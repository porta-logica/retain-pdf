> English translation of [docs/ops/planning/backend-review/20261024-同步收进来的路径只能在数据目录里.md](../../../../../../docs/ops/planning/backend-review/20261024-同步收进来的路径只能在数据目录里.md). The Chinese original is authoritative.

# Synchronized Paths Must Be Within the Data Directory

> 2026-10-24, Addressing [Server-Side Engineering Review](20261024-Backend%20Engineering%20Review.md) - M10. Branch: `fix/sync-path-confinement`.

## Problem

Multi-device synchronization (folder or WebDAV) writes entire records from other devices into the local database. The file manifest (`files`) has already been checked: it can only contain relative paths, cannot contain `..`, and must reside within the `jobs/` or `uploads/` directories. However, the **path column stored in each row** has not been checked:

- `uploads.stored_path`, `job_artifact_entries.relative_path`, `agent_calculation_artifacts.relative_path`,
  `document_versions.artifact_key`, and the artifact paths within `artifacts.artifacts_json`;
- Before sending, the sender replaces paths within their data directory with `{{data_root}}/…`, and the receiver converts them back to the local data directory. Absolute paths outside the data directory are preserved.
- During reading, `resolve_data_path` returns absolute paths as is, without checking if they are within the data directory (writing uses `to_relative_data_path` to reject paths outside the data directory, but reading does not).

When using WebDAV with a third-party or shared account, the other party might write a record with a `stored_path` of `/Users/<someone>/.ssh/id_rsa`. This would cause the download, task creation, and other interfaces to read this file on the local machine. Before this change, three such records were accepted (applied: 3).

## Solution

This involves two layers, each addressing a different aspect:

- **During Receiving (Synchronization):** (`retainpdf-data/src/sync/files.rs`'s `path_outside_data_root`, called within `engine.rs`'s `consider`):
  For the columns mentioned above, and for any string containing `/` or `\` in the artifact manifest (which does not include `/` in the ID, timestamp, or status), after removing the `{{data_root}}` prefix,
  the resulting path must be a relative path consisting only of regular names: absolute paths, Windows drive letters, and `..` are considered out of bounds. Records that are out of bounds are rejected and counted as `rejected`, with the table, column, and path logged. Data from normal devices already satisfies this requirement.
- **During Reading:** (`retainpdf-core/src/storage_paths/path_ops.rs`'s `resolve_data_path`): Absolute paths must be within the data directory and cannot contain `..`. If there is a mismatch (e.g., the data directory is configured as a relative path, or a symbolic link exists, such as `/tmp` -> `/private/tmp` on macOS),
  the comparison is performed after expanding the path. An error is returned if the path is out of bounds, which the calling code typically treats as the file not existing. This applies to paths used during downloads, reads, task resumptions, and AI-powered document editing.
- As a side effect: The `resolve_stored` function used during export synchronization also no longer accepts paths containing `..` (e.g., `/data/../etc`, which starts with `/data` literally).

## Impact

- Absolute paths outside the data directory in old records (e.g., if the data directory was changed in the past, and files from the old location are still present) will no longer be accessible.
  Writing paths outside the data directory has always been rejected (`to_relative_data_path`), so these records likely originate from very old versions or synchronizations.
- Synchronization: Only records with out-of-bounds paths are rejected. Records with out-of-bounds paths originally point to paths on the sending machine, which would not be accessible on the local machine anyway.

## Not Addressed

- The `jobs.command_json` has not been checked on a per-column basis: the runner does not directly execute it during the rebuild phase (the review only noted that this is to be confirmed), and the read-side restrictions already prevent path-related reading issues.
- The overall synchronization model (which trusts the other end for the entire row) has not been changed. The risks associated with shared accounts are documented.

## Testing

- `retainpdf-core`'s `storage_paths::tests`: Absolute paths outside the data directory, absolute and relative paths containing `..`, and sibling directories with only a different extension all result in errors;
  old absolute paths within the data directory are parsed as expected; data directories accessible through symbolic links are correctly resolved.
- `retainpdf-data`'s `sync::tests::rows_pointing_outside_the_data_directory_are_not_applied`: The three upload records with out-of-bounds `stored_path` values
  (`/etc/passwd`, `{{data_root}}/../…`, `uploads/../../…`) are all rejected, and these rows do not exist in the database;
  `artifact_manifests_are_checked_for_paths_outside_the_data_directory`: Out-of-bounds paths in the artifact manifest (including nested diagnostic artifacts and Windows paths) can be detected, and normal manifests are not falsely flagged.
- Reverse verification: Disabling the check during receiving results in all three records being accepted (`applied: 3`); disabling the check during reading results in the `resolve_data_path` line showing a red error.
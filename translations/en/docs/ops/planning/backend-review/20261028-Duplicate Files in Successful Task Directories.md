> English translation of [docs/ops/planning/backend-review/20261028-成功任务目录里的重复文件.md](../../../../../../docs/ops/planning/backend-review/20261028-成功任务目录里的重复文件.md). The Chinese original is authoritative.

# Duplicate Files in Successful Task Directories (2026-10-28)

This document outlines the automated cleanup of data directories. The user defined the following four rules on 2026-10-28:

| Item | User-Defined Action |
|---|---|
| Duplicate intermediate files within successful tasks (OCR raw zip files, original PDF and image copies extracted from the zip, multiple copies of `rendered/` zip files, `.previous.pdf` after a successful re-render) | Delete immediately after success |
| Intermediate files for rendering preparation (`artifacts/render_prepare/`, `render_prewarm/`) | Retain for a duration based on `RUST_API_DERIVED_CACHE_RETENTION_DAYS` (default: do not clear) |
| Entire directory of failed or cancelled tasks | Do not automatically delete |
| Duplicate uploads | Reuse with hard links (another branch: `fix/upload-dedupe-hardlink`, documented in `20261028-重复上传用硬链接共用一份.md` in the same directory) |

The translated text, normalized documentation, translation checklists, and Markdown files that readers and libraries use for re-rendering should not be deleted.

## Clarifications

Two read-only proxy agents have been reviewed in detail to determine who reads these files and what the consequences are if they are missing (code locations are noted in their respective reports; conclusions are as follows):

- A book, from the time it is uploaded to the time it is translated, has 3 complete copies of the original PDF: 1 in the `uploads/` directory, 1 in the task's `source/` directory, 1 as `*_origin.pdf` extracted by MinerU, and 1 within the OCR zip file. The original text is *not* stored in the `documents/<book>/` directory.
- **OCR Raw Zip File:** No one reads this after it is extracted. Reuse of OCR, continuation of processing, and re-rendering only require the normalized document, the original text, and the layout. This file is listed for administrators only as `ocr-provider/raw.zip`. The "availability and size" information in the list is recorded in `job_artifact_entries` when the job is created. **If deleted, this field must be cleared and re-saved**, otherwise, the list will still show it as present.
- **MinerU Extracted Directory:** The `source_pdf` is *never* written to this directory (both Rust and Python copy it to `source/`); readers only read the `md/` directory, and there is no fallback to read the extracted directory (a test specifically asserts that the original Markdown is not exposed externally); the `md/` directory is copied from the MinerU OCR process every time, starting on 2026-04-05. After normalization, the extracted directory only contains the `layout.json` file, which is read (an error occurs if it is missing when reusing OCR). The images referenced in the `md/images` directory are hard links to the extracted images, so deleting the `images/` directory only removes the unreferenced images.
- **`rendered/<task>.zip`:** Only written to, not read. Synchronization specifically excludes it, and it does not appear in the file list.
- **`.previous.pdf`:** Used only during the queuing period (for library merging) and during this failure (as a fallback `output_pdf`). It is no longer read after success and is overwritten by the next re-render.
- **Rendering Preparation and Warm-up:** The cache is found by fingerprint. If missing, it is re-prepared (if warm-up is missing, it falls back to synchronization preparation). The warm-up manifest file `render_source_prewarm_manifest.json` is read by the rendering layout interface (if missing, it returns an empty result, and font size adaptation is degraded). Synchronization also retains this file, so it is preserved. The `render_prewarm/visual_profile.v1.json` path recorded in `pipeline_summary.json` is only for recording purposes and is only read by the pipeline; it is re-generated during preparation.
- **`downloads/<task>.zip`:** Re-generated for each request (a temporary file with a rename). There is a small time window between generation and delivery, so only files older than one hour are deleted.
- **Shared Directory:** The output of OCR sub-tasks is written to the parent task directory, and tasks that reuse OCR or translations point to other directories. Therefore, any directories referenced by queued or running tasks are not touched.

## Implementation

- New module `artifacts/intermediates.rs` within the `retainpdf-files` package:
  - `prune_succeeded_job_intermediates(data_root, job)`: Only deletes intermediate files within the task's own directory `jobs/<task>/`; does not delete anything if the task ID is not a standard name; does not follow symbolic links. Only recognizes the MinerU extracted directory (based on `provider_artifact_layout(Mineru)`) and requires the presence of `md/full.md`; any files referenced by fields in the record are retained. The previous translation is only deleted if its name is `.previous.pdf` and *not* `output_pdf` (if `output_pdf` is not present, it may be because a re-render was started); if it is present, it is considered the current version and is not deleted (the next re-render will overwrite it).
  - `clear_pruned_record_fields(data_root, job)`: Clears fields in the record that point to the task's own directory, which reference the original zip file ( `provider_zip`, `provider_bundle_zip` in the diagnostic information) and the previous translation (`previous_output_pdf`, `previous_finished_at`). Does not handle fields that point to other directories.
  - `job_dirs_referenced_by(data_root, job)`: Returns the task's own directory, the `source.artifact_job_id`, directories of OCR sub-tasks, and directories where the artifacts are located.
- Bundling and downloading no longer copies `rendered/<task>.zip` (`bundle.rs` removes `persist_bundle_copy`).
- Derived artifact retention (`derived_artifacts/retention.rs`) is extended to include `render_prepare/` and `render_prewarm/`: Each item (sub-directory) is checked for the most recent file; files older than the specified duration are deleted (the warm-up manifest is not deleted); a new function `prune_stale_download_bundles` is added.
- The database is updated with `succeeded_job_ids` and `unfinished_job_ids`.
- The complete cleanup process in `app/cleanup.rs` (runs once at startup and then every `RUST_API_CLEANUP_INTERVAL_SECS`, default: 6 hours):
  1. First, identify directories referenced by queued and running tasks.
  2. For each successful task (directory not in the list above), delete duplicate files, then clear fields for the task and its OCR sub-tasks; if changes are made, use `cas_save_job` to save only the `succeeded` state (if it is re-run during this process, it will not be saved until the next run); the file list is re-calculated during saving.
  3. Delete zip files older than one hour from the `downloads/` directory.
  4. Recycle derived caches based on the specified duration, skipping the directories listed above.

## Differences from the User-Defined "Delete Immediately After Success" Action

The deletion is performed during the next periodic cleanup: one run at startup, and then a default of once every 6 hours, *not* immediately after a task succeeds. The point at which the task completes is within the runner package, which is one layer below the file package and is not used by the runner; if it were, it would require changes to the dependencies. Waiting 6 hours has minimal impact (the temporary disk space used is temporary). To make it faster, reduce the value of `RUST_API_CLEANUP_INTERVAL_SECS`; each run only performs a few `stat` operations on the directories of successful tasks.

## Not Implemented

- For tasks that reuse OCR from others, the copied `provider_zip` path in the record is not cleared: the cleanup only modifies the records and sub-tasks within the task's own directory. For these tasks, the file list will show `ocr-provider/raw.zip` as present, and a 404 "not_ready" error will occur during download (the file's presence is checked before download), and it will only be visible to administrators.
- Directories of failed or cancelled tasks are not automatically deleted (as per user definition).
- There is a small window (milliseconds) between checking and deleting: during this time, someone may start a re-render, which could result in the previous translation being deleted, and if the re-render fails, the previous version cannot be retrieved; if the rendering cache is deleted, the render will still proceed as normal.
- The pipeline stores nearly complete PDFs in `artifacts/render_prepare/source_base/base.pdf` and `text_strip/stripped.pdf`, and these are deleted only based on the derived cache retention duration.

## Verification

- 8 new tests in the file package (`artifacts/intermediates_tests.rs`): Files that should be deleted are deleted, and files that should be retained are retained (original text, layout, normalized document, `md/`, translation, pipeline output); fields are cleared after deletion, and nothing is done on subsequent runs; the directory is not touched if `md/full.md` is missing; directories of other vendors are not touched; only the previous version is deleted (if it is being used as a fallback `output_pdf`); directories referenced by other tasks are not deleted or cleared; the task ID is not deleted if it is not a standard name; only the link itself is deleted from symbolic links in the extracted directory; referenced directories are considered complete.
- The derived cache test includes rendering cache: Expired preparation directories and warm-up files are deleted, and the manifest is retained; if any new file exists in the directory, the entire directory is retained; old zip files in `downloads/` and temporary files that are not retained are deleted, while new files and other files are retained.
- 3 new tests in `api_tests/job_intermediates_cleanup.rs`: After a complete cleanup, duplicate files are deleted, record fields are cleared, the file list no longer lists `ocr-provider/raw.zip`, and the task is still in the `succeeded` state; referenced directories by queued tasks are not touched; old bundled zip files are deleted, and files older than one minute are retained.
- Reverse check: Disabling the "do not touch referenced directories" test causes a test to fail; disabling field clearing causes another test to fail; re-enabling them restores the tests to passing.
- A complete pre-merge check is available in the merge description.
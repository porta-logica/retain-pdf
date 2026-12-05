> English translation of [docs/ops/planning/backend-review/20261024-启动时的旧数据修正改成迁移.md](../../../../../../docs/ops/planning/backend-review/20261024-启动时的旧数据修正改成迁移.md). The Chinese original is authoritative.

# Startup Data Correction Modified to Migration

> 2026-10-24, Addressing the issue related to database package bypass logging in M6 (part) and M11, as part of the [Server-Side Engineering Review](20261024-Backend%20Engineering%20Review.md).
> Branch: `fix/db-startup-cleanup` (following `fix/auth-key-baseline`).

## What was done

- **`cleanup_legacy_workflows` refactored into migration v29** (`database/retainpdf-db/src/db/schema/migrations/v29_legacy_mineru_workflow.sql`):
  In the early days of 2026, the workflow was called `mineru`, which was later renamed to `book`. This correction previously ran during each startup of `rust_api` (`app/state.rs`'s `build_state`),
  performing a `LIKE '%"workflow":"mineru"%'` check on `events.payload_json`.  As the event table grew, this resulted in a full table scan. Since the current code doesn't support `mineru` (the `WorkflowKind` enum doesn't have this value), it was changed to run only once during the upgrade: the three `UPDATE` statements were moved directly into the migration, and the `Db::cleanup_legacy_workflows` function and its call during startup were removed.
  The script `backend/api/scripts/cleanup_legacy_workflows.py` used for manually cleaning up old libraries was not modified.
- **`eprintln!` in database packages replaced with `tracing`** (stderr in the desktop version and Docker may not be monitored):
  - Upgrade failure: `tracing::error!`, indicating "Upgraded without a fallback copy." The upgrade proceeds as normal: if the backup directory is inaccessible, the program should not start.
  - Failure to set up WAL after backup: `warn`.
  - During book library startup (cleaning up orphaned books that haven't been uploaded: `info`; full-text index backfill failure, invalid upload path, or read errors: `warn`).

## What was not done

- `ensure_*_column` incorporated into the schema migration, and `CREATE TABLE IF NOT EXISTS` in `apply_schema` consolidated:  This affects the table creation paths for all libraries, requiring individual verification of each historical version to ensure consistent results after the upgrade. This will be addressed separately.
- Rejecting upgrades when backups fail (configurable):  Make failures visible first; whether to block the upgrade will be determined based on actual failure scenarios.
- Storing quoted JSON strings in status columns (e.g., `"queued"`) and accepting both writing styles during comparison:  Changing the storage format involves synchronization, backups, and all read/write operations, which is beyond the scope of this change.

## Testing

- `retainpdf-api`'s `app::state::tests::upgrading_to_v29_rewrites_legacy_workflow_rows_once` (formerly `build_state_cleans_legacy_workflow_rows`):
  A library is initialized as v28 and contains a single `mineru` task and event. After startup, the `workflow`, `request_json`, and event are all changed to `book`. If a library is already v29, starting it again should leave newly written entries with the old name (proving that the scan no longer runs repeatedly). A reverse check is performed: changing v29 to an empty statement should result in a failure.
- The migration tests for `retainpdf-db` (version continuity, non-duplicate names, idempotence) pass as expected.
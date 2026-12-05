> English translation of [docs/ops/planning/backend-review/20261028-恢复备份期间不建任务不收上传.md](../../../../../../docs/ops/planning/backend-review/20261028-恢复备份期间不建任务不收上传.md). The Chinese original is authoritative.

# No task creation or uploads during backup restoration (2026-10-28)

[Request to decouple backup restoration and synchronization](../api-reorg/20261022-backup-restore-and-sync-outside-the-request.md) - "Not done" - The first item: " 'Restoring' indicator, task creation entry returns 409."
User requested this to be implemented on 2026-10-28.

## Problem

The backup restoration process takes several seconds: It involves checking the backup (decompression, integrity, version), creating a copy of the backup before restoration, applying the schema to the replica, and finally, switching the database. During this process, before the database switch, there's a check to see if any tasks are queued, and while the tasks are running (`restore_blocked`), and during the few seconds involved:

- New tasks: The task record is overwritten by the database switch, but the task directory is created, resulting in a directory without a corresponding record.
- Uploads: Upload records and associated files are overwritten, leaving the files in the `uploads/` directory (which are then orphaned and cannot be found by the cleanup process, which deletes files based on records in the database).

## Solution

- The `Db` package will add an in-process read-write lock (`restore_gate`) for each database instance (clones share the same lock):
  - `Db::begin_restore()`: Acquires the write lock for restoration and releases it if the process is terminated.
  - `Db::hold_off_restore()`: Before creating tasks or saving uploads, attempts to acquire the lock (`try_read`). If the lock is already held (meaning restoration is in progress), it immediately returns `RestoreInProgress` (without waiting). Otherwise, it acquires the lock after the upload is saved.
- The `restore_in_place` package acquires the lock at the beginning (`begin_restore`) and holds it until the database switch is complete. Tasks and uploads (holding a read lock) are completed before the restoration process begins. The tasks created before the database switch will still block the restoration process (`restore_blocked`), while uploads will be saved normally and then overwritten by the database switch. Only tasks that were created *after* the "restoration started" message will not be affected.
- Entry points: The `submit_job` package (for all new tasks) and `relaunch_in_place` (for in-place restarts) will be modified. The `publish_upload` package (for saving uploads before hard linking) will also be updated. If a request is rejected, a 409 `restore_in_progress` error will be returned. In this case, task creation will be rejected before the directory is created, and temporary upload directories will be deleted along with the `PendingUpload` object.
- The lock is a synchronized `std::sync::RwLock`. Task submission, upload saving, and the restoration process all run in blocking threads. The lock does not involve `await`.

## Not Implemented

- Only affects the current process: `jobsd` will not create tasks (it only creates tasks using the `rust_api`), and the CLI offline restoration process should not be running.
- AI-related operations such as writing messages, modifying the glossary, changing metadata for books, and synchronizing changes will not be blocked: These operations will be lost if the database is switched during the process. AI operations are not addressed in this implementation. Synchronization is already paused during the restoration process.
- There are no specific user-facing prompts (the handover documentation includes optional implementation details).

## Verification

- `Db` package: `work_is_refused_while_a_restore_runs_and_allowed_again_after` (clones share the same lock, the lock is released after restoration, and there is no mutual exclusion between read locks), `a_restore_waits_for_work_already_in_progress`.
- `restore_in_place` package: `a_restore_waits_for_work_already_holding_off_the_restore`: The entire restoration process (`BackupService::restore`) waits when a read lock is held. When the lock is released, the restoration succeeds and the lock is reopened.
- `rust_api`: `api_tests::restore_in_progress`: Creating tasks and uploads during restoration returns a 409 `restore_in_progress` error, and no task records, task directories, or upload directories are created. After the restoration is complete, the same request will return a 200 status code.
- Reverse check: Removing `begin_restore` from the `restore_in_place` package results in a red error. Removing `hold_off_restore` from the `submit_job` package results in a red error. Reverting these changes results in green status.
- For a complete list of pre-merge checks, see the merge description.
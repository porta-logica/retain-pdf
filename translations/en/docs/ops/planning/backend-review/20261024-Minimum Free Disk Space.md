> English translation of [docs/ops/planning/backend-review/20261024-磁盘剩余空间下限.md](../../../../../../docs/ops/planning/backend-review/20261024-磁盘剩余空间下限.md). The Chinese original is authoritative.

# Disk Space Threshold

2026-10-24. Addressing half of the tasks related to the [Backend Engineering Review](20261024-Backend%20Engineering%20Review.md) (M4). Branch: `fix/disk-space-guard`.

## Problem

Currently, only the CLI-based `doctor` tool checks disk space on the entire backend. When the disk is full, SQLite commits fail, workers cannot write output files, tasks fail in batches, and there are no prior warnings. Task directories and derived caches are also only cleared when a user deletes a task.

## Decision

- **Threshold:** `RUST_API_MIN_FREE_DISK_MB` (default: `1024`, `0` disables the check) will be added to `AppConfig.min_free_disk_bytes`.
  The available disk space will be determined using `statvfs`'s `f_bavail × f_frsize` (the portion available to regular users). If the path doesn't exist, the nearest existing parent directory will be checked.
  If the information cannot be obtained (e.g., on Windows, or if the call fails), the check will be bypassed – it shouldn't prevent normal usage if the information cannot be retrieved. The code is located in the `disk_space` module within the `retainpdf-api-base` core package.
- **Reject New Requests, Don't Interfere with Running Processes:** When the disk space is below the threshold, return a 503 error with `error.details.reason = "insufficient_storage"` (a new `AppError::service_unavailable_because` will be added).  This 503 error will have the same structure as a standard 503 error, but with the addition of the `reason` field. A warning log message will also be recorded.
  - **Uploads:** Before processing the request body, check the disk space against the threshold. After the upload service receives the entire file, check the disk space again based on "threshold + twice the file size" (as originally intended).
  - **Task Creation:** The `submit_job` function checks the disk space before creating the task directory and persisting data to the database. All entry points for creating new tasks will pass through this check.
  - **In-place Relauch:** The `relaunch_in_place` function checks the disk space before moving existing PDF files and persisting data to the database (if rejected, no changes will be made, and this rule remains unchanged).
  - **Do Not Check Running Tasks:** Stopping a process midway is worse than the disk being full, and these processes are already consuming resources.
- **`/health` Endpoint:** The `/health` endpoint will report: `data.disk = { free_bytes, min_free_bytes, low }`. The `/ready` endpoint will not change: the web container and other backend components should only start after the backend is ready.  Even if the disk is full, users should be able to access the page to delete tasks and free up space.
- **No Periodic Cleanup Task for Alerts:** A periodic cleanup task is too infrequent (running only every 6 hours).  Recording a log message each time a request is rejected is more direct.

## Not Implemented (Remaining Half of M4)

- Automatic cleanup of final task directories and derived artifacts (Word documents, side-by-side comparisons, page previews). Deleting user data is risky, so a retention policy must be defined first (default: disabled, based on the number of days, only deleting artifacts that can be recreated), and this will be implemented separately.
- Preventing multiple uploads of the same PDF file (a known issue for the library audit).

## Testing

- **Core Package:** Verify that the check uses the parent directory when the path doesn't exist. Ensure that a threshold of 0 disables the check, a threshold of 1 byte is sufficient, a threshold of `u64::MAX` is always insufficient, and a 503 error with `insufficient_storage` is returned. Verify that the 503 error with a reason is consistent with a standard 503 error in all fields except for the added `reason` field.
- `rust_api api_tests::disk_space`: When the threshold is set to `u64::MAX`, uploading a file should result in a 503 error, and the upload directory should be empty. Increasing the threshold after uploading a PDF should result in a 503 error when creating a task, and there should be no task entries. The `/health` endpoint should report `low: true`, while the `/ready` endpoint should still return 200. Setting the threshold to 0 should report `low: false`. Removing the disk space checks in task creation and uploads should result in red test failures (as confirmed through testing).
- The test configuration sets the threshold to 0 (the disk space of the test machine is not managed by the testing framework). The specific threshold to be tested should be configured in each test case.
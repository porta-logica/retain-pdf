> English translation of [docs/ops/planning/backend-review/20261024-派生缓存的定期回收.md](../../../../../../docs/ops/planning/backend-review/20261024-派生缓存的定期回收.md). The Chinese original is authoritative.

# Periodic Reclamation of Derived Caches

Second half of M4 (the first half is [Disk Space Lower Limit](20261024-Minimum%20Free%20Disk%20Space.md)). Review of the original text can be found in [Backend Engineering Review](20261024-Backend%20Engineering%20Review.md), M4.

## Agreed-upon Strategy (User Choice)

Only delete **derived caches that can be rebuilt on demand**, and disabled by default:

- New configuration: `RUST_API_DERIVED_CACHE_RETENTION_DAYS` (default: `0`, meaning no cleanup), added to `CleanupConfig.derived_cache_retention_days`.  The service will not start if the value is invalid (similar to `env_u64_allow_zero` in M12).
- Follows the existing periodic cleanup process (`RUST_API_CLEANUP_INTERVAL_SECS`, default: 6 hours; runs one cycle when the service starts).
- What to delete:
  - In the `jobs/<job>/artifacts/` directory for jobs that have completed (successfully, failed, or cancelled): `<job>-side-by-side.pdf`, `<job>-layout-*.docx` (for different DPIs and exporter versions), `*.linearized.pdf`, `preview-source-p*.jpg`, `preview-translated-p*.jpg`, and their corresponding metadata files (e.g., `<filename>.inputs.json`).
  - Page previews and metadata files in the `documents/<document>/pages/` directory for books.
- Delete files based on their modification time; files older than the retention period are deleted. They will be regenerated during the next download or page turn (generating a full book in Word can take several minutes).
- What *not* to delete: Translated PDFs, original documents, normalized documents, files written by the pipeline to `artifacts/` (e.g., `pipeline_summary.json`, rendering preheating, preparation stages), covers and thumbnails (each thumbnail is small, and opening a library listing would require rendering dozens of them), temporary files being generated, caches for jobs that are queued or running, and symbolic links.

## Why use filenames?

The `artifacts/` directory contains more than just caches; it also contains files written by the pipeline. Deleting them would prevent them from being recreated. Therefore, only filenames used by the generation process are considered for deletion. The filenames are defined in several functions within `derived_artifacts.rs` (`side_by_side_file_name`, `layout_docx_file_name`, `linearized_file_name`, `job_page_preview_file_name`, `document_page_preview_path`), which are used for both generation and reclamation. If the filenames are changed on the generation side, the reclamation process will not recognize them, and the tests will fail.

## Additional Notes

- Previously, the entire cleanup process (deleting events, orphaned uploads, scanning job directories) was executed synchronously within the async loop, including the initial cleanup cycle when the service started. Now, it runs through `run_cleanup_blocking` (using `spawn_blocking`).
- Added `terminal_job_ids()` to the database.

## Not Implemented

- Derived caches in the merged results directory (`documents/<document>/merged/<fingerprint>/artifacts/`): This directory uses content-based naming and is immutable, with its own lifecycle. This will be addressed separately.
- ZIP files for downloads (`downloads/`, `translated/<job>.zip`): These are not cached; they are repacked for each request and will be handled separately.
- Intermediate products for failed jobs and reclamation of entire job directories: The user did not choose this option (as it involves deleting files that cannot be easily recreated).
- Duplicate uploads of the same PDF file.

## Testing

- File package `derived_artifacts::retention`: This test deletes all generated filenames along with their metadata files. It preserves pipeline artifacts, covers, thumbnails, temporary files, files with the same name in subdirectories, and files from other jobs. It preserves files that are not expired. It does not follow symbolic links. Job IDs `..`, with slashes, or empty values are not deleted. Page previews for books are deleted, while covers and the AI workspace are preserved.
- Rust API `api_tests::derived_cache_retention`: This test verifies that the entire cleanup process only deletes expired caches for successful and failed jobs and expired page previews for books. It preserves caches for jobs that are running and not expired, and files written by the pipeline. When the retention period is 0, no files are deleted.
- Reverse Verification: Disabling the filename filtering causes both sides of the test to fail (verified).
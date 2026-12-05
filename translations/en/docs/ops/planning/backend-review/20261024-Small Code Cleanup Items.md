> English translation of [docs/ops/planning/backend-review/20261024-几处小的代码清理.md](../../../../../../docs/ops/planning/backend-review/20261024-几处小的代码清理.md). The Chinese original is authoritative.

# Minor Code Cleanups

Here are a few small code cleanup tasks that can be addressed during the L5 server-side engineering review (see [Server-Side Engineering Review](20261024-Backend%20Engineering%20Review.md)).

## Completed

- **Regular expression compilation:** In `retainpdf-jobs/src/reader/markdown.rs` (modifying image links when reading Markdown), there are three instances. In `retainpdf-runner/.../paddle_markdown.rs` (Paddle Markdown processing), there are six instances, where `markdown_image_from_attrs` compiles the regular expression for each image.  This has been changed to compile it once and store the result as a static variable (the task package uses `std::sync::LazyLock`, and the runner uses the existing `once_cell::sync::Lazy`).
- **WebDAV synchronization lock poisoning:** In `retainpdf-data/src/sync/webdav.rs`, three caches (created directories, downloaded files, and abandoned downloads) previously used `lock().expect("… poisoned")`. After a single panic, subsequent synchronization attempts would also panic. These caches only protected the cache during a single synchronization round and would not prevent partially written data. This has been changed to `relock`: even if the lock is poisoned, it can still be reacquired.
- **Duplicate `upsert` logic:** In `database/retainpdf-db/src/db/job_writes.rs`, the `cas_save_job` function duplicated the preparation logic from `prepare_job_write` (synchronizing the running state, resuming from a previous PDF, normalizing paths, and handling JSON segments) and the entire `INSERT … ON CONFLICT` statement from `persist_prepared_job`, each for approximately 60 lines. This has been refactored to directly call these two functions. The code for checking status and iteration count remains unchanged.

## Not Completed (Remaining L5 Items)

- **Chained `pub use` statements:** In `retainpdf-runner` and `retainpdf-data`, there are chained `pub use retainpdf_core::{config, models, …}` statements.  `retainpdf-data` imports too many things. The task package directory follows the HTTP nine categories, which were intentionally left as a transitional measure during unpacking.  Changing this would require modifying numerous import paths, which is a separate discussion.
- **Long `AppError` file with `unreachable!("handled above")`:** The `AppError` file is long and contains `unreachable!("handled above")`.  That branch is indeed unreachable (as it is handled above), so it is not considered a problem.

## Testing

- `retainpdf-data` `sync::webdav`: After lock poisoning, the `relock` mechanism allows for continued reading and writing (new functionality). Existing synchronization tests still pass.
- `retainpdf-db`: All 153 tests pass as before (including tests for the status, iteration count, and cases where rows are not inserted if they do not exist in `cas_save_job`).
- `retainpdf-jobs`: Markdown tests and `retainpdf-runner`: related Paddle tests pass as before.
> English translation of [docs/ops/planning/api-reorg/20261019-正确性与状态一致性审计明细/2-书库与归属.md](../../../../../../../docs/ops/planning/api-reorg/20261019-正确性与状态一致性审计明细/2-书库与归属.md). The Chinese original is authoritative.

# Document Library, Documents, and Task Attribution (documents / jobs.document_id / active_job_id)

Code Reviewed: Integration worktree `wt-int` (all paths below are relative to it).

## Conclusion

The core functionality related to document handling is relatively stable: uploading documents, deleting entire books (`delete_document_cascade`), reverting book pointers when a task is in its final state or canceled (`active_job_after_success` / `release_document_active_job`), merging fingerprint catalogs for reading, and atomic publishing are all handled within single transactions or immutable directories, and have targeted tests. The real problems are concentrated in three main areas. First, `documents.active_job_id` has two conflicting sets of rules: at runtime, releasing a job preserves the associated failed task, giving priority to running tasks, while `backfill_active_jobs`, which runs every time `Db::init` is called (both for the API and `jobsd`), ignores these rules and clears the pointer for books without successful tasks to NULL. Second, the "deletion" process only handles the deleted object itself: forcefully deleting a running task does not cancel the runner, nor does it check whether other tasks depend on the deleted task's directory or translation. Deleting a book misses derived directories like `data/documents/<id>/`, and deleting a task does not rebuild the full-text index. Third, the paths for writing the final state at runtime (during recovery) bypass the maintenance of book pointers and the full-text index. No issues were found that would cause users to lose their original text or have different books intermingle their content.

## Issues

### 1. Forcefully deleting a running task/book does not cancel the runner, and the deleted task row can be written back by the runner.
- Severity: Medium (only triggered by `force=true`, but triggers a state error that does not self-correct; also continues to consume OCR/model quotas)
- Confidence: Confirmed (code for both the deletion and writing back sides has been reviewed; no real-world reproduction has been performed, and the specific moment when the runner writes back to the database has not been traced)
- Scenario:
  1. Task J is running, and `DELETE /library/books/J?force=true` (or `DELETE /documents/:id?force=true`) is executed.
  2. `ensure_deletable` allows the deletion because of `force` (`books.rs:102`), and then directly deletes the `jobs/events` rows (`books.rs:62`, `documents.rs:171`) and the disk directory. The entire process does not call `cancel` and does not notify the runner.
  3. The runner/sub-process continues to run. The runner's progress and logs are written using `persist_job_with_resources` (`job_events.rs:69-77`), which uses `INSERT … ON CONFLICT DO UPDATE` (`job_writes.rs:59-64`). If the row does not exist, it is re-inserted. For the final state, `cas_save_job` is used, which, if the row does not exist, sets `current_status` to None, skips the expected state check, and also performs an INSERT (`job_writes.rs:151-169`).
  4. Result: The deleted task reappears as running after a few seconds, with `document_id` set to NULL (upsert does not write `document_id`). When reaching the final state, `job_document` is re-assigned based on `upload_id` (`lifecycle.rs:347`), and the book pointer is updated. If `delete_document` is used, the `documents` row is gone, and the job becomes an orphaned job without a book. Because the output directory is deleted, the pipeline often fails, resulting in a "failed task that reappeared after being deleted." The subprocess continues to consume external quotas after the directory is deleted.
- Location: `backend/packages/retainpdf-library/src/books.rs:45,62,102-110`; `documents.rs:147,171`; `database/retainpdf-db/src/db/job_writes.rs:59-64,151-169`; `backend/packages/retainpdf-runner/src/job_runner/lifecycle.rs:347`
- Why the existing protection is insufficient: Only the `ensure_deletable` protection of 409 is present, but `force` bypasses it. There is no check on the runner side for "if my row is deleted, then exit" (grep `deleted`/no results from handling missing rows). The tests do not include a deletion use case with `force=true`.
- Suggested fix: Before force deleting, call `cancel_job` (wait for the final state to be written using CAS, and the worker to exit), and then delete the row. Alternatively, return `false` when the CAS writes to a non-existent row (do not perform the INSERT). This has no impact on the frontend (the frontend does not pass `force`).

### 2. Deleting a task does not check whether other tasks depend on its output, which will cause a 500 error for reading the entire book later.
- Severity: Medium (causes errors, and requires deleting the dependent tasks to recover)
- Confidence: Confirmed (the path from Rust to Python merge commands has been reviewed; no actual Python execution has been performed)
- Scenario:
  1. Book D has a translation task A (succeeded). The user performs "font replacement and re-layout" on A, creating a render task R. The `translations_dir` of R points to the `translated/` directory of A (`render_flow_artifacts.rs:42,62`; the comment in `merge/reading.rs` for `producer_created_at` also mentions this).
  2. The user deletes A (`delete_library_book`, which only deletes A and `A-ocr`, `books.rs:38-67`). The entire directory of A is deleted.
  3. Subsequently, when accessing `GET /documents/D/reading`, `job_merge_source(R)` only requires the existence of `rendered/*.pdf` and the correct number of pages for R, and uses `resolve_data_path` to resolve `translations_dir` without checking for its existence (`merge/sources.rs:121-125`). R is added to the merge plan, and `artifacts_plan_json` passes the non-existent directory to the Python `merge-translated-artifacts` script. When the `translation-manifest.json` is missing, Python directly throws a `MergeArtifactsError` (`render/tools/merge_translated_artifacts.py:191-193`). The entire reading entry returns a 500 error until R is also deleted.
  4. Similar: Directly referencing the OCR of a deleted task (using `artifact_job_id`) in a translation task will result in an error during a retry/resume. This is less severe than issue #1.
- Location: `books.rs:38-67`; `merge/sources.rs:121-125`; `merge/build.rs:127-145` (`artifacts_plan_json` only checks for `translations_dir` as `Some`)
- Why the existing protection is insufficient: `reading_tests.rs:49 a_render_job_whose_producer_is_gone_falls_back_to_its_own_time` only covers the scenario of "reverting the rendering job's submission time," but not what happens when the producer is deleted.
- Suggested fix: In `job_merge_source`, require the existence of `translations_dir/translation-manifest.json` and do not participate in the merge if it does not exist. Fundamentally, check "who is referencing me" (`translations_dir`, `artifact_job_id`) before deleting a task and return a 409. This has no impact on the frontend.

### 3. The `backfill_active_jobs` function, which runs every time `Db::init` is called, has rules that are opposite to the runtime rules: it will change the pointer to the best successful task, and clear it to NULL if there is no successful task.
- Severity: Medium (triggered by API or `jobsd` restarts; only affects book card display/the "current task" and does not cause the task to be lost)
- Confidence: Confirmed (SQL semantics: `x IS NOT NULL` is true when x is not NULL; the subquery returns no rows when `SET active_job_id = NULL`)
- Scenario:
  1. Book D has only one task J, which fails (or is still running). The book card points to J. The design of `release_document_active_job` is "if there is no successful task, keep the failed task pointer so that the user can see the error and retry" (`crud.rs:553-563` and the test `release_active_job_falls_back_only_when_…`).
  2. The API is restarted (`state.rs:44`, `db.init()`), or the remote `jobsd` is restarted separately (`backend/jobs/src/main.rs:191` also calls `init()`). At the end of `init`, `backfill_library_records` is unconditionally called, which calls `backfill_active_jobs` (`backfill.rs:209-221`): `UPDATE documents SET active_job_id = (BEST_SUCCEEDED) WHERE active_job_id IS NOT (BEST_SUCCEEDED)`. `BEST_SUCCEEDED` only looks at succeeded tasks and is NULL if there are none, so the `active_job_id` of D becomes NULL.
  3. The failed task pointer disappears. If J is running at the time of the restart, `release_document_active_job` requires that "the book card still points to it" before taking action (`crud.rs:569`). Because the value is NULL, the card will not reappear. If `active_job_after_success(current=None)` is called, it will point back (so the success path self-recovers, but the failure path does not).
  4. Conversely: If a book has an old successful task S and a new running task N, the book card points to N (set at the time of submission). The restart changes the card to S, and the progress of N disappears from the book card until N succeeds. The runtime rule (`IN_PROGRESS_JOB_SQL`) clearly states that the running task should have priority.
  5. In addition, `init()` runs `reconcile_owned_runtime` (`state.rs:51`) before `backfill_active_jobs`, so it sees the old "legacy running" state.
- Location: `database/retainpdf-db/src/db/documents/backfill.rs:11-17,209-221`; `database/retainpdf-db/src/db/db.rs:355`; `crud.rs:12-34,553-590`; `backend/api/src/app/state.rs:44-52`
- Why the existing protection is insufficient: The test `active_job_backfill_prefers_non_ocr_success_over_newer_ocr_job` only verifies that "when there is a successful task, switch to the best one" but does not cover the cases of "no successful task" or "a task is running".
- Suggested fix: The backfill should only fix "orphaned/pointing to a non-existent task" and "pointer is NULL and there is a successful task", and should not change the pointers pointing to running or failed tasks (i.e., add `AND (active_job_id IS NULL OR active_job_id NOT IN (SELECT job_id FROM jobs))` to the WHERE clause, or restrict it to only final-state successes). For the frontend: The value of the `active_job_id` field on the book card will be more stable and will not change.

### 4. Deleting a task (`delete_library_book`) does not clear the full-text index, which will cause searches to match deleted tasks.
- Severity: Medium (causes errors; requires the next successful task for the book to self-recover)
- Confidence: Confirmed
- Scenario:
  1. Book D has tasks A and B, and `blocks_fts` contains rows for A and B (the `blocks_fts.job_id` records the task that provides the page).
  2. Task A is deleted: `delete_jobs` only deletes events and jobs (`crud.rs:602-607`), and then only `reconcile_document_active_job` is called (which only fixes the pointer). It does not call `rebuild_document_fts` or delete the `blocks_fts` rows (compare with `delete_document_cascade`, which deletes them, `crud.rs:521`).
  3. A full-text search `search_blocks` directly queries `blocks_fts` and returns a match for `job_id=A` (`search.rs:86-150`, which does not join with the `jobs` table). Clicking on the match will lead to a non-existent task, and the same applies to the page number anchor in AI question answering.
  4. Self-recovery conditions: The next task for D succeeds (`maintain_document_after_terminal` rebuilds the index), or the backfill finds a successful task that is newer than the index and rebuilds it. If D has only task A deleted, D becomes a "clean collection," and the index rows will remain forever unless the entire book is deleted.
- Location: `books.rs:57-82`; `crud.rs:488-495,602-607`; `documents/backfill.rs:76-120`
- Why the existing protection is insufficient: `backfill_fts_indexes` only rebuilds the index when "there are no index rows" or "there is a new successful task," but does not handle the case of "there are non-existent tasks in the index."
- Suggested fix: After successfully deleting a book, call `rebuild_document_fts` for that book (`maintain_document_after_terminal`), or in `delete_jobs`, delete the relevant rows from `blocks_fts` in the same transaction. This has no impact on the frontend.

### 5. Forcefully deleting a book misses `data/documents/<id>/` and related directories, leaving orphaned directories that are not recycled.
- Severity: Low (disk leak; re-uploading the same PDF will reuse the same `document_id` directory)
- Confidence: Confirmed
- Scenario:
  1. `delete_document` deletes the job directory, zip, and upload directory (`documents.rs:171-186`), but does not touch `data/documents/<document_id>/`. This directory contains the cover image/thumbnail/page preview (`derived_artifacts.rs:54-61`, `media.rs:151`), the merged reading cache `merged/<fingerprint>/` (containing the entire merged PDF and translated copies, `merge/build.rs:176`), and AI data (`ai/`, `ai_carryover.rs:159`).
  2. Only `merge::build::prune_stale` cleans up the old merge directories when **a new fingerprint is built for the same book**; it will not be triggered if the book is deleted.
  3. `version-upload-*` uploads point to `data/operations/.../outputs/candidate.pdf`. Deleting the book only deletes the `outputs/` directory, leaving the remaining parts of the operations workspace (source copies, program, logs).
  4. Also: If the file deletion fails at any step after the DB is deleted, the remaining files are not scanned by any cleaner (`cleanup.rs` only clears events and orphaned upload rows). The code comments say "orphaned files can be recycled and re-deleted," but there is no recycler, and re-deleting will result in a 404 error.
- Location: `documents.rs:163-195`; `books.rs:112-124`; `app/cleanup.rs:93-136`
- Suggested fix: After deleting a book, `remove_dir_all(data/documents/<id>)`. Also, add a scanner that checks for orphaned directories based on the DB (in `jobs/`, `documents/`, and `uploads/`) and checks if there are corresponding rows. This has no impact on the frontend.

### 6. Old `favorites` rows will cause the entire book deletion/task deletion to fail (500), and it is not a 409 as documented.
- Severity: Low (new code does not write to the `favorites` path; only affects old libraries/rows synced from multiple devices)
- Confidence: Uncertain (the FK semantics have been confirmed; whether there are still users with `favorites` rows that have not been confirmed - `grep` does not find any `INSERT INTO favorites` in the backend/database, only the sync engine can write it)
- Scenario: `favorites.job_id REFERENCES jobs(job_id) ON DELETE RESTRICT` (`migrations/v04_favorites_job_fk.sql:6`), and `foreign_keys=ON` is enabled (`db.rs:191`). `delete_document_cascade` deletes the `jobs` row first and then the `documents` row (`crud.rs:509-535`), which immediately triggers an error due to RESTRICT in the first step, causing the entire transaction to roll back, preventing the book from being deleted. `delete_library_book` has the same issue. The error is converted to a 500. The route comment `library_data.rs:190` states "collected reference → 409," but this has not been implemented. The `favorites` table should be cascaded when deleting the `documents` row, but the order is reversed.
- Location: `crud.rs:509-535`; `books.rs:62`; `library_data.rs:189-190`
- Suggested fix: In the cascade, delete the `documents` row first (which triggers the `favorites CASCADE`), and then delete the `jobs` row. Alternatively, in `delete_library_book`, check and return a 409.

### 7. The agent workspace for collections incorrectly uses `active_job_id` for entire books, ignoring the status, which will point to running or failed tasks.
- Severity: Medium (causes errors; the view will be correct after the task ends and refreshes)
- Confidence: Confirmed
- Scenario:
  1. Book D already has a complete translation task J1 (succeeded). The user submits a new task J2 (re-translation), and when submitted, the book card is set to J2 (`launcher.rs:162`).
  2. When accessing `GET /collections/:id/agent-workspace`, `resolve_reading_target` for D returns `ReadingTarget::Job(J1)`, but the closure in `collection_agent_workspace` only handles `Merged` and returns None for `Job`/`None` (returns to the logic of `active_job` (`reading.rs:91`)).
  3. `ensure_collection_workspace` gets the `document.active_job_id` as J2, but only checks if the task exists (`collection_workspace.rs:193-216`) and does not check if it is succeeded. The workspace's `books/<name>` links to the task directory of J2 (either a half-finished or empty directory), and the manifest writes J2. The agent reads the directory without translations; the complete translations of J1 are lost, while `ReadingTarget::Job(J1)` has already been calculated.
  4. This is only corrected after task J2 succeeds and the view is refreshed.
- Location: `backend/packages/retainpdf-library/src/reading.rs:77-93`; `collection_workspace.rs:177-216`
- Suggested fix: The closure should also return the root directory of the task for `ReadingTarget::Job(id)`; if it is None, return "no available translation" instead of returning the active job. This route is `closed` (multi-user) and can be used in a single-machine environment. This has no impact on the frontend.

### 8. When recovering from a crash, tasks are converted to a final state without maintaining book pointers or full-text indexes.
- Severity: Low (only affects display; the next restart and backfill will correct part of the issue)
- Confidence: Confirmed (the path has been reviewed); the impact depends on issue #3
- Scenario:
  1. Task J crashes while running, and the rendering output of J has already been submitted. After restarting, `reconcile_stale_running_jobs` converts J to Succeeded (`startup_recovery.rs:96-112,146`) or Failed, directly `persist_job_with_resources`, which does not call `run_job` and therefore does not call `maintain_document_after_terminal` (does not set the book pointer or rebuild the full-text index).
  2. After J succeeds, the book card either still points to the old task or is NULL, and the page of J is not in the search index. The next restart and `backfill_active_jobs` and `backfill_fts_indexes` will correct this (the latter only rebuilds when "there is a new successful task"), but if J was submitted earlier than the newest task in the index, it will not be corrected.
  3. `settle_orphaned_ocr_children` (`:213`) has the same issue, but child tasks are not involved in the book card.
- Location: `backend/packages/retainpdf-runner/src/job_runner/startup_recovery.rs:96-146,213`; compare with `lifecycle.rs:291-319`
- Suggested fix: After recovery, call the "book pointer + index" maintenance for the book involved (i.e., `maintain_document_after_terminal`).

### 9. Submission endpoints return errors after the task has been persisted and started, causing the caller to think that the task has not been created.
- Severity: Low
- Confidence: Confirmed (the path has been reviewed); it is difficult to trigger this because it requires a temporary database failure or concurrent book deletion
- Scenario:

### 10. Re-uploading/Backfilling Content Overwrites Original PDF Metadata

- **Severity:** Low
- **Confidence:** Uncertain (Only visible if "page count in edited version differs from original"; unclear if the restricted page program can modify page counts)
- **Scenario:**
    1.  Book D undergoes document processing (`commit_document_candidate`), followed by `project_committed_candidate_as_source`, which creates a `version-upload-<v>` upload and then `upsert_document_from_upload`. This updates the `page_count/bytes` in the `documents` table with the new version's values (`source_projection.rs:86-107`).
    2.  A user uploads the same original PDF (same hash, `staging.rs:100` -> `upsert_document_from_upload_on` with `ON CONFLICT DO UPDATE`, `crud.rs:153-185`), or `adopt_job_source_document` matches an existing upload (`source_document.rs:31-35`, retrieving the **earliest** upload using `upload_with_content_hash`). This restores the `page_count/bytes/source_filename` to the original PDF's values, while `find_upload_for_document` still prioritizes the `version-upload` (`crud.rs:364-405`). The document record (page count) is inconsistent with the actual source PDF; page previews in `media.rs:107` are limited by `document.page_count`.
    3.  Non-atomic operations on the same chain: `commit_document_candidate` (updates `active_version_id` in the database) and `project_committed_candidate_as_source` (creates an upload and updates the `documents` table) are separate steps (`actions.rs:76-79`). If one of these steps fails or crashes, the `active_version_id` might point to the new version, but the `version-upload` record is missing, causing `find_upload_for_document` to revert to the original upload. This requires the client to re-commit (which re-projects the committed state, `actions.rs:56-58`), and there's no server-side recovery.
    4.  New tasks are translated based on the current source (edited version), while the `ocr_page_numbers` for older tasks are based on the old page numbers. The merge plan uses the new page numbers, which might cause misalignment (requires further investigation).
- **Location:** `crud.rs:153-185,364-405`; `source_projection.rs:86-107`; `actions.rs:56-79`; `source_document.rs:31-35`
- **Proposed Solution:** In `upsert_document_from_upload_on`, only write `page_count/bytes` during INSERT; use `ON CONFLICT` to only update `updated_at` (or don't change it if `active_version_id` exists); place the commit and projection within the same database transaction.

### 11. Time-of-Check-Time-of-Use (TOCTOU) Window During Concurrent Delete and Upload

- **Severity:** Low
- **Confidence:** Uncertain (The sequence of events was inferred from the code, not reproduced)
- **Scenario:**
    - `delete_document` first snapshots `job_ids_for_document` and `uploads_for_document` before starting the transaction (`documents.rs:139-171`).  Tasks submitted after the snapshot (with `document_id=D`) will not be deleted. Subsequently, the `documents` row and `uploads` rows are deleted, and the uploaded file is deleted, leaving behind running tasks with a missing source file and `job` rows pointing to a non-existent document.
    - Simultaneously, another upload of the same original content (new `upload_id`) is stored after the snapshot: the transaction deletes the `documents` row but not this new `upload` row (which is not in the `upload_ids` list), leaving a "upload exists but no document" situation. The orphaned upload GC will remove this after `orphan_upload_retention_hours` (`retention.rs:93-134`), but during this period, submitting a task using this `upload_id` via `link_job_to_document` will point `jobs.document_id` to a non-existent document.
- **Location:** `documents.rs:139-171`; `crud.rs:509-535`
- **Existing Protection:** The rows deleted within the transaction are from the snapshot. The "snapshot" is not part of the same transaction.
- **Proposed Solution:** Re-fetch the job/upload lists within an IMMEDIATE transaction and delete them. Use the transaction's results for the file path.

### 12. Concurrent Full-Text Index Rebuilds May Cause Overwrites

- **Severity:** Low
- **Confidence:** Uncertain (Requires two tasks for the same book to succeed almost simultaneously; the locks/transactions are correct, but the problem lies in the lack of serialization between "reading the list" and "writing").
- **Scenario:** Tasks A and B for Book D are running concurrently. After Task A completes, `rebuild_document_fts` reads `list_jobs_for_document` (at which point Task B has not yet completed) -> Task B completes and rebuilds its index -> Task A's rebuild transaction commits, replacing the index with a version that "doesn't include B" (`search.rs:50-82`, which performs a full DELETE and INSERT). If Task B's `created_at` is earlier than Task A's (an older task completes after a newer one), the criteria in `fts_backfill_targets` is `j.created_at > i.newest` (`backfill.rs:96-117`), so it will not be backfilled on the next run.
- **Location:** `lifecycle.rs:312-316`; `search.rs:50-82`; `backfill.rs:96-117`
- **Proposed Solution:** Read the task list within the write transaction during rebuild, or use a mutex per book.

### 13. Uploaded `content_hash` (document_id) Reflects the Original Bytes Before Repair

- **Severity:** Low (Potential Issue)
- **Confidence:** Confirmed
- **Scenario:** `prepare_upload` calculates the SHA256 hash of the received bytes (`staging.rs:64`). If the PDF parsing fails, the uploaded file is repaired in-place using PyMuPDF (`service.rs:115`). The file saved to disk no longer contains the content corresponding to the original hash. Uploading the same corrupted PDF again will still result in the same `document_id` (so deduplication works), but `backfill_upload_hashes` (`backfill.rs:151-179`) or `adopt_job_source_document` (which re-hashes the file on disk, `source_document.rs:28`) will calculate a different hash for the same file, creating a second "same book."
- **Recommendation:** Clarify the meaning of `document_id`: either it represents the hash of the repaired file or document it explicitly; at the very least, avoid re-calculating the `content_hash` for uploads with existing hashes.

### 14. Orphaned Directories After Crashes Are Not Recycled

- **Severity:** Low
- **Confidence:** Confirmed
- **Scenario:** In `prepare_upload`, files are written to the upload directory before the database commit. If a crash occurs in between, it can leave behind `uploads/<id>/` directories (`PendingUpload`'s Drop only handles normal failures). The same applies to `adopt_job_source_document` (`source_document.rs:74-100`). The cleaner only processes rows that exist in the database (`cleanup_orphaned_uploads`), but it does not scan directories.
- **Recommendation:** Implement a directory reconciliation scan similar to the one described in section 5.

## Verified and Reliable Information

- **Full Book Deletion:** `delete_document_cascade` places the job, events, upload, blocks_fts, and documents rows in a single IMMEDIATE transaction (`crud.rs:509-535`). Files are deleted after the transaction succeeds, so the worst-case scenario is orphaned files rather than dangling indexes; there is test coverage.
- **Book Card Rollback:** `active_job_after_success` (`active_job.rs`) implements pure functions to ensure that "a completed old task cannot overwrite a new task," "OCR does not overwrite translation," and "failed/canceled tasks are superseded by successful ones." It has 12 use cases. `release_document_active_job` is called during cancellation (`cancel.rs:105-121`, only if the CAS wins) and in various terminal states of the runner (`lifecycle.rs:154,204,287,337`). If the CAS fails, `release_document_after_foreign_terminal` is called, ensuring no terminal state writes are missed (except for the recovery start in section 8).
- **`documents.active_job_id` Points to a Task in Another Book:** All setting points (`launcher.rs:162`, `lifecycle.rs:311`) derive the `document_id` from the task itself; no cross-book pointers have been found. Dangling pointers are handled by `reconcile_document_active_job` (after task deletion).
- **Task Ownership `jobs.document_id`:** Task creation entry points (`link_new_job_to_document`) resolve ownership using a three-level chain: upload -> `source.artifact_job_id` -> `derived_from`. OCR child tasks are assigned ownership immediately after row creation (`translation_flow_child.rs:119`). Source files downloaded by providers use `adopt_provider_source_document`. `backfill_job_document_links` backfills old data, including tasks that only have `artifact_job_id`. Retries, re-runs, and re-rendering from artifacts are all covered.
- **Uploads:** Upload rows and document rows are published in the same transaction (`save_upload_with_document_for`); there is a test for rollback and deduplication (`upload_and_document_publish_rolls_back_and_preserves_deduplication`). Concurrent uploads of the same content create two upload rows and one document row (`ON CONFLICT`); duplicate documents do not occur. Failure paths are handled by `PendingUpload`'s Drop, which cleans up the directory. Orphaned upload GC excludes uploads that are referenced by documents or tasks.
- **Merged Reading:** The product directory name is a content fingerprint (including the merge version, source PDF, page source for each page, and the size + mtime of each task's PDF/manifest/OCR document). The build process completes in two steps within a temporary directory before being renamed and published. In concurrent builds of the same fingerprint, the loser's build is discarded. Sidecars first write to a temporary file and then rename it; if a crash occurs, a subsequent request will re-write it. The old directory is cleaned up after 24 hours. Virtual task IDs read from immutable directories, ensuring that new tasks that complete during the open period will not replace the old ones. `load_virtual_job` only depends on the base task row; if it is deleted, a 404 is returned instead of reading incorrect data. Deleting a newer task changes the fingerprint (there is a test `deleting_a_newer_job_changes_the_fingerprint…`).
- **Collections/Folders:** `collection_documents` uses `ON DELETE CASCADE` for both documents and collections, and foreign keys are enabled, so deleting a book will not leave behind dangling members. `add_documents_to_collection` uses `INSERT OR IGNORE` within a transaction. If a parent folder is deleted, its child folders are set to NULL, preventing loops.
- **Metadata:** `update_document_fields` and `apply_document_metadata_suggestion` lock the title within a transaction (the latter is IMMEDIATE), so user renames will not overwrite suggestions. `list_documents_with_total` reads the list and total using the same snapshot. The number of pages in a book is unified in the list/details from the upload record (`SummaryCache::book_page_count` is a request-level cache and does not have stale issues across requests).
- **Summary Cache:** The `SummaryCache` lifecycle is only within a single request. Cover images, thumbnails, and page previews use the mtime comparison of `cached_output_is_fresh`. If the source file is updated, it will be regenerated. (Browser-side page previews use `max-age=1year, immutable`, and the client might see an old image if an edited version is changed - this is not a problem in the current implementation, but is not listed as an issue).
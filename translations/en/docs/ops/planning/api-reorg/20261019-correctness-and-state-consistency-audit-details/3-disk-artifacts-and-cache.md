> English translation of [docs/ops/planning/api-reorg/20261019-正确性与状态一致性审计明细/3-磁盘产物与缓存.md](../../../../../../../docs/ops/planning/api-reorg/20261019-正确性与状态一致性审计明细/3-磁盘产物与缓存.md). The Chinese original is authoritative.

# Disk Products, Derived Caches, and Translation Revision

Baseline: wt-int (local main + batch-1 with nine fixes). Paths are relative to `backend/` or `database/`.

## Conclusion

The disk writing discipline for this area is generally good: For the Python side, translation pages, manifests, checkpoints, and revision logs all use the "temporary file + fsync + rename" pattern. For the Rust side, derived products (e.g., PDF, Word, linearized files, zip archives, merged directories) also use the temporary file + rename pattern.  Only request-level `SummaryCache` and `data/` datasets (validated by "path+size+mtime") are kept in memory; there are no long-lived in-memory caches based on names. The main problems fall into three categories: (1) Python subprocesses handling revision PATCHes can be interrupted by `kill_on_drop` using SIGKILL, and rollbacks only occur in the `except` block, leading to a situation where the page file can be ahead of the checkpoint, with no automatic recovery; (2) When re-rendering is disabled (`rerender` is false by default), Word caches, QA/diagnostic reports, and merged directory fingerprints do not reflect translation changes, leading to inconsistencies between different products; and (3) Deletion/recovery only affects DB rows and task directories, leaving behind lingering states in running tasks, document-level directories, and backups. No high-level issues that cause loss of user translation data were found, but there are a few "unrecoverable" error states.

## Issues

### 1. Python Subprocesses Handling Revision PATCHes are Killed by SIGKILL, Leading to Page File Being Ahead of Checkpoint with No Automatic Recovery

- Severity: Medium
- Confidence: Confirmed (logical chain is complete; the window for this issue is only a few hundred milliseconds to about 1 second, and the probability of triggering it is low)
- Scenario:
  1. A user patches a chunk. The Rust code `revise_translation_item` starts `translation-revise` using `Command::...kill_on_drop(true)` and waits for its output (`retainpdf-jobs/src/translations/revision.rs:92-127`).
  2. In the `_revise_locked` function, Python first writes the page file using `_atomic_write_bytes`, then calculates the project progress and snapshots the pages (reading each page of the entire book to calculate the SHA256 hash), and finally saves the checkpoint using `store.save(checkpoint)` and writes the revisions to `revisions.v1.jsonl` (`translation/retainpdf_translation/workflow/revision.py:~470-520`).
  3. During this time, the client disconnects (Axum discards the future handling the connection when the connection is closed, `routes/jobs/translations.rs:37`), or the API process shuts down, causing the `Child` process to be dropped, and Tokio sends SIGKILL. The `except BaseException: _rollback(...)` block is not executed (`revision.py` file header comment states that "if the process is killed between the two renames, the checkpoint's generation provides a fallback"), but this fallback only occurs during the next translation phase.
  4. Result: The page JSON contains new content, but the checkpoint still records the old `page_hash`. Subsequently, each PATCH returns a 409 "publication_inconsistent" error at the `_verify_publication` stage (`revision.py:~205-217`); during the rendering stage, `load_translated_pages` uses the checkpoint's hash to validate the page file, resulting in an error like "Translation publication is not committed or consistent" (`pipeline/retainpdf_pipeline/render/translation_loader.py`), so both `rerender` and regular in-place re-rendering fail.
  5. The only way to fix this is using `restore_committed_pages`, which is only called in the `TranslationCheckpointSession._initialize` during the translation phase (`checkpoint/session.py:135`), meaning the user must re-run the translation stage. The API provides no detection or indication of this issue.
  6. A second, narrower window: The process is killed after `store.save(checkpoint)` but before writing `revisions.v1.jsonl`, the checkpoint has already advanced, and this line is not in the logs; re-sending the same request returns "unchanged" and "revision: None", and the logs never catch up, so `publish_translation_revisions` will not register this page because it cannot find the `page_hash` in the logs (`retainpdf-data/src/translation_revisions.rs:84-87`).
- Location: `retainpdf-jobs/src/translations/revision.rs:92-127`; `translation/.../workflow/revision.py` (`_revise_locked`, `_rollback`); `checkpoint/store.py:106` (`restore_committed_pages`); `render/translation_loader.py:_committed_page_hashes`
- Why the existing protection is not enough: The rollback only covers Python exceptions, not SIGKILL; file locks are automatically released when the process is killed, so subsequent requests can access the system, but they will only encounter the "publication_inconsistent" error. The 120-second timeout on the Rust side is not the problem; the problem is that the process is killed upon being dropped.
- Suggested fix: Rust should not use SIGKILL to kill this subprocess when it is dropped (allow tasks started with `spawn` to complete, or send SIGTERM before dropping and let Python handle the rollback); also, in the "publication_inconsistent" branch, Python should directly use the checkpoint snapshot to restore the page file (`restore_committed_pages` already has an implementation). This has no impact on the frontend.

### 2. After In-Place Re-rendering/Fine-tuning Fails, the Available Translation PDF is Lost, and `previous_output_pdf` is Never Used Again

- Severity: Medium
- Confidence: Confirmed that "`output_pdf` is cleared and not restored upon failure"; the confirmation that "old files are overwritten by new renderings" is uncertain (the output filename of in-place re-rendering was not verified to be the same as the previous one).
- Scenario:
  1. A successful task has `artifacts.output_pdf`. The user triggers a re-rendering stage (`create_new_job=false`) or an in-place fine-tuning, or the PATCH request includes `rerender=true`.
  2. `prepare_in_place_render_job` calls `reset_render_artifacts`: `output_pdf` is moved to `previous_output_pdf`, and `output_pdf` is set to `None` (`retainpdf-jobs/src/actions/rerun.rs:154-165`).
  3. The rendering fails or is canceled. `output_pdf` is only re-set by the stdout parser when the rendering is successful (`retainpdf-runner/.../stdout_parser/artifact_rules.rs:115`); it is not restored in the failure path. Only `rerun.rs` and the merge source (`retainpdf-library/src/merge/sources.rs:~86`, used only when `Queued`) read `previous_output_pdf`.
  4. Result: The task status is "failed", `resolve_output_pdf` is `None`, and the branches that provide "a translation PDF" in `/files/output/translated.pdf`, previews, and Word are all unavailable (404 "not ready"), while the previous PDF version might still be on disk (or it might be directly truncated and overwritten by Python's `doc.save(output_pdf_path)`, `render/document/pdf_ops.py:27`, instead of being atomically replaced). The user must re-render successfully to retrieve the PDF.
- Location: `retainpdf-jobs/src/actions/rerun.rs:98-165`; `retainpdf-runner/src/job_runner/stdout_parser/artifact_rules.rs:115`; `retainpdf-library/src/merge/sources.rs:~86`; `pipeline/retainpdf_pipeline/render/document/pdf_ops.py`
- Why the existing protection is not enough: The design of `previous_output_pdf` only considers the case where it is being read "while queued"; there is no logic to "roll back to the previous successful state" when the state is "failed/canceled", nor is there logic to "write to a temporary file first, then rename after successful rendering".
- Suggested fix: In the "failed/canceled" final state, if `output_pdf` is empty and `previous_output_pdf` exists, restore it (or have Python render first to a temporary file, then rename). This only involves backend fields and does not change anything on the frontend.

### 3. After Revision (without `rerender`), No "PDF Expired" Mark is Added, and Word Cache, QA/Diagnostic Reports, and Merged Directories are Inconsistent

- Severity: Medium
- Confidence: Confirmed (Word cache keys, report files, and merged fingerprints have been read)
- Scenario:
  1. A task has already been successfully completed, and the user has downloaded the Word document (cached as `artifacts/<job>-layout-dpi180-v2.docx`).
  2. The user patches a chunk, and `rerender` is set to false by default. Python only modifies `translated/page-*.json`, the checkpoint, and `revisions.v1.jsonl`; `translated.pdf` does not change, nor do `translation_qa.v1.json`, `translation_diagnostics.json`, or `fit_report.v1.json` (`translations/edits.rs:54-95`; these reports are only generated during the rendering stage).
  3. When the Word document is downloaded again: The freshness check in `ensure_layout_docx` only compares the mtime of the source PDF and the translated PDF (`retainpdf-files/src/derived_artifacts/word.rs:69-76`); the translated JSON is not an input, so the old Word document (without revisions) is returned. For tasks that have never generated a Word document, the first generation reads `job_root/translated/page-*.json` (`render/output/word/job_io.py:19`), including the revisions. The Word document for the same task has different content depending on the cache state, and both are inconsistent with `translated.pdf`.
  4. For tasks that only have translation (no translation PDF), the Word document only depends on the source PDF, so the old cache is always hit after a revision.
  5. The QA/diagnostic/fit reports continue to display issues from before the revision (`reports/translation_reports.rs` only reads files), and the response only contains `rerender_error` without any persistent "expired" status.
- Location: `retainpdf-files/src/derived_artifacts/word.rs:58-98`; `retainpdf-jobs/src/translations/edits.rs`; `retainpdf-jobs/src/reports/translation_reports.rs`; `retainpdf-jobs/src/files/downloads/files.rs` (`TranslatedDocx` branch)
- Why the existing protection is not enough: `cached_output_is_fresh` only considers the mtime, and `RENDERER_VERSION` only concerns the code version; the checkpoint `generation` is not included in the cache key.
- Suggested fix: Include the current checkpoint's `generation` (or the mtime of the manifest/checkpoint) in the Word cache filename/freshness check; in the task view or file list, include a `translation_generation` field for comparison with the `pdf_generation` field to allow the frontend to display a message like "The translation has been updated, but the PDF has not been re-rendered" (add a new field without changing existing fields).

### 4. The Fingerprint of the Merged Table of Contents Only Includes the mtime of the Manifest, and Revisions to the Translated JSON After the Merge are Not Updated

- Severity: Low (`PDF mtime changes when `rerender=true``, so this only manifests when re-rendering is not used)
- Confidence: Confirmed
- Scenario:
  1. A book has multiple range tasks, and the merged table of contents is named based on `merge_fingerprint` (`retainpdf-library/src/merge/build.rs:77-113`). The fingerprint includes the `output_pdf`, normalized document, and `translation-manifest.json` size and mtime for each task, but not the individual page JSON files or the checkpoint.
  2. A chunk is patched on a source task (`rerender=false`). The manifest is not modified in `revision.py`, only the page files, so the fingerprint remains unchanged, and the old table of contents is considered "fresh".
  3. When the merged content is accessed (e.g., in a reader selection, Word export, AI Q&A, or full-text search, see `build.rs` header comment), the user sees the translation from before the revision, while the individual source tasks have new translations.
- Location: `retainpdf-library/src/merge/build.rs:77-113`; `translation/.../workflow/revision.py` (does not write to the manifest)
- Why the existing protection is not enough: The table of contents name is immutable for the purpose of resumable downloads, but the fingerprint input misses the actual source of the translated pages.
- Suggested fix: Include the `checkpoint.generation` (or the stamp of `translation-checkpoint.v1.json`) in the fingerprint. This has no impact on the frontend.

### 5. Deleting a Running Task Does Not Cancel the Runner

- Severity: Medium
- Confidence: Confirmed that "deleting the path does not cancel the process"; the specific behavior of the runner after the row disappears is uncertain (not traced to the bottom of the code)
- Scenario:
  1. `DELETE /library/books/:job_id?force=true` or `DELETE /documents/:id?force=true` is called on a task that is currently running.
  2. `delete_library_book` / `delete_document` only perform the following: `ensure_deletable(force)` → `db.delete_jobs` or `delete_document_cascade` → `remove_job_files` (`retainpdf-library/src/books.rs:35-100`, `retainpdf-library/src/documents.rs:124-190`). It does not call a cancellation function, does not notify the `canceled_jobs` registry, and does not `release_for_job` page quotas.
  3. The worker process continues to run: it continues to call OCR/translation services (which incur charges) and continues to write files to `data/jobs/<id>/` (the directory is re-created, becoming an orphan directory); the final state is that the CAS updates to 0 rows because the row is no longer present, and it quietly exits as "already in a terminal state" (`runner/lifecycle.rs:~250-262`).
- Location: `retainpdf-library/src/books.rs:35-100`; `retainpdf-library/src/documents.rs:124-190`
- Why the existing protection is not enough: `force` only bypasses the 409 check; no one has translated "delete" into "cancel first, then delete".
- Suggested fix: Before force deleting, go through the cancellation process and wait for the terminal state; or, the deletion API should return a 409 error for running tasks, requiring the user to cancel them first. This has no impact on the frontend.

### 6. Database Recovery Brings Back "Queued/Running" Tasks from the Backup as Is, Without Re-Checking; Stale PIDs Will Be Treated as Orphan Processes During the Next Startup

- Severity: Medium
- Confidence: Confirmed that "running tasks are not re-checked after recovery"; uncertainty about whether "stale PIDs will incorrectly kill processes during the next restart" (only confirmed that the implementation of `kill(-pid)` does not validate the process identity)
- Scenario:
  1. An automatic backup occurs every 24 hours (`platform/src/backup/mod.rs`), and at that time, there are likely to be tasks in the `queued` or `running` state.
  2. The user then restores this backup. `restore_blockers` only checks if there are currently running tasks (`database/.../backup.rs:~255-275`) but does not check the content of the backup.
  3. After recovery, the database contains rows for queued/running tasks, but there are no drivers; `reconcile_stale_running_jobs` and `requeue_stuck_queued_jobs` are only called during process startup (`api/src/app/jobs.rs:24-41`), not after recovery. The user sees a perpetual loading indicator; `rerun` returns a 409 error for queued/running tasks.
  4. During the next restart, the old PIDs recorded in these rows are used with `worker_process_exists` (which only performs `kill(pid,0)`, `retainpdf-proc/src/lib.rs:57`); if the PID has been reused by a different process, it will be `kill(-pid, SIGTERM/SIGKILL)` (`lib.rs:84-96`).
  5. At the same time, only the database is changed during recovery, not the files: tasks created after the backup, uploads, and document directories become orphaned directories without DB rows; tasks completed after the backup have old states in the DB, but the finished products are on disk. The documentation acknowledges this, but there are no cleaning/re-checking mechanisms.
- Location: `retainpdf-platform/src/backup/mod.rs` (`restore`); `database/retainpdf-db/src/db/backup.rs:restore_unpacked`; `retainpdf-runner/src/job_runner/startup_recovery.rs:27-70`; `api/src/app/jobs.rs:24-41`
- Why the existing protection is not enough: The SQLite online backup used for recovery writes once, ensuring consistency, but there is no responsibility for "whether the restored state is trustworthy".
- Suggested fix: After a successful recovery, immediately run `reconcile_stale_running_jobs` on the recovered queued/running rows (set the PID to null and mark as failed/recoverable); in the startup reconciliation, check the process command line or startup time before killing. This has no impact on the frontend.

### 7. The Writing of Cover/Thumbnail and Background Cleanup Caches Is Not Atomic, and Only Checks for "File Existence/Size > 0"

- Severity: Low
- Confidence: Confirmed (code); triggering requires a process being killed during writing
- Scenario:
  1. In `render_book_image`, `pix.save(output)` directly writes to the target file (`retainpdf-files/src/derived_artifacts/preview.rs:~125-140`); `ensure_book_image_at_path` only checks if `output_path.exists()`. If the process is killed or the disk is full, a partial JPG file is left behind, which will permanently hit the cache (the browser cache for the cover includes `max-age=86400`). For single-page previews, `.part.jpg` + `os.replace` is used, but this is not implemented here.
  2. For background cleanup caches, `shutil.copy2(cleaned_background_pdf, cached_background_pdf)` directly writes (`render/output/typst/book_renderer.py:~846`), and the hit condition is `exists() and st_size > 0` (`~826`); the cache key remains unchanged, so a partial PDF will cause every subsequent rendering to hit and fail unless you manually clear the `background-cache/` directory.
- Location: `retainpdf-files/src/derived_artifacts/preview.rs:55-125`; `pipeline/retainpdf_pipeline/render/output/typst/book_renderer.py:~820-850`
- Why the existing protection is not enough: "admitted tasks are not canceled due to request cancellation" design allows stuck tasks to permanently occupy the slots.
- Suggested fix: Use a "write to a temporary file → fsync → rename" approach for both, and for background caches, also check if the file can be opened by fitz. This has no impact on the frontend.

### 8. Derived Product Subprocesses Do Not Have Timeouts, Which Permanently Occupy the Download Generation Channel with Only 2 Slots

- Severity: Medium
- Confidence: Uncertain (requires a PDF that can hang fitz/qpdf; there is no protection in the code)
- Scenario:
  1. `DownloadGeneration::default()` has only 2 concurrent slots and 128 keys (`retainpdf-files/src/download_generation.rs:57-60`). `JobDownloads::open` puts all file exports (including regular `translated.pdf` downloads, page previews, and covers) into it (`files/downloads/service.rs:10-25`; the same applies to the book's `open_document_file`).
  2. Page previews and covers start Python using `std::process::Command::status()`, which do not have timeouts ( `preview.rs:~100,~150`). Word has a timeout of 600 seconds, and the comparison PDF has a timeout of 120 seconds, but these have `run_supervised`.
  3. If a PDF that hangs fitz is used for two previews, the two slots are occupied; subsequently, all file requests are queued, and when 128 new keys are accumulated, a 429 error is returned, and only a restart can recover. HTTP clients do not cancel blocked threads.
- Location: `retainpdf-files/src/derived_artifacts/preview.rs:render_book_image/render_pdf_page_preview`; `retainpdf-files/src/download_generation.rs`
- Why the existing protection is not enough: The design of "tasks admitted do not cancel due to request cancellation" allows stuck tasks to permanently occupy the slots.
- Suggested fix: Also use `run_supervised` (with a timeout and kill) for previews/covers. This has no impact on the frontend.

### 9. The freshness of generated files is only compared based on modification time (mtime), and changes made during the build process can incorrectly mark old content as fresh.

- Severity: Low
- Confidence: Confirmed (code); The trigger requires re-rendering that falls within a window of seconds to minutes, exactly when the comparison against the PDF/Word build is made.
- Scenario: The `ensure_side_by_side_pdf` / `ensure_layout_docx` / `linearized_pdf_or_original` processes start building by reading `translated.pdf`. During the build process, a new `translated.pdf` is written, replacing the old one (mtime T2). After the build completes, the resulting file is renamed (mtime T3 > T2), and is incorrectly considered fresh, even though its content originates from the old PDF ( `derived_artifacts.rs:cached_output_is_fresh`, `pdf.rs:21-25`). This also happens when the comparison uses `>=` and re-renders within the same second on a file system with 1-second granularity.
- Location: `retainpdf-files/src/derived_artifacts.rs:62-77`; `derived_artifacts/pdf.rs:20-26`
- Why the existing protection is insufficient: The input timestamp is not recorded at the beginning of the build and compared at the end.
- Recommended fix: Obtain the input timestamp before the build and compare it to the timestamp after the build. If they are different, discard the result. Alternatively, write the input timestamp to the filename. This change has no impact on the frontend.

### 10. When deleting a document, the `data/documents/<id>/` directory is not cleaned up, and deleting a document that has favorites results in a 500 error instead of the expected 409.

- Severity: Low
- Confidence: The directory retention is confirmed; the "favorites" part is uncertain (there is no entry for creating favorites in the current routing, so it is likely from old data or a synchronization import).
- Scenario:
  1. The `delete_document` process deletes the job directory, downloads a zip file, and uploads a directory (`documents.rs:150-185`), but the `documents/<document_id>/` directory (containing the cover, thumbnail, preview cache in `pages/`, merged directory in `merged/`, and AI directory in `ai/`) is not deleted. There is no `remove_dir_all` call for this directory anywhere in the repository. The merged directory contains the entire book as a PDF and consumes significant space.
  2. `favorites.job_id` has a `ON DELETE RESTRICT` constraint (`v04_favorites_job_fk.sql`). When `delete_jobs` or `delete_document_cascade` deletes a job row and encounters a job with favorites, it triggers a foreign key error, which results in a 500 internal error. The transaction is rolled back, and nothing is deleted. The "application-level 409" mentioned in the comments for `documents.rs:119` and `v04` does not exist in the code.
- Location: `retainpdf-library/src/documents.rs:124-190`; `retainpdf-library/src/books.rs:35-100`; `database/retainpdf-db/src/db/schema/migrations/v04_favorites_job_fk.sql`
- Why the existing protection is insufficient: There is no test coverage for "deletion when there are favorites."
- Recommended fix: When deleting a document, also delete the `documents/<id>/` directory. Change the "favorites" check to explicitly return a 409 (or delete the favorite first). This change has no impact on the frontend (the "favorites" branch only changes the 500 error to a 409).

### 11. When exporting to Word, the `job_root/translated/` directory is read, and the rendering task might not be able to find the manifest if it reuses the translation from another job.

- Severity: Low
- Confidence: Uncertain (it is not confirmed whether the `translated/` directory is created/copied for this type of job).
- Scenario: A rendering task with `retry-stage create_new_job=true` points the `artifacts.translations_dir` to the source job's directory (`translations/revision.rs:owned_job_root`). The comment and the 409 error `translations_owned_by_another_job` in `translations.rs` also mention this. The `ensure_layout_docx` process passes the `job_root` to Python, which uses `job_root/translated/translation-manifest.json` (`render/output/word/job_io.py:19-27`) and does not accept the `translations_dir` parameter. If the `translated/` directory does not exist in the new job's directory, the export process returns a 500 error. The `data`, `reports`, and `reader` components all parse the `translations_dir`, but Word is an exception.
- Location: `retainpdf-files/src/derived_artifacts/word.rs`; `pipeline/.../render/output/word/job_io.py:19`
- Why the existing protection is insufficient: No test covers this scenario.
- Recommended fix: Add a `--translations-dir` parameter to the `layout-docx` process, and pass the `translations_dir` from Rust. This change has no impact on the frontend.

## Verified and Reliable Information

- Atomic writing of revisions: Page files, checkpoints, and revision logs are written atomically using `_atomic_write_bytes`/`store.save` (tmp + fsync + rename + fsync directory). Snapshots use hard links, so atomic replacement of the new inode does not affect old snapshots. In case of a Python exception, the `_rollback` process restores the page, checkpoint, log, and creates a new snapshot directory.
- Concurrent PATCH operations: `CheckpointStore.acquire` is a non-blocking `flock`, so the second attempt immediately receives a 409 `checkpoint_locked`. `expected_generation` provides optimistic concurrency. Concurrent modifications to the same area are handled by `generation_mismatch`. The worker is only started after the Rust side checks `job_running`, and the Python file lock prevents this.
- Revision registration in the database: `publish_translation_revisions` is idempotent and monotonically increasing, using the checkpoint as the basis. If registration fails, the file is not rolled back, and re-sending the request or opening the live translation will complete the registration. `prune_superseded_revision_snapshots` only deletes directories with a generation less than the current generation when all pages have been registered and there are no running attempts.
- Rendering reads translated pages: `load_translated_pages` validates that the checkpoint has been committed, that the page hash is consistent with the file, and re-compares the checkpoint/manifest bytes after reading. This prevents reading a partially written state.
- Translation page preview cache: It is aware of mtime and uses `.part.jpg` + `os.replace` (a fix in batch-1), and there is a test for this.
- PDF, Word, linearization, and zip files are all created using a "temporary file -> rename" approach. The `all.zip` and markdown zip files are rebuilt on each request, so there are no stale issues. Word cache keys include DPI and exporter version.
- `SummaryCache` is request-level, and failures are only cached for the current request. The dataset cache key for `data/` is the path + size + mtime. If parsing fails, it is not cached, and the file is parsed at most once during the read.
- Concurrent generation of the same artifact is handled by `DownloadGeneration`, and the result is not preserved (no historical cache). Requests are not canceled if the write has already been accepted.
- Merged reading directory names are based on content fingerprints and are immutable. They are first generated in a temporary directory and then renamed as a whole.
- Deleting a book/document: First, all DB rows are deleted in an IMMEDIATE transaction (sub-tables have ON DELETE CASCADE), and then the files are deleted. The worst-case scenario is an orphaned file, not a dangling index. There is test coverage for "rollback if any step fails."
- Backup: `VACUUM INTO` creates a consistent snapshot, uses a temporary name + rename, performs integrity checks, version checks, and saves a "before recovery" backup before recovery. During recovery, it is mutually exclusive and synchronization is paused.
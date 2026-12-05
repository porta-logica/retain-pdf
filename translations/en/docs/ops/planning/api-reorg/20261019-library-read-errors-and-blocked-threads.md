> English translation of [docs/ops/planning/api-reorg/20261019-书库读错和阻塞线程.md](../../../../../../docs/ops/planning/api-reorg/20261019-书库读错和阻塞线程.md). The Chinese original is authoritative.

# Library Lookup Errors and Blocking Threads

> Date: 2026-10-19
> Branch: `fix/library-lookup-errors`
> Source: [Library Interface Audit](20261019-library-interface-audit.md) Section 1, paragraphs 3, 9 (delete the latter part), 10; Section 2, "Return 200 with zero usage when the book does not exist"; Details: A3, A5, A12, B4, B7, B13, C6

## Changes Made

| Issue | Solution | Status Code |
|---|---|---|
| Any error during book or collection reading is converted to `not_found`: library locked, decoding error also reported as "book not found" | Replaced with `AppError::from_lookup`: no more 404 for missing rows, other errors remain 500 | Only library lookup errors now return 404 → 500 |
| Deletion returns 409 (Conflict) without a `reason` when "jobs are still running" | Added `conflict_because("job_active", …)` with the same value as the job operation | 409 remains unchanged, with an added `reason` |
| `GET /documents/:id/usage` returns 200 with zero usage when the book does not exist | First read the book, use `from_lookup`; otherwise, return 200 with zero usage as before | 200 → 404 (without a reason) |
| Processing functions for books, collections, searches, and fonts run on asynchronous threads with SQLite, directory deletion, and child process creation | Moved to `spawn_blocking` | No change |

Locations where `from_lookup` was used (11 places in the library package + a few more):

- `documents.rs`: `require_document_upload` (used by `/translate`, `/ocr`, and metadata suggestion), `get_document`, `document_delete_job_ids`, `patch_document`; `.ok()` for branches with `?job_id=merged-…` (returns an empty list if the book is not found, returns 500 if there's an error)
- `collections.rs`: `patch_collection`; `get_document(..).is_err()` in `add_collection_documents` → 404
- `media.rs`: `document_source` (used by `/files/…`, `/reading`), `document_files_view` (used by `/files`: only returns `ready: false` if "the book exists but the original file is not on the disk", otherwise returns a regular error)
- `conversations.rs`: Verifies the existence of the book when creating and forking conversations
- `metadata_suggestions.rs`: Suggestion list; any error from `get_job` when specifying an OCR task → 404 `OCR_JOB_NOT_FOUND` (changed to only return 404 if the task does not exist)
- `reading.rs`: Translation covers the number of pages read (using `get_document`)
- AI package `public_document_operations.rs`: `GET /documents/:id/agent-versions`
- Task package `reports/usage/api.rs`: Book usage.

In two places in the database layer, "row not found" now returns `QueryReturnedNoRows` (used by `from_lookup` to determine 404) and is similar to `get_document`:

- `update_collection`: Cannot read the collection after updating.
- `update_document_fields`: First confirms the existence of the book. Previously, this was not checked: changing the document name would cause a foreign key error in the title status table, and patching a non-existent book would result in a 500 error in the new implementation.

## Trade-offs

1. **Use `spawn_blocking` for blocking threads instead of `run_read_query_once`.** The audit suggested wrapping read interfaces with `run_read_query_once` (like the bookshelf).
   However, that pool has only 2 slots and a maximum queue of 128, which means it returns 429 when full; `GET /documents` is the most frequently called interface and competes for those 2 slots with job read queries, adding another 429 error.
   This would change the return behavior. This time, we directly use `spawn_blocking` as in `reading.rs` and `token_usage.rs`, and the return and error behavior remain the same.
   The common pattern in processing functions is `routes/common/library.rs`'s `run_library_blocking` and `routes/common/fonts.rs`'s `run_fonts_blocking`:
   Only the database and configuration `Arc` are passed, and `LibraryDeps` / `FontApiDeps` are re-created within the blocking thread, without passing the task runtime.
2. **When deleting, if a job row cannot be read, change the status code to 500 and do not skip it.** Previously, when deleting a book or document, each `get_job(..)` was checked individually: if a job could not be read, it was skipped:
   This bypassed the check of whether it was running (`job_active`) and whether it was on the deletion list. Now, the row is only skipped if it does not exist; a 500 error is returned if it cannot be read, and the same applies if `force=true` is used.
   The cost is that books with bad job rows cannot be deleted, requiring a database check beforehand; this is better than silently deleting a book that might have running tasks associated with it. Before deleting a book, check the associated document (`get_document_by_job_id`).
   Errors are no longer suppressed.
3. **Return 404 for book usage when the book does not exist.** Previously, after a book was deleted, the row with that `document_id` could still be found in the assistant's record; now, it cannot be found, which is not entirely the same as the usage for jobs (404 only when the book and directory do not exist): a book can be returned without its own directory. The frontend `BookUsageCard` only calls for existing books.

## Not Done

- The remaining issues with metadata suggestions (not using blocking threads, 409/404 without reason, 422) are deferred to `fix/document-metadata-and-entries`; only lookup errors were addressed here.
- Processing functions for books, collections, searches, and fonts in `/translate`, `/ocr`, metadata suggestions, conversations, and `/assets` have not been moved to blocking threads (not in the scope of this change, and `/assets` will be deleted).
- In `media.rs`, the step of finding the original file when no upload record exists does not return `active_job_id`; reading errors with `get_job` are still treated as "original file not found" (404);
  The `.ok()` in the book selection screen in `reading.rs` for collections will be handled by the collection workspace branch.
- In the AI package, `agent_capabilities.rs` and `document_operations/facade/create.rs` also have the same `map_err(|_| not_found)`, which will be addressed in the AI section.

## For the Frontend

- Deletion now returns a `reason = "job_active"` for 409 conflicts. The frontend's `friendlyDocumentDeleteError` in `error-messages.ts` now relies on "409 and not job_has_dependents" to determine the result, which remains unchanged; it can be changed to check for `reason === "job_active"` for convenience.
- Library lookup errors now return 500 instead of 404. The frontend treats any non-OK response as "read failed" and does not use the 404 for book interfaces to determine "book is missing" (the 404 in `session-load-plan.ts` is specifically for tasks).
- The usage card now shows "read failed" instead of "0 usage" when a book has just been deleted.
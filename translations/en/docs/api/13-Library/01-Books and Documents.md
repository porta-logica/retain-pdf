> English translation of [docs/api/13-书库/01-书与文档.md](../../../../../docs/api/13-书库/01-书与文档.md). The Chinese original is authoritative.

# Books and Documents

A book (document) is a PDF with a stable identity: it is de-duplicated based on the SHA256 hash of its original content. Regardless of how many times a PDF is uploaded or translated, it will always have the same `document_id`. A job is a record of a processing event associated with a book. The backend is the single source of truth for books, PDFs, artifacts, and covers. The frontend does not store actual files locally and only returns views and links from read-only interfaces.

See the API directory [API Directory · Books](../00-API%20Index/14-Books.md) for a list of available endpoints. Fields are defined by the contract [`library-documents.v1.schema.json`](../../../../../contracts/library-documents.v1.schema.json) (as of 2026-10-22, the TypeScript type is `@retainpdf/contracts/library-documents`; the `api_tests::library_documents_contract` in Rust fixes the actual set of keys returned). See [Frontend Integration Guide: Library Data Layer](../../core/frontend/library-api.md) for instructions on how to integrate with the frontend (for book details and collection pages).

## Book List

```http
GET /api/v1/documents?limit=50&offset=0&reading_status=&collection_id=&tag_id=&q=
GET /api/v1/documents?job_id=<any job ID>
```

Response:

```json
{ "documents": [ … ], "total": 128, "limit": 50, "offset": 0, "has_more": true }
```

- Only `limit`, `offset`, `reading_status`, `collection_id`, `tag_id`, `job_id`, and `q` are recognized. Unknown parameters will return a `400` error.
  (For example, a `tag` that was deleted a long time ago; use `tag_id` to filter by tag).
- `limit` defaults to 50, with a range of 1 to 500. Values outside this range will return a `400` error (silently truncated before 2026-10-22). See [Pagination](../00-Conventions/03-Pagination.md) for details.
  `limit`, `offset`, and `has_more` are returned in the response. `has_more` is `true` if `offset + page size < total`. `total` is determined from a snapshot.
- Sorting is by `added_at DESC, document_id DESC` to ensure that books uploaded in bulk within the same second are paginated correctly.
- `total` is the total number of books after applying the filters (`reading_status`, `collection_id`, `tag_id`, `q`) and before pagination. Books without any upload records are not included in the count.
- `reading_status`: `unread`, `reading`, or `done`.
- `q` searches only the book's **title and original filename** (a match on either will be considered a hit; ASCII is case-insensitive; `%` and `_` are treated literally; an empty string is treated as no search term).
  Use `GET /search` to search the full text (see [Collections, Tags, and Search](02-Collections,%20Tags,%20and%20Search.md#full-text-search)).
- **Using `job_id` performs a direct lookup, not pagination**: It finds the book associated with the given job ID (including historical jobs). Other filters and `offset` are ignored. The response will contain at most one result. If a match is found, `total` will be 1; otherwise, `total` will be 0. `limit` is still validated, and `limit` and `offset` are returned in the response. `has_more` is always `false`.
  Do not use this endpoint to reverse-lookup `active_job_id`.

### Fields for a Single Book (`DocumentRecord`)

The fields are the same for a list item and `GET /documents/{document_id}`:

| Field | Description |
|---|---|
| `document_id` | The SHA256 hash (hex) of the original content; it is stable and immutable. |
| `title`, `title_source`, `title_locked` | The book's title, the source of the title (`filename`, `user`, `ocr`, or `pdf_metadata`), and whether the title is locked by the user. See [Metadata Recommendations](03-Metadata%20Suggestions.md) for details. |
| `source_filename`, `page_count`, `bytes` | The original filename, the number of pages, and the file size in bytes. |
| `active_job_id` | The job ID associated with the book's card: prioritizes running jobs, then the best-succeeded job, and finally the most recently submitted job. **Do not use this for the reader; use the `job_id` provided by `/reading`**. |
| `reading_status` | `unread`, `reading`, or `done`. |
| `added_at`, `updated_at` | The timestamps when the book was added and last updated. |
| `source_pdf_url`, `cover_url`, `thumbnail_url` | The URLs for the book's file ( `/documents/{document_id}/files/…` ). See [Download Overview](../07-Artifact%20Downloads/01-Download%20Overview.md#book-files) for details. These fields are not included if they are empty. |
| `has_translation` | Indicates whether there is at least one successful translation task (i.e., a task that is not purely OCR-based), allowing for side-by-side reading. This is independent of `active_job_id`: even if a translation is in progress or has failed, the old translation may still be available. Only the task table is checked; there is no guarantee that the PDF is still on disk. Use `/reading` to determine what is actually readable. |
| `tags` | The book's tags, an array of objects with the format `[{tag_id, name, color}]`, sorted by name. If no tags are present, the array is `[]` (as of 2026-11-21). |
| `active_version_id` | This field is a legacy field from AI-rewritten documents that have been deleted. It will no longer appear after 2026-11-21 and should not be used. |
| `authors_json`, `year`, `doi`, `last_opened_at` | These fields are always `"[]"`, `null`, `""`, and `null`, respectively. They are included only for compatibility with older clients and should not be used for display. |

## Creating, Updating, and Deleting a Book

```http
GET    /api/v1/documents/{document_id}
PATCH  /api/v1/documents/{document_id}          {"title": "…", "reading_status": "reading"}
DELETE /api/v1/documents/{document_id}?force=true
```

- The `PATCH` endpoint only accepts `title` and `reading_status`. A `400` error is returned for any other fields.
  If the book title is changed manually, `title_source` is set to `user`, and `title_locked` is set to `true`. This prevents automatic renaming from overriding the user-provided title.
- `DELETE` deletes the entire book: all tasks (including `-ocr` sub-tasks), uploads, the original file, and the book record. The query string only accepts `force`; a misspelling will return a `400` error (previously treated as a non-forced delete).
  If there are any pending or running tasks, a `409` error is returned with `error.details.reason = "job_active"` unless `force=true` is included. If `force=true` is included, the tasks are first canceled before the book is deleted. Dependencies in other books may also result in a `409 job_has_dependents` error. See [Authentication and Errors · 409 Reasons for Deletion](../00-Conventions/02-Authentication-and-Errors.md#deletion-409-reasons) for a list of possible reasons.
  The response includes `{deleted, document_id, removed_jobs, removed_paths}`; `removed_paths` contains the server paths and is only used for debugging.
- To delete only a single task and keep the book, use `DELETE /jobs/{job_id}` (see [Deleting a Task](../01-Jobs/05-Delete%20a%20Job.md)).
- Uploading the same PDF again will not create a new book. Do not assume that "upload successful = new entry in the list".

If a book does not exist, a standard `404` error (`document not found: …`) is returned. If the book record exists but cannot be read from the database, a `500` error is returned (not treated as a non-existent book).

## Book Task List

```http
GET /api/v1/documents/{document_id}/jobs?limit=20&offset=0
```

Response: `{items, invocation_summary, total, limit, offset, has_more}`. `items` is the same as the task list returned by `GET /jobs` (`JobListItemView`, contract `job-status.v1`), including simplified `failure` information for failed tasks.

- **The OCR, translation, and rendering statuses are refreshed to match this list when the page is reloaded**. Do not rely solely on the last `job_id` stored in the browser's memory.
- Sorting is by `updated_at DESC, job_id DESC` to ensure that tasks with the same timestamp are paginated correctly.
- Only `limit` (default: 20, range: 1 to 500, values outside this range return a `400` error) and `offset` are recognized. Other parameters will return a `400` error.
- `total` is the total number of tasks (COUNT(*)). `has_more` is determined by checking if `offset + page size` is less than `total` (as of 2026-10-22; rows that could not be read will be skipped in the list, which may lead to an inaccurate `has_more` value on the last page).
- Each item includes `attempt` (starting from 1), `retry_count`, and `last_retry_at`. Do not infer the number of attempts or the time elapsed from the event count.
- To batch-query the **active states** (status, progress, stage) of tasks for a book, use `GET /jobs?job_ids=a,b&limit=n&include_live_stage=true` (where `n` ≤ 500, split into batches if necessary; see [Task List](../01-Jobs/03-Job%20List.md)). The display name is read from `display_name`, and the stage and progress are read from `stage_snapshot`.

`GET /documents/{document_id}/agent-versions` (Agent rewrite history) was removed along with RetainPDF's own AI on 2026-11-03.

## Translating a Book or Performing OCR on a Book

```http
POST /api/v1/documents/{document_id}/translate
POST /api/v1/documents/{document_id}/ocr
```

The request body is the same `CreateJobInput` used by `POST /jobs`. The response is a `JobSubmissionView`. The original file is provided by the book's upload. `/translate` can reuse existing OCR results. Rules (fields that cause a `400` error if they contradict the entry point, validation for reuse of OCR, and `runtime.job_id` cannot be sent) are described in [Creating a Task](../01-Jobs/01-Create%20a%20Job.md). A `402 PAGE_QUOTA_EXCEEDED` error is returned if the user exceeds their page quota in multi-user mode.

## Reading Entry and Translation Coverage

```http
GET /api/v1/documents/{document_id}/reading[?version=<version_id>|auto]
GET /api/v1/documents/{document_id}/translation-coverage
```

`/reading` tells the reader which task to open:

```json
{ "job_id": "…", "merged": false, "contributing_job_ids": ["…"], "version_id": null }
```

- If `job_id` is `null`, the book has no available translations.
- If a book is translated in multiple sessions, each translating only a few pages, a merged virtual task `merged-<document_id>-<fingerprint>` is returned (`merged: true`). The reader treats this as a normal task (`/jobs/{job_id}`, `files/…`, `reader/…`), and the merged task represents the entire book (pages are numbered sequentially for the entire book). If the merged ID is not accessed for over a day, and a new merged version of the book has been created, the old ID will be cleaned up. Attempting to read it will result in a `404` error with `error.details.reason = "merged_reading_expired"`. To resolve this, make another call to `/reading` to obtain a new ID. See [Authentication and Errors · Expired Merged Reading](../00-Conventions/02-Authentication-and-Errors.md#expired-merged-reading-404-merged_reading_expired).
- The page of each task is the most recently translated one. The total number of pages for the book is determined by the actual number of pages in the original PDF; if the PDF page count is unavailable, the value from the database is used.
- A standard `404` error is returned if the original PDF is not available on disk.

`/translation-coverage` provides the "progress" for the book details: `{page_count, translated_pages, contributing_jobs, segments, jobs}`.
`segments` represents the entire book by page, indicating the source (continuous pages are merged into `{first, last, job_id}`), where `job_id` is `null` for original pages. `jobs` lists all tasks for the book (from newest to oldest), including the number of pages translated, the cause of failure (if any), and the current merged version. Only calculations are performed; a new merge is not created. The same "most recently translated page" rule is used as in `/reading`.

## Translation Versions

Starting 2026-11-18, different translations of a book can be switched (see [Translation Versions: Phase 1](../../ops/planning/translation-versions/20261118-translation-versions-phase-1.md) for details).

```http
GET   /api/v1/documents/{document_id}/translation-versions[?include_hidden=true]
PUT   /api/v1/documents/{document_id}/translation-version             {"version_id": "…" | null}
PATCH /api/v1/documents/{document_id}/translation-versions/{version_id}  {"label": "…", "hidden": true}
```

All three endpoints return a `TranslationVersionsView`: `{document_id, current_version_id, has_newer, versions}`. `versions` is a list of versions, from oldest to newest, each with `version_id`, `name` (display name: user-provided, if not provided, a name is generated based on the translation settings), `label`, `origin` (`translate`, `retranslate`, or `backfill`), `base_version_id`, `hidden`, `status`, `job_ids`, `page_ranges` (the pages translated by this version, an inclusive interval starting from 1), `whole_book`, `engine`, `model`, `reviewer_model`, `edited_blocks`, and `is_current`.

- A new version is created for each full translation. A new version is created for each re-translation based on the source task version. A new version is created for each partial translation, based on the user's currently read version. A new version is created for OCR recovery, individual rendering, and standalone re-renders of the source task version. Pure OCR tasks do not create new versions.
- `PUT …/translation-version` with `version_id: null` reverts to automatic selection (choosing the newest version of each page). Switching to a hidden version returns a `409` error with `error.details.reason = "version_hidden"` (starting 2026-11-24). Restore it by using `PATCH` with `{"hidden": false}`. A `404` error is returned if the version does not exist.
- The `label` in `PATCH` is cleared if set to an empty string, reverting it to the generated name. A `400` error is returned if the label exceeds 80 characters.
- `version` in `/reading?version=<id>` reads a specific version (prioritizing its own pages, and falling back to the parent version chain if necessary). `version=auto` forces automatic selection; the current version is not returned if there are no readable pages in the current version. Hidden versions are not included in automatic merging. The actual version read is returned in the `version_id` field in the response (it is `null` for automatic selection).
- The request body and query string for all three endpoints do not recognize any unknown fields and will return a `400` error.

## Book Files

The original file, cover image, thumbnail, and original page previews are available at `/documents/{document_id}/files/…`. See [Download Overview · Book Files](../07-Artifact%20Downloads/01-Download%20Overview.md#book-files) for details.
The `cover_url` and `thumbnail_url` in the task list and details already point to the book's URLs. If the book ID cannot be found, `null` is returned, and a local placeholder cover image is used.

## Deleted Bookshelves

`/api/v1/library/books` was the old endpoint (each item was actually a task, without a `document_id`, and OCR tasks were excluded). It was frozen and deleted on 2026-10-19, and the list and deletion endpoints were removed on 2026-10-22. No methods remain on either path; requests will return `404` errors. The fields from the old bookshelf have been moved to the task list: the title is read from `display_name`, and the stage and progress are read from `stage_snapshot`. The `library-books.v1.schema.json` file still exists, but its name is only used to document the response for deleted task deletions (`LibraryDeleteResultView`). See [Bookshelf Frozen and Task Deletion New Endpoint](../ops/planning/api-reorg/20261019-bookshelf-frozen-and-task-deletion-new-endpoint.md) and [Old Bookshelf Deletion Endpoint](../ops/planning/api-reorg/20261022-old-bookshelf-deletion-endpoint.md) for more information.
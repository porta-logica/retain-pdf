> English translation of [docs/ops/planning/api-reorg/20261022-书库列表分页与未知字段.md](../../../../../../docs/ops/planning/api-reorg/20261022-书库列表分页与未知字段.md). The Chinese original is authoritative.

# Library List Pagination and Unknown Fields

> Date: 2026-10-22
> Branch: `fix/library-paging-and-unknown-fields`
> Triggered by: [Library API Audit](20261019-library-interface-audit.md) Section 2, Details A4, A7, A10, C7, C8, B14
> Rules: [Rules and guidelines for task interfaces](20261019-task-interface-rules-and-removals.md) Sections 3 and 4, [Pagination Agreement](../../../api/00-Conventions/03-Pagination.md)

## Changes Made

### Pagination (Adding, Not Modifying, Existing Fields Remain the Same)

| Interface | Before | After |
|---|---|---|
| `GET /documents` | Returns `documents`, `total`; `limit` silently capped at 1..=500; Sorted by `added_at DESC` only | Adds `limit`, `offset`, `has_more`; `limit` out of range returns 400 (`limit must be 1..=500`); Sorted by `added_at DESC, document_id DESC` |
| `GET /documents?job_id=` | Returns `documents` (0 or 1), `total`; Other parameters silently ignored | Also returns `limit`, `offset` (as requested), `has_more` is always `false`; `limit` still validated; Documentation specifies "Other parameters are invalid when `job_id` is present" |
| `GET /search` | Returns `query`, `hits`; `limit` silently capped at 1..=100 | Adds `limit`, `has_more` (returns one extra item); `limit` out of range returns 400 |
| `GET /documents/:id/metadata-suggestions` | Returns `suggestions`; `limit` silently capped at 1..=100 | Adds `limit`, `has_more` (returns one extra item); `limit` out of range returns 400 |
| `GET /documents/:id/jobs` | `has_more = offset + count < total` | Calculates `has_more` by fetching one extra item (same as `GET /jobs`); `total` remains the same |

- For `/documents`, `has_more` is directly calculated as `offset + count < total`: Page and `total` are read within the same SQLite transaction, the list doesn't skip rows, so they should match.
- For `/documents/:id/jobs`, this calculation is not possible: `total` is `COUNT(*)`, which skips rows that cannot be read, potentially leading to a false positive for having a next page (B14 (b)).
- Fetching one extra row ensures that if a problematic row falls within that extra item, `has_more` will be `false`, even though there are more valid rows. This is consistent with `GET /jobs`, and the problematic rows need to be fixed anyway.
- The `limit` validation (`checked_limit`) has been moved from the task package to the base package (`retainpdf_api_base::paging`) for shared use between tasks and the library, providing a consistent error message.
- `offset` is not added to search and metadata suggestion endpoints, as the frontend and AI only fetch the first page. Increase `limit` for more results.
- The following endpoints remain unchanged: bookshelf `GET /library/books` (frozen), `GET /documents/:id/agent-versions` (deferred to AI), `GET /ai/conversations`, `GET /collections` (not paginated).
- The comment "temporarily silently capped" in `limits.rs` has been updated, leaving only `/conversations` and `agent-versions`.

### Unknown Fields Return 400

Added `#[serde(deny_unknown_fields)]`:

| Type | Interface | Recognized Fields |
|---|---|---|
| `ListDocumentsQuery` | `GET /documents` | `limit`, `offset`, `reading_status`, `collection_id`, `job_id`, `q` |
| `PatchDocumentInput` | `PATCH /documents/:id` | `title`, `reading_status` |
| `SearchQuery` | `GET /search` | `q`, `limit`, `document_id` |
| `CreateCollectionInput` | `POST /collections` | `name`, `parent_id` |
| `PatchCollectionInput` | `PATCH /collections/:id` | `name`, `sort_order` |
| `AddCollectionDocumentsInput` | `POST /collections/:id/documents` | `document_ids` |
| `DeleteDocumentQuery` (New) | `DELETE /documents/:id` | `force` |
| `ListDocumentMetadataSuggestionsQuery` | `GET /documents/:id/metadata-suggestions` | `limit` |
| `ListDocumentJobsQuery` | `GET /documents/:id/jobs` | `limit`, `offset` |

- When sending `parent_id` in the PATCH request for collections, it used to return 200 but was ignored; now it returns 400. The documentation has been updated to reflect the change from "patching the collection (name, parent)" to "patching the collection (name, sort_order)". Supporting patching the parent is a separate discussion (to prevent loops).
- When query parameters are rejected, the custom `ApiQuery` is used, which returns a unified 400 error (code 40000, `error.code` is BAD_REQUEST). The default axum 400 response (plain text) cannot be bypassed.
- Previously, the error message was always "invalid query parameters," making it difficult to identify the problematic parameter. Now, unknown parameters are displayed with their names in the error message, similar to the request body:
  ``unknown field `tag`, expected one of `limit`, ... in the query string`` (only the parameter name is included, without the value). Incorrect types, out-of-range integers, and missing parameters still result in the "invalid query parameters" message. This change also applies to the existing list, event, data, and quality item endpoints, only the message has been changed, the status code remains the same.

### Frozen Bookshelf Deletion

The `LibraryDeleteQuery` was previously shared by `DELETE /documents/:id` and the frozen `DELETE /library/books/:job_id`. Adding `deny_unknown_fields` directly to it changes the behavior of the frozen endpoint (parameters that were previously ignored now return 400). Since the bookshelf is frozen since 2026-10-19 and "behavior should not change," it has been split:

- A new `DeleteDocumentQuery` has been added (more strict), and `DELETE /documents/:id` now uses it.
- `LibraryDeleteQuery` remains for the bookshelf, unchanged, with a comment indicating that it does not enforce stricter validation.
- A new endpoint `DELETE /jobs/:job_id` uses the task package's own `DeleteJobQuery`, which is not within the scope of this change and has not been modified.

The test `library_request_bodies_and_delete_query_reject_unknown_fields` verifies that bookshelf deletion requests with misspelled parameters still do not return a 400 error.

## Client-Side Verification

The frontend has been reviewed in `main`, `refactor/library-shelf-to-jobs`, and `fix/collection-workspace-post` (using `git show <branch>:<path>`), and the calls are the same in all three branches:

| Interface | Client | Parameters Sent | Will it be hit by the new 400? |
|---|---|---|---|
| `GET /documents` | `frontend/packages/api/src/documents.ts` `fetchDocumentList`: Library grid (`document-library-source.ts`, `limit=24`), Collections (`collections/domain/controller.ts:43,51,65`, `limit=500`), Ask/Select Book (`ask/domain/document-picker.ts`, 80 / 100), Search Island (`library/ui/island/index.ts`, default 50) | `limit`, `offset`, optional `reading_status`, `collection_id`, `q` | No: The maximum value of 500 is within the limit; the `tag` parameter was removed in bb3497fe (all three branches include this commit) |
| `GET /documents?job_id=` | `documents.ts` `fetchDocumentByJobId` (reader, auto-naming); AI `rust_client.py:get_document_by_job` | Only `job_id` | No |
| `GET /documents` | AI `rust_client.py:list_documents` (tool `list_documents`) | `limit`, optional `reading_status` | The tool declares 1..=200, but the code doesn't enforce it. Values passed by the model are forwarded as-is. The model will be hit if it sends >500. **Changed `backend/ai/retainpdf_ai/tools.py` to enforce 1..=200, added a test** |
| `GET /documents` | `frontend/desktop/scripts/windows-live-smoke.ps1:120` | `limit=1` | No |
| `PATCH /documents/:id` | `library/domain/documents/update-document.ts` (book details, change title `{title}`, change reading status `{reading_status}`), `library-search-app.tsx:127` (`{reading_status}`) | `title` or `reading_status` | No |
| `DELETE /documents/:id` | `documents.ts` `deleteDocument` | Optional `force=true` | No |
| `GET /search` | `frontend/packages/api/src/search.ts` (search island, default `limit=20`), AI `rust_client.py:search_fulltext` (tool enforces 1..=30) | `q`, `limit`, AI also has `document_id` | No |
| `GET /documents/:id/metadata-suggestions` | `documents.ts` `fetchDocumentMetadataSuggestions` (auto-naming, `limit=20`) | `limit` | No |
| `GET /documents/:id/jobs` | `documents.ts` `fetchDocumentJobs` (`job-actions.ts:81`, `limit=50&offset=0`) | `limit`, `offset` | No |
| `POST /collections` | `collections.ts` `createCollection` (`CollectionDialog.tsx:129` only sends `name`) | `name`, `parent_id` is `undefined` (not present in JSON) | No |
| `PATCH /collections/:id` | `collections.ts` `patchCollection` (`CollectionDialog.tsx:134`) | `name` | No |
| `POST /collections/:id/documents` | `collections.ts` `addDocumentsToCollection` (`controller.ts:37`) | `document_ids` | No |

- The `backend/cli`, `ops/`, `scripts/`, and other scripts in the repository do not call these endpoints (`git grep` on `api/v1/documents`, `/search`, `/collections`).
- The internal library package (`collection_workspace.rs`) directly calls the database and does not go through these interfaces.
- The frontend mocks (`frontend/web/src/platform/api/mocks/`) do not go through the backend.

## For the Frontend

No code changes are required. The frontend's `DocumentListView` has already declared `limit` and `offset`; the backend is now providing them. Optional:

- The library grid (`document-library-source.ts`) can be updated to read `has_more` instead, which will result in the same outcome as the current `offset + count < total`.
- The job list in the book details view (`job-actions.ts:81`) is fixed with `limit=50, offset=0` and does not use `has_more`. This means that only the first 50 jobs are displayed for a book with more than 50 jobs (audit B14 (c)).
- To view all jobs, use the `has_more` pagination.

See [Frontend Handover](../../../core/frontend/backend-changes-handoff.md) for more details.

## Testing

`backend/api/src/api_tests/library_paging.rs` (write tests first, then run on the code that hasn't been changed, initially 7 tests fail):

- `documents_list_echoes_limit_offset_and_has_more_with_a_stable_order`: Paginates through 3 pages of 5 books added in the same second, without duplicates or omissions, sorted by `document_id DESC`; default `limit` is 50; `offset` out of range returns an empty page; `limit=500` works.
- `documents_list_rejects_out_of_range_limit_and_unknown_params`: `limit=0` and `501` return 400; `tag` returns 400, with the field name in the message and ending with `in the query string`.
- `documents_list_by_job_id_echoes_paging_fields`: When `job_id` is present, returns `limit`, `offset`, and `has_more` is `false`; other parameters are ignored; `limit=0` still returns 400.
- `search_echoes_limit_and_has_more`, `metadata_suggestions_list_echoes_limit_and_has_more`: Tests `has_more`, default values, out-of-range `limit` (400), and `offset` (400).
- `document_jobs_has_more_comes_from_the_extra_row_not_the_count`: When the oldest task row cannot be read, `total` remains 3, and `has_more` is `false`; the `status` parameter returns 400.
- `library_request_bodies_and_delete_query_reject_unknown_fields`: Four requests each have one unknown field that returns 400 (including the collection PATCH with `parent_id`); the frontend actually sends a 200; deleting a book with a misspelled `force` returns 400, and the book still exists; deleting a bookshelf with a misspelled parameter still does not return 400.

Also, the base package `paging::tests::limit_must_be_within_one_and_max` and the AI test `test_list_documents_tool_keeps_limit_within_its_declared_range`.

## Contracts

The `contracts/` directory does not have schemas for books, search, metadata suggestions, or the list of jobs for a document (`job-status.v1` only has the job list item). This will not be added; a separate branch will be created for the library contracts.
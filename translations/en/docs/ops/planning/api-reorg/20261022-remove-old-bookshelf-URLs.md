> English translation of [docs/ops/planning/api-reorg/20261022-删书架旧地址.md](../../../../../../docs/ops/planning/api-reorg/20261022-删书架旧地址.md). The Chinese original is authoritative.

# Deprecating the Old Library Shelf Routes

> Date: 2026-10-22
> Branch: `refactor/drop-library-shelf-old-routes`
> Reason: To remove the old routes for the library shelf functionality, as the frontend has been updated and the changes have been merged into the main branch (16d13071). See related issues:
> [Library Interface Removal](20261019-library-interface-removals-and-retentions.md),
> [New Address for Shelf Freezing and Deletion Tasks](20261019-freeze-bookshelf-and-new-task-deletion-URL.md),
> [Validation and POST for Collection Workspace ID](20261019-collection-workspace-ID-validation-and-POST.md)

## What Has Been Removed

| Endpoint | Before | After | Test |
|---|---|---|---|
| `GET /api/v1/library/books` | Returns the list of library books (frozen) | Returns `404` | `delete_safety::library_shelf_addresses_are_gone` |
| `DELETE /api/v1/library/books/:job_id` | Old address for `DELETE /jobs/:job_id` (OCR task returns 404) | Returns `404` (task remains unchanged) | Same as above |
| `GET /api/v1/library/books/:job_id` | Returns data; 10-19: Returns `405` (same path has a DELETE method) | Returns `404` (no method remains on the path) | Same as above |
| `GET /api/v1/collections/:collection_id/agent-workspace` | Old address for `POST` on the same path | Returns `405` (same path still has a POST method), no data is materialized or written to disk | `collection_workspace::get_on_the_workspace_is_405_and_touches_nothing` |

For endpoints that return `404` or `405`, follow the approach used on 2026-10-19 for `GET /library/books/:job_id`: If other methods are present on the same path, return `405` (Axum's standard); if no methods are present, return `404` (as a fallback).  Avoid creating empty handler functions just to satisfy a desired HTTP status code.

Code Changes:

- Registration files: `app/router/library.rs` is completely removed (no longer merged into `router.rs`); `app/router/collections.rs` removes the `GET` line;
  Handler function `routes/library.rs` is removed. The `src/routes/library.rs` entry, which only existed for this functionality and was listed in the architecture check's allow list, is removed (reducing the number of entries).
- Library package: `books.rs` (list of books, deletion of books, pre-deletion range retrieval), `book_projection.rs` and `book_projection/` (list projection, `live.rs`,
  and its tests) are removed; `api.rs`, `lib.rs` remove `list_library_books_view`, `delete_library_book_view`, and `book_delete_job_ids_view` from the facade;
  `views.rs` removes aliases for `LibraryBookListView`, `LibraryBookListItemView`, `LibraryDeleteQuery`, and `LibraryDeleteResultView`;
  `models.rs` in `rust_api` no longer includes these names. The `job_deletion` code used for deleting entire books is moved from `books.rs` to `documents.rs` (only used by the latter).
- Task package: `JobDeletion::scope_ids` and `delete_loaded` are made private, as they are only used for deleting books from the library shelf.
- Architecture check: `book_projection` no longer exists. The rules related to it (tasks must not depend on book projections, `book_projection/artifacts.rs` must not exist, book projection directories in the stage view and `job_readiness` rules, and the facade rules for paths) are removed or the corresponding items are removed, and the corresponding rule tests are modified to only test the task side.
- Contract `library-books.v1` (filename, `$id` remains unchanged): Three library shelf endpoints (list, individual items marked as removed, deletion old address) are removed, as are `LibraryBookListView`,
  `LibraryBookListItemView`, `LibraryBookDetailView`, `ListLibraryBooksQuery`, and `ArtifactDisplayItemView` (used only for individual item details).
  The `job-status` contract remains unchanged, and the consistency test list shared by both contracts is removed from it. `title`, `description`, and `base_path` are updated to reflect the current descriptions.
  TypeScript needs to be regenerated, and the `backend/contracts/` directory is synchronized.
- Tests: The deletion safety tests that previously covered library deletion (cancellation, 409 `job_active` / `job_has_dependents`, full-text index clearing, PID reuse) are now directed to
  `DELETE /jobs/:job_id`, with the same rules. The library's `job_ids` filtering and book title tests are now checked against `GET /jobs`; library-specific tests (no `limit` on `job_ids`, unknown parameters not tightened, OCR task 404, contract key sets for library shelves, consistency between library and task lists) are removed along with the interfaces.
  The list pressure tests in `scripts/query_acceptance.py` remove the three library shelf items, and the search test is changed to test `GET /jobs?q=`.

## What Remains and Why

| Remaining | Reason |
|---|---|
| Contract `JobListView`, `JobListItemView`, `JobFailureBriefView`, `JobProgressView`, `JobStageSnapshotView`, and other task list types, and two enumerations | Frontend `frontend/web/tests/contracts/library-books-contract.test.mjs`, `job-failure-brief-contract.test.mjs` read them; `job_view_contract.rs` uses them to verify `GET /jobs` |
| Contract `LibraryDeleteResultView`, `LibraryDeleteQuery` (`DELETE /jobs/:job_id` endpoint) | `frontend/packages/api/src/types.ts`, `jobs-actions.ts` import `LibraryDeleteResultView` from `@retainpdf/contracts/library-books`; the name remains the same in the contract to avoid frontend import changes, but in Rust, it is `JobDeleteResultView` and `DeleteJobQuery` |
| Contract filename `library-books.v1`, `$id` | Frontend tests, and the `@retainpdf/contracts/library-books` subdirectory uses this name |
| `classify_param` | No entries are specific to the library shelf ( `job_id` is used elsewhere); only the `query_references` example in the test, which uses the library shelf address, is changed to `/api/v1/jobs` |
| `POST /collections/:id/agent-workspace` and the "same address, different method" description in the `endpoints!` documentation | The pattern will be used again in the future, and the example clarifies that the old addresses were removed on 2026-10-22 |
| Other library processing functions like `routes/library_data.rs`, `library_extras.rs` | Related to `/documents`, `/search`, collections, and dialogs, but not to the library shelf |
| Book title, page number, and cover rules (`titles.rs` in `retainpdf-files`, `SummaryCache` in the task package) | Used by task lists, task details, `/documents`, and the library projection is just one of its consumers |

The library projection is not shared by other components: `/documents` uses book cards and collection workspaces (`collection_workspace.rs`, which uses the read entry), and AI tools do not go through it.  `rg book_projection` only found the library itself, its tests, documentation, and architecture checks before deletion.

## Dependencies to Check

Run `git grep` across the entire repository (including `frontend/` with its `dist` build products, `backend/ai`, `backend/cli`, `frontend/desktop/scripts`, `ops/`, `.github/`, docs, and tests) to identify any remaining dependencies:

- Frontend: No code calls the deprecated endpoints. `library/books` only appears in comments (`packages/api/src/jobs.ts:127`, `jobs-actions.ts:129`,
  `job-images.ts:23`, `web/scripts/frontend-homepage-smoke.py:24`, `packages/api/README.md:13`), frontend test assertions
  that prohibit combining `library/books`, and historical example data (`documents-library-source.test.mjs`, `recent-job-cards-and-covers.test.mjs`
  where `cover_url` is a string, but no requests are made). `agent-workspace` only appears in `features/reader/domain/terminal-scope.ts:92`, which makes a `POST` request
  (`{method:"POST"}` in `dist/reader.bundle.js`), and the test `terminal-scope.test.mjs:120` asserts that a `POST` request is made.
- `frontend/packages/api/src/types.ts:18` only exports `LibraryDeleteResultView` from `@retainpdf/contracts/library-books`;
  the frontend does not use `LibraryBookDetailView`, `LibraryBookListView`, `ListLibraryBooksQuery`, or `ArtifactDisplayItemView` (from the library-books part).
- `backend/ai`, `backend/cli`, `frontend/desktop/scripts`, `.github/`: No references found. `ops/reports/api-endpoint-audit.md` is a historical report and does not need to be changed.

## Usage

Run `python3 ops/development/route_usage_report.py` (read-only, does not clear data):

| Usage File | Time Interval | `GET /library/books` | `DELETE /library/books/:job_id` | `GET …/agent-workspace` |
|---|---|---|---|---|
| `data/diagnostics/` (single-machine development stack) | 2026-10-18 08:06 – 2026-10-22 04:11 | 12 | 0 | 0 (2 for `POST`) |
| `data/multi-user/diagnostics/` (deprecated multi-user stack) | 2026-10-10 – 2026-10-16 | 134 | 0 | 0 |
| `data/single-check/diagnostics/` | 2026-10-12 | 3 | 0 | 0 |

The 12 instances of `GET /library/books` were from development testing before the frontend was updated to use `GET /jobs?job_ids=`; the multi-user stack numbers are from before the freeze. The old endpoints had 0 requests in the specified time interval.

## For the Frontend Team

No changes are required; see the top section of [Frontend Handover](../../../core/frontend/backend-changes-handoff.md). Optionally, update the comments listed above to change "frozen" to "deprecated".
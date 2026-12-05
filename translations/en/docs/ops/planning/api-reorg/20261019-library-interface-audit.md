> English translation of [docs/ops/planning/api-reorg/20261019-书库接口审计.md](../../../../../../docs/ops/planning/api-reorg/20261019-书库接口审计.md). The Chinese original is authoritative.

# Library API Audit

> Date: 2026-10-19
> Branch: `docs/library-api-audit` (Documentation only, no code changes)
> Scope: The library section, covering 32 APIs: 17 under `/documents`, 3 under `/library/books`, 7 under `/collections`, `/search`, 2 under `/assets`, and 2 under `/fonts`.  The `POST /uploads` endpoint will be examined only in relation to its connection with books.
> Details (Each entry includes location, current status, suggested changes, and impact on the frontend):
> - [A: Books, Book List, Search, Collections](20261019-library-interface-audit-details/A-book-and-library-list-collection.md)
> - [B: Book Files, Reading, Coverage, and Usage](20261019-library-interface-audit-details/B-book-file-reading.md)
> - [C: Actions and Metadata Related to Books](20261019-library-interface-audit-details/C-book-actions-and-metadata.md)

## Methodology

- After receiving the task, the APIs were broken down by section, with the library being the second section.
- The work was divided into three teams, each with a sub-agent, who only reviewed the code and did not run tests.
- Each API was evaluated using the same checklist:
  - URL and naming
  - Response structure
  - Error handling (compared to the four established rules [Task API Rules and Deprecations](20261019-task-interface-rules-and-removals.md))
  - Contract
  - Documentation
  - Calling parties
  - Obvious correctness issues.
- The entries marked as "Reviewed" were personally checked against the code.

A total of 42 entries were identified: 0 high priority, 21 medium priority, and 21 low priority. The entries below are categorized based on how they should be addressed, regardless of the team.

## I. Issues That Are Definitely Incorrect and Should Be Fixed (No Impact on Frontend)

| # | Issue | Location | Review Status |
|---|---|---|---|
| 1 | **Collection workspace ID is not validated.** The `collection_id` is directly concatenated into the path. Path parameters are URL-decoded, allowing `%2E%2E%2F` to navigate outside the `collections/` directory and perform `remove_dir_all` and reconstruction in that area. Additionally, non-existent collections return a 200 status code and create directories. | A6 | Reviewed: `collection_workspace_dir` is directly joined. |
| 2 | **Generating metadata suggestions causes asynchronous threads to hang.** The frontend automatically calls this endpoint after each successful task. The processing function uses `lopdf` to parse the entire PDF book asynchronously, solely to extract the Info Title, and also loads the entire (up to 256MB) normalized JSON into memory. | C1 | Reviewed: The route directly calls the function without `spawn_blocking`. |
| 3 | **Database errors are reported as 404.** For books, collections, book files, `/reading`, `/translation-coverage`, and metadata suggestions, the error `map_err(|_| not_found)` is used. During the same error, `/documents/:id/jobs` returns 500, while the others return 404. This should be changed to use the existing `AppError::from_lookup`. | A3, B4, C6 | Reviewed: 11 instances in the library package. |
| 4 | **Images are not updated after a book is revised.** After a user submits changes to an Agent document in single-user mode, the original book receives a new version: <br>• Existing images (cover, thumbnail) are directly returned if the file exists; <br>• Preview images on the book page are cached by the browser for a year using `immutable`. <br> The premise that "the book ID is the fingerprint of the original" is no longer valid. | B1 |  |
| 5 | **Automatic naming fails when the same book is re-uploaded with a different filename.** If a book is re-uploaded, the title remains the default. This is determined by `title == filename without extension`. Re-uploading overwrites the `source_filename`, causing the system to treat it as if the user has changed the book title. Applying changes manually results in a 409 error. This should be changed to check `title_source`/`title_locked` instead. | C2 |  |
| 6 | **OCR and translation entry points silently modify client-side fields.** <br>• The `/ocr` endpoint forces any request to the OCR process, clearing `artifact_job_id` and `source_url`. <br>• The `/translate` endpoint also clears `source_url`. <br> This violates the rule "All request errors must return 400." Additionally, the book entry first checks the status and then the request, which is the opposite of the order for `POST /jobs`. The frontend does not send these fields. | C4, C10 |  |
| 7 | **Merged reading entries may be deleted when read.** When a new merged entry is generated, entries older than one day are deleted, regardless of whether anyone is currently reading them. This can cause subsequent requests from users who are currently reading to return a 404 error, making it difficult to distinguish from "the task was deleted." The sub-agent initially reported "immediate expiration," but after review, it was determined to be "deleted after more than one day," which is less impactful than initially reported. | B2 | Reviewed: `prune_stale` modifies the directory modification time and deletes entries after 24 hours. |
| 8 | **`/reading` and `/translation-coverage` load the entire original PDF and each translation PDF for each request**, only to count the number of pages, without caching. `/reading` also does not queue or deduplicate the generation of merged entries. | B3, B10 |  |
| 9 | The 409 error returned when deleting a book that "has running tasks" does not include a `reason`. The 409/404 errors for metadata endpoints also lack a `reason`, and there are two different response structures for the same error code, as well as an undocumented 422 error. | A5, C5 |  |
| 10 | The processing functions for books, collections, and searches run SQLite and delete directories directly in asynchronous threads. Font scanning and uploads also run subprocesses in asynchronous threads. | A12, B13 |  |
| 11 | There are three instances in the library package and one in the metadata suggestions where the output path is constructed manually, which is not covered by the architecture check's regular expression. | B9, C9 |  |

## II. Changes to Implement Based on Established Rules (Only Adds Functionality, No Changes to Existing Functionality)

- **Pagination:** The `/documents`, `/library/books`, `/search`, metadata suggestion lists, and Agent version lists all silently limit the `limit` parameter to the maximum value, without returning the `limit` value or the `has_more` flag. This should be changed according to the [pagination agreement](../../../api/00-Conventions/03-Pagination.md) (A4, C8). `/documents/:id/jobs` is already compliant; only three minor adjustments are needed (B14).
- **Unknown Fields Return 400:** The request bodies and query parameters for books and collections, as well as the request body for metadata suggestions, silently ignore unknown fields (A7, C7). The `parent_id` in the collection PATCH operation is particularly misleading: it does not generate an error, nor does it take effect. This should be delayed until the frontend and AI tools stop sending these tags (third section, item 2).
- **Return 200 for Book Not Found Usage:** The `/documents/:id/usage` endpoint returns a 200 status code with an empty summary when the book does not exist. The rule is to return a 404 status code for tasks or books that do not exist, without a reason (B7).

## III. Changes Based on User Requirements

| # | Task | Suggestion | Impact on Frontend |
|---|---|---|---|
| 1 | **`/library/books` and `/documents` are two different API endpoints describing the same book** (A1). Each item in the bookshelf is actually a task, and it does not have a `document_id`. The frontend already pulls `/documents` first, and the bookshelf is only used to overlay task status. `GET /jobs?job_ids=` can replace the bookshelf list, and it is not impossible to include OCR tasks. | • Keep `/documents` and freeze the bookshelf; <br>• Delete `GET /library/books/:job_id` (which is not used); <br>• Add `DELETE /jobs/:job_id` (currently, only individual tasks can be deleted through the bookshelf, and OCR tasks cannot be deleted). Mark the bookshelf deletion as an old address; <br>• Update the frontend to use `GET /jobs?job_ids=` instead of the bookshelf list. | Requires changes to: `library-books.ts` (two instances), `recent-jobs/loader.ts` (one instance) |
| 2 | **The tag is deprecated as of 2026-09-26, but it is still present** (A2): <br>• The frontend is sending `tag`/`tags`; <br>• The AI's `list_documents` tool exposes "filtering by tag" to the model, which sends the tag and receives the entire library; <br>• The registration form, `library-api.md`, and other documentation still mention the tag. | Remove the `tag` parameter and the `tags` result from the AI tool's API. Update the registration form, documentation, and `library-api.md`. The frontend should also remove tag filtering and sending. | Requires changes to: `documents.ts`, `update-document.ts`, `LibraryFilterMenu` |
| 3 | **The `/assets` endpoints have no calling parties** (B11, B12). Collections have been deprecated since September 2026 and are no longer used; MIME clients have reported that sending the same byte with a different MIME type creates orphan files. | Delete: including the `assets` table, `data/assets/`, and `AssetConfig`. | No impact. |
| 4 | **`GET /documents/:id/agent-versions` has no calling parties** and is closed for multi-user access (C13). | This should be determined in conjunction with the document operation API for the AI side, and will not be addressed in this iteration. | No impact. |
| 5 | **The collection workspace uses GET for deleting and rebuilding the directory** (A6). | Add `POST /collections/:id/agent-workspace`. Mark GET as an old address. Clear the `data/collections/<id>/` directory when deleting a collection. | Requires changes to: `terminal-scope.ts:91` (change to POST) |
| 6 | **Each upload of the same PDF creates a new, complete copy** (C11). The book is never recycled, even if it already exists. The response also does not indicate whether the book is new or an existing copy. | Reuse existing files if the hash is the same. Add a `document_existed` field to the `UploadView`. | Add a field. |

## IV. Contract and Response Structure

- **Missing Contracts** (A9, B5): There are no schemas for books, collections, searches, reading entries, translation coverage, or book file lists. The frontend uses handwritten types or `any`. The `library-books.v1` file still contains the deprecated `batch-delete` endpoint. It is recommended to add `library-documents.v1` and use the `job_view_contract.rs` file as a reference for the key set.
- **Response Structure** (A8, B15, C3):
  - The same things are written in different ways, and there are several dead fields.
  - The deletion results include the server's absolute path. The font list also returns absolute paths.
  - The `jobs[]` in translation coverage is the third type of task summary.
  - The book information returned by `apply` is missing three links compared to the PATCH request.
- **`GET /documents?job_id=` is another endpoint embedded within the list endpoint** (A10): Keep this endpoint, but clearly document that the other parameters are invalid when `job_id` is present.
- **Inconsistent page count** (B8): The page count source is different for translation coverage and reading entries.

## V. Documentation

- The `docs/core/api/index.md` file still recommends using `/library/books` and lists the collection endpoint, which is now 404 (A11, B6).
- There is no chapter on the library in `docs/api/`: Reading, coverage, and book usage are not documented.
- The documentation and contracts for the library API and metadata endpoints are incomplete (C12).

## VI. Known Issues (Correctness Audit Notes - Current Status)

- Deleting a book does not clear the `data/documents/<id>/` directory: No change.
- Books with collection records return a 500 error when deleted: No change. There are also two comments that still state "returns 409 if referenced by a collection."
- The collection workspace links to a running partial file: Partially fixed. It links correctly when there is a readable translation available, but it still links to the book's `active_job_id` if there is no readable translation, regardless of whether it is running.
- The reading entry returns a 500 error after the producer is forcibly deleted: This now returns a 409 error with `job_has_dependents` if there are dependencies. However, `force=true` still allows deletion, and the `/reading` entry still returns a 500 error.

## Recommended Order of Implementation

1.  First, fix issue #1 in Section I (collection workspace path) with a regression test.
2.  Implement the remaining issues in Section I in two or three branches based on the package:
    -  Database errors (3 and 10).
    -  Images and merged reading (4, 7, and 8).
    -  Metadata and task entry points (2, 5, 6, and 9).
3.  Implement Section III (user requirements) after the users have defined them. Add any frontend changes to a tracking list.
4.  Implement Section II (pagination, unknown fields) and Section IV (contracts) together, prioritizing contracts.
> English translation of [docs/ops/planning/api-reorg/20261022-书库契约.md](../../../../../../docs/ops/planning/api-reorg/20261022-书库契约.md). The Chinese original is authoritative.

# Library Documents Contract: library-documents.v1

> Date: 2026-10-22
> Branch: `contracts/library-documents-v1` (following `fix/library-paging-and-unknown-fields`)
> Reason: [Library API Audit](20261019-library-interface-audit.md), sections A8, A9, and B5.

## Changes Made

### New Contract: `contracts/library-documents.v1.schema.json`

This contract defines the current return values for the library API and fixes them. No changes were made to the API behavior itself.

| Endpoint | Request | Response |
|---|---|---|
| `GET /documents` | `ListDocumentsQuery` | `DocumentListView` |
| `GET /documents/:id` | - | `DocumentRecord` |
| `PATCH /documents/:id` | `PatchDocumentInput` | `DocumentRecord` |
| `DELETE /documents/:id` | `DeleteDocumentQuery` | `DocumentDeleteResultView` |
| `GET /documents/:id/reading` | - | `DocumentReadingView` |
| `GET /documents/:id/translation-coverage` | - | `TranslationCoverageView` (`CoverageSegment`, `CoverageJobView`) |
| `GET /documents/:id/files` | - | `DocumentFilesView` (`DocumentFileEntryView`, `DocumentPagesView`) |
| `GET /documents/:id/metadata-suggestions` | `ListDocumentMetadataSuggestionsQuery` | `DocumentMetadataSuggestionListView` |
| `POST /documents/:id/metadata-suggestions` | `CreateDocumentMetadataSuggestionInput` | `DocumentMetadataSuggestionView` |
| `POST /documents/:id/metadata-suggestions/:sid/apply` | `ApplyDocumentMetadataSuggestionInput` | `DocumentMetadataSuggestionApplyView` |
| `GET /search` | `SearchQuery` | `SearchResultView` (`BlockSearchHit`) |
| `GET /collections` | - | `CollectionListView` |
| `POST /collections` | `CreateCollectionInput` | `CollectionRecord` |
| `PATCH /collections/:id` | `PatchCollectionInput` | `CollectionRecord` |
| `DELETE /collections/:id` | - | `CollectionDeleteResultView` |
| `POST /collections/:id/documents` | `AddCollectionDocumentsInput` | `CollectionRecord` |
| `DELETE /collections/:id/documents/:doc` | - | `CollectionDocumentRemoveResultView` |

Key Decisions:

*   **Null Values Reflect Actual Serialization:** Keys with the type `["x", "null"]` always exist and are `null` when empty.  They are included in the `required` array. Keys that use `skip_serializing_if` are *not* included in `required`, and their description states "field not present when null". The three links in `DocumentRecord` use `skip_serializing_if = "String::is_empty"` in Rust, but are populated before the response is returned (via `with_document_media_urls`), so they are included in `required`. Only `active_version_id` can be absent.
*   **`additionalProperties: false` for All Request Bodies:** This aligns with the `deny_unknown_fields` attribute added in the previous branch (and was already present for the two request bodies used for metadata suggestions).
*   **Optional Fields Follow Rust Conventions:** `Option<T>` is represented as `["T", "null"]` (passing `null` is equivalent to not passing the field). Fields with `#[serde(default)]` are represented as `default`.
*   **Dead Fields Are Not Removed (A8):** `authors_json` (always `"[]"`), `year` (always `null`), `doi` (always `""`), and `last_opened_at` (always `null`) are preserved. The description indicates "unused, always null" and the actual null value is documented. Tests assert that these values are indeed null. Removing them would be a breaking change and will be addressed later.
*   **`CollectionMutationResult` is Split into Two Definitions:** To differentiate between deleting a collection (`deleted`) and removing a document from a collection (`removed`), the Rust type is split into `CollectionDeleteResultView` and `CollectionDocumentRemoveResultView`. Both are enums with a single value: `true`. This is a purely internal refactoring and does not affect the client-side keys.
*   **Enums are Narrowed to Actual Values:** `reading_status` is restricted to `unread | reading | done` (validated in `PATCH` requests, defaults to `unread` in the library). `title_source` is restricted to `filename | pdf_metadata | ocr | user` (only these sources are used).  The `status` field for metadata suggestions is restricted to `completed | applied`. The frontend uses a value `"ai"` that the backend does not recognize.
*   `removed_paths` still represents absolute paths on the server (A8, part 2). Whether to change this is deferred to a later discussion.
*   List key names (`documents`, `collections`, `hits`, `suggestions`) remain unchanged. Unifying them to `items` would be a breaking change.

### Rust Key Set Tests

Located in `backend/api/src/api_tests/library_documents_contract.rs`, following the pattern of `job_view_contract.rs` (the helper functions in that file are made `pub(super)` for reuse).

*   `book_collection_search_and_delete_views_match_published_schema`: Tests the real API endpoints for listing books (with and without versions), renaming a book, listing files, accessing the reading view, accessing translation coverage (without actual translations), retrieving two metadata suggestions (verifying that all properties are present when the fields are populated, and that all optional fields are absent when empty), applying a suggestion, performing a full-text search, creating, listing, updating, and deleting collections, adding and removing documents from collections, and deleting a book. Each response is validated against the schema and key set.
*   `reading_and_coverage_of_a_translated_book_match_published_schema`: Tests the reading view and coverage for a book with translations (using a fixture from `merged_reading.rs`). The empty values for coverage segments and tasks (`CoverageJobView`) are explicitly `null` and not omitted.
*   `request_bodies_and_queries_accept_exactly_the_contract_fields`: Tests ten request types.  The test attempts to parse each request body with an unrecognized field. The `serde` error (e.g., ``unknown field `x`, expected one of `a`, `b` ``) should list all recognized fields, which are then compared to the `properties` section of the contract. The test then attempts to parse each request body with all the fields filled in, ensuring that it can be successfully parsed. All `input` and `query` parameters must have `additionalProperties: false`.

The contract includes intentional errors: one removed return key, one added request field, and one removed coverage task key. These tests should fail (reporting the missing/added key).

### `library-books.v1` Finalization

*   The endpoint entries for `POST /api/v1/library/books/batch-delete` and the associated types `LibraryBatchDeleteInput` and `LibraryBatchDeleteResultView` have been removed.  A `git grep` of the entire repository and the frontend's main branch, `refactor/library-shelf-to-jobs`, and `fix/collection-workspace-post` reveals that the only reference is a DOM ID (`batch-delete-confirm-dialog`) in a frontend confirmation dialog.  A test in `contracts/tests/package-boundary.test.mjs` asserts that these types and endpoint are no longer generated.
*   The `ListLibraryBooksQuery` description has been updated to indicate that it is frozen.  It only lists the four parameters sent by the frontend. The Rust code uses `ListJobsQuery` and also recognizes `status`, `workflow`, `provider`, and `include_live_stage` (unrecognized fields are ignored). The frontend's default value of `40` is used when the parameter is not provided; the Rust code defaults to `20` if the parameter is not provided. No new fields are added (following the "frozen" principle).
*   `LibraryBookDetailView` remains unchanged, as it is still used by the frontend (`frontend/packages/api/src/types.ts` and `frontend/web/tests/contracts/library-books-contract.test.mjs`).

### Minor Adjustments

*   The comment for `CollectionRecord.document_count` stating that it is "always 0 for a single query" was updated (A8).  It is actually calculated each time (`COLLECTION_COLUMNS`).

## To Do

*   `GET /documents/:id/jobs`: The `DocumentJobListView`, which lists job items (`JobListItemView`), should be shared with `job-status.v1` and `library-books.v1`. The task definitions in these three contracts should be deduplicated.
*   `POST /documents/:id/translate` and `/ocr`: The `JobSubmissionView` (used in job creation, but only the request body is relevant) should be addressed together with the return value of `POST /jobs`.
*   `GET /documents/:id/usage`: This endpoint is already covered by `token-usage.v1` (`UsageSummaryView`) and should not be included.
*   `GET /documents/:id/agent-versions` and `POST /collections/:id/agent-workspace`: These are Agent-related endpoints that should be handled in the AI area.
*   The file endpoints `/files/:name` and `/files/pages/:page`, which return the actual files, are not included in the JSON contract. The response headers are already defined in `file-responses.txt`.

## For the Frontend Team

No code changes are required. The frontend team can gradually replace the hand-written types in `frontend/packages/api/src/documents.ts`, `collections.ts`, `search.ts`, and `frontend/web/src/features/collections/domain/controller.ts` with `@retainpdf/contracts/library-documents`.  See the section [Hand-off to Frontend](../../../core/frontend/backend-changes-handoff.md) for specific instructions.
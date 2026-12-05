> English translation of [docs/ops/planning/api-reorg/20261018-返回类型按领域拆开.md](../../../../../../docs/ops/planning/api-reorg/20261018-返回类型按领域拆开.md). The Chinese original is authoritative.

# Splitting Return Types by Domain

> Date: 2026-10-18
> Branch: `refactor/core-views-by-domain` (following `main` at 197042be)
> Plan: Section 5, Item 5, "Shared Return Types" of the [Modular Monolith Decomposition Plan](20261015-modular-monolith-package-splitting-plan.md)

## Decision

On 2026-10-18, it was decided to implement the last item from the decomposition plan: to split the shared return types within the core package based on their respective domains.

Principle: **Place a type in the lowest-level package where it is needed.**
- Request and return types used by only one domain (plus the `rust_api` routes and tests) should be moved to that domain package and exported from the package's `lib.rs` interface.
- "Records stored in the library" that are used by both the database layer and the event stream should remain in the core package: tasks, uploads, documents, glossary, and events.
- Types used by two domains should be placed in the lower-level package. For example, product links are used by both tasks and files; since files are under tasks, the type should be placed in the file package.

The `rust_api` has added its own `models` interface (`backend/api/src/models.rs`):
- The models from the core package are exported as-is, and the types from each domain package are included in `models::api`.
- Routes and tests should continue to use `crate::models::api::…` without modification, as they should not need to know which package a type resides in.

## Where to Move Things

| Original (Core Package `models/`) | Now | Explanation |
|---|---|---|
| `view/` (task details, lists, events, stage operations, reader, real-time translation, translation revisions, etc.) | Task Package `src/views/` | The entire directory is moved, preserving the structure. Only the pagination default values used by task views are also moved. |
| `view/file_paths.rs` (file paths returned to the frontend) | File Package `src/links.rs` | Used by both tasks and the library; placed in the lower-level file package. |
| `ArtifactLinksView`, `JobActionsView` and related functions like `build_artifact_links`, `build_job_actions` | File Package `src/artifacts/links_view.rs` | The file package's product display also uses this; placed in `artifacts/`, which is the allowed location for concatenating product paths within the file package. |
| `UploadView`, `upload_to_response` | Entry Package `src/uploads/view.rs` | |
| Request and return types in `library.rs`, and the 6 types in `view/job_types.rs` for the library | Library Package `src/views.rs` | "Records stored in the library" (e.g., `DocumentRecord`, `AssetRecord`, `ConversationRecord`, `MessageRecord`, `CollectionRecord`, `FtsBlockRow`, `BlockSearchHit`) remain in the core package, as they are used by the database layer. |
| Request and return types and conversion functions in `glossary.rs`, and `ListGlossariesQuery` | Glossary Package `src/views.rs` | `GlossaryRecord` and `build_glossary_id` remain in the core package. |
| `backup.rs` | Platform Package `src/backup/views.rs` | |
| `view/reader_ai.rs` (8 types), and 7 types related to collections | Removed | Not used: the reader AI interface and collection functionality have already been removed. |

Only three views remain in the core package, all in `models/view.rs`:
- `JobEventRecord` (event within "records stored in the library").
- Its two field types: `JobEventRawView` and `JobEventProgressView`.
- `to_absolute_url` (for constructing absolute URLs).

The `models/` directory was reduced from 8364 lines to 4767 lines.

Unchanged:
- `document_operation.rs`: Document operation records, used by the database layer.
- `sync.rs`, `ocr.rs`: Synchronization and OCR services used by the data layer.
- `input/`: Request for creating tasks, used by all layers.

## External Changes

- JSON remains unchanged: field names, order, and serialization methods are the same. The three snapshots (API specification, file export return values, task creation result) have not been modified.
- The contract for `library-books` contained an outdated path (`services/api/crates/...`); this has been updated to the current location, and `contracts/src` and `dist` have been regenerated accordingly.

## Frontend

The frontend has a test that reads Rust source code: `frontend/web/tests/contracts/job-failure-brief-contract.test.mjs`, which reads `JobFailureBriefView` from `job_types.rs`.
- The file has been moved from `backend/packages/retainpdf-core/src/models/view/job_types.rs` to `backend/packages/retainpdf-jobs/src/views/job_types.rs`.
- A small branch in the frontend is being created to follow this change, and it will be merged with this branch. If not, frontend tests will fail after the merge.
- It is recommended that the frontend be updated to use the `JobFailureBriefView` defined in the contract instead of reading Rust source code directly.

A few other places only mention the old path in comments and do not affect functionality:
- `frontend/packages/domain/src/job-status/types.ts` and `job/types.ts`.
- The introductory comments of two contract tests.

## Rules

A line has been added to `CLAUDE.md`: "Request and return types for an API should be placed in the domain package to which they belong; no return types should be added to the core package."

The architecture check does not need to be updated.
- The code that was moved contains two places that directly concatenate product paths; it is important to adhere to the rule that "only export modules should concatenate paths":
  - Product links have been moved to the `artifacts/` directory, which is the allowed location within the file package.
  - The test helper for task views has been updated to use `stored_path`.
- The `KNOWN_ARTIFACT_PATH_READERS` list remains empty.
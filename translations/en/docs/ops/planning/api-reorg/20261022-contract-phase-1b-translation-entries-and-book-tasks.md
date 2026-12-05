> English translation of [docs/ops/planning/api-reorg/20261022-契约第1b期译文条目和书的任务.md](../../../../../../docs/ops/planning/api-reorg/20261022-契约第1b期译文条目和书的任务.md). The Chinese original is authoritative.

# Contract Phase 1b: Translation Items and Document Tasks

2026-10-22, branch `contracts/phase1b-translations-documents`. Following up on [Contract Phase 1a: Function Name Completion](20261022-add-function-names-to-contract-phase-1a.md),
the list consists of 3 translation item entries and 3 document tasks from section 3 (1b) of the "Frontend Phase 1 API Specification". The tasks related to job actions and reports will be handled in another branch (creating new contracts for `job-actions` and `job-reports`) and are not included here.
The API behavior and the three API snapshots have not been changed.

## What was done

| Method | Endpoint | `client_name` | Contract | Response |
|---|---|---|---|---|
| GET | `/api/v1/jobs/:job_id/translations` | `listTranslationItems` | `translation-revisions.v1` | `TranslationDebugListView` (querying `ListTranslationItemsQuery`) |
| GET | `/api/v1/jobs/:job_id/translations/:item_id` | `getTranslationItem` | `translation-revisions.v1` | `TranslationDebugItemView` |
| POST | `/api/v1/jobs/:job_id/translations/:item_id/replay` | `replayTranslationItem` | `translation-revisions.v1` | `TranslationReplayView` (no request body) |
| GET | `/api/v1/documents/:document_id/jobs` | `listDocumentJobs` | `library-documents.v1` | `DocumentJobListView` (querying `ListDocumentJobsQuery`) |
| POST | `/api/v1/documents/:document_id/translate` | `translateDocument` | `library-documents.v1` | `JobSubmissionView`, request body `CreateJobInput` |
| POST | `/api/v1/documents/:document_id/ocr` | `ocrDocument` | `library-documents.v1` | `JobSubmissionView`, request body `CreateJobInput` |

The field names follow the Rust type names (`TranslationDebug*` are Rust names, not changed to "TranslationItem*"), to avoid naming conflicts.

## Decisions Made

1. **Translation item entries are placed in `translation-revisions.v1`, not in a separate contract.** The same endpoint `/jobs/:job_id/translations/…` is used for writing (PATCH) and revision history.
   The frontend can access all types in this group using `@retainpdf/contracts/translation-revisions`. The contract title has not been changed, and a sentence has been added to the `description`.
   Within the same contract, the PATCH and `revisions` entries in the frontend specification do not have names assigned, so they are left unnamed (tests ensure they do not have a `client_name`).
2. **The `input` for replaying is not included.** The processing function does not have request body parameters, and the frontend also sends an empty body without a content-type. A `note` is added stating "no request body is included; if a request body is sent, it will be ignored".
   The `item` and `payload` for single entries and replaying are identical to the original entries in the document and the output of the development script. The contract is written as an open object (`additionalProperties: true`, which is `{[k: string]: any}` in TS), and the description explains that it is not a stable structure.
3. **The request bodies for translation and OCR are copied from `create-job.v1` and not referenced across files.** `$ref` does not work across files: `lint-schemas.mjs` only parses local references, and the frontend generator (`frontend/packages/api/scripts/generate-client.mjs`) only recognizes names in the `definitions` of a single contract, and imports them from `@retainpdf/contracts/<same-named-contract>`. Therefore, `CreateJobInput` and its referenced types (`JobSourceInput`, `OcrInput`, `TranslationInput`, `RenderInput`, `RuntimeInput`, `GlossaryEntryInput`, `ModelConnection`, `JsonValue`) are copied verbatim into `library-documents.v1`, with the names unchanged (which means they are structurally compatible in TypeScript, allowing assignment between `CreateJobInput` instances on both sides). The `JobListItemView` entry for the document task list, along with the stages and failure summary it uses, and the `JobLinksView`, `JobActionsView`, and `ActionLinkView` from the submission results, are copied from `job-status.v1`.
   A new test `contracts/tests/library-documents-shared-definitions.test.mjs` verifies that the copied definitions and their sources are identical (including the comments), and that it's a closure (copies everything referenced). The existing `WorkflowKind` and `JobStatusKind` descriptions in `library-documents.v1` are different, and only the values are compared. This follows the same approach as the existing `job-definitions-parity.test.mjs` (for `job-status` vs. `library-books`). Changes should be made to the source first, then copied.
4. **`JobSubmissionView` is introduced to the contract for the first time, and the definition is placed in `library-documents.v1`.** The `createJob` function in `create-job.v1` does not yet have an `output` defined.
   When it is added, it should be copied to this contract as well, and it should be added to the consistency test mentioned above (or added to both sides). `sibling_job_ids` only appears when a job is split into multiple tasks, so it is not included in the `required` fields.
5. **402 Page Quota Limit.** This is only counted in multi-user mode (not in single-user mode). Unlike other errors, the top-level `code` is a string (`PAGE_QUOTA_EXCEEDED`, not a number like 40200), and the `error` is `{code: "PAGE_QUOTA_EXCEEDED", http_status: 402, details: {required_pages, balance}}`. No job is created when this error occurs. This is added to the `note` for `translateDocument` and `ocrDocument`, and a new definition `PageQuotaExceededErrorDetails` is added for `error.details` (following the same pattern as `TranslationRevisionErrorDetails` in `translation-revisions.v1`). The envelope used for OCR errors (top-level string `code`, `reason`, `can_fallback_to_ocr`) is also copied into the `note` for `translateDocument`.
6. **Endpoint Table Test.** In the `endpoint-client-names.test.mjs` test, the original test used `deepEqual` to compare the entire `library-documents.v1` table. This is changed to compare only the first 17 entries (the first 17 entries in Phase 0 have not changed in order or content, and the new 3 entries are appended after them).  For Phase 1a, the original test scanned all contracts except for `library-documents`, which is changed to scan only the 7 contracts in Phase 1a, otherwise the test will fail due to name conflicts with contracts created in this phase and the other branch. A new test is created for the 6 entries in Phase 1b.

## Rust-Side Tests

- `backend/api/src/api_tests/translation_debug/items_contract.rs`: The three real responses for listing, single item, and replaying are used to verify the contract's types and key sets. The fields of `ListTranslationItemsQuery` are verified against the contract. The replay operation does not include an `input`.
- A new test `library_documents_contract.rs`: OCR (single task, `sibling_job_ids` does not appear), translation replaying OCR (split into two tasks, `sibling_job_ids` appears, key sets are all attributes), document task list (`DocumentJobListView`, entry `JobListItemView`); the request side includes `ListDocumentJobsQuery` and the top-level fields of `CreateJobInput` (the five sections are covered by the consistency test mentioned above and the `request.rs`'s `contract_tests` in `retainpdf-core`).
- A new test `jobs_creation/page_quota.rs`: The actual quota limit error is converted to an HTTP response, and the keys and `error.details` are verified against `PageQuotaExceededErrorDetails`.

## For Later

- If the `job-actions` (resume, retry-stage) in the other branch also return a submission view, and it uses types like `RetryStageSubmissionView`, then it should be copied and a consistency test should be added.
- After the frontend generator is merged, `frontend/packages/api/src/generated/` will have a new `translation-revisions.ts` file, and `library-documents.ts` will have 3 new functions, which need to be regenerated.
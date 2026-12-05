> English translation of [docs/ops/planning/api-client-codegen/20261028-第2期前端收拾.md](../../../../../../docs/ops/planning/api-client-codegen/20261028-第2期前端收拾.md). The Chinese original is authoritative.

# Issue 2: Frontend Refactoring (Part 2) and Settings API (Batch 2)

**Date:** 2026-10-28

**Scope:** Only changes within the `frontend/` directory.  Corresponds to section 6 of the [API Specification (Issue 1)](20261022-Phase%201%20API%20List.md) and the remaining manual requests from Issue 1.

## 1. What was done in this issue (branch `refactor/api-client-phase2`)

| Item from Section 6 | Current State |
|---|---|
| `GET /collections` (generation layer exists, but manual implementation still present) | Now uses `@/platform/api/listCollections` (a generated function). |
| Same as above: `GET /documents/:document_id`, `GET /jobs/:job_id/data/revisions` (reading package) | The reading package no longer constructs the URL manually.  The `ReaderSessionDataPort` now includes two optional methods: `fetchDocument` and `fetchRevisionGroups`. The web host uses `fetchDocument` and `fetchJobData` (generated functions, `getDocument` and `getJobDataset`) to implement this. If the host doesn't provide these, they are considered unavailable. |
| File addresses are constructed in multiple places (original PDF, `translated.pdf`, `side-by-side.pdf`, `ocr.md`) | Now located within `@retainpdf/domain/job` as `documentSourcePdfPath` and `jobOutputFilePath`.  Returns a path starting with `/api/v1`. The calling code still uses its own `resolveResourceUrl` to append the server prefix.  The `tests/jobs/file-paths.test.mjs` test suite checks for this and will fail if manual construction is attempted. |
| Duplicate implementation: `fetchJobMarkdown` / `fetchJobMarkdownDocument` | The latter is unused and has been removed. |
| Duplicate implementation: `buildApiUrl` in the web code and the same function in `packages/api` | The web implementation, which is only called by the upload endpoint, has been replaced with the `packages/api` implementation. The web implementation has been removed. |
| Duplicate implementation: Two versions of the upload endpoint | Both now use `packages/api/buildUploadsEndpoint`. |
| Not using `apiFetch`: `/collections` and `agent-workspace` in the terminal scope, `ai/board` in the canvas, and `/health` in the ingest process | Now all use `apiFetch` (which includes the login cookie for multi-user mode and handles 401 errors consistently).  The `agent-workspace` and canvas list contracts were not yet defined and were implemented by borrowing the `request()` function from the generation layer in `packages/api` (`materializeCollectionWorkspace` and `listJobBoard`).  Manual requests were avoided.  Canvas files are binary exports and only provide the URL (`jobBoardFileUrl`) using `fetchProtected`. |
| 6 unused functions were encapsulated | Removed: `deleteCredential`, `uploadFont` (including `uploadFontFile`), `fetchJobDataCatalog`, `fetchJobUsage`, `fetchQualityItems`, and `fetchJobImageBlob`.  The latter three have corresponding generated functions (`listJobDatasets`, `getJobUsage`, and `listQualityItems`) and should be used directly.  Credential deletion and other settings-related features will be implemented in the second batch and generated later. Font uploads will be deferred to Issue 3. |

The "gear" mechanism for manually issuing requests within `packages/api` (used by `tests/contracts/api-client-codegen.test.mjs`) was reduced from 36 to 34.

The following were not modified:

- The `jobOutputFileUrl` in `artifact-resources.ts` (for book details) is extracted from the translated link provided by the backend (`/jobs/{id}`) and the filename is appended. The domain and prefix follow the backend and are not constructed from scratch, and this behavior is preserved.
- The legacy flat adapter for reading packages (hosts that don't inject `sessionData`) cannot retrieve books by book number or revision markers.  The web code always injects `sessionData`.  Only test stubs use the flat adapter, and the corresponding tests have been updated to inject `sessionData`.

## 2. Settings API (Batch 2): Backend, please provide contracts and `client_name` in this order.

The frontend generates and replaces batches as they are received.

1.  6 glossary terms (requires the most manual work).
2.  4 credentials (`DELETE /credentials/:credential_ref`. The frontend currently has no callers for this, but the contract should still be provided).
3.  4 service providers + `GET /fonts` (`fonts/upload` is for uploading, which will be deferred to Issue 3).
4.  4 synchronization features.
5.  4 backup features, placed after the backend's "restore marker for restoring backups" to avoid immediate changes and reverts.
6.  2 AI runtime configurations (AI features are on hold).

The frontend does not currently call `reports/translation-qa` or `reports/layout-fit`, so no contracts are needed for these.
> English translation of [docs/ops/planning/api-client-codegen/20261022-第1期接口清单.md](../../../../../../docs/ops/planning/api-client-codegen/20261022-第1期接口清单.md). The Chinese original is authoritative.

# Phase 1: Frontend interfaces missing `client_name` in contracts

Phase 0 replaced 17 library interfaces with generated functions (`frontend/packages/api/src/generated/library-documents.ts`).
This list represents the inputs for Phase 1: Each frontend interface is compared against the contract endpoint table and `backend/api/docs/routes.txt` to determine if it:
1. "Exists in the contract, just needs a `client_name`"
2. "Does not exist in the contract"
The interfaces are then prioritized and passed to the backend for contract completion.

Scope: `frontend/packages/{api,reader,domain}/src`, `frontend/web/src`, `frontend/desktop/src` (as of 2026-10-22, commit `b9508d3e`).

## 1. Total Count

*   The frontend encapsulates 111 interfaces (excluding the 17 generated in Phase 0), of which 5 have wrappers but no callers (see section 6).
*   All interfaces can be found in `routes.txt` and do not use old addresses.
*   30 interfaces exist in the contract but are missing the `client_name`; 81 interfaces do not exist in the contract.

| Category | Count | Action |
|---|---|---|
| Contract exists: Tasks, Reading data, Usage | 16 | **1a**: Backend adds only the `client_name` |
| Contract exists: AI Conversations, Document Operations | 13 | Postponed to the AI batch |
| Contract exists: Progress stream (SSE) | 1 | Phase 3 |
| No contract: Task operations, Reports, Translation entries, Book translation / OCR / Task lists | 16 | **1b**: Backend creates endpoints and types |
| No contract: Settings (Glossaries, Credentials, Sync, Backup, Provider, Font, AI runtime configuration) | 25 | Batch 2 |
| No contract: AI related (Collection workspace, Canvas) | 2 | AI batch |
| No contract: Files, Upload, SSE, WebSocket, `/health` | 13 | Phase 3 |
| No contract: Multi-user (Admin panel, Login, Account) | 25 | Frozen, not implemented |

## 2. 1a: Contract exists, only add `client_name`

Method names follow the verbs from Phase 0: `list` / `get` / `create` / `patch` / `delete`. The operation itself is the verb.

| Method | Path | Contract | `client_name` | Current handwritten function |
|---|---|---|---|---|
| GET | `/api/v1/jobs` | job-status | `listJobs` | `jobs.ts:fetchJobList`, `fetchJobsByIds` |
| POST | `/api/v1/jobs` | create-job | `createJob` | `jobs-submit.ts:submitJobRequest` |
| GET | `/api/v1/jobs/:job_id` | job-status | `getJob` | `jobs.ts:fetchJobPayload` |
| DELETE | `/api/v1/jobs/:job_id` | library-books | `deleteJob` | `jobs-actions.ts:deleteJob` |
| GET | `/api/v1/jobs/:job_id/data` | job-data | `listJobDatasets` | `job-data.ts:fetchJobDataCatalog` |
| GET | `/api/v1/jobs/:job_id/data/:dataset` | job-data | `getJobDataset` | `job-data.ts:fetchJobData` |
| GET | `/api/v1/jobs/:job_id/files` | reader-data | `listJobFiles` | `jobs-artifacts.ts:fetchJobFiles` |
| GET | `/api/v1/jobs/:job_id/progress/events` | job-events | `listJobEvents` | `jobs-events.ts:fetchJobEvents` |
| GET | `/api/v1/jobs/:job_id/progress/layout` | reader-data | `getLiveLayout` | `live-translation.ts:fetchLiveTranslationLayout` |
| GET | `/api/v1/jobs/:job_id/progress/pages/:page` | reader-data | `getLivePage` | `live-translation.ts:fetchLiveTranslationPage` |
| GET | `/api/v1/jobs/:job_id/reader/markdown` | reader-data | `getReaderMarkdown` | `jobs-artifacts.ts:fetchJobMarkdown` |
| GET | `/api/v1/jobs/:job_id/reader/metadata` | reader-data | `getReaderMetadata` | `reader.ts:fetchReaderMetadata` |
| GET | `/api/v1/jobs/:job_id/reader/regions` | reader-data | `getReaderRegions` | `reader.ts:fetchReaderRegions` |
| GET | `/api/v1/usage` | token-usage | `getUsageSummary` | `usage.ts:fetchUsageSummary` |
| GET | `/api/v1/documents/:document_id/usage` | token-usage | `getDocumentUsage` | `usage.ts:fetchDocumentUsage` |
| GET | `/api/v1/jobs/:job_id/reports/usage` | token-usage | `getJobUsage` | `usage.ts:fetchJobUsage` |

For the backend's convenience:

*   `GET /api/v1/jobs` is registered in both `job-status` and `library-books`, with the same `query` and `output`. The generator should not allow `client_name` conflicts. Add the `client_name` to the `job-status` entry; the backend should decide whether to keep or remove the `library-books` entry.
*   The `ts_consumer` for the two `job-status` entries still points to `apps/web/src/js/job/types.ts`, which is no longer a valid directory.
*   The page number in `progress/pages/:page` starts from 0; this should be noted in the contract.

## 3. 1b: No contract, create endpoints and types

The 13 task-related interfaces should be placed in the corresponding contract (create new files like `jobs-actions`, `job-reports`, etc. - determined by the backend); the 3 book-related interfaces should be placed in `library-documents.v1`.

| Method | Path | `client_name` | Current handwritten function | Notes |
|---|---|---|---|---|
| GET | `/api/v1/jobs/:job_id/actions` | `listJobActions` | `jobs-actions.ts:fetchJobStageActions` |  |
| POST | `/api/v1/jobs/:job_id/actions/cancel` | `cancelJob` | `jobs-actions.ts:cancelJob` (`cancelOcrJob` is an alias) |  |
| POST | `/api/v1/jobs/:job_id/actions/resolve-ocr-ambiguity` | `resolveOcrAmbiguity` | `jobs-actions.ts:resolveOcrAmbiguity` |  |
| GET | `/api/v1/jobs/:job_id/actions/resume` | `getResumePlan` | `jobs-actions.ts:fetchResumePlan` |  |
| POST | `/api/v1/jobs/:job_id/actions/resume` | `resumeJob` | `jobs-actions.ts:resumeJob` |  |
| POST | `/api/v1/jobs/:job_id/actions/retry-stage` | `retryJobStage` | `jobs-actions.ts:retryJobStage` |  |
| GET | `/api/v1/jobs/:job_id/reports/failure` | `getFailureReport` | `jobs-actions.ts:fetchJobDiagnostics` |  |
| GET | `/api/v1/jobs/:job_id/reports/quality` | `getQualityReport` | `quality.ts:fetchQualitySummary` |  |
| GET | `/api/v1/jobs/:job_id/reports/quality/items` | `listQualityItems` | `quality.ts:fetchQualityItems` | Encapsulated, no callers |
| GET | `/api/v1/jobs/:job_id/reports/translation` | `getTranslationReport` | `translation-debug.ts:fetchTranslationDiagnostics` |  |
| GET | `/api/v1/jobs/:job_id/translations` | `listTranslationItems` | `translation-debug.ts:fetchTranslationItems` |  |
| GET | `/api/v1/jobs/:job_id/translations/:item_id` | `getTranslationItem` | `translation-debug.ts:fetchTranslationItem` | PATCH for the same path already exists in `translation-revisions` |
| POST | `/api/v1/jobs/:job_id/translations/:item_id/replay` | `replayTranslationItem` | `translation-debug.ts:replayTranslationItem` | No request body |
| GET | `/api/v1/documents/:document_id/jobs` | `listDocumentJobs` | `documents.ts:fetchDocumentJobs` |  |
| POST | `/api/v1/documents/:document_id/translate` | `translateDocument` | `documents.ts:translateDocument` | 402: Page limit error |
| POST | `/api/v1/documents/:document_id/ocr` | `ocrDocument` | `documents.ts:ocrDocument` | 402: Page limit error |

## 4. Batch 2: Settings

Complete 1a and 1b first. Verify whether the `ai/runtime-config` uses the Python AI service and whether it includes an envelope when creating it.

| Domain | Interface |
|---|---|
| Glossaries (6) | `GET/POST /glossaries`, `GET/PUT/DELETE /glossaries/:glossary_id`, `POST /glossaries/parse-csv` |
| Credentials (4) | `GET/POST /credentials`, `PUT/DELETE /credentials/:credential_ref` |
| Sync (4) | `GET/PUT /sync`, `POST /sync/run`, `POST /sync/test` |
| Backup (4) | `GET/POST /backups`, `DELETE /backups/:backup_id`, `POST /backups/:backup_id/restore` |
| Provider (4) | `POST /providers/{mineru,paddle,deepseek}/validate-token`, `POST /providers/deepseek/balance` |
| Font (1) | `GET /fonts` |
| AI Runtime Configuration (2) | `GET/PUT /ai/runtime-config` |

## 5. Interfaces not included in the generator

*   **Phase 3:** File export (`documents/:document_id/files/:name`, `files/pages/:page`, `jobs/:job_id/files/{output,internal}/*name`, `files/pages/:page`, `ai/operations/:operation_id/candidate.pdf`, `glossaries/:glossary_id/export.csv`, `jobs/:job_id/ai/board/:name`), upload (`uploads`, `fonts/upload`), `ai/ask`, and `progress/stream` (SSE), `ai/terminal` (WebSocket), and `/health`.
*   **AI Batch:** `ai/conversations*`, `ai/operations*` (13 existing in the contract), `collections/:collection_id/agent-workspace`, `jobs/:job_id/ai/board`.
*   **Frozen:** `admin/*` (19), `auth/*` (5), `account/pages` (1).

## 6. Interfaces the frontend needs to address (Phase 2, backend not involved)

*   Interfaces that exist in the generator but are still implemented manually: `GET /collections` (`web/features/reader/domain/terminal-scope.ts`), `GET /documents/:document_id` (`packages/reader/src/hooks/reader-session/session-assets.ts`), `GET /jobs/:job_id/data/revisions` (`packages/reader/src/hooks/use-reader-revised-blocks.ts`).
*   Duplicate URL construction in multiple locations: Original PDF (5 locations), `translated.pdf` (3 locations), `side-by-side.pdf` (2 locations), `ocr.md` (2 locations). Create a single function for constructing these URLs.
*   Redundant implementations: `fetchJobMarkdown` and `fetchJobMarkdownDocument`; the `platform/config/runtime.ts:buildApiUrl` in web and the function with the same name in `packages/api`; duplicated upload URL.
*   Calls that don't use `apiFetch` (no login cookie, 401 is not handled consistently): Terminal scope `/collections`, `agent-workspace`, canvas `ai/board`, ingest `/health`.
*   Encapsulated but unused: `deleteCredential`, `uploadFont`, `fetchJobDataCatalog`, `fetchJobUsage`, `fetchQualityItems`, `fetchJobImageBlob`. Delete these when replacing with generated functions, or keep them if they are needed.
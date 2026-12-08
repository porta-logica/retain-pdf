> English translation of [docs/api/README.md](../../../../docs/api/README.md). The Chinese original is authoritative.

# RetainPDF API Wiki

This documentation is intended for frontend developers, desktop applications, and third-party integrations, and describes the stable HTTP API contracts exposed by the RetainPDF backend.

**This is the only official API documentation** (effective November 24, 2026; see [API documentation at `docs/api`](../ops/planning/api-reorg/20261124-use-docs-api-as-source-of-truth-for-interface-documentation.md)):
Any changes to API behavior should be reflected in the corresponding section here. The `docs/core/api/` directory contains only internal design documentation (architecture, implementation details, configuration, storage); see [Internal design of the backend API](../core/api/README.md). The `backend/api/API_SPEC.md` and `backend/api/docs/api-spec/` directories are no longer maintained.
JSON schema definitions for individual fields are defined in the [`contracts/`](../../contracts/README.md) directory.

## Basic Information

- Base URL: `/api/v1`
- Health Check: `GET /health`
- Most API endpoints require an `X-API-Key` header. The following endpoints are exempt (see [Authentication and Errors](00-Conventions/02-Authentication%20and%20Errors.md#认证)):
  - `GET /health`, `GET /ready` (also available on a second port);
  - Authentication: `GET /api/v1/auth/session`, `POST /api/v1/auth/login`, `POST /api/v1/auth/register`;
  - The three internal endpoints for the model executor: `/api/v1/internal/model/jobs/{job_id}/requests…` These endpoints require a capability token ( `Authorization: Bearer …`) instead of an API key.
  - The first five endpoints listed above are marked as `public` in the API registration table ([Login and Health Check](00-API%20Index/01-Login%20and%20Health%20Checks.md)). The "who can use" section of the registration table refers only to whether website accounts in multi-user mode can access the endpoint, not whether an API key is required.
- Except for file download endpoints, all endpoints return a JSON wrapper object by default.

## Quick Navigation

- [API Directory](00-API%20Index.md): A comprehensive list of all endpoints, with a table of contents, statistics, and groupings. Each group is documented in a separate file within the `00-接口目录/` directory (method, address, permissions, responsible party, users, description, old address), and is automatically generated from the backend API registration table.
- [Response Format](00-Conventions/01-Response%20Format.md)
- [Authentication and Errors](00-Conventions/02-Authentication%20and%20Errors.md)
- [Pagination](00-Conventions/03-Pagination.md): All list endpoints return `limit` and `has_more`. Returning an invalid `limit` value will result in a 400 error.
- [Rate Limits](00-Conventions/04-Limits.md): Request body size, upload size, maximum `limit` for each list endpoint, timeouts, and corresponding environment variables.
- [Health Checks, Ports, and CORS](00-Conventions/05-Health%20Checks%20and%20CORS.md): `/health`, `/ready`, second port, CORS for single-machine mode, and `Host` validation.
- [Idempotency](00-Conventions/06-Idempotency.md): The `Idempotency-Key` request header is used for creating tasks, resuming tasks, and retries. Duplicate requests for resuming or retrying will return a 409 `derived_job_active` error.
- [Create Task](01-Jobs/01-Create%20a%20Job.md): Upload, complete request, limits, timeout, credentials, reusing OCR results, return values.
- [Query Task Details](01-Jobs/02-Get%20Job%20Details.md)
- [Task List](01-Jobs/03-Job%20List.md)
- [Task API Classification](01-Jobs/04-Job%20Endpoint%20Categories.md): New addresses for the 8 categories of endpoints under `/jobs/{job_id}`, along with a table mapping old addresses.
- [Delete Task](01-Jobs/05-Delete%20a%20Job.md): `DELETE /jobs/{job_id}`: Deletes a task and its associated OCR sub-tasks.
- [Generic Data Retrieval](01-Jobs/06-Generic%20Data%20Retrieval.md): `/jobs/{job_id}/data/{dataset}`: Reads existing data within a task (contract `job-data.v1`).
- [Progress Events Overview](02-Progress%20Events/01-Event%20Overview.md)
- [display_stage and lane](02-Progress%20Events/02-display-stage%20and%20lane.md)
- [Editorial Events (Translation Agent)](02-Progress%20Events/03-Editorial%20Events.md)
- [Real-time Translation](02-Progress%20Events/04-Live%20Translation.md): `progress/layout`, `progress/pages/{page}`, `progress/stream`.
- [OCR Provider List](03-OCR/01-Provider%20List.md)
- [OCR-only Tasks](03-OCR/02-OCR-Only%20Jobs.md)
- [local_command Plugin](03-OCR/04-Local%20Command%20Plugin.md)
- [remote_command Plugin](03-OCR/05-Remote%20Command%20Plugin.md)
- [GLM-OCR (Zhipu)](03-OCR/06-GLM-OCR.md)
- [Translation Parameters](04-Translation/01-Translation%20Parameters.md)
- [Translation Concurrency and Batching](04-Translation/02-Concurrency%20and%20Batching.md)
- [Glossaries](04-Translation/03-Glossaries.md): Contract `glossaries.v1` (list, create, read, save entire glossary, delete, export, and parse CSV).
- [Contextual Terminology Memory Mode](04-Translation/04-Contextual%20Glossary%20Memory%20Mode.md)
- [translate.stage.v1](04-Translation/05-translate-stage-spec.md)
- [Translation Workflow](04-Translation/06-Translation%20Workflow.md)
- [Translation Events](04-Translation/07-Translation%20Events.md)
- [Stage Actions Overview](06-Stage%20Operations/01-stage-actions.md): Contract `job-actions.v1` (available actions, resume, cancel, retry, OCR ambiguity resolution).
- [Retry Stage](06-Stage%20Operations/02-retry-stage.md)
- [Resume, Cancel, and OCR Ambiguity Resolution](06-Stage%20Operations/03-Resume,%20Cancel,%20and%20OCR%20Ambiguity.md)
- [Jobs submitted by AI: per-page quota, holding and approval](06-Stage%20Operations/04-AI%20Job%20Holds%20and%20Approval.md) (2026-12-02, `hold`, `POST …/actions/approve`)
- [Download Overview](07-Artifact%20Downloads/01-Download%20Overview.md)
- [Failure Structure](08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md): Contract `job-reports.v1` (failure reasons, quality health check card, checklist, translation diagnostics).
- [Translation Debug API](08-Debugging%20and%20Diagnostics/02-translation-debug.md)
- [Provider Error Codes](08-Debugging%20and%20Diagnostics/03-Provider%20Error%20Codes.md): `GET /providers/error-codes`, contract `provider-error-codes.v1` (error codes for each OCR and translation model, user-facing messages, our handling of errors, filterable by provider and error code).
- [Provider Verification](08-Debugging%20and%20Diagnostics/05-Provider%20Validation.md): Checks for MinerU, Paddle, translation endpoints, DeepSeek balance, list models, query models.
- [Translation Report](08-Debugging%20and%20Diagnostics/06-Translation%20Reports.md): Translation diagnostics, quality check, proofreading, pagination and scaling reports.
- [Operational Metrics](08-Debugging%20and%20Diagnostics/04-Operational%20Metrics.md): `GET /metrics` (requires a key, available only to administrators in multi-user mode). Prometheus metrics in text format, categorized by API request count, status code, request duration histograms, and task count. Instructions for integrating with Prometheus.
- [Multi-Device Synchronization](09-Sync/01-Multi-Device%20Sync.md): Contract `platform-settings.v1` (also includes font lists, database backups, and health checks).
- [Database Backup](10-Backups/01-Database%20Backups.md): Contract `platform-settings.v1`.
- [Model Usage](11-Usage/01-Model%20Usage.md): `GET /usage`, token usage for a book and a task, contract `token-usage.v1`.
- [Reader API](12-Reading/01-Reading%20API.md): `reader/regions`, `reader/metadata`, `reader/markdown`, links to details in the `artifacts` section, contract `reader-data.v1`.
- [Books and Documents](13-Library/01-Books%20and%20Documents.md): `/documents`, task list for a book, reading entry point, translated versions, contract `library-documents.v1`.
- [Collections, Tags, and Search](13-Library/02-Collections,%20Tags,%20and%20Search.md)
- [Metadata Suggestions](13-Library/03-Metadata%20Suggestions.md)
- [Fonts and Runtime Resources](13-Library/04-Fonts%20and%20Runtime%20Resources.md)
- [Book Folders](13-Library/05-Book%20Folders.md): `POST /book-folder/export`: Exports a book collection as Markdown for AI consumption (`<data directory>/books/`).
- [Reader Notes](13-Library/06-Reader-Notes.md): `/documents/{document_id}/notes`: list, create, edit and delete (to the recycle bin) notes per book; each note is pinned to a spot on a book page; contract `reader-notes.v1` (2026-11-29).
- [Credentials](14-Credentials/01-Credentials.md): `/credentials`, contract `credentials.v1`.
- [Multi-User Mode](15-Multi-User/01-Multi-User.md): Access permissions for website accounts, page limits, admin panel, platform settings (commercial version is deprecated, but the code remains).
- [AI Question Answering and PDF Operations](16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md): `/ai/agents` (list agents), `/ai/agents/{id}/acp` (ACP bridge via WebSocket), contract `ai-agents.v1`. Question and answer history: `/documents/{document_id}/ask-threads`, contract `ask-threads.v1`.
- [Main Conversation and Memory](16-AI/02-Main%20Conversation%20and%20Memory.md): `/ai/ask-conversations`: the global main conversation, side conversations, append-only messages (each carrying its book and structured sources), context for starting a new session; `/ai/memories`: memories; contract `ask-conversations.v1` (2026-11-26).
- [AI Control Tree](../../../../docs/api/16-AI/03-AI控制树.md): `/ai/control/{tools,list,read,write,invoke}`, tools shared by the three kinds of agent (reading books, memory, editing translations); requires the control session token issued by the ACP bridge; editing translations asks the user via the bridge by default (2026-11-29).
- [Details of Provider Key Verification](08-Debugging%20and%20Diagnostics/05-Provider%20Validation.md): Request body, possible `status` values for each provider; contract `provider-probes.v1`.
- Login status: `GET /auth/session`, contract `auth-session.v1`. Upload endpoint: `POST /uploads`, return values: contract `uploads.v1` (as of November 24, 2026).

## Current API Structure

### Tasks

Categorized by prefix with 8 categories. See [Task API Classification](01-Jobs/04-Job%20Endpoint%20Categories.md) for a complete mapping of old and new addresses:

- `POST /api/v1/jobs`, `GET /api/v1/jobs`, `GET /api/v1/jobs/{job_id}`, `DELETE /api/v1/jobs/{job_id}`
- Actions: `/api/v1/jobs/{job_id}/actions/…` (cancel, resume, retry stage)
- Progress: `/api/v1/jobs/{job_id}/progress/…` (events, real-time updates, side-by-side view)
- Files: `/api/v1/jobs/{job_id}/files/…`
- Reports: `/api/v1/jobs/{job_id}/reports/…`
- Reader: `/api/v1/jobs/{job_id}/reader/…`
- Translations: `/api/v1/jobs/{job_id}/translations/…`
- Data: `/api/v1/jobs/{job_id}/data/…`

### Documents and Versions

- `GET /api/v1/documents`
- `GET|PATCH|DELETE /api/v1/documents/{document_id}`
- `POST /api/v1/documents/{document_id}/ocr`
- `POST /api/v1/documents/{document_id}/translate`
- `GET /api/v1/documents/{document_id}/jobs`

### Security Credentials

- `POST|GET /api/v1/credentials`
- `GET|PUT|DELETE /api/v1/credentials/{credential_ref}`

New translation clients should submit `translation.credential_ref` instead of repeatedly sending the inline `translation.api_key`. The credentials endpoint only returns metadata, not the actual credentials.

### AI Question Answering and PDF Operation (Deprecated)

The RetainPDF AI (`/api/v1/ai/*`: question answering, chat, document operations, terminal, runtime configuration) was removed on November 3, 2026, and the corresponding database tables were removed on November 20, 2026 (v31). Studio no longer embeds RetainPDF or calls these endpoints starting November 6, 2026. The only remaining model calls within RetainPDF are for translation (including the translation agent) and the translation debugging endpoint: `POST /providers/translation/ask`.

### OCR

The `/ocr/jobs/…` alias has been removed as of October 18, 2026. OCR-only tasks and other task types use the same `/jobs` endpoint. See [OCR-only Tasks](03-OCR/02-OCR-Only%20Jobs.md) for details:

- `POST /api/v1/uploads` (upload PDF to get `upload_id`)
- `POST /api/v1/jobs` (`workflow: "ocr"`, `source.upload_id`)
- `GET /api/v1/jobs/{job_id}`, `GET /api/v1/jobs/{job_id}/progress/events`, `POST /api/v1/jobs/{job_id}/actions/cancel`
- `GET /api/v1/jobs/{job_id}/files`, `GET /api/v1/jobs/{job_id}/files/internal/normalized-document.json`, `.../normalization-report.json`
- `GET /api/v1/providers/ocr`

### Events and Diagnostics

- `GET /api/v1/jobs/{job_id}/progress/events`
- `GET /api/v1/jobs/{job_id}/reports/failure`
- `GET /api/v1/jobs/{job_id}/reports/translation`
- `GET /api/v1/jobs/{job_id}/translations`
- `GET /api/v1/jobs/{job_id}/translations/{item_id}`
- `POST /api/v1/jobs/{job_id}/translations/{item_id}/replay`

### Stage Actions

- `GET /api/v1/jobs/{job_id}/actions`
- `GET /api/v1/jobs/{job_id}/actions/resume`
- `POST /api/v1/jobs/{job_id}/actions/resume`
- `POST /api/v1/jobs/{job_id}/actions/retry-stage`

### Download

- `GET /api/v1/jobs/{job_id}/files`
- `GET /api/v1/jobs/{job_id}/files/output/{name}`
- `GET /api/v1/jobs/{job_id}/files/pages/{page}.jpg`
- `GET /api/v1/jobs/{job_id}/files/internal/{name}` (only for administrators in multi-user mode)
- `GET /api/v1/jobs/{job_id}/reader/markdown`
- `GET /api/v1/documents/{document_id}/files`
- `GET /api/v1/documents/{document_id}/files/{name}` (original `source.pdf`, cover image, thumbnail)

Old addresses (`/pdf`, `/download`, `/markdown`, `/cover`, `/artifacts`, etc.) were removed on October 18, 2026. See [Download Overview](07-Artifact%20Downloads/01-Download%20Overview.md) for a mapping.

## Frontend Reading Principles

- Prioritize `display_stage` for the main status; do not guess the stage based on `message` or `stage_detail`.
- Prioritize `substage` for sub-stages.
- Only read events or snapshots with `lane=main` for the main progress.
- Use `lane=background` only for background processing, pre-heating, and caching.
- `message` and `stage_detail` are for human-readable text and should not be used for business logic.
- Use the URLs returned by the API for displaying files and images; do not directly construct local file paths.
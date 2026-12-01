> English translation of [docs/api/README.md](../../../../../docs/api/README.md). The Chinese original is authoritative.

# RetainPDF API Wiki

This documentation is intended for frontend developers, desktop applications, and third-party integrations, and describes the stable HTTP API contracts exposed by the RetainPDF backend.

**This is the only official API documentation** (effective November 24, 2026; see [API documentation at `docs/api`](../ops/planning/api-reorg/20261124-接口文档以docs-api为准.md)):
Any changes to API behavior should be reflected in the corresponding section here. The `docs/core/api/` directory contains only internal design documentation (architecture, implementation details, configuration, storage); see [Internal design of the backend API](../core/api/README.md). The `backend/api/API_SPEC.md` and `backend/api/docs/api-spec/` directories are no longer maintained.
JSON schema definitions for individual fields are defined in the [`contracts/`](../../contracts/README.md) directory.

## Basic Information

- Base URL: `/api/v1`
- Health Check: `GET /health`
- Most API endpoints require an `X-API-Key` header. The following endpoints are exempt (see [Authentication and Errors](00-约定/02-认证与错误.md#认证)):
  - `GET /health`, `GET /ready` (also available on a second port);
  - Authentication: `GET /api/v1/auth/session`, `POST /api/v1/auth/login`, `POST /api/v1/auth/register`;
  - The three internal endpoints for the model executor: `/api/v1/internal/model/jobs/{job_id}/requests…` These endpoints require a capability token ( `Authorization: Bearer …`) instead of an API key.
  - The first five endpoints listed above are marked as `public` in the API registration table ([Login and Health Check](00-接口目录/01-登录和健康检查.md)). The "who can use" section of the registration table refers only to whether website accounts in multi-user mode can access the endpoint, not whether an API key is required.
- Except for file download endpoints, all endpoints return a JSON wrapper object by default.

## Quick Navigation

- [API Directory](00-接口目录.md): A comprehensive list of all endpoints, with a table of contents, statistics, and groupings. Each group is documented in a separate file within the `00-接口目录/` directory (method, address, permissions, responsible party, users, description, old address), and is automatically generated from the backend API registration table.
- [Response Format](00-约定/01-响应格式.md)
- [Authentication and Errors](00-约定/02-认证与错误.md)
- [Pagination](00-约定/03-分页.md): All list endpoints return `limit` and `has_more`. Returning an invalid `limit` value will result in a 400 error.
- [Rate Limits](00-约定/04-限制.md): Request body size, upload size, maximum `limit` for each list endpoint, timeouts, and corresponding environment variables.
- [Health Checks, Ports, and CORS](00-约定/05-健康检查与跨域.md): `/health`, `/ready`, second port, CORS for single-machine mode, and `Host` validation.
- [Idempotency](00-约定/06-防重复提交.md): The `Idempotency-Key` request header is used for creating tasks, resuming tasks, and retries. Duplicate requests for resuming or retrying will return a 409 `derived_job_active` error.
- [Create Task](01-任务/01-创建任务.md): Upload, complete request, limits, timeout, credentials, reusing OCR results, return values.
- [Query Task Details](01-任务/02-查询任务详情.md)
- [Task List](01-任务/03-任务列表.md)
- [Task API Classification](01-任务/04-任务接口分类.md): New addresses for the 8 categories of endpoints under `/jobs/{job_id}`, along with a table mapping old addresses.
- [Delete Task](01-任务/05-删除任务.md): `DELETE /jobs/{job_id}`: Deletes a task and its associated OCR sub-tasks.
- [Generic Data Retrieval](01-任务/06-通用取数.md): `/jobs/{job_id}/data/{dataset}`: Reads existing data within a task (contract `job-data.v1`).
- [Progress Events Overview](02-进度事件/01-事件总览.md)
- [display_stage and lane](02-进度事件/02-display-stage与lane.md)
- [Editorial Events (Translation Agent)](02-进度事件/03-编辑部事件.md)
- [Real-time Translation](02-进度事件/04-实时译文.md): `progress/layout`, `progress/pages/{page}`, `progress/stream`.
- [OCR Provider List](03-OCR/01-provider列表.md)
- [OCR-only Tasks](03-OCR/02-OCR-only任务.md)
- [local_command Plugin](03-OCR/04-local-command插件.md)
- [remote_command Plugin](03-OCR/05-remote-command插件.md)
- [GLM-OCR (Zhipu)](03-OCR/06-GLM-OCR.md)
- [Translation Parameters](04-翻译/01-翻译参数.md)
- [Translation Concurrency and Batching](04-翻译/02-并发与批次.md)
- [Glossaries](04-翻译/03-术语表.md): Contract `glossaries.v1` (list, create, read, save entire glossary, delete, export, and parse CSV).
- [Contextual Terminology Memory Mode](04-翻译/04-上下文术语记忆模式.md)
- [translate.stage.v1](04-翻译/05-translate-stage-spec.md)
- [Translation Workflow](04-翻译/06-翻译工作流.md)
- [Translation Events](04-翻译/07-翻译事件.md)
- [Stage Actions Overview](06-阶段操作/01-stage-actions.md): Contract `job-actions.v1` (available actions, resume, cancel, retry, OCR ambiguity resolution).
- [Retry Stage](06-阶段操作/02-retry-stage.md)
- [Resume, Cancel, and OCR Ambiguity Resolution](06-阶段操作/03-续跑取消与OCR歧义.md)
- [Download Overview](07-产物下载/01-下载总览.md)
- [Failure Structure](08-调试诊断/01-失败结构.md): Contract `job-reports.v1` (failure reasons, quality health check card, checklist, translation diagnostics).
- [Translation Debug API](08-调试诊断/02-translation-debug.md)
- [Provider Error Codes](08-调试诊断/03-服务商错误码.md): `GET /providers/error-codes`, contract `provider-error-codes.v1` (error codes for each OCR and translation model, user-facing messages, our handling of errors, filterable by provider and error code).
- [Provider Verification](08-调试诊断/05-服务商校验.md): Checks for MinerU, Paddle, translation endpoints, DeepSeek balance, list models, query models.
- [Translation Report](08-调试诊断/06-翻译报告.md): Translation diagnostics, quality check, proofreading, pagination and scaling reports.
- [Operational Metrics](08-调试诊断/04-运维指标.md): `GET /metrics` (requires a key, available only to administrators in multi-user mode). Prometheus metrics in text format, categorized by API request count, status code, request duration histograms, and task count. Instructions for integrating with Prometheus.
- [Multi-Device Synchronization](09-同步/01-多设备同步.md): Contract `platform-settings.v1` (also includes font lists, database backups, and health checks).
- [Database Backup](10-备份/01-数据库备份.md): Contract `platform-settings.v1`.
- [Model Usage](11-用量/01-模型用量.md): `GET /usage`, token usage for a book and a task, contract `token-usage.v1`.
- [Reader API](12-阅读/01-阅读接口.md): `reader/regions`, `reader/metadata`, `reader/markdown`, links to details in the `artifacts` section, contract `reader-data.v1`.
- [Books and Documents](13-书库/01-书与文档.md): `/documents`, task list for a book, reading entry point, translated versions, contract `library-documents.v1`.
- [Collections, Tags, and Search](13-书库/02-合集标签与检索.md)
- [Metadata Suggestions](13-书库/03-元数据建议.md)
- [Fonts and Runtime Resources](13-书库/04-字体与运行资源.md)
- [Book Folders](13-书库/05-书文件夹.md): `POST /book-folder/export`: Exports a book collection as Markdown for AI consumption (`<data directory>/books/`).
- [Credentials](14-凭据/01-凭据.md): `/credentials`, contract `credentials.v1`.
- [Multi-User Mode](15-多用户/01-多用户.md): Access permissions for website accounts, page limits, admin panel, platform settings (commercial version is deprecated, but the code remains).
- [AI Question Answering and PDF Operations](16-AI/01-阅读页提问.md): `/ai/agents` (list agents), `/ai/agents/{id}/acp` (ACP bridge via WebSocket), contract `ai-agents.v1`. Question and answer history: `/documents/{document_id}/ask-threads`, contract `ask-threads.v1`.
- [Details of Provider Key Verification](08-调试诊断/05-服务商校验.md): Request body, possible `status` values for each provider; contract `provider-probes.v1`.
- Login status: `GET /auth/session`, contract `auth-session.v1`. Upload endpoint: `POST /uploads`, return values: contract `uploads.v1` (as of November 24, 2026).

## Current API Structure

### Tasks

Categorized by prefix with 8 categories. See [Task API Classification](01-任务/04-任务接口分类.md) for a complete mapping of old and new addresses:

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

The `/ocr/jobs/…` alias has been removed as of October 18, 2026. OCR-only tasks and other task types use the same `/jobs` endpoint. See [OCR-only Tasks](03-OCR/02-OCR-only任务.md) for details:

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

Old addresses (`/pdf`, `/download`, `/markdown`, `/cover`, `/artifacts`, etc.) were removed on October 18, 2026. See [Download Overview](07-产物下载/01-下载总览.md) for a mapping.

## Frontend Reading Principles

- Prioritize `display_stage` for the main status; do not guess the stage based on `message` or `stage_detail`.
- Prioritize `substage` for sub-stages.
- Only read events or snapshots with `lane=main` for the main progress.
- Use `lane=background` only for background processing, pre-heating, and caching.
- `message` and `stage_detail` are for human-readable text and should not be used for business logic.
- Use the URLs returned by the API for displaying files and images; do not directly construct local file paths.
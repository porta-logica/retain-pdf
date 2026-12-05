> English translation of [docs/api/00-约定/04-限制.md](../../../../../docs/api/00-约定/04-限制.md). The Chinese original is authoritative.

# Limitations

2026-11-24. Maintained by: rust_api. This document outlines size, quantity, and time limits for external APIs. For each entry, the configuration item (environment variable, or "constant" if not defined) and the code location are specified.

Values are based on the code; please update this table whenever the code is modified. Responses exceeding the size limit will return a `413` error (`error.code = "PAYLOAD_TOO_LARGE"`), exceeding the `limit` will return a `400` error, and envelope details can be found in [Response Format](01-Response%20Format.md#错误响应).

## Request Body Size

| Range | Limit | Configuration | Code Location | Description |
|---|---|---|---|---|
| Standard JSON Requests (unspecified endpoints) | 2 MB (2,097,152 bytes) | Constant (`axum DefaultBodyLimit` default value) | `backend/api/src/app/endpoints.rs` macro `endpoints!`:  Do not modify the default unless `[large_body]` or `[unlimited_body]` is specified. |  Exceeding this limit results in a `413` error: `request body is too large` (`backend/api/src/routes/common/extractors.rs`'s `safe_json_rejection`). This limit also applies to internal interfaces of the model executor. |
| JSON with Images: `POST /providers/translation/ask` | 24 MiB | Constant `LARGE_BODY_LIMIT_BYTES` | `backend/api/src/app/endpoints.rs` (`large_body`) |  Applies to endpoints marked with `[large_body]` in the endpoint registry.  Requests can include up to 4 images, each with a base64 encoded size of up to 4 MiB.  Text input is limited to 100,000 characters (`backend/packages/retainpdf-providers/src/provider_probe/ask.rs`'s `ASK_MAX_*`). |
| JSON request body for access control reads | 16 MiB | Constant `ACCESS_JSON_BODY_LIMIT` | `backend/api/src/auth.rs`'s `enforce_access` | **Only applies to website accounts in multi-user mode:**  The JSON request body is read to verify that the IDs belong to the user.  Exceeding this limit results in a `413` error. This step is skipped for single-user mode and API Key calls. |
| PDF Upload: `POST /uploads` | 512 MiB | `RUST_API_UPLOAD_MAX_BYTES` (bytes, specify only the number; use the default or `0` if not specified) | Default value `DEFAULT_UPLOAD_MAX_BYTES` is in `backend/packages/retainpdf-core/src/config/upload.rs`. Endpoints marked with `[unlimited_body]` (`backend/api/src/app/router/ingestion.rs`). The upload process checks against this limit as data is received. | Page limit: `RUST_API_UPLOAD_MAX_PAGES` (default is unlimited). If the remaining disk space is below `RUST_API_MIN_FREE_DISK_MB` (default is 1024, `0` disables the check), a `503` error (`insufficient_storage`) is returned. |
| File size limit when using an OCR provider | MinerU: 600 pages, less than 200 MiB; PaddleOCR: 999 pages, no more than 100 MiB (chunked uploads are not subject to byte limits) | `RUST_API_MINERU_MAX_PAGES`, `RUST_API_MINERU_MAX_BYTES`, `RUST_API_PADDLE_MAX_PAGES`, `RUST_API_PADDLE_MAX_BYTES` | `limits` in the provider list `backend/config/ocr_providers.json`, read in `backend/packages/retainpdf-core/src/config/provider_config.rs`'s `upload_limits_from_definition`. | Checked when creating a task.  Providers without `limits` specified in the list have no limits. |

## Quantity

For each list, exceeding the `limit` (either `0` or greater than the limit) results in a `400` error.  No silent truncation occurs; see [Pagination](03-Pagination.md) for details.

| Endpoint | Default | Limit | Configuration | Code Location |
|---|---|---|---|---|
| `GET /jobs` | 20 | 500 | Constant `MAX_JOB_LIMIT` | `backend/packages/retainpdf-core/src/config/limits.rs`; validation in `backend/packages/retainpdf-jobs/src/presentation/listing.rs` |
| `GET /documents/{document_id}/jobs` | 20 | 500 | Constant `MAX_JOB_LIMIT` | Same as above; `backend/packages/retainpdf-jobs/src/query.rs` |
| `GET /documents` (library list) | 50 | 500 | Constant `MAX_DOCUMENT_LIMIT` | Default value in `backend/packages/retainpdf-library/src/views.rs`; validation in `backend/packages/retainpdf-library/src/documents.rs` |
| `GET /search` (full-text search) | 20 | 100 | Constant `MAX_SEARCH_LIMIT` | `backend/packages/retainpdf-library/src/search.rs` |
| `GET /documents/{document_id}/metadata-suggestions` | 20 | 100 | Constant `MAX_SUGGESTIONS` | `backend/packages/retainpdf-library/src/metadata_suggestions.rs` |
| `GET /jobs/{job_id}/translations` (translation entries) | 20 | 500 | Constant `MAX_LIST_LIMIT` | `backend/packages/retainpdf-jobs/src/translations/index.rs` |
| `GET /jobs/{job_id}/data/{dataset}` | 200 | 1000 | Constant `MAX_LIMIT` | `backend/packages/retainpdf-jobs/src/data/mod.rs` |
| `GET /jobs/{job_id}/progress/events` | 500 | 500 | Constant `MAX_JOB_EVENT_LIMIT` | `backend/packages/retainpdf-jobs/src/progress/event_feed/mod.rs` |
| `GET /jobs/{job_id}/progress/editorial` (editorial events) | 500 | 2000 | Constant `MAX_LIMIT` | `backend/packages/retainpdf-jobs/src/progress/editorial.rs` (exceeding this limit results in a `400` error since 2026-11-24; previously truncated to 1..=2000). |
| `POST /usage/prices` (bulk price lookup) | — | 100 items per request | Constant `MAX_PRICE_LOOKUP_ITEMS` | `backend/packages/retainpdf-jobs/src/reports/usage/estimate.rs`; exceeding this limit results in a `400` error. |
| Queued tasks (task creation, re-runs) | — | 1000 queued tasks | `RUST_API_MAX_QUEUED_JOBS` (`0` for unlimited) | `backend/packages/retainpdf-core/src/config/job_runner.rs`; exceeding this limit results in a `429` error (`queue_full`), see [Authentication and Errors](02-Authentication%20and%20Errors.md). |

Lists that are not paginated and returned entirely (collections, glossaries, OCR providers, backups, synchronization) are described in [Pagination](03-Pagination.md).

## Time

**JSON endpoints do not have a unified request timeout:**  `rust_api` does not have a global timeout middleware. The duration of a request depends on the specific processing function (see the table below).  For long-lived connections like streaming progress updates (SSE), the connection remains open until the server shuts down, at which point it is closed after `RUST_API_SHUTDOWN_GRACE_SECS` (default is 3 seconds, `0` disables this). Clients must set their own timeouts (e.g., 30 seconds for web applications).

| Action | Timeout | Configuration | Code Location | Behavior on Timeout |
|---|---|---|---|---|
| Provider key verification (MinerU, Paddle, translation APIs, DeepSeek balance, model list retrieval) | 20 seconds | `RUST_API_PROVIDER_PROBE_TIMEOUT_SECS` (uses old name `RUST_API_DEEPSEEK_PROBE_TIMEOUT_SECS` if not specified) | `backend/packages/retainpdf-core/src/config/provider.rs` |  Reports a timeout in the response. Shorter than the 30-second web client timeout to prevent premature client abandonment. |
| Model query: `POST /providers/translation/ask` | 180 seconds | Constant `ASK_TIMEOUT_SECS` | `backend/packages/retainpdf-providers/src/provider_probe/ask.rs` |  Returns an error: "Model did not respond after 180 seconds." |
| Preview, thumbnail (rendering a page) | 60 seconds | Constant `RENDER_TIMEOUT` | `backend/packages/retainpdf-files/src/derived_artifacts/preview.rs` |  Kills the rendering process and returns an error; no partial file is returned. |
| Deriving: side-by-side PDF | 120 seconds | Constant `BUILD_TIMEOUT` | `backend/packages/retainpdf-files/src/derived_artifacts/side_by_side.rs` |  Same as above. |
| Deriving: linearized PDF (qpdf) | 120 seconds | Constant | `backend/packages/retainpdf-files/src/derived_artifacts/pdf.rs` |  If the process fails, the original PDF is returned. |
| Deriving: Word document | 600 seconds | Constant `BUILD_TIMEOUT` | `backend/packages/retainpdf-files/src/derived_artifacts/word.rs` |  Kills the generation process and returns an error. |
| Model Executor (translation job process calls the model through an internal interface): queuing / connection / data received interval / entire process | 30 / 10 / 60 / 180 seconds | Constants (cannot be set in the task request: `Deadlines::default`) | `backend/packages/retainpdf-core/src/model_connection.rs`; used in `backend/packages/retainpdf-providers/src/model_executor/`. |  Reports `queue_timeout` and `read_idle_timeout` in the response; the job process decides whether to retry. |
| Failure diagnosis subprocess (`retainpdf-pipeline diagnose-failure`) | 60 seconds | `RUST_API_FAILURE_AI_DIAGNOSIS_TIMEOUT_SECS` | `backend/packages/retainpdf-core/src/config/job_runner.rs`; used in `backend/packages/retainpdf-runner/src/job_runner/process_runner/failure_ai_diagnosis.rs` | Does not affect the failure record. |
| Maximum runtime for a worker process (one stage) | 24 hours (`0` for unlimited); if the task request's `runtime.timeout_seconds` is greater, that value is used. | `RUST_API_WORKER_MAX_RUNTIME_SECS` | `backend/packages/retainpdf-core/src/config/job_runner.rs`; used in `backend/packages/retainpdf-runner/src/job_runner/worker_process.rs`'s `max_runtime_secs`. | Kills the worker and the stage fails. |
| MinerU, PaddleOCR requests / uploads / downloads | 120 / 300 / 300 seconds | `RUST_API_MINERU_REQUEST_TIMEOUT_SECS`, `RUST_API_MINERU_UPLOAD_TIMEOUT_SECS`, `RUST_API_MINERU_DOWNLOAD_TIMEOUT_SECS`; Paddle has the same names: `RUST_API_PADDLE_*` | `backend/packages/retainpdf-core/src/config/provider.rs` | OCR stage handles errors according to the provider. |
| Waiting for a database lock | 5000 milliseconds | `RUST_API_DB_BUSY_TIMEOUT_MS` | `backend/packages/retainpdf-core/src/config/db.rs` | Returns a `500` error (library is locked). |

See [Local Development](../../core/api/local-dev.md) for other environment variables (port, data directory, cleanup interval, etc.).
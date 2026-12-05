> English translation of [docs/api/01-任务/01-创建任务.md](../../../../../docs/api/01-任务/01-创建任务.md). The Chinese original is authoritative.

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "job_id": "20260327190500-ef3456",
    "status": "queued",
    "workflow": "book",
    "ocr_reused": false,
    "source_artifact_job_id": null,
    "stages": {
      "ocr": {"state": "pending", "progress": {"current": null, "total": null, "percent": null}},
      "translation": {"state": "pending", "progress": {"current": null, "total": null, "percent": null}},
      "render": {"state": "pending", "progress": {"current": null, "total": null, "percent": null}}
    },
    "links": {
      "self_path": "/api/v1/jobs/20260327190500-ef3456",
      "self_url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456",
      "artifacts_path": "/api/v1/jobs/20260327190500-ef3456/files",
      "events_path": "/api/v1/jobs/20260327190500-ef3456/progress/events",
      "cancel_path": "/api/v1/jobs/20260327190500-ef3456/actions/cancel"
    },
    "actions": {
      "open_job": {"enabled": true, "method": "GET", "path": "/api/v1/jobs/20260327190500-ef3456", "url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456"},
      "cancel": {"enabled": true, "method": "POST", "path": "/api/v1/jobs/20260327190500-ef3456/actions/cancel", "url": "…"},
      "download_pdf": {"enabled": false, "method": "GET", "path": "/api/v1/jobs/20260327190500-ef3456/files/output/translated.pdf", "url": "…"}
    }
  }
}
```

**Creating Tasks**

First, upload the PDF to obtain the `upload_id`, and then create the task. Starting from November 24, 2026, this document merges the content from `backend/api/docs/api-spec/jobs-submission.md` and sections 4 and 5 of `docs/core/api/index.md` regarding external usage (uploading, complete request, limits, timeouts, credentials, OCR reuse, return values). The implementation details regarding how uploads are queued and how memory is managed are described in [Runtime and Implementation Notes](../../core/api/runtime.md#upload-handling).

## Uploading

```http
POST /api/v1/uploads
Content-Type: multipart/form-data
```

- `file`: Required, must be a PDF. If this field is missing, you will receive a `400 missing multipart field: file` error. Providing two files will also result in a `400` error.
- `developer_mode`: Optional, setting it to `1` or `true` enables developer mode. Other fields are ignored.

Response (schema: `contracts/uploads.v1.schema.json`):

```json
{
  "upload_id": "20260327190000-ab12cd",
  "document_id": "<SHA256 hash of the document's bytes>",
  "filename": "paper.pdf",
  "bytes": 1234567,
  "page_count": 18,
  "uploaded_at": "2026-03-27T11:00:00Z"
}
```

Uploading creates a document: the `document_id` is the book's identifier, which the frontend can directly use to open the book's details.  If the file is not a PDF or cannot be parsed, you will receive a `400` error.  If the file exceeds `RUST_API_UPLOAD_MAX_BYTES` (which defaults to 512 MiB if not set or set to 0), you will receive a `413 PAYLOAD_TOO_LARGE` error (the server checks the size as it receives the data). If the number of pages exceeds `RUST_API_UPLOAD_MAX_PAGES` (0 means unlimited), you will receive a `400` error.  If parsing or fixing fails, or if there is a timeout, you will receive a `503` error.  If the remaining disk space is below the configured limit, you will receive a `503 insufficient_storage` error.  See [Limits](../00-Conventions/04-Limits.md) for a summary of limits.

## API Endpoint

```http
POST /api/v1/jobs
```

This endpoint is used to create `book`, `translate`, `render`, or OCR-only (`ocr`) tasks.

## Workflow

- `book`: OCR -> Normalize -> Translate -> Render.
- `translate`: OCR -> Normalize -> Translate, without rendering a PDF.
- `render`: Reuses existing artifacts and only re-renders.
- `ocr`: Performs only OCR and normalization, without translation or rendering. See [OCR-only Tasks](../03-OCR/02-OCR-Only%20Jobs.md).
  The original `POST /api/v1/ocr/jobs` endpoint was removed on October 18, 2026. To perform OCR, first use `POST /api/v1/uploads` to obtain the `upload_id`, and then call this endpoint with `workflow: "ocr"`.

## JSON Request Example

```json
{
  "workflow": "book",
  "source": {
    "upload_id": "upload-xxx"
  },
  "ocr": {
    "provider": "paddle",
    "paddle_token": "secret",
    "options": {
      "paddle_model": "PaddleOCR-VL-1.6"
    }
  },
  "translation": {
    "api_key": "secret",
    "base_url": "https://api.deepseek.com/v1",
    "model": "deepseek-flash",
    "workers": 100,
    "batch_size": 1
  },
  "render": {
    "render_mode": "auto",
    "source_cleanup_strategy": "pikepdf_text_strip"
  }
}
```

## Key Fields

- `source.upload_id`: Returned by the upload endpoint.
- `source.source_url`: A remote PDF URL.  Whether this is supported depends on the provider.
- `ocr.provider`:  Can be `mineru`, `paddle`, `local`, or a configured command provider.
- `ocr.options`: Provider-specific parameters. Non-secret configurations should be placed here. Only client-fillable options (those with `client_settable: true` in `GET /api/v1/providers/ocr`, or those not listed there) can be used.  Server-defined options (local OCR commands, `raw_provider`, and configurations containing `env`) will return a `400` error (`ocr.options.command is server-owned; …`, as of October 22, 2026). The same applies to the `/translate` and `/ocr` endpoints for books, as well as to retry overrides (`overrides.ocr.options`).  Existing tasks that contain these keys will have them removed during re-runs or stage retries without causing an error; their values will default to the server configuration.
- `translation`: Configuration for the translation model, concurrency, glossaries, and context.
- `render`: Rendering parameters.
- `runtime.job_id`: The task ID is assigned by the server and should not be provided (leave it blank or omit it). Providing a value will result in a `400` error (`runtime.job_id is set by the server; do not send it`). The same applies to `POST /api/v1/documents/{document_id}/translate` and `/ocr`.
- The two entry points on the book page, `POST /api/v1/documents/{document_id}/translate` and `/ocr`, are as strict as `POST /api/v1/jobs` (as of October 19, 2026).  Fields that conflict with the entry point will result in a `400` error, and the field name will be indicated in the error message. For example, the `workflow` field for `/ocr` can only be `ocr` or omitted; it cannot be `source.artifact_job_id` or `source.source_url`. The original PDF source is provided by the book's upload functionality.  If you make a mistake in the request, you will receive a `400` error. If the book is not found, you will receive a `404` error. If the OCR artifact you are trying to reuse is not available or cannot be used, you will receive a `404` or `409` error. Previously, this field could be used to specify an ID, but the data is stored in an overwrite manner. Providing an existing ID will overwrite the existing task, and providing `...` will trigger the output directory. The server provides a fallback: the task ID must be `[A-Za-z0-9_-]{1,128}` (a `400` error if invalid), and if a task with the same ID already exists in the database, a `409` error is returned.

## Complete Request Structure

Only grouped JSON is accepted (`workflow`, `source`, `ocr`, `translation`, `render`, `runtime`).  Old, flat fields (top-level `upload_id`, `model`, `api_key`, etc.) will result in a `400` error.  The complete list of fields is defined in the schema `contracts/create-job.v1.schema.json`.  See [Translation Parameters](../04-Translation/01-Translation%20Parameters.md) and [Rendering Parameters](../05-Rendering/01-Rendering%20Parameters.md) for the meaning of translation and rendering parameters.

```json
{
  "workflow": "book",
  "source": { "upload_id": "20260327190000-ab12cd", "source_url": "", "artifact_job_id": "" },
  "ocr": {
    "provider": "mineru",
    "credential_ref": "cred_ocr_0123456789abcdef",
    "model_version": "vlm",
    "is_ocr": false,
    "disable_formula": false,
    "disable_table": false,
    "language": "ch",
    "page_ranges": "",
    "data_id": "",
    "no_cache": false,
    "cache_tolerance": 900,
    "extra_formats": "",
    "poll_interval": 5,
    "poll_timeout": 1800,
    "options": {}
  },
  "translation": {
    "mode": "sci",
    "math_mode": "direct_typst",
    "model": "deepseek-flash",
    "base_url": "https://api.deepseek.com/v1",
    "credential_ref": "cred_0123456789abcdef",
    "glossary_id": "",
    "glossary_entries": [],
    "start_page": 0,
    "end_page": -1,
    "batch_size": 1,
    "workers": 0
  },
  "render": { "render_mode": "auto", "compile_workers": 0, "engine": "rpr_fit" },
  "runtime": { "timeout_seconds": 1800, "no_output_timeout_seconds": 0 }
}
```

- `ocr.provider` only determines which OCR provider to use; `workflow = "book"` is a fixed name defined in the protocol and does not represent a specific service provider.
- When `translation.page_ranges` is not empty, it is used (page numbers start from 1), taking precedence over the old `start_page` and `end_page` (which start from 0 and are inclusive).
- `ocr.mineru_token`, `translation.api_key` cannot look like URLs; `translation.base_url` must start with `http://` or `https://`.
- Invalid values for enumerations in rendering (`render_mode`, `font_unify_mode`, `source_cleanup_strategy`, `engine`) will result in a `400` error.  The same applies to `overrides.render.engine` when retrying.
- The page and size limits for each OCR provider only apply to the selected provider. See [Limits](../00-Conventions/04-Limits.md).

### Limits

As of October 24, 2026, values exceeding the following limits will result in a `400` error with the message `"<field> must be at most <limit>"` (the lower limits remain the same):

| Field | Limit |
|---|---|
| `translation.workers` | 256 |
| `translation.batch_size`, `translation.classify_batch_size` | 1000 |
| `render.compile_workers` | 64 |
| `render.pdf_compress_dpi` | 1200 |
| `runtime.timeout_seconds`, `runtime.no_output_timeout_seconds` | 604800 (one week; the field name in the error message is `timeout_seconds` and `no_output_timeout_seconds`) |

### Timeouts

`timeout_seconds` and `no_output_timeout_seconds` are two separate limits:

- `timeout_seconds` is the time after which the task is considered to have timed out (as of October 31, 2026; previously, it was the entire duration of a stage starting from the worker process). Progress is defined as the worker reporting new stages or progress (e.g., completing a page or batch), submitting checkpoints, or publishing artifacts. Simply changing the description or repeatedly reporting the same progress does not count. It must be a positive integer. The task will continue to run as long as there is progress. However, there is an absolute upper limit to prevent infinite loops: the server's `RUST_API_WORKER_MAX_RUNTIME_SECS` (default is 24 hours, 0 means unlimited). If `timeout_seconds` exceeds this value, `RUST_API_WORKER_MAX_RUNTIME_SECS` will be used.
- `no_output_timeout_seconds` is for detecting inactivity: The timer is reset each time a line of stdout is received. It is only triggered when the worker is completely silent. The default value is `0` (disabled) because the normal idle duration varies greatly for each stage (waiting for a provider response, OCR processing). A specific value should be configured based on the workflow.

All three conditions result in a `failed` status with a `return_code: -1`, and the failure code is `process_timeout`. Artifacts that have already been produced before the timeout are preserved.

## Credentials

- It is recommended to first create credentials using `POST /api/v1/credentials` (use `translation_api_key` for translation and `ocr_provider_token` for OCR), and then include the returned `credential_ref` in `translation.credential_ref` and `ocr.credential_ref`. See [Credentials](../14-Credentials/01-Credentials.md) for more information on the credentials endpoint.
- Inline `translation.api_key`, `ocr.mineru_token`, `ocr.paddle_token`, and configured provider `ocr.options.credential` / `token` / `api_key` are still supported as input: they are imported into managed credentials when the task is created and removed before being stored. Inline credentials and the corresponding `credential_ref` cannot be provided together.
- To use a remote OCR provider, both `ocr.credential_ref` and the inline token for the selected provider must be provided, and only one can be provided. If you are translating, `translation.base_url` and `translation.model` are required, and both `translation.credential_ref` and `translation.api_key` must be provided, and only one can be provided. Reusing OCR artifacts (see below) does not call the OCR provider, so the OCR token is not required; only the translation credentials are checked.
- If `credential_ref` does not exist, is of the wrong type, does not match the provider, or the credentials database is unavailable, a structured `CREDENTIAL_*` error will be returned, without the credential value.
- The backend will no longer automatically provide default OCR/model credentials.

In the response, the plaintext values are omitted: `request_payload.ocr.mineru_token`, `paddle_token`, and `translation.api_key` are always empty strings. `*_configured` (`mineru_token_configured`, `paddle_token_configured`, `api_key_configured`) indicates whether a credential has been configured. The `credential_ref` is an opaque identifier that can be returned as is. The `error`, `log_tail`, event `message` / `payload`, translation diagnostics, translated entries, and replayed content have been redacted since the introduction of the `rust_api`.

## Reusing OCR Artifacts: `source.artifact_job_id`

For `book` and `translate` tasks, you can use `source.artifact_job_id` to reference a task that has already completed OCR successfully. The backend will first verify that the referenced task has a reusable successful OCR stage, that the original document and normalized document, the layout data are available, that the provider is compatible, and that the OCR pages cover the translation range. If the verification is successful, the OCR sub-task will not be created, and the translation will proceed directly. If the book's range is not provided, the system cannot determine if it belongs to the same book. The book's `/translate` endpoint will also check the ownership. If the verification fails, you will not silently re-OCR the document. Instead, you will receive an error:

| `error.code` | HTTP | Meaning |
|---|---|---|
| `OCR_JOB_NOT_FOUND` | 404 | The specified job does not exist. |
| `OCR_JOB_NOT_SUCCEEDED` | 409 | The specified job has not completed successfully or does not have a reusable OCR stage. |
| `OCR_ARTIFACT_MISSING` | 409 | Required OCR artifacts are missing or expired. |
| `OCR_ARTIFACT_NOT_REUSABLE` | 409 | The artifact is not compatible (e.g., different ownership, layout, or provider). |
| `OCR_PAGE_COVERAGE_MISMATCH` | 409 | The OCR pages do not cover the requested translation range. |

```json
{
  "code": "OCR_PAGE_COVERAGE_MISMATCH",
  "message": "OCR pages do not cover the requested translation range",
  "reason": "page_coverage_mismatch",
  "can_fallback_to_ocr": true,
  "error": {
    "code": "OCR_PAGE_COVERAGE_MISMATCH",
    "http_status": 409,
    "details": { "reason": "page_coverage_mismatch", "can_fallback_to_ocr": true }
  }
}
```

You can branch based on the `error.code`; the `reason` provides further details. `can_fallback_to_ocr=true` indicates that the frontend can provide a "Re-OCR" button, but it does not mean that the backend will automatically revert to OCR. If you want to re-OCR, you must remove the `source.artifact_job_id` and resubmit the request. The response does not include the artifact paths, provider requests, credentials, or signature URLs.

## Response

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "job_id": "20260327190500-ef3456",
    "status": "queued",
    "workflow": "book",
    "ocr_reused": false,
    "source_artifact_job_id": null,
    "stages": {
      "ocr": {"state": "pending", "progress": {"current": null, "total": null, "percent": null}},
      "translation": {"state": "pending", "progress": {"current": null, "total": null, "percent": null}},
      "render": {"state": "pending", "progress": {"current": null, "total": null, "percent": null}}
    },
    "links": {
      "self_path": "/api/v1/jobs/20260327190500-ef3456",
      "self_url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456",
      "artifacts_path": "/api/v1/jobs/20260327190500-ef3456/files",
      "events_path": "/api/v1/jobs/20260327190500-ef3456/progress/events",
      "cancel_path": "/api/v1/jobs/20260327190500-ef3456/actions/cancel"
    },
    "actions": {
      "open_job": {"enabled": true, "method": "GET", "path": "/api/v1/jobs/20260327190500-ef3456", "url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456"},
      "cancel": {"enabled": true, "method": "POST", "path": "/api/v1/jobs/20260327190500-ef3456/actions/cancel", "url": "…"},
      "download_pdf": {"enabled": false, "method": "GET", "path": "/api/v1/jobs/20260327190500-ef3456/files/output/translated.pdf", "url": "…"}
    }
  }
}
```

The `JobSubmissionView` (from `backend/packages/retainpdf-jobs/src/views/common.rs`) includes:

1. Create a main task and store the parsed request.
2. If `source.artifact_job_id` is not provided, create an OCR sub-task with the name `{job_id}-ocr`. This sub-task is responsible for interacting with the service provider and normalizing the data.
3. The main task receives the normalized documents, normalization reports, layout data, and the original output from the service provider from the OCR sub-task.
4. Proceed to translation and/or rendering.

When `source.artifact_job_id` is available, steps 2 and 3 are replaced with referencing the OCR output from the source task instead of creating a sub-task.

After the frontend receives the `job_id`, it should start polling:

- `GET /api/v1/jobs/{job_id}`
- `GET /api/v1/jobs/{job_id}/progress/events`

## Preventing Duplicate Submissions

`POST /jobs` (as well as the book's `POST /documents/{document_id}/translate` and `/ocr` endpoints) accepts an `Idempotency-Key` request header (starting November 24, 2026):
Each time a user clicks, a new key (UUID) is generated. Network retries will reuse the same key. If the same key is used for the same request a second time, no new task will be created. Instead, the original result from the first request will be returned with the response header `Idempotent-Replayed: true`. Without this header, the behavior remains unchanged. See [Preventing Duplicate Submissions](../00-Conventions/06-Idempotency.md) for more details.
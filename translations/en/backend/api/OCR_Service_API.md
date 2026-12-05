> English translation of [backend/api/OCR_Service_API.md](../../../../backend/api/OCR_Service_API.md). The Chinese original is authoritative.

# OCR-Only API Documentation

This document explains how to create, query, and retrieve results for OCR-only tasks ( `workflow: "ocr"`).

Notes:

- This is a dedicated documentation for OCR-only tasks. For the official API documentation, refer to [docs/api/](../../docs/api/README.md) (OCR-only tasks are described in [OCR-only Tasks](../../docs/api/03-OCR/02-OCR-Only%20Jobs.md)), and the main chain is described in [CURRENT_API_MAP](CURRENT_API_MAP.md).
- The currently selected provider is determined by the `provider` / `ocr.provider` in the request. The actual supported providers are subject to health checks and `OCR_PROVIDER_CONTRACT.md`.

Its goals are clearly defined:

- Only perform OCR parsing.
- Only standardize raw OCR data into `document.v1.json` / `document.v1.report.json` format.
- No translation.
- No Typst processing.
- No PDF rendering.

OCR-only tasks use the same `/jobs` API as other tasks, distinguished by `workflow: "ocr"`. There is no separate API endpoint for OCR-only tasks.
The original `/api/v1/ocr/jobs` endpoints have been **removed on 2026-10-18** (requests will return a 404).  The following table shows the mapping:

| Deprecated Old Endpoint | Current Replacement |
|---|---|
| `POST /api/v1/ocr/jobs` (multipart) | First `POST /api/v1/uploads`, then `POST /api/v1/jobs` (JSON, `workflow: "ocr"`, `source.upload_id`) |
| `GET /api/v1/ocr/jobs` | `GET /api/v1/jobs?workflow=ocr` |
| `GET /api/v1/ocr/jobs/{job_id}` | `GET /api/v1/jobs/{job_id}` |
| `GET /api/v1/ocr/jobs/{job_id}/events` | `GET /api/v1/jobs/{job_id}/progress/events` |
| `GET /api/v1/ocr/jobs/{job_id}/artifacts`, `/artifacts-manifest` | `GET /api/v1/jobs/{job_id}/files` |
| `GET /api/v1/ocr/jobs/{job_id}/normalized-document` | `GET /api/v1/jobs/{job_id}/files/internal/normalized-document.json` |
| `GET /api/v1/ocr/jobs/{job_id}/normalization-report` | `GET /api/v1/jobs/{job_id}/files/internal/normalization-report.json` |
| `POST /api/v1/ocr/jobs/{job_id}/cancel` | `POST /api/v1/jobs/{job_id}/actions/cancel` |

The `/jobs/{job_id}` endpoints are categorized in [Task API Classification](../../docs/api/01-Jobs/04-Job%20Endpoint%20Categories.md), and the complete list of endpoints is available in [API Directory](../../docs/api/00-API%20Index.md).

The following examples still use `mineru` as the default provider, but this is only an example and does not imply that MinerU is the default provider for OCR-only tasks.

The position of this OCR-only workflow within the entire system is as follows:

1. The OCR API is responsible for converting the raw results from the provider into the `document.v1` format.
2. The complete translation chain continues with the upstream `normalize -> translate -> render` process.
3. The OCR API is not a testing script or a translation/rendering entry point; it is the first part of the normalization process in the official production pipeline.

The current `document.v1` is provided to the downstream system with the following fields:

- `geometry`
- `content`
- `layout_role`
- `semantic_role`
- `structure_role`
- `policy`
- `provenance`

The `type/sub_type/bbox/text/lines/segments` fields are compatible but should not be considered the primary semantic entry point for downstream systems.

Internal Implementation Details:

- Routing is registered in the `app/router/jobs/` interface registry. The `/jobs` handler is shared between OCR-only and other tasks (`routes/jobs/*`).
- `routes/jobs/lifecycle.rs` handles task creation and querying; PDF uploads go through `/uploads`.
- `routes/jobs/actions.rs` / `routes/jobs/files.rs` handle task cancellation and artifact downloads.
- `routes/job_requests.rs` handles request parsing.
- `routes/common.rs` / `routes/download_response/**` / `routes/job_helpers.rs` handle common response logic and download assistance for OCR and generic jobs.
- The following lines indicate the logical path, and the code is located in the `backend/packages/retainpdf-jobs/src/` package.
- `services/jobs/facade.rs` provides a stable service entry point.
- `services/jobs/lifecycle/creation/submit.rs` (`submit_job`) is responsible for building OCR jobs.
- `services/jobs/lifecycle/validation.rs` is responsible for validating provider parameters.
- `services/jobs/lifecycle/snapshot_factory.rs` is responsible for assembling snapshots and commands.
- `services/jobs/lifecycle/launcher.rs` is responsible for executing the job.

When troubleshooting API behavior, please refer to the responsibilities of these decomposed modules, not the old monolithic file structure.

## 1. Basic Information

- Service Port: `41000`
- Base Prefix: `/api/v1`
- Health Check: `GET /health`
- Authentication: Request header `X-API-Key`
- Response Format: By default, returns JSON except for download endpoints.

Request Header Example:

```http
X-API-Key: your-rust-api-key
```

Unified Response Format:

```json
{
  "code": 0,
  "message": "ok",
  "data": {}
}
```

Explanation:

- `code=0` indicates success.
- A non-zero value indicates failure.
- The `message` can be displayed to the frontend.

## 2. OCR Task Status

Overall Task Status:

- `queued`
- `running`
- `succeeded`
- `failed`
- `canceled`

Common Stages:

- `queued`
- `mineru_upload`
- `mineru_processing`
- `normalizing`
- `finished`
- `failed`
- `canceled`

Additional Notes:

- `queued`: The task is in the queue, waiting for a slot to become available.
- `mineru_upload`: The file has been uploaded to MinerU and is waiting to be processed.
- `mineru_processing`: MinerU is parsing the file.
- `normalizing`: Generating the `document.v1` format.
- `finished`: OCR and standardization are complete.

## 3. Health Check

`GET /health`

Example Response:

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "status": "up",
    "db": "ok",
    "queue_depth": 0,
    "running_jobs": 0,
    "provider_backends": ["mineru", "paddle"],
    "time": "2026-03-31T03:33:44Z"
  }
}
```

Field Explanation:

- `status`: `up` or `degraded`.
- `db`: Indicates whether the SQLite database is available.
- `queue_depth`: The number of tasks in the queue.
- `running_jobs`: The number of tasks currently running.
- `provider_backends`: The currently enabled OCR providers.

## 4. Creating an OCR Task

This is a two-step process:

1. `POST /api/v1/uploads` ( `multipart/form-data`, field `file`): Upload the PDF and obtain the `upload_id`.
2. `POST /api/v1/jobs`: Send a JSON request with `workflow` set to `ocr`.

OCR-only tasks only run the OCR provider and normalization processes, so they do not require the `translation` or `render` steps. Any unrecognized fields in the request body will result in a `400` error.

Implementation Details:

- Request parsing is handled in `routes/job_requests.rs`.
- The creation entry point is in `routes/jobs/lifecycle.rs`.
- The facade handles the overall process in `services/jobs/facade.rs`.
- Provider, token, URL, and timeout validation before creation are performed in `services/jobs/lifecycle/validation.rs`.
- Building and starting the OCR job involves collaboration between `services/jobs/lifecycle/creation/submit.rs` (`submit_job`), `services/jobs/lifecycle/snapshot_factory.rs`, and `services/jobs/lifecycle/launcher.rs`.

Choose one of the following submission methods:

- Upload a local PDF: First, use `POST /api/v1/uploads` and then specify the returned ID in `source.upload_id`.
- Submit a remote PDF: Use `source.source_url` (no upload required).

### Required Fields

- `workflow`: Must be `ocr`.
- `source.upload_id` or `source.source_url`.
- `ocr.provider`:
  Currently, the commonly used value is `mineru`. Other providers depend on the currently deployed configuration.
- `ocr.mineru_token` (or `ocr.credential_ref`):
  Required when `ocr.provider=mineru`.
- `runtime.timeout_seconds`:
  The total timeout duration for the OCR task in seconds.

### Common Optional Fields

Fields from the old form are now in the corresponding sections of the JSON:

- `ocr.model_version`
- `ocr.is_ocr`
- `ocr.disable_formula`
- `ocr.disable_table`
- `ocr.language`

These are MinerU options. When `provider=paddle`, `disable_formula` and `disable_table` are not effective (the Paddle network interface does not have corresponding switches, and a message will be logged in the task log: `paddle provider note: ... will be ignored`), and `language`, `is_ocr`, and `model_version` are not passed to Paddle. The models and parameters used by Paddle can be found in `backend/config/ocr_providers.json` and `retainpdf_pipeline/ocr/ocr_provider/paddle_api.py` under `build_optional_payload`.
- `ocr.page_ranges`
- `ocr.data_id`
- `ocr.no_cache`
- `ocr.cache_tolerance`
- `ocr.extra_formats`
- `ocr.poll_interval`
- `ocr.poll_timeout`
- `ocr.options`: Provider-specific, non-credential parameters.
- `runtime.job_id`

The complete definition of fields can be found in `contracts/create-job.v1.schema.json`.

### Local File Example

```bash
# 1. Upload the PDF and note the returned upload_id.
curl -X POST "http://127.0.0.1:41000/api/v1/uploads" \
  -H "X-API-Key: your-rust-api-key" \
  -F "file=@/path/to/paper.pdf"

# 2. Create an OCR task using the upload_id.
curl -X POST "http://127.0.0.1:41000/api/v1/jobs" \
  -H "X-API-Key: your-rust-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "workflow": "ocr",
    "source": {"upload_id": "20260331033700-ab12cd"},
    "ocr": {"provider": "mineru", "mineru_token": "your-mineru-token", "model_version": "vlm"},
    "runtime": {"timeout_seconds": 1800}
  }'
```

### Remote URL Example

```bash
curl -X POST "http://127.0.0.1:41000/api/v1/jobs" \
  -H "X-API-Key: your-rust-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "workflow": "ocr",
    "source": {"source_url": "https://example.com/paper.pdf"},
    "ocr": {"provider": "mineru", "mineru_token": "your-mineru-token"},
    "runtime": {"timeout_seconds": 1800}
  }'
```

### Response Example

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "job_id": "20260331033736-c2bcda",
    "status": "queued",
    "workflow": "ocr",
    "links": {
      "self_path": "/api/v1/jobs/20260331033736-c2bcda",
      "self_url": "http://127.0.0.1:41000/api/v1/jobs/20260331033736-c2bcda",
      "artifacts_path": "/api/v1/jobs/20260331033736-c2bcda/files",
      "artifacts_url": "http://127.0.0.1:41000/api/v1/jobs/20260331033736-c2bcda/files",
      "cancel_path": "/api/v1/jobs/20260331033736-c2bcda/actions/cancel",
      "cancel_url": "http://127.0.0.1:41000/api/v1/jobs/20260331033736-c2bcda/actions/cancel"
    }
  }
}
```

### Validation Rules

- The `ocr.provider` must be a supported OCR provider.
- When `ocr.provider=mineru`, either `ocr.mineru_token` or `ocr.credential_ref` must be provided.
- If `ocr.mineru_token` is provided, it cannot be a URL.
- If `source.source_url` is provided, it must start with `http://` or `https://`.
- `runtime.timeout_seconds` must be greater than `0`.

## 5. OCR Task List

`GET /api/v1/jobs?workflow=ocr`

Supported Parameters:

- `limit`
- `offset`
- `status`
- `workflow`: Set to `ocr` to only display OCR-only tasks.
- `provider`

Example:

```bash
curl -H "X-API-Key: your-rust-api-key" \
  "http://127.0.0.1:41000/api/v1/jobs?workflow=ocr&limit=20&offset=0&status=failed&provider=mineru"
```

The list item structure is described in [Task List](../../docs/api/01-Jobs/03-Job%20List.md).

## 6. OCR Task Details

`GET /api/v1/jobs/{job_id}`

Example:

```bash
curl -H "X-API-Key: your-rust-api-key" \
  "http://127.0.0.1:41000/api/v1/jobs/20260331033736-c2bcda"
```

Pay attention to the following fields in the details:

- `status`
- `stage`
- `stage_detail`
- `trace_id`
- `provider_trace_id`
- `ocr_provider_diagnostics`
- `artifacts`

Explanation:

- `trace_id`: The internal link ID within the OCR microservice.
- `provider_trace_id`: The link ID returned by the provider.
- `ocr_provider_diagnostics`: Used for troubleshooting.
- `ocr_provider_diagnostics.artifacts` only provides a summary of the provider's transport/raw artifacts and normalized artifacts, and does not directly expand the fields within `document.v1`.

Boundary Conventions:

- The provider's original status, errors, and raw bundle information are preserved in `ocr_provider_diagnostics`.
- `document.v1.json` / `document.v1.report.json` are still the main contracts for downstream systems.
- Provider-specific fields are not directly included in `document.v1`.

## 7. Obtaining the File Manifest

`GET /api/v1/jobs/{job_id}/files`

This endpoint is one of the most important endpoints for OCR tasks, replacing the deprecated `/ocr/jobs/{job_id}/artifacts` and `/artifacts-manifest`.

It lists the files for the task in three groups: `output`, `pages`, and `internal`, with each item including `name`, `url`, `content_type`, `ready`, `size_bytes`, `updated_at`, and `stage`. The complete structure is described in [Download Overview](../../docs/api/07-Artifact%20Downloads/01-Download%20Overview.md).

For OCR-only tasks, the downstream system is primarily interested in the `internal` group (visible in single-machine mode but only available to administrators in multi-user mode):

| File Name in `internal` | Content |
|---|---|
| `normalized-document.json` | The standardized `document.v1.json`. |
| `normalization-report.json` | The standardization report `document.v1.report.json`. |
| `ocr-provider/result.json` | The raw result returned by the provider. |
| `ocr-provider/raw.zip` | The raw zip file. |

The `output` group contains `ocr.md` (original Markdown) and `ocr.zip` (Markdown + images).

Each file can be downloaded directly using the `url` listed in the manifest, for example:

```text
/api/v1/jobs/20260331033736-c2bcda/files/internal/normalized-document.json
/api/v1/jobs/20260331033736-c2bcda/files/internal/normalization-report.json
```

Additional Notes:

- `ocr-provider/result.json` / `ocr-provider/raw.zip` are provider raw artifacts.
- `normalized-document.json` / `normalization-report.json` are normalized artifacts.
- Both of these layers need to be preserved: the former for troubleshooting OCR provider issues, and the latter for troubleshooting `document_schema` compatibility issues.
- The manifest no longer returns `schema_version` and the provider's directory path (`provider_raw_dir`, etc.); the directory cannot be downloaded.

## 8. Downloading the Standardized OCR Result

### Download `document.v1.json`

`GET /api/v1/jobs/{job_id}/files/internal/normalized-document.json`

### Download `document.v1.report.json`

`GET /api/v1/jobs/{job_id}/files/internal/normalization-report.json`

Purpose:

- `document.v1.json` is directly consumed by the translation pipeline.
- `document.v1.report.json` is used for troubleshooting, frontend diagnostics, and schema checks.

## 9. Canceling an OCR Task

`POST /api/v1/jobs/{job_id}/actions/cancel`

```bash
curl -X POST \
  -H "X-API-Key: your-rust-api-key" \
  "http://127.0.0.1:41000/api/v1/jobs/20260331033736-c2bcda/actions/cancel"
```

Current Cancellation Rules:

- If the task is still in the queue, it will be canceled directly.
- If the task is in the provider stage, subsequent polling/execution will be stopped.
- If the task has entered the `normalizing` stage, the current normalization process will be completed, the standardized output will be discarded, and then the task will be marked as `canceled`.

## 10. File Organization Convention

For example, with task `20260331033736-c2bcda`:

```text
output/20260331033736-c2bcda/
├── source/
│   └── font_test.pdf
└── ocr/
    ├── mineru_result.json
    ├── mineru_bundle.zip
    ├── unpacked/
    └── normalized/
        ├── document.v1.json
        └── document.v1.report.json
```

Explanation:

- `source/`: The original PDF file.
- `ocr/unpacked/`: The unpacked raw data from the provider.
- `ocr/normalized/`: The standardized output consumed by the main pipeline.

## 11. Current Limitations and Boundaries

The OCR microservice interface can now handle the flow from `provider raw` to `document.v1`.

However, please note:

- Currently, there are more providers than just `mineru`, but the set of providers enabled may vary depending on the deployment.
- The Rust side is responsible for submitting, polling, downloading results, or persisting raw data for MinerU/Paddle providers.
- The Python side is still responsible for normalizing raw OCR data into `document.v1.json`, as well as subsequent translation/rendering tasks.
- The Rust side is also responsible for:
  - HTTP API
  - Task status
  - Paginated lists
  - `trace_id`
  - Cancellation/timeout
  - File listings

## 12. Recommended Integration Method

If you want the main system to integrate with this OCR microservice, we recommend following this sequence:

1. `POST /api/v1/uploads`
2. `POST /api/v1/jobs` (with `workflow: "ocr"`)
3. `GET /api/v1/jobs/{job_id}` (or `GET /api/v1/jobs/{job_id}/progress/events`)
4. `GET /api/v1/jobs/{job_id}/files`
5. Download:
   - `/files/internal/normalized-document.json`
   - `/files/internal/normalization-report.json`

The main system should not directly read the provider's raw JSON.

The main system should prioritize consuming:

- `document.v1.json`
- `document.v1.report.json`
- `schema_version`
- `trace_id`
- `provider_trace_id`

This way, when replacing the OCR provider, the translation and rendering pipeline does not need to be modified together.
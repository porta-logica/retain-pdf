> English translation of [docs/core/api/overview.md](../../../../../docs/core/api/overview.md). The Chinese original is authoritative.

# Service Overview

Internal overview. For external API usage, please refer to [docs/api/](../../api/README.md).

## Ports and Endpoints

- `40001`: Docker delivers the frontend pages.
- `41000`: Full Rust API, including endpoints for uploading, tasks, artifacts, and provider validation.
- `42000`: A secondary port, only for `GET /health` and `GET /ready`.
- `GET /health`: Health check, does not require `X-API-Key`.
- `/api/v1`: Business API prefix, requires `X-API-Key`.

By default, the Docker Web frontend has `FRONT_API_BASE` set to empty, so the frontend uses the same-origin proxy `/api/` to access the backend. During local development, the frontend falls back to port `41000` on the current host.

## Main Workflow

The current asynchronous main workflow is:

1. `POST /api/v1/uploads`: Upload a PDF file.
2. `POST /api/v1/jobs`: Create a main task.
3. If `source.artifact_job_id` is not provided, the main task creates an OCR sub-task `{job_id}-ocr`. If reusable OCR artifacts are specified, the backend validates them, and if successful, the OCR step is skipped directly.
4. The OCR process provides standardized `document.v1` and layout data for new or reused artifacts.
5. Based on the workflow, proceed to translation and/or rendering.
6. Download artifacts via the task details' `actions`, `artifacts`, or `GET /jobs/{job_id}/files`.

For production tasks, only grouped structures are used in the JSON:

- `workflow`
- `source`
- `ocr`
- `translation`
- `render`
- `runtime`

Currently supported workflows:

- `book`: OCR -> Normalize -> Translate -> Render.
- `translate`: OCR -> Normalize -> Translate (skips rendering).
- `render`: Re-runs rendering based on existing task artifacts.
- `ocr`: Performs only OCR and normalization, without translation or rendering.

OCR-only tasks follow the same process as other tasks: first, upload the PDF using `POST /api/v1/uploads`, then create a task using `workflow: "ocr"` and `source.upload_id` (the original `POST /api/v1/ocr/jobs` endpoint was removed on 2026-10-18).

## Response Structure and Frontend Interpretation

Information on how to interpret the response envelopes, error codes, detail fields, and button states is available in the API documentation: [Response Format](../../api/00-Conventions/01-Response%20Format.md), [Querying Task Details](../../api/01-Jobs/02-Get%20Job%20Details.md), [Artifact Download Overview](../../api/07-Artifact%20Downloads/01-Download%20Overview.md).  This information is not repeated here (as of 2026-11-24).

## Provider

The default frontend OCR provider delivered by Docker is `paddle`, but the backend also supports:

- `mineru`
- `paddle`
- `deepseek` (with credential validation)

Do not hardcode a specific provider as the only primary option in the API documentation.
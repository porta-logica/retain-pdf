> English translation of [backend/packages/retainpdf-data/src/ocr_provider/paddle/API_SUMMARY.md](../../../../../../../../backend/packages/retainpdf-data/src/ocr_provider/paddle/API_SUMMARY.md). The Chinese original is authoritative.

# Paddle OCR API Summary

This document addresses a single question:

**What is the actual protocol for the Paddle OCR asynchronous API that we currently use?**

It does not discuss `document.v1`, rendering, or translation, but focuses on the provider transport layer.

Related resources:

- Paddle official asynchronous API examples:
  [`AsyncParse.md`](AsyncParse.md)
- Rust client:
  [`client.rs`](../../../../../../../../backend/packages/retainpdf-data/src/ocr_provider/paddle/client.rs)
- Python client:
  [`services/pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_api.py`](../../../../../../pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_api.py)
- Provider boundary:
  [`PROVIDER_BOUNDARY.md`](PROVIDER_BOUNDARY.md)

## 1. Which API are we currently using?

We are currently using the asynchronous task API for Paddle OCR:

- `POST /api/v2/ocr/jobs`
- `GET /api/v2/ocr/jobs/{jobId}`
- Download `resultUrl.jsonUrl`

Default base URL:

- `https://paddleocr.aistudio-app.com`

Current code entry points:

- Rust:
  [`client.rs`](../../../../../../../../backend/packages/retainpdf-data/src/ocr_provider/paddle/client.rs)
- Python:
  [`paddle_api.py`](../../../../../../pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_api.py)

## 2. Authentication

Headers:

```http
Authorization: bearer <token>
Accept: application/json
```

Current code configuration:

- Environment variable: `RETAIN_PADDLE_API_TOKEN`
- Local `.env` file: `services/pipeline/.env/paddle.env`

Python code:

- [`get_paddle_token(...)`](../../../../../../pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_api.py)

## 3. Three-stage protocol

### 3.1 Submission

Endpoint:

- `POST /api/v2/ocr/jobs`

Two submission methods:

1. Upload local file
2. Submit remote URL

We currently support these two methods:

- Python:
  - `submit_local_file(...)`
  - `submit_remote_url(...)`
- Rust:
  - `submit_local_file(...)`
  - `submit_remote_url(...)`

Key input parameters:

- `model`
- `optionalPayload`
- For local files, use multipart `file`
- For remote files, use JSON `fileUrl`

Most important return field after success:

- `data.jobId`

### 3.2 Polling

Endpoint:

- `GET /api/v2/ocr/jobs/{jobId}`

Key return fields we are interested in:

- `data.state`
- `data.extractProgress.totalPages`
- `data.extractProgress.extractedPages`
- `data.resultUrl.jsonUrl`
- `data.errorMsg`

Current system-wide state mapping:

- `pending` -> queued
- `running` -> processing
- `done` -> succeeded
- `failed` -> failed

Implementation:

- [`status.rs`](../../../../../../../../backend/packages/retainpdf-data/src/ocr_provider/paddle/status.rs)

### 3.3 Downloading the result

Instead of directly receiving a structured JSON, we download:

- `resultUrl.jsonUrl`

This URL returns a `jsonl` file, not a single JSON file.

The current parsing logic combines the following from each line:

- `result.layoutParsingResults`
- `result.dataInfo`

Into a provider raw payload that the subsequent adapter can consume.

Implementation:

- Rust:
  [`client.rs`](../../../../../../../../backend/packages/retainpdf-data/src/ocr_provider/paddle/client.rs)
- Python:
  [`paddle_api.py`](../../../../../../pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_api.py)

## 4. Key parameters we are currently sending

### `model`

Current default model name:

- `PaddleOCR-VL-1.6`

The default value comes from the shared configuration:

- [`services/config/ocr_providers.json`](../../../../../../config/ocr_providers.json)

Normalization compatibility:

- `paddleocr-vl`
- `paddle-ocr-vl`
- `paddleocr-vl-1.6`
- `paddle-ocr-vl-1.6`
- `paddleocr-vl-1.5`
- `paddle-ocr-vl-1.5`

### `optionalPayload`

The current code constructs different payloads based on the model name:

- `PaddleOCR-VL(-1.6/-1.5)` uses a default set of rich-content parameters.
- `PP-StructureV3` uses a different set of structured parameters.

Implementation:

- [`build_optional_payload(...)`](../../../../../../pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_api.py)

## 5. Error handling

The transport layer currently handles these types of errors:

- HTTP status errors
- Provider returns `errorCode != 0`
- Incomplete response structure
- Missing `jobId`
- Missing `resultUrl.jsonUrl`
- Polling timeout
- JSONL parsing failure

Rust error mapping:

- [`errors.rs`](../../../../../../../../backend/packages/retainpdf-data/src/ocr_provider/paddle/errors.rs)

## 6. Boundary with `document.v1`

The following fields belong only to the provider transport layer:

- `jobId`
- `state`
- `extractProgress`
- `resultUrl.jsonUrl`
- `errorCode`
- `errorMsg`

Only after downloading and parsing the `jsonl` file do we obtain:

- `layoutParsingResults`
- `dataInfo`

These are then passed to the adapter, which ultimately converts them into:

- `document.v1.json`

Do not directly mix provider task state fields into the unified document layer.

## 7. The actual flow that works

The following workflow has been successfully tested:

- `workflow = book`
- `ocr.provider = paddle`
- `translation.base_url = https://api.deepseek.com/v1`
- `translation.model = deepseek-flash`

The following steps work:

- Upload
- Paddle OCR submission
- Polling
- Result download
- Normalization
- Translation
- Rendering

This demonstrates that the Paddle API integration in the current repository is not just based on the documented protocol, but is actually integrated with the main system.
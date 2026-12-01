> English translation of [backend/packages/retainpdf-data/src/ocr_provider/paddle/PROVIDER_BOUNDARY.md](../../../../../../../../backend/packages/retainpdf-data/src/ocr_provider/paddle/PROVIDER_BOUNDARY.md). The Chinese original is authoritative.

# Paddle Provider Boundary

This document clarifies one crucial point:

The API boundary for the Paddle OCR provider and the unified document boundary for `document.v1` must be kept separate.

Related documentation:

- API Summary:
  [`API_SUMMARY.md`](API_SUMMARY.md)
- Official Asynchronous Interface Examples:
  [`AsyncParse.md`](AsyncParse.md)

## 1. The Three-Part Boundary of the Paddle Provider API

According to [`AsyncParse.md`](AsyncParse.md), the asynchronous interface of Paddle naturally consists of three parts:

### `submit`

- `POST /api/v2/ocr/jobs`
- Input:
  - `fileUrl` or multipart `file`
  - `model`
  - `optionalPayload`
- Output:
  - `jobId`

### `poll`

- `GET /api/v2/ocr/jobs/{jobId}`
- Status:
  - `pending`
  - `running`
  - `done`
  - `failed`
- During execution, you can retrieve:
  - `extractProgress.totalPages`
  - `extractProgress.extractedPages`
- After completion, you can retrieve:
  - `resultUrl.jsonUrl`

### `download_result`

- Downloads the `jsonUrl`
- Returns a `jsonl` file
- Only after unpacking each line of the `jsonl` file can you obtain the actual:
  - `result.layoutParsingResults`
  - `result.dataInfo`

## 2. What Belongs to the Provider API Layer

The following elements belong to the Paddle provider client / OCR service layer:

- `jobId`
- `state`
- `extractProgress`
- `resultUrl.jsonUrl`
- Submission parameters:
  - `model`
  - `optionalPayload`
  - `fileUrl`
  - multipart `file`

This information is used for:

- Submitting tasks
- Polling tasks
- Downloading results
- Troubleshooting failures

These elements do not belong to `document.v1`.

## 3. What Enters `document.v1`

Only the actual OCR page content extracted from the `jsonl` file *after* the `download_result` step enters the unified document layer:

- `layoutParsingResults`
- `dataInfo`

The adapter then handles the subsequent processing:

1. Provider raw JSON
2. Adapter normalization
3. Generation of `document.v1.json`

In other words:

- The Paddle provider API layer handles "how the task is executed."
- The `document.v1` layer handles "what the final document looks like."

These two layers should not be mixed.

## 4. Current Implementation Recommendations

If you are continuing to integrate with Paddle in Rust or Python:

- The provider client should only be responsible for:
  - `submit`
  - `poll`
  - `download`
  - Unpacking `jsonl`
- The adapter should only be responsible for:
  - `layoutParsingResults/dataInfo -> document.v1`
- The translation/rendering pipeline should only accept:
  - `document.v1.json`

Do not include the following provider API runtime fields within `document.v1`:

- `jobId`
- `state`
- `resultUrl`
- `extractProgress`
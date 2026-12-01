> English translation of [docs/core/rust_api/01-基础契约.md](../../../../../docs/core/rust_api/01-基础契约.md). The Chinese original is authoritative.

# Basic Principles

This document covers only the most fundamental aspects.

## Response Format

All business interfaces use a unified format:

```json
{
  "code": 0,
  "message": "ok",
  "data": {}
}
```

Reading Order:

1.  First, check if the HTTP status code is `2xx`.
2.  Then, check the `code` field.
3.  Only read the `data` field if `code === 0`.

Do not directly read the top-level `items`, `stage`, or `failure` fields.

## List Interfaces

Main list interface:

- `GET /api/v1/jobs` (Only for OCR-only tasks, with the query parameter `?workflow=ocr`)

Common Fields:

- `job_id`
- `display_name`
- `workflow`
- `status`
- `stage`
- `created_at`
- `updated_at`
- `detail_url`
- `invocation`

It is recommended to treat this as a "recent tasks entry point" and avoid embedding detailed page logic within the list.

## Provider Validation

MinerU Token Validation:

- `POST /api/v1/providers/mineru/validate-token`

Purpose:

- Validate the token before submitting an OCR task to ensure its validity.
- Detect issues such as expiration, invalid tokens, or network problems in advance.

Recommended Return States:

- `valid`
- `unauthorized`
- `expired`
- `network_error`
- `provider_error`

## Basic Interpretation

- Task status: check the `status` field.
- Current stage: check the `stage` field.
- Whether a button can be clicked: check the `actions` field.
- Whether a file can be downloaded: check the `artifacts` or use `GET /jobs/{job_id}/files`.
- Whether a task is truly complete: check if `status === succeeded`.
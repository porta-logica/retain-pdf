> English translation of [docs/api/03-OCR/02-OCR-only任务.md](../../../../../docs/api/03-OCR/02-OCR-only任务.md). The Chinese original is authoritative.

# OCR-Only Tasks

> The `/ocr/jobs/…` endpoints have been removed (returning 404) as of 2026-10-18. OCR-only tasks now use the same `/jobs` endpoint as other tasks, but with `workflow` set to `ocr`.
> See the mapping of the 8 types of endpoints under `/jobs/{job_id}` in [Task Interface Classification](../01-Jobs/04-Job%20Endpoint%20Categories.md).  See the complete list of endpoints in [API Directory](../00-API%20Index.md).

## Creation

This is done in two steps:

```http
POST /api/v1/uploads
POST /api/v1/jobs
```

1. `POST /api/v1/uploads` (`multipart/form-data`, field `file`): Upload the PDF file and obtain the `upload_id`.
2. `POST /api/v1/jobs`: JSON request body. Set `workflow` to `ocr` and `source.upload_id` to the ID obtained in the previous step (you can also use `source.source_url` to submit a remote PDF without uploading it).

```json
{
  "workflow": "ocr",
  "source": { "upload_id": "upload-xxx" },
  "ocr": { "provider": "mineru", "mineru_token": "secret" },
  "runtime": { "timeout_seconds": 1800 }
}
```

This only executes the OCR provider and generates the normalized document, without proceeding to translation or rendering. Therefore, `translation` and `render` are not required. The OCR provider is determined by `ocr.provider`. See `backend/api/OCR_Service_API.md` for complete field details and curl examples.

## Querying and Cancellation

```http
GET  /api/v1/jobs?workflow=ocr
GET  /api/v1/jobs/{job_id}
GET  /api/v1/jobs/{job_id}/progress/events
GET  /api/v1/jobs/{job_id}/files
GET  /api/v1/jobs/{job_id}/files/internal/normalized-document.json
GET  /api/v1/jobs/{job_id}/files/internal/normalization-report.json
POST /api/v1/jobs/{job_id}/actions/cancel
```

| Deprecated Endpoint | Current Endpoint |
|---|---|
| `POST /ocr/jobs` (multipart) | `POST /uploads` + `POST /jobs` |
| `GET /ocr/jobs` | `GET /jobs?workflow=ocr` |
| `GET /ocr/jobs/{job_id}` | `GET /jobs/{job_id}` |
| `GET /ocr/jobs/{job_id}/events` | `GET /jobs/{job_id}/progress/events` |
| `GET /ocr/jobs/{job_id}/artifacts`, `/artifacts-manifest` | `GET /jobs/{job_id}/files` |
| `GET /ocr/jobs/{job_id}/normalized-document` | `GET /jobs/{job_id}/files/internal/normalized-document.json` |
| `GET /ocr/jobs/{job_id}/normalization-report` | `GET /jobs/{job_id}/files/internal/normalization-report.json` |
| `POST /ocr/jobs/{job_id}/cancel` | `POST /jobs/{job_id}/actions/cancel` |

`/files/internal/…` is only available to administrators (in multi-user mode); it is accessible in single-machine mode.

## Output

Key outputs after successful execution:

- `source_pdf`
- `provider_result_json`
- `provider_raw_dir`
- `normalized_document_json`
- `normalization_report_json`

The `normalized_document_json` is the only OCR intermediate format that should be consumed by subsequent translation and rendering processes.
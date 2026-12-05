> English translation of [docs/api/01-任务/03-任务列表.md](../../../../../docs/api/01-任务/03-任务列表.md). The Chinese original is authoritative.

# Task List

## Endpoint

```http
GET /api/v1/jobs
```

This endpoint is used to display recent tasks, a link to the library, and a list of task cards.

## Query Parameters

| Parameter | Description |
|---|---|
| `limit` | The number of items per page, defaults to 20, range 1-500. **Returns 400 if out of range.** (Does not silently clamp). |
| `offset` | The starting position (zero-based). Defaults to 0. |
| `status` | Filter tasks by status, e.g., `running`, `succeeded`, `failed`. |
| `workflow` | Filter tasks by type: `book`, `translate`, `render`, `ocr`. |
| `provider` | Filter OCR providers (case-insensitive). |
| `q` | Search query (see below). |
| `job_ids` | A comma-separated list of job IDs to include. Only these tasks will be listed; pagination still applies based on `limit` and `offset`. |
| `include_live_stage` | If `false`, only the stored task summary is read, and the live stage information is not retrieved (faster initial load). |

Tasks are sorted by `updated_at` in descending order, and then by `job_id` in descending order if the `updated_at` values are the same. Filtering is performed before pagination, so parameters like `q` and `status` will not reduce the number of items on a single page.

### What `q` Searches

The search is case-insensitive (ASCII), performs substring matching, ignores leading/trailing whitespace, and `%` and `_` are not wildcards. A match on any of the following is considered a hit:

- Task ID (`job_id`);
- Book title: the current title of the associated document (`display_name` is preferred; if the book has been renamed, the new name is used in the search);
- Original uploaded filename; if no upload record exists, this is the last segment of the `source_url` (same as `source_file_name`);
- The full `source_url`;
- The current stage (`stage`), stage description (`stage_detail`);
- Error message (`error`).

For book cards and folders, `job_ids` are used to fetch the status of tasks in batches (previously used `/library/books?job_ids=`, which has been removed since 2026-10-22). The `job_ids` parameter is also validated (1-500), and lists exceeding 500 items must be provided in batches.

Unknown query parameters are currently ignored and will be changed to return a 400 error after they have been verified to be sent by the frontend.

## Response Highlights

The `data` section contains: `items`, `invocation_summary`, and the pagination fields `limit` (the actual upper limit of items), `offset`, and `has_more` (whether there are more pages). See [Pagination](../00-Conventions/03-Pagination.md) for pagination rules. The frontend should use `has_more` to determine if there is a next page, rather than assuming there is a next page based on whether the current page has reached the `limit`.

`invocation_summary` provides a count of worker invocation methods for this page: `stage_spec_count` and `unknown_count`.

The list items are stable projections for library cards, and the frontend should not need to extract information from `request_payload`, artifacts, or events (the shape is defined in the contract [`job-status.v1.schema.json`](../../../../../contracts/job-status.v1.schema.json) as `JobListItemView`):

- `job_id`, `workflow`, `status`
- `display_name`: Book title (current title of the associated document); if unavailable, it's the filename
- `attempt`: The execution attempt number (starting from 1, equal to `retry_count + 1`); `retry_count`: The number of recorded retries; `last_retry_at`: The time of the last successful retry (null if no retry was accepted)
- `trace_id`
- `completion_note`: Additional notes for completed tasks (e.g., "N content blocks retained original text and were not translated"); normally null.
- `stage_snapshot`: The current stage (includes `display_stage`, `stage`, `substage`, `lane`, `stage_detail`, `progress`, and `upstream_wait` when rate limiting is in effect); null for completed tasks. When `include_live_stage=false`, a stored summary is used.
- `background_snapshots`, `stages`: Same as in [Task Details](02-Get%20Job%20Details.md)
- `page_count`
- `source_file_name`
- `cover_url`
- `thumbnail_url`
- `output_pdf_ready`
- `markdown_ready`
- `bundle_ready`
- `invocation`: Same as in Task Details
- `created_at`, `updated_at`
- `detail_path`, `detail_url`: Relative/absolute URL to the task details
- `source_artifact_job_id`: The ID of the task whose artifacts (OCR / translation) were reused; null if not reused. By following this ID, you can find the task that actually holds the translation, without having to check the details of each task.
- `failure`: Only present for failed tasks; the entire key is omitted for successful and in-progress tasks (not null). This is a simplified version: `category`, `stage`, `retryable`, `summary` are required; `failure_code` (same as `failure.failure_code` in task details; used to differentiate different descriptions within the same `category`, e.g., `auth` has `auth_failed`, `upstream_model_unavailable`, `upstream_region_unsupported`; added on 2026-11-24; omitted if not present for older tasks), `root_cause`, `suggestion`, `provider`, `upstream` (the provider's response `{provider, http_status, code}` – added on 2026-11-23, see [Failure Structure](../08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md)) are also omitted if not present; no traceback is included; for complete error information, read the `failure` section in the task details. The shape is defined in the contract [`job-status.v1.schema.json`](../../../../../contracts/job-status.v1.schema.json) as `#/definitions/JobFailureBriefView` (currently also present in `library-books.v1.schema.json` for frontend contract testing). The list items for `GET /documents/{document_id}/jobs` are the same as this.

### List Item Example

```json
{
  "job_id": "20260327190500-ef3456",
  "display_name": "paper.pdf",
  "workflow": "book",
  "status": "running",
  "attempt": 1,
  "retry_count": 0,
  "last_retry_at": null,
  "trace_id": null,
  "completion_note": null,
  "stage_snapshot": {
    "display_stage": "translation",
    "stage": "translating",
    "substage": "translation_batches",
    "lane": "main",
    "stage_detail": "正在翻译，第 3/12 批",
    "progress": {"unit": "batch", "current": 3, "total": 12, "percent": 25.0}
  },
  "background_snapshots": [],
  "stages": {
    "ocr": {"state": "completed", "progress": {"current": null, "total": null, "percent": null}},
    "translation": {"state": "in_progress", "progress": {"unit": "batch", "current": 3, "total": 12, "percent": 25.0}},
    "render": {"state": "pending", "progress": {"current": null, "total": null, "percent": null}}
  },
  "page_count": 12,
  "source_file_name": "paper.pdf",
  "cover_url": "http://127.0.0.1:41000/api/v1/documents/<document_id>/files/cover.jpg",
  "thumbnail_url": "http://127.0.0.1:41000/api/v1/documents/<document_id>/files/thumbnail.jpg",
  "output_pdf_ready": false,
  "markdown_ready": true,
  "bundle_ready": false,
  "invocation": {"stage": "translate", "input_protocol": "stage_spec", "stage_spec_schema_version": "translate.stage.v1"},
  "created_at": "2026-03-27T11:05:00Z",
  "updated_at": "2026-03-27T11:05:30Z",
  "detail_path": "/api/v1/jobs/20260327190500-ef3456",
  "detail_url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456",
  "source_artifact_job_id": null
}
```

## Frontend Rules

- List cards should use the snapshot returned by the list endpoint and do not need to immediately fetch the details of each job.
- Use `cover_url` and `thumbnail_url` for images; if these are not available, the frontend should use a placeholder image.
- Do not scan the local filesystem or construct job directories.
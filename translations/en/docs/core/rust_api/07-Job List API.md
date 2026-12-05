> English translation of [docs/core/rust_api/07-任务列表接口.md](../../../../../docs/core/rust_api/07-任务列表接口.md). The Chinese original is authoritative.

# Task List API

## 1. Main Endpoint

Task List:

`GET /api/v1/jobs`

Filter for OCR-only tasks:

`GET /api/v1/jobs?workflow=ocr`

(The original `GET /api/v1/ocr/jobs` has been removed as of 2026-10-18.) This endpoint is suitable for:

- The "Recent Tasks" section on the homepage
- Task history lists
- Task panels with simple filtering

## 2. Query Parameters

Currently supported parameters:

- `limit`
- `offset`
- `status`
- `workflow`
- `provider`

Description:

- `limit`
  - Optional, defaults to a backend-defined default value.
- `offset`
  - Optional, defaults to `0`.
- `status`
  - Optional
  - Possible values: `queued` / `running` / `succeeded` / `failed` / `canceled`
- `workflow`
  - Optional
  - Possible values: `book` / `ocr`
- `provider`
  - Optional
  - Currently primarily used for filtering diagnostic information by OCR provider, such as `mineru`.

## 3. Sorting Rules

The current sorting rule is fixed:

- By `updated_at DESC`

This means:

- Tasks with the most recent changes are listed first.
- This is more suitable for the "Recent Tasks" panel.
- It does not equal "most recently created."

## 4. Response Structure

Response wrapper:

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "items": [
      {
        "job_id": "20260406063244-2176e4",
        "display_name": "paper.pdf",
        "workflow": "book",
        "status": "running",
        "trace_id": "trace-abc",
        "display_stage": "translation",
        "stage": "translating",
        "substage": "translation_batches",
        "lane": "main",
        "stage_detail": "Translating, batch 3/12",
        "progress": {
          "unit": "batch",
          "current": 3,
          "total": 12,
          "percent": 25.0
        },
        "invocation": {
          "stage": "provider",
          "input_protocol": "stage_spec",
          "stage_spec_schema_version": "provider.stage.v1"
        },
        "created_at": "2026-04-06T06:32:44Z",
        "updated_at": "2026-04-06T06:33:00Z",
        "detail_path": "/api/v1/jobs/20260406063244-2176e4",
        "detail_url": "http://127.0.0.1:41000/api/v1/jobs/20260406063244-2176e4"
      }
    ],
    "invocation_summary": {
      "stage_spec_count": 1,
      "unknown_count": 0
    }
  }
}
```

Each item consistently includes:

- `job_id`
- `display_name`
- `workflow`
- `status`
- `trace_id`
- `stage`
- `created_at`
- `updated_at`
- `detail_path`
- `detail_url`
- `invocation`

The list response also includes an aggregate field:

- `data.invocation_summary`

## 5. Understanding the Fields

- `job_id`
  - Unique identifier for the task.
- `display_name`
  - The task name displayed to the user.
  - Priority of values:
    1. Filename of the uploaded PDF.
    2. Filename of the remote URL.
    3. Fallback to `job_id`.
- `workflow`
  - The main task is typically `book`.
  - OCR sub-tasks are typically `ocr`.
- `status`
  - The current or final status.
- `trace_id`
  - The trace ID for the task, associated with artifacts; may be empty.
- `stage`
  - The current high-level stage.
  - Suitable for use as a list label, but not a replacement for `stage_detail` in the details.
- `detail_url`
  - The main entry point for the frontend to open the details.
- `invocation`
  - A summary of the execution protocol at the list level.
  - New tasks should display `input_protocol=stage_spec`.
  - Suitable for use as a debug label, but not a substitute for the complete judgment in the details.
- `invocation_summary`
  - An aggregate statistic of protocols in the current pagination result.
  - Suitable for the frontend to provide lightweight prompts, such as "Has this page switched to the new protocol?"

## 6. Recommended Reading Method for the Frontend

Recent tasks list:

`GET /api/v1/jobs?limit=20&offset=0`

Filter for failed tasks only:

`GET /api/v1/jobs?status=failed&limit=20&offset=0`

Filter for OCR-only tasks:

`GET /api/v1/jobs?workflow=ocr&limit=20&offset=0`

Recommended display:

- Title: `display_name`
- Status: `status`
- Current stage: `display_stage`
- Current sub-stage: `substage`
- Current progress: `progress`
- Protocol label: `invocation.input_protocol`
- Last updated time: `updated_at`
- Click to go to: `detail_url`

## 7. What You Shouldn't Expect from the List Endpoint

The current list endpoint does not directly return:

- `runtime`
- `runtime.stage_history`
- `failure.summary`
- `artifacts`

Therefore, if the frontend wants to display:

- Failure summary
- Total duration
- Download button
- Process timeline

It should make a separate request to the details endpoint instead of requiring the list endpoint to carry all that information.

## 8. Relationship between the OCR List and the Main List

The OCR-only list is the main list with `workflow=ocr` (the original `GET /api/v1/ocr/jobs` has been removed):

- Reuses the same list logic.
- Has a consistent response structure.
- Only the data range is different.

## 9. Why This Design

The purpose of this design is very direct:

- Keep the list endpoint lightweight.
- The details endpoint carries complete state information.
- The homepage loads quickly, and then the details page loads all the information.

This is more stable and easier to maintain in the long run than loading `runtime`, `failure`, and `artifacts` into the list endpoint from the beginning.
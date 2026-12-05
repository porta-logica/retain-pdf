> English translation of [docs/core/rust_api/02-任务详情与事件.md](../../../../../docs/core/rust_api/02-任务详情与事件.md). The Chinese original is authoritative.

# Task Details and Events

> The endpoints have been reorganized into 8 categories (new endpoints such as `/jobs/{job_id}/progress/events`, `/jobs/{job_id}/reports/failure`, and `/jobs/{job_id}/actions/resume`). The corresponding old endpoints have been removed as of 2026-10-18 (returning a 404). This document has been updated to use the new endpoints.  See [Task API Classification](../../api/01-Jobs/04-Job%20Endpoint%20Categories.md) for a comparison of old and new endpoints, and [API Directory](../../api/00-API%20Index.md) for a complete list of endpoints.

This document explains how to read task execution information.

## Main Endpoints

Task Details:

- `GET /api/v1/jobs/{job_id}`

Event Stream:

- `GET /api/v1/jobs/{job_id}/progress/events`

Failure Diagnostics and Recovery:

- `GET /api/v1/jobs/{job_id}/reports/failure`
- `GET /api/v1/jobs/{job_id}/actions/resume`
- `POST /api/v1/jobs/{job_id}/actions/resume`

## What to Look for in Task Details

Key Fields:

- `status`
- `display_stage`
- `stage`
- `substage`
- `lane`
- `stage_detail`
- `progress`
- `stage_snapshot`
- `background_snapshots`
- `stages`
- `runtime`
- `failure`
- `failure_diagnostic`
- `timestamps`
- `actions`
- `artifacts`
- `ocr_job`
- `invocation`
- `normalization_summary`
- `glossary_summary`
- `log_tail`

Recommended Frontend Usage:

- Use `stage_snapshot` for the current main status.
- Use `stages` for the status in the stage panel.
- Use the event stream only for historical data, timelines, and troubleshooting.
- Use `stage_detail` for the description of the current stage.
- `stage` is an internal machine stage on the backend and should not be used as the primary basis for determining the frontend's main stage.
- Use `runtime.current_stage` to determine the current stage of the task.
- Use `runtime.total_elapsed_ms` to see the total elapsed time.
- Use `runtime.active_stage_elapsed_ms` to see the elapsed time for the current stage.
- Use `runtime.stage_history` for the process timeline.

## The True Source of the Timeline

`runtime.stage_history` is the true source for the main timeline; do not try to infer it from the `progress/events` endpoint.

Each entry typically includes:

- `stage`
- `detail`
- `enter_at`
- `exit_at`
- `duration_ms`
- `terminal_status`

## How to Read the Event Stream

The event stream is suitable for status cards, progress display, and troubleshooting, but it is not the main timeline. The main timeline is still `runtime.stage_history`.

`GET /api/v1/jobs/{job_id}/progress/events` returns standardized, public events, not the original Python events. In the public events:

- `display_stage` is the user-facing stage/event, which can only be `ocr | translation | render | null` and will never be `done`.
- `stage` is the internal machine stage on the backend, such as `ocr_processing`, `translating`, or `rendering`.
- `substage` is a machine-readable sub-stage, such as `translation_batches`, `render_prewarm`.
- `lane` distinguishes between the main progress and background/artifact/diagnostic events.
- `event_type` is the normalized event type, such as `progress`, `artifact`, `terminal`, `error`, or `diagnostic`.
- `message` and `stage_detail` are for human consumption only; the frontend should not use them to determine the stage.
- The original Python `stage`, `user_stage`, and `event_type` are stored in `payload.raw_stage`, `payload.raw_user_stage`, and `payload.raw_event_type` respectively, and can be used for troubleshooting.

Stable Fields in Event Items:

- `seq`
- `ts`
- `created_at`
- `level`
- `lane`
- `display_stage`
- `stage`
- `substage`
- `stage_detail`
- `event`
- `event_type`
- `raw_event_type`
- `progress`
- `message`
- `provider`
- `provider_stage`
- `payload`

The `progress` object is a public progress object:

```json
{
  "unit": "page",
  "current": 37,
  "total": 142,
  "percent": 26.056338028169012
}
```

The frontend should prioritize the following for status cards:

- `display_stage`
- `lane`
- `substage`
- `stage_detail`
- `event_type`
- `progress.unit`
- `progress.current`
- `progress.total`
- `progress.percent`

Do not prioritize these internal/compatibility fields:

- `payload.raw_stage`
- `payload.raw_user_stage`
- `payload.raw_event_type`
- `message`
- `provider_stage`

The `lane` field is used to distinguish between main progress and background events:

- `main`:  Visible in the main status card.
- `background`: Used for background preheating, background preparation, etc., and should not obscure the main stage.
- `artifact`: For publishing artifacts.
- `diagnostic`: For diagnostic or error-related information.

Current Stable Sub-stages:

| Public Stage | Sub-stage | Progress Unit | Description |
| --- | --- | --- | --- |
| `ocr` | `ocr_processing` | `page` | OCR page processing progress; if the provider can only return a completed state, provide the total number of pages. |
| `ocr` | `normalizing` | `step` | OCR result normalization. |
| `translation` | `translation_prepare` | `step` | Translation preparation. |
| `translation` | `domain_inference` | `step` | Document domain identification. |
| `translation` | `page_policies` | `page` | Page policies and block classification. |
| `translation` | `continuation_review` | `page` | Cross-paragraph review for continuation across columns/pages. |
| `translation` | `translation_batches` | `batch` | Main translation batch. |
| `translation` | `translation_tail_retry` | `batch` | Tail retry queue. |
| `translation` | `garbled_repair` | `page` | Candidate segment repair for garbled text. |
| `translation` | `agent_repair` | `page` | Translation result repair. |
| `translation` | `final_untranslated_recovery` | `page` | Final recovery for untranslated content. |
| `render` | `render_prepare` | `step` | Rendering preparation. |
| `render` | `render_prewarm` | `step` | Rendering preheating; typically `lane=background`. |
| `render` | `render_pages` | `page` | Page building, cleaning, overwriting, and Typst source generation. |
| `render` | `render_compile` | `step` | Typst compilation and PDF saving, which are steps that cannot be split by page. |

Progress Rules:

- For the same `stage + substage + progress.unit`, `progress.current` should not decrease.
- Do not display the progress of steps like `render_compile` as "of N pages".
- `render_prewarm` belongs to the background lane and should not obscure the main progress of `render_pages`.
- Completed events should ideally include the final `current=total` to allow the status to be restored after a refresh.

## Lifecycle

Common Workflows:

- `book`
- `ocr`
- `translate`
- `render`

Common Main Stages:

- `queued`
- `ocr_submitting`
- `ocr_processing`
- `normalizing`
- `translation_prepare`
- `translating`
- `render_prepare`
- `render_preprocess`
- `rendering`
- `saving`
- `finished`
- `failed`

## Failure Protocol

When a failure occurs, prioritize the following:

- `failure.summary`
- `failure.category`
- `failure.root_cause`
- `failure.retryable`
- `failure.suggestion`

Compatibility Fields:

- `failure_diagnostic`
- `log_tail`

If the frontend only needs the clean failure information for the task details page, prioritize:

`GET /api/v1/jobs/{job_id}/reports/failure`

Return Fields:

- `failed_stage`
- `failed_substage`
- `summary`
- `detail`
- `suggestion`
- `retryable`
- `resume_available`

This endpoint reuses the official fields in `failure` and, if necessary, falls back to the backend classifier. It does not require the frontend to parse `request_payload`, `events`, or `log_tail`.

## Resuming from a Checkpoint

Recovery Plan:

`GET /api/v1/jobs/{job_id}/actions/resume`

Return Fields:

- `can_resume`
- `job_id`
- `from_stage`
- `resume_workflow`
- `reuses_artifacts`
- `reruns_stages`
- `reason`
- `reason_code` (The machine-readable version of `reason`. It is `null` when a resume is possible. See [Error Conventions](../../api/00-Conventions/02-Authentication%20and%20Errors.md#任务操作的-409-原因) for possible values.)

Current Rules:

- If `translations_dir + source_pdf` exists: `from_stage=render`, `resume_workflow=render`, and only the rendering stage is re-run.
- If `normalized_document_json + source_pdf` exists: `from_stage=translate`, `resume_workflow=book`, and both the translation and rendering stages are re-run.
- If neither checkpoint exists: `can_resume=false`, `reason` provides the reason, and `reason_code=artifacts_missing`.
- If the task is in the `queued` or `running` state: `can_resume=false`. A resume operation (`POST`) will return a 409 in these cases, and `error.details.reason` will contain the same value.

Executing the Resume:

`POST /api/v1/jobs/{job_id}/actions/resume`

The current implementation reuses the execution contract of `actions/rerun`:

- If original rendering can be re-run: the original `job_id` is preserved, old rendering artifacts are cleared, and a `render` workflow is queued.
- If only the OCR checkpoint exists: a new `book` recovery task is created.
- If the task is still in the `queued` or `running` state, a conflict error (409) is returned, and the task must be canceled first.

## Key Takeaways

- The main endpoint for task details is `GET /api/v1/jobs/{job_id}`.
- The timeline can be found at `runtime.stage_history`.
- The event stream can be accessed at `GET /api/v1/jobs/{job_id}/progress/events`.
- The root cause of failures can be found in the `failure` field.
- `GET /api/v1/jobs/{job_id}/reports/failure` provides concise failure information.
- The status of the resume button can be checked using `GET /api/v1/jobs/{job_id}/actions/resume`.
> English translation of [docs/api/02-进度事件/02-display-stage与lane.md](../../../../../docs/api/02-进度事件/02-display-stage与lane.md). The Chinese original is authoritative.

# `display_stage` and `lane`

## `display_stage`

`display_stage` represents the major stage of the frontend display.

Allowed values:

- `ocr`
- `translation`
- `render`

The value `done` was previously listed here, but it will no longer appear. If the event cannot determine the major stage, the `display_stage` key will not be present.  In task details and lists, the `stage_snapshot` is empty for tasks in the final state (the final state is determined by the `status`, not by considering "completed" as a stage; additional information upon completion is provided in `completion_note`), as described in `backend/packages/retainpdf-jobs/src/views/job_types.rs`.

It is different from the internal `stage` used within the backend. The frontend's main status should not directly use the internal `stage`.

How to report the stage (a common agreement between the worker and the frontend):

- For OCR: uploading, processing by the service provider, and normalization, report `display_stage=ocr`; use `stage=ocr_processing` and `progress.unit=page` for the service provider's page progress.
- For translation: report `display_stage=translation` and `stage=translating`; use `progress.unit=batch` for batches; use `progress.unit=page` for page-level substages such as `continuation_review`, `page_policies`, `domain_inference`, and `garbled_repair`.
- For rendering: report `display_stage=render`, `stage=rendering`, and `progress.unit=page`; use `step` if the page progress is unavailable during Typst compilation, overlaying, or saving.

## `status` and `stage`

The `status` of a task: `queued`, `running`, `succeeded`, `failed`, `canceled`. New tasks start as `queued`, and at most `RUST_API_MAX_RUNNING_JOBS` tasks can be `running` simultaneously.  Available tasks will automatically start running.

`stage` is an internal backend stage name. Common stages include: `queued`, `startup`, `ocr_upload`, `ocr_submitting`, `ocr_processing`, `ocr_result_ready`, `normalization`, `normalizing`, `translation_prepare`, `domain_inference`, `continuation_review`, `page_policies`, `translating`, `render_prepare`, `rendering`, `compile`, `overlay`, `saving`, `finished`, `failed`, and `canceled`.  Provider-specific progress is not included in this enumeration and is represented using `provider` + `provider_stage`.

It is used for diagnostics and log categorization and is not guaranteed to be suitable for direct use as a UI major stage.

## `substage`

`substage` represents a machine-readable sub-stage, such as:

- `ocr_upload`
- `ocr_processing`
- `translation_batches`
- `continuation_review`
- `page_policies`
- `domain_inference`
- `garbled_repair`
- `render_prepare`
- `render_prewarm`
- `render_pages`
- `render_compile`

## `lane`

`lane` is used to address the issue of displaying "translation and rendering pre-processing happening concurrently."

- `main`: The main execution path for the task.
- `background`: Background auxiliary stages (e.g., rendering pre-warming: `render_prewarm`).
- `artifact`: Artifact publishing events.
- `diagnostic`: Diagnostic and failure categorization events.

Examples:

```json
{
  "display_stage": "translation",
  "stage": "translating",
  "substage": "translation_batches",
  "lane": "main"
}
```

```json
{
  "display_stage": "render",
  "stage": "rendering",
  "substage": "render_prewarm",
  "lane": "background"
}
```

The frontend should display the first entry as the main status and the second entry as the background preparation status.
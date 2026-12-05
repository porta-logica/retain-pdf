> English translation of [docs/api/01-任务/02-查询任务详情.md](../../../../../docs/api/01-任务/02-查询任务详情.md). The Chinese original is authoritative.

```text
# Query Task Details

## API Endpoint

```http
GET /api/v1/jobs/{job_id}
```

This endpoint retrieves the current snapshot of a task. The initial rendering of the page should prioritize fetching this data, followed by the integration of events. The structure of the fields is defined in the contract `[job-status.v1.schema.json](../../../../../contracts/job-status.v1.schema.json)` (`JobDetailView`).

## Current Stage: `stage_snapshot`

The current stage and progress are **only available within the `stage_snapshot`**. The top-level object does not include keys such as `display_stage`, `stage`, `substage`, `lane`, `stage_detail`, `progress`, or `background_stages`. (The backend prevents modifications to the top-level structure; older documentation incorrectly placed these fields at the top level.)

```json
{
  "job_id": "20260616120000-abcdef",
  "workflow": "book",
  "status": "running",
  "ocr_reused": false,
  "source_artifact_job_id": null,
  "stage_snapshot": {
    "display_stage": "translation",
    "stage": "translating",
    "substage": "translation_batches",
    "lane": "main",
    "stage_detail": "Translating batch 789 / 5216",
    "progress": {"unit": "batch", "current": 789, "total": 5216, "percent": 15.1}
  },
  "background_snapshots": [
    {
      "display_stage": "render",
      "stage": "rendering",
      "substage": "render_prewarm",
      "lane": "background",
      "stage_detail": "Rendering prewarm complete",
      "progress": {"unit": "step", "current": 2, "total": 3, "percent": 66.7}
    }
  ],
  "stages": {
    "ocr": {"state": "completed", "progress": {"current": null, "total": null, "percent": null}},
    "translation": {"state": "in_progress", "progress": {"unit": "batch", "current": 789, "total": 5216, "percent": 15.1}},
    "render": {"state": "pending", "progress": {"current": null, "total": null, "percent": null}}
  },
  "completion_note": null
}
```

Field Descriptions:

- `status`: `queued`, `running`, `succeeded`, `failed`, `canceled`.
- `stage_snapshot`: Represents the current main stage. This is the authoritative source for the current stage and progress. For tasks in a terminal state (success, failure, or cancellation), this value is `null`. The terminal state is indicated by the `status` field.  Do not treat `done` as a stage. Within `stage_snapshot`:
  - `display_stage`: The top-level display stage for the frontend (`ocr | translation | render`).
  - `stage`: The internal stage name used by the backend, intended for diagnostic purposes only.
  - `substage`: A machine-readable substage.
  - `lane`:  `main`.
  - `stage_detail`: Human-readable text that should not be used for logical decision-making.
  - `progress`: `{unit, current, total, percent}`. This provides the most reliable progress information.
  - `upstream_wait`:  Appears only when waiting for rate limiting by a service provider (see details below).
- `background_snapshots`: Represents background stages that are running concurrently (e.g., `render_prewarm`). The `lane` is `background`, and the structure is the same as `stage_snapshot`.
- `stages`: Contains the `state` and `progress` for each of the three main stages (`ocr`, `translation`, `render`). The possible values for `state` are: `pending`, `queued`, `in_progress`, `completed`, `failed`, `skipped`, `reused`.
- `completion_note`: Contains additional information for tasks in a terminal state (e.g., "N content blocks remain untranslated"). This field is `null` for tasks that complete normally.  It is not a stage field.

### OCR Reuse and OCR Subtasks

- Both `ocr_reused` and `source_artifact_job_id` are always included. If OCR is reused from another task, `ocr_reused` is `true` and `stages.ocr.state` is `"reused"`. Do not infer reuse based on the absence of OCR events or the current stage.
- When OCR runs in a subtask (e.g., GLM-OCR recognizes pages and sends them to translation), `stages.ocr.state` follows the subtask: If the subtask is running, `stages.ocr.state` is `in_progress` (even if translation has started). If the subtask succeeds, `stages.ocr.state` is `completed`. Failure, cancellation, or interruption of the parent task will set `stages.ocr.state` to `failed`. Only `completed` (or `reused`) indicates that the OCR output from this task can be used for subsequent translations. If the OCR subtask succeeds but the parent translation fails, the parent task remains in the `completed` state. Prior to 2026-11-02, the stage order was used for inference, which sometimes displayed `completed` prematurely.
- `ocr_job`: Contains a summary of the OCR subtask (`job_id`, `status`, `trace_id`, `provider_trace_id`, `detail_path`, `detail_url`). This field is `null` if there is no subtask.

## Other Fields

| Field | Description |
|---|---|
| `request_payload` | Parsed request payload, sanitized: Inline secrets (`ocr.mineru_token`, `ocr.paddle_token`, `translation.api_key`) are always empty strings. Whether they are configured is indicated by the `*_configured` flag. `credential_ref` is an opaque identifier that can be echoed. |
| `trace_id`, `provider_trace_id` | Trace identifiers |
| `timestamps` | `created_at`, `updated_at`, `started_at`, `finished_at`, `duration_seconds` |
| `links` | `self_*`, `artifacts_*`, and `artifacts_manifest_*` (all point to `/jobs/{job_id}/files`), `events_*`, `cancel_*`, `*_path` is a relative path, and `*_url` is an absolute URL. |
| `actions` | Button links: `open_job`, `open_artifacts`, `cancel`, `download_pdf`, `open_markdown`, `open_markdown_raw`, `download_bundle`, `resume` (resumes the `actions/resume` endpoint; the old alias `rerun` and its URL were removed on 2026-11-25). Each is in the format `{enabled, method, path, url}`. |
| `artifacts` | Links and readiness status for deliverables: `pdf_ready`, `markdown_ready`, `bundle_ready`, `pdf_url`, `markdown_url`, `markdown_images_base_url`, `bundle_url`, `normalized_document_url`, `normalization_report_url`, and the objects `pdf`, `markdown`, `bundle`, `normalized_document`, and `normalization_report` (containing `ready`, `path`, `url`, `content_type`, `file_name`, and `size_bytes`). Address rules are described in [Download Overview](../07-Artifact%20Downloads/01-Download%20Overview.md). |
| `artifacts_display` | A list of deliverables for direct display in the UI: `key`, `label`, `ready`, `kind`, `file_name`, `size_bytes`, `download_url` (which is `null` if not ready). |
| `book_summary` | Summary of the book: `title`, `authors`, `page_count`, `source_language`, `target_language`, `source_file_name`, `cover_url`, `thumbnail_url`, `file_size_bytes`, `document_id` (the book ID; the original and cover image are located under `/documents/{document_id}/files/`). This field is `null` if the book cannot be found, and `cover_url` and `thumbnail_url` are also `null`. |
| `contracts` | Stage boundary deliverable readiness checks (see below). |
| `ocr_provider_diagnostics` | OCR provider diagnostics (last known classification errors, HTTP status codes, error codes, etc.). This field is `null` if no errors have occurred. |
| `runtime` | Runtime projection (e.g., retry timeline). |
| `failure` | The formal failure object (see [Failure Structure](../08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md). This field is `null` if no failure has occurred. |
| `failure_diagnostic` | A compatibility projection for older clients. This field is derived from `failure` if the `failure` field is present; new code should read `failure` directly. |
| `error` | The original error message (sanitized). |
| `normalization_summary` | A lightweight summary from `document.v1.report.json`: `provider`, `detected_provider`, `provider_was_explicit`, `pages_seen`, `blocks_seen`, `document_defaults`, `page_defaults`, `block_defaults`, `schema`, `schema_version`, `page_count`, `block_count`. For the full report, download `artifacts.normalization_report`. |
| `glossary_summary` | Information about the glossary used for this task and the number of entries ( `enabled`, `glossary_id`, `glossary_name`, `entry_count`, `resource_entry_count`, `inline_entry_count`, `overridden_entry_count`, `source_hit_entry_count`, `target_hit_entry_count`, `unused_entry_count`, `unapplied_source_hit_entry_count`). This is read from `translation-manifest.json` and is `null` if no glossary is used; it is also `null` for tasks that only re-render. This represents a snapshot of glossary usage for the task, not the glossary itself. |
| `invocation` | How the worker was invoked: `stage`, `input_protocol` (currently always `stage_spec`), `stage_spec_schema_version` (e.g., `translate.stage.v1`). |
| `translation_request_recovery` | Status of the translation request journal (`status`, `journal_ready`, `unresolved_dispatches`, `active_ambiguous_request_keys`, `historical_ambiguous_request_keys`, `requires_confirmation`, `supported_retry_policies`, `detail`). If `requires_confirmation` is `true`, you must include `ambiguous_request_policy=accept_duplicate_risk` when retrying the translation (see [Stage Retry](../06-Stage%20Operations/02-retry-stage.md). |
| `log_tail` | The last few lines of the log (sanitized). |

### Stage Readiness Checks: `contracts`

The `contracts.schema_version` is now `job_stage_contracts.v1`. `contracts.stages[]` contains the deliverable readiness checks performed by Rust for several stage boundaries. The frontend can use this information to explain "why a task cannot proceed" or "why a worker reported success but the task was marked as failed."

| `stage` | Requirement |
|---|---|
| `ocr_ready_for_translation` | `source_pdf` and `normalized_document_json` must be present. `layout_json` is optional, but if it exists, it must also be present. |
| `translation_ready_for_render` | `source_pdf`, `translations_dir`, and `translation_manifest_json` are required. Tasks with checkpoints also require that the `translation_checkpoint_json` be in a completed or submitted state (checkpoints in progress cannot be rendered). This ensures compatibility with older tasks that do not use checkpoints. |
| `render_complete` | `output_pdf` and `summary` are required. |

Each deliverable item has the following fields: `artifact_key`, `required`, `ready`, `relative_path`, and `detail` (the reason for not being ready). The `payload.contracts` in failure events (`failure_classified`, `job_terminal`) also has this structure.

## Frontend Rules

- Display the main stage in the status card using `stage_snapshot.display_stage` (when `lane=main`). If `stage_snapshot` is `null`, display the terminal state based on the `status` field.
- Read the progress from `stage_snapshot.progress.unit`, `stage_snapshot.progress.current`, `stage_snapshot.progress.total`, and `stage_snapshot.progress.percent`.
- `stage_detail` is displayed for informational purposes only and should not be used for decision-making.
- The current stage is determined by the `stage_snapshot` in the details view or the list view, not by replaying events from the event stream (`progress/events`).
- After a page refresh, do not rely solely on replaying events; use the initial snapshot to restore the state.
- The availability of buttons is determined by `actions.*.enabled`, `artifacts.*.ready`, and `artifacts_display[].ready`. The available stage operations are determined by the `[GET /jobs/{job_id}/actions](../06-Stage%20Operations/01-stage-actions.md)` endpoint.

## Upstream Wait: `stage_snapshot.upstream_wait`

Starting on 2026-11-23 (only additions, no changes): When a translation or OCR request is rate-limited (HTTP 429), overloaded (529), or temporarily unavailable (503) by a service provider, and the task is waiting for a retry or back-off, a `upstream_wait` field is added to the `stage_snapshot`. This field disappears when all waiting requests have completed. The progress numbers and `stage_detail` remain unchanged. The `stage_snapshot` also includes this field for tasks listed in the task list (`include_live_stage` is enabled).

```json
"stage_snapshot": {
  "display_stage": "translation",
  "stage": "translating",
  "substage": "translation_batches",
  "lane": "main",
  "stage_detail": "Translated 96 / 408 blocks · 9 / 48 pages completed",
  "progress": {"unit": "block", "current": 96, "total": 408, "percent": 23.5},
  "upstream_wait": {
    "provider": "deepseek",
    "http_status": 429,
    "reason": "rate_limited",
    "code": "rate_limit_exceeded",
    "retry_after_s": 30.0,
    "wait_source": "retry_after",
    "attempt": 1,
    "max_attempts": 2,
    "started_at": "2026-11-23T00:00:00.000Z",
    "until": "2026-11-23T00:00:30.000Z"
  }
}
```

- `provider`: Translation providers: `openai`, `anthropic`, `deepseek`, `zhipu`, `qwen`, `opencode`, or `custom` (determined by the domain of the base URL). OCR providers: `paddle`, `mineru`, or `glm_ocr`.
- `reason`: `rate_limited` (429), `overloaded` (529), or `unavailable` (503). `code` is the upstream error code and is never `null`.
- `retry_after_s`, `wait_source` (either the `retry_after` from the response header or the back-off implementation), `attempt`, `max_attempts`, and `until` (the estimated time until the wait is over). If multiple requests are waiting for the same stage, this information reflects the most recent wait.
- For HTTP 5xx errors, timeouts, or connection errors, the status remains as "retrying" and does not trigger the `upstream_wait` field. The contract for this is `job-status.v1`'s `UpstreamWaitView`.

Frontend Rules: The `upstream_wait` field should display the message "Waiting for the service provider (may include the provider name and the `until` countdown)" when present. If the field is not present, display the progress normally. Even if the `until` time has passed but the field is still present (because the request hasn't returned yet), display the "waiting" message. Do not use the presence of this field to determine if the task is hung.
```
> English translation of [docs/core/rust_api/11-阶段事件与失败协议.md](../../../../../docs/core/rust_api/11-阶段事件与失败协议.md). The Chinese original is authoritative.

# Stage Events and Failure Protocol

> Addresses have been reorganized into 8 categories (new addresses such as `/jobs/{job_id}/progress/events`, `/jobs/{job_id}/reports/failure`, `/jobs/{job_id}/actions/resume`), and the corresponding old addresses have been removed on 2026-10-18 (returning 404). This document has been updated to use the new addresses. See the mapping between old and new addresses in [Task Interface Classification](../../api/01-Jobs/04-Job%20Endpoint%20Categories.md). For a complete list of interfaces, see [Interface Directory](../../api/00-API%20Index.md).

This document defines the boundaries of stage events, progress events, and failure objects between the Rust API and the Python worker.

The goal is to prevent the frontend from inferring the state based on `message`, `log_tail`, or stdout text.

## 1. Three Layers of Event Sources

Currently, there are three layers of events:

1.  Python raw pipeline events
    *   File: `DATA_ROOT/jobs/{job_id}/logs/pipeline_events.jsonl`
    *   Writer: Python OCR / translation / render worker
    *   Purpose: Granular progress within a stage, artifact publishing, failure context

2.  Rust DB events
    *   Table: SQLite `events`
    *   Writer: Rust job runner
    *   Purpose: Job creation, status changes, terminal states, compatibility with old events

3.  Rust API canonical events
    *   Interface: `GET /api/v1/jobs/{job_id}/progress/events`
    *   Assembler: `services/jobs/progress/live_stage`
    *   Purpose: A public event stream that the frontend and third parties should consume.

The frontend only consumes the third layer. The first and second layers are internal to the backend.

## 2. Python Raw Event Contract

When Python writes to `pipeline_events.jsonl`, it must include these fields:

```json
{
  "job_id": "job-123",
  "seq": 12,
  "ts": "2026-05-28T10:12:33Z",
  "created_at": "2026-05-28T10:12:33Z",
  "level": "info",
  "user_stage": "translation",
  "stage": "translating",
  "substage": "translation_batches",
  "stage_detail": "已完成第 18/55 批翻译" (Completed the 18th of 55 translation batches),
  "event_type": "stage_progress",
  "semantic_event_type": "progress",
  "message": "已完成第 18/55 批翻译" (Completed the 18th of 55 translation batches),
  "progress_current": 18,
  "progress_total": 55,
  "progress_unit": "batch",
  "provider": "",
  "provider_stage": "",
  "elapsed_ms": 193822,
  "payload": {}
}
```

Field Rules:

*   `user_stage`
    Python-side coarse stage, only allowed: `ocr | translation | render | done`.
*   `stage`
    Python internal machine stage, such as `translating`, `render_preprocess`.
*   `substage`
    Machine-readable substage, which is the core field for the frontend's state semantics.
*   `stage_detail`
    Short text for the user.
*   `message`
    Log text, for human consumption only; do not carry machine semantics.
*   `progress_current` / `progress_total` / `progress_unit`
    Must be aligned with the current `user_stage + substage`.
*   `semantic_event_type`
    Python's semantic normalization of old `stage_progress` / `artifact_published` events. Rust will still perform a secondary canonicalization.
*   `payload`
    Can only contain extended data, not main semantics.

The following events are prohibited:

```json
{
  "user_stage": "translation",
  "stage": "translating",
  "message": "render payload prewarm: ready"
}
```

Correct way to write:

```json
{
  "user_stage": "render",
  "stage": "render_preprocess",
  "substage": "render_prewarm",
  "message": "render payload prewarm: ready"
}
```

## 3. Stable Substage Table

| `user_stage` | `stage`         | `substage`           | `progress_unit` | Description                                 |
| :---------- | :-------------- | :------------------- | :-------------- | :------------------------------------------ |
| `ocr`       | `ocr_processing` | `ocr_processing`     | `page`          | OCR page progress.                         |
| `ocr`       | `normalizing`   | `normalizing`        | `step`          | OCR result normalization.                   |
| `translation` | `translation_prepare` | `translation_prepare` | `step`          | Translation preparation.                    |
| `translation` | `domain_inference` | `domain_inference`   | `step`          | Domain inference.                           |
| `translation` | `page_policies` | `page_policies`      | `page`          | Page policies and block classification.      |
| `translation` | `continuation_review` | `continuation_review` | `page`          | Cross-page continuity review.                |
| `translation` | `translating`   | `translation_batches`  | `batch`         | Main translation batch.                     |
| `translation` | `translating`   | `translation_tail_retry` | `batch`         | Tail retry queue.                            |
| `translation` | `garbled_repair` | `garbled_repair`      | `page`          | Garbled text repair.                        |
| `translation` | `agent_repair`  | `agent_repair`       | `page`          | Translation result repair.                   |
| `translation` | `final_untranslated_recovery` | `final_untranslated_recovery` | `page`          | Final recovery of untranslated text.         |
| `render`     | `render_prepare` | `render_prepare`     | `step`          | Render preparation.                         |
| `render`     | `render_preprocess` | `render_prewarm`      | `step`          | Render prewarm.                              |
| `render`     | `rendering`     | `render_pages`       | `page`          | Page-by-page rendering, background cleanup, Typst source building. |
| `render`     | `rendering`     | `render_compile`      | `step`          | Typst compilation and PDF saving.              |

When adding a new substage, you must synchronize the following:

*   Python: `backend/base/retainpdf_base/events.py` (retainpdf-base package)
*   Rust: `models/job/stage.rs`
*   Rust API tests: `src/api_tests/jobs_query.rs`
*   Python protocol tests: `devtools/tests/translation/test_pipeline_events_protocol.py`
*   This document

## 4. Rust Canonical Event Contract

The events returned by the Rust API are not the original Python events, but canonical events.

Example of external fields:

```json
{
  "job_id": "job-123",
  "seq": 24,
  "ts": "2026-05-28T10:12:33Z",
  "created_at": "2026-05-28T10:12:33Z",
  "level": "info",
  "lane": "main",
  "stage": "translation",
  "substage": "translation_batches",
  "stage_detail": "已完成第 18/55 批翻译" (Completed the 18th of 55 translation batches),
  "event": "stage_progress",
  "event_type": "progress",
  "raw_event_type": "stage_progress",
  "progress": {
    "unit": "batch",
    "current": 18,
    "total": 55,
    "percent": 32.72727272727273
  },
  "message": "已完成第 18/55 批翻译" (Completed the 18th of 55 translation batches),
  "payload": {
    "raw_stage": "translating",
    "raw_user_stage": "translation",
    "raw_event_type": "stage_progress"
  }
}
```

The public `stage` only expresses the frontend display layer:

*   `ocr`
*   `translation`
*   `render`
*   `done`

The public `event_type` only expresses the event type:

*   `progress`
*   `artifact`
*   `terminal`
*   `error`
*   `diagnostic`

`user_stage` is an internal source field and is hidden by default in the API output. The frontend should not depend on it.

## 5. Lane Rules

`lane` is used to solve the problem of "background events overriding the main status".

*   `main`
    Main progress. Can be displayed on the status card.
*   `background`
    Background preheating, cache building, etc. Cannot override the main stage.
*   `artifact`
    Artifact publishing. Cannot override the main stage.
*   `diagnostic`
    Diagnostic and error auxiliary information.

Current fixed rules:

*   `substage=render_prewarm` -> `lane=background`
*   `event_type=artifact` -> `lane=artifact`
*   `event_type=diagnostic` or failure auxiliary events -> `lane=diagnostic`
*   Other progress events -> `lane=main`

## 6. Stage Snapshot

`GET /api/v1/jobs/{job_id}` and the list interface will return the authoritative `stage_snapshot`, `background_snapshots`, and `stages`.

Selection rules:

*   Only select the main stage from `lane=main`.
*   `artifact` and `background` events cannot override the main stage.
*   `render_prewarm` events, which are render preheating during translation, will be included in `background_snapshots`.
*   The `render_pages` page-level progress is prioritized for display in the render stage; `render_compile` is a step-level progress and cannot be disguised as "N pages total".
*   If a failure occurs, if there is no progress in the terminal event, the last trusted progress will be preserved.
*   When `status=succeeded|failed|canceled`, `stage_snapshot=null`, and the terminal state is only expressed by the `status`.
*   `display_stage=done` never appears.
*   `stages.ocr.state`: The state of the sub-tasks ( `<task>-ocr`) that OCR is delegated to is determined by the sub-task's status, not by the order of stages. When OCR and translation are parallel, if the sub-task is not complete, the status is `in_progress` (even if translation has started); if the sub-task fails, is canceled, or is stopped along with the parent task, the status is `failed`; only `completed` (or `reused`) indicates that this OCR can be reused (starting on 2026-11-02; previously, translation would show `completed` at the beginning).

The `stage_snapshot.progress` in the details interface is the current snapshot:

```json
{
  "current": 120,
  "total": 533,
  "percent": 22.5140712945591,
  "unit": "page"
}
```

The frontend only reads the `stage_snapshot` of the details interface when refreshing the page to determine the current stage; the event stream is only used for history, debugging, and timelines, and is not used to select the current stage. `stage_detail` is only for text, and `stage` is only for the internal machine stage of the backend.

`stage_snapshot.upstream_wait` (starting on 2026-11-23, optional): This will appear when the request is waiting for a service provider to limit the rate (429/529/503). It is taken from the `upstream_wait` in the payload of the selected main-line event (durable events have `upstream_wait` in `payload.observation.upstream_wait`). If it is null or not present, it will not appear. The worker will re-send a `stage_progress` event with the same progress as the previous one when the waiting starts and when all waiting ends (only the `message` is changed, and the `payload` has `upstream_wait` / `upstream_wait_transition`). Therefore, the selection rules and progress monotonicity are not affected. See [Query Task Details](../../api/01-Jobs/02-Get%20Job%20Details.md#服务商限流等待stage_snapshotupstream_wait) for details on the fields, and see `pipeline-stdout.v1` for the stdout protocol `stage_observation_event.upstream_wait`.

## 7. Progress Monotonicity

The Python writer maintains monotonic progress based on `(user_stage, substage, progress_unit)`.

Requirements:

*   `progress_current` must not decrease under the same key.
*   Different substages can be counted independently, such as `render_pages` and `render_compile`.
*   `render_prewarm` is a background step and does not participate in the main rendering page count.
*   New tasks or retried tasks must re-write events and cannot reuse events from old tasks.

The scope of `seq` (2026-11-26, status management Z5 / S29):

*   The `seq` of Python = the number of non-empty lines when the events file is opened + 1, incrementing by 1 each time an event is sent (in `retainpdf_base/events.py`). When a task directory is resumed, the count continues from the file.
*   Before opening the events file for appending, the last incomplete line must be truncated (occurs when the process is killed while writing a line), following the `_load_existing_state` in the translation request log.  Previously, it was not truncated: an incomplete line and the next line would be merged, resulting in the number of lines being one less than the used `seq`. When a task is resumed for the second time, the `seq` sent will be repeated.
*   Each line is first written to disk (with a newline, a single `write`) and then written to stdout; the truncated incomplete line has never been to Rust, so reusing its `seq` will not cause regression.
*   Rust only checks the `seq` of stage transitions (`stage_transition`, `stage_progress`): the `producer_seq` must be strictly increasing within the same (task, attempt, stage) (in `db/pipeline/stages.rs`). Python's `seq` is a linear increase for the entire file, so it satisfies this requirement.
*   Power outages (not process termination) may cause a few lines that have been written to stdout but not yet flushed to disk to be lost. The `seq` after these lines will be smaller than what Rust has seen. Each line of the events file is fsync, which is too expensive, so it is not implemented.

## 8. Failure Protocol

The official failure object is `failure` in the job detail.

Example:

```json
{
  "failed_stage": "translation",
  "provider": "translation",
  "provider_stage": "continuation_review",
  "failure_code": "upstream_timeout",
  "failure_category": "timeout",
  "provider_code": null,
  "summary": "翻译阶段超时" (Translation stage timeout),
  "root_cause": "provider timed out",
  "retryable": true,
  "upstream_host": "api.deepseek.com",
  "suggestion": "从断点恢复任务" (Resume the task from the breakpoint),
  "last_log_line": "request timed out",
  "raw_excerpt": "timeout"
}
```

Field Hierarchy:

*   `failed_stage`
    Public failure stage, prioritize `ocr | translation | render | done`.
*   `provider` / `provider_stage`
    Belongs to the upstream or internal substage.
*   `failure_code`
    Stable machine code.
*   `failure_category`
    Coarse-grained error category.
*   `provider_code`
    Upstream provider's original error code.
*   `summary` / `root_cause` / `suggestion`
    Readable information for the frontend and operators.
*   `raw_excerpt`
    De-identified raw excerpt.

`failure_diagnostic` is a compatibility projection and is not a target for writing new code.

When the frontend needs clean failure information, use the following interface:

`GET /api/v1/jobs/{job_id}/reports/failure`

This interface also exposes the optional `render_diagnostics`. The data source is the `artifacts/pipeline_summary.json` file's field with the same name, which currently mainly records fallback behavior in the rendering stage, such as `typst_cover_fallback_pages` and `typst_cover_fallback_items`. These fields are used to locate the pages and blocks that failed to be deleted physically and were replaced with a Typst background, but they are not used for failure classification and do not change the semantics of `failed_stage` / `retryable` / `resume_available`.

## 9. Acceptance Criteria

Changes to the event and failure protocol must meet the following criteria:

*   The frontend should not infer stages based on `message`.
*   Render-related events should not contain `user_stage=translation`.
*   `render_prewarm` should not override the main rendering progress.
*   The `progress/events` output should only expose the public `stage` and stable `substage`.
*   The `progress` in `/jobs/{job_id}` should be the final snapshot that is available after a refresh.
*   Failure information should come primarily from `failure`, not from `log_tail` or stdout text.

## 10. Corresponding Code

Python writing:

*   `backend/base/retainpdf_base/events.py`
*   `backend/translation-classic/retainpdf_translation_classic/workflow/stages.py`
*   `backend/translation/retainpdf_translation/llm/domain_context.py`
*   `backend/pipeline/retainpdf_pipeline/render/source/prewarm.py`
*   `backend/pipeline/retainpdf_pipeline/render/source/prewarm_payload.py`
*   `backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_runner.py`

Rust reading and canonicalization:

*   `backend/packages/retainpdf-jobs/src/progress/live_stage/pipeline_events.rs`
*   `backend/packages/retainpdf-jobs/src/progress/live_stage/canonical_events.rs`
*   `backend/packages/retainpdf-jobs/src/progress/live_stage.rs`
*   `backend/packages/retainpdf-core/src/models/job/stage.rs`

Tests:

*   `backend/pipeline/devtools/tests/translation/test_pipeline_events_protocol.py`
*   `backend/api/src/api_tests/jobs_live_stage.rs`
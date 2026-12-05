> English translation of [docs/api/02-进度事件/01-事件总览.md](../../../../../docs/api/02-进度事件/01-事件总览.md). The Chinese original is authoritative.

# Overview of Events

> The endpoint address has been reorganized into 8 categories (new address: `/jobs/{job_id}/progress/events`). The corresponding old addresses will be removed on 2026-10-18 (returning a 404). See [Task Interface Classification](../01-Jobs/04-Job%20Endpoint%20Categories.md) for a mapping of old and new addresses.

## Endpoint

```http
GET /api/v1/jobs/{job_id}/progress/events
```

This event stream displays the task history and granular progress. **The current stage and progress are based on the task details and the `stage_snapshot` in the list; do not infer the current stage from the events** (see [Querying Task Details](../01-Jobs/02-Get%20Job%20Details.md)). This endpoint is also used for OCR-only tasks. The schema is defined in `contracts/job-events.v2.schema.json`.

Starting November 24, 2026, this document combines sections 6, "Events," from `docs/core/api/index.md` and the "Job Events" section from `backend/api/docs/api-spec/runtime-and-events.md`. Information on how events are stored, merged from various sources, and reconstructed can be found in [Event Cursor v2 Design](../../core/api/event-feed-v2.md).

## Pagination: Cursor

| Parameter | Description |
|---|---|
| `start` | Specifies the starting point for the first page: `tail` (default, the most recent page) or `head` (from the beginning, for retrieving the entire history). |
| `cursor` | Used for continuing from the previous page. Pass the `next_cursor` returned by the previous request unchanged. Cannot be used with `start`. |
| `limit` | 1 to 500 (default: 500). Values outside this range will result in a 400 error (without a silent notification). |

The `offset` parameter is not supported. Values outside the allowed range for other parameters will also result in a 400 error. The response includes a `data` section:

```json
{ "protocol_version": 2, "items": [ … ], "next_cursor": "…", "has_more": false, "limit": 500 }
```

- On the frontend: Retrieve the first page using `tail`, and then use `next_cursor` to incrementally retrieve new events. When the task is complete or you want to view the entire history, start from `start=head` and continue until `has_more` is `false`.
- Each page "pins" an upper limit at the beginning: This page will not include events that occurred after the request was initiated. The next request will include them. Even if events arrive later, their timestamps may be earlier, and they will appear in the next batch. The initial `tail` page always has `has_more: false` (only reads up to the snapshot boundary).
- Each event has a unique `event_id`; `seq` represents the delivery position. Sorting is done by time, and de-duplication is done by `event_id`. Do not construct the cursor using `event_id` or `seq` directly.
- `410`, `error.code = "EVENT_CURSOR_EXPIRED"`: This indicates that the event history has been rebuilt (the source file has been changed, truncated, or cleaned up due to retention policies). In this case, the event window for this task needs to be cleared and re-retrieved from `head` or `tail`. Invalid cursor formats or values exceeding the current upper limit will result in a 400 error. Errors such as the task not existing will return the original 404/409 errors before parsing the cursor.

## Event Structure

```json
{
  "created_at": "2026-06-16T12:00:00Z",
  "seq": 1234,
  "display_stage": "translation",
  "stage": "translating",
  "substage": "translation_batches",
  "lane": "main",
  "event_type": "progress",
  "stage_detail": "Translating batch 789 out of 5216",
  "message": "translation batch progress",
  "progress": {
    "unit": "batch",
    "current": 789,
    "total": 5216,
    "percent": 15.1
  }
}
```

## Field Descriptions

Based on `backend/packages/retainpdf-core/src/models/view.rs`'s `JobEventRecord` and `backend/packages/retainpdf-jobs/src/progress/live_stage/canonical_events.rs`:

- `event_id`: A unique identifier for the event, used for de-duplication.
- `job_id`, `seq`, `ts`, `created_at`, `level`. `seq` represents the delivery position within this task and is used for sorting. If `seq` is not available, `created_at` is used.
- `display_stage`: The user-facing stage (e.g., "ocr", "translation", "render"). This key is **not present** if the stage cannot be determined (the event will not contain "done").
- `stage`: The internal backend stage (e.g., "ocr_processing", "translating", "rendering"), used for diagnostics. Do not use this directly as the UI stage.
- `substage`: A machine-readable sub-stage (see [display_stage and lane](02-display-stage%20and%20lane.md)).
- `lane`: `main`, `background` (for rendering pre-warm), `artifact` (artifact publishing), `diagnostic` (diagnostics, failure classification). Only `main` is recognized for the main state.
- `event_type`: A normalized type, including only "progress" (originally "stage_progress", "stage_transition"), "artifact" ("artifact_published"), "terminal" ("job_terminal"), "error" ("failure_classified", or level is "error"), and "diagnostic" (everything else).
- `raw_event_type`: The original type written by the worker (e.g., "stage_transition", "artifact_published"). For new code, use `event_type` instead of the deprecated `event` alias.
- `provider`, `provider_stage`: Service-specific progress (e.g., "mineru_upload", "paddle_running"). These are not part of the official stage enumeration.
- `progress`: The only official progress object: `{unit, current, total, percent}`. `unit` can be one of "page", "batch", "block", "step", "percent", or "none". `percent` is only provided when `total` is present. The top-level `progress_current`, `progress_total`, and `progress_unit`, as well as `user_stage`, are not serialized. The raw values are found in `raw` (`source_kind`, `source_seq`, `stage`, `user_stage`, `event_type`) or `payload.raw_user_stage`.
- `message` / `stage_detail`: Human-readable text, not used for decision-making.
- `payload`: The original structured content, sanitized before being exposed. For failed tasks, the "failure_classified" and "job_terminal" events in the `payload.contracts` section include the `job_stage_contracts.v1` details, allowing you to understand from the event stream which artifacts are missing.

## Frontend Rules

- Sort by `seq`.
- Within the same `display_stage + substage + progress.unit`, prioritize the most recent event.
- For the main state, select `lane=main`.
- Pre-processed background events are displayed in a secondary area and do not overlap the main stage.
- Do not use the `message` field to determine the stage.

## Events and Progress Snapshots for OCR Subtasks

- The event stream combines events from three sources: events from the core library, `pipeline_events.jsonl`, and events from the OCR subtask `{job_id}-ocr`. The events from the subtask are associated with the parent task's `job_id`. `payload.source_job_id` is the subtask ID, and `payload.source_event` is the original event from the subtask.
- When a task is completed, the historical events are retained. Do not only wait for the last "finished" event.

- The event stream of the parent task is merged with the events of its OCR subtask (`artifacts.ocr_job_id` points to the task). This allows display of "page n/m" during OCR.
- Starting November 20, 2026, only subtasks with the process type of "ocr" are merged. Previously, tasks that reused OCR artifacts would sometimes report the parent task as the `ocr_job_id`, causing the entire history of the parent task to be merged. This has been corrected. The event projection version has been upgraded, and existing projections will be rebuilt.
- The three fields `progress_current`, `progress_total`, and `progress_unit` in the task details are taken from the **same** event. If a numerical value is present in the current event, the entire event is used. Otherwise, the entire event with the most recent numerical progress value is used. The numerical value and the unit are not mixed from different events.

## Service Provider Rate Limiting Waiting Events (November 23, 2026)

When a request is rate-limited (429), overloaded (529), or temporarily unavailable (503) by the service provider, two `event_type=progress` events are added (only added, not modified) to the event stream:

- Start waiting: `payload.observation.upstream_wait` contains the waiting information (fields are described in [Querying Task Details](../01-Jobs/02-Get%20Job%20Details.md#服务商限流等待stage_snapshotupstream_wait]), `payload.observation.upstream_wait_transition = "started"`, and the `message` is something like "Service provider rate limit, waiting (deepseek HTTP 429, will retry in approximately 30 seconds)".
- End waiting: `upstream_wait = null`, `upstream_wait_transition = "ended"`, and the `message` is "Service provider rate limit wait ended, continuing the request".

Both events preserve the current stage's most recent progress: `stage`, `substage`, `progress`, and `stage_detail` remain the same, and the progress will not regress. Only one pair of events exists for multiple requests waiting in the same stage. During the waiting period, other progress events will also include `upstream_wait` in their `payload.observation`. To determine if a task is currently waiting, read the `stage_snapshot.upstream_wait` field in the task details; do not attempt to reconstruct this information from the event stream.
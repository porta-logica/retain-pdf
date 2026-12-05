> English translation of [docs/core/rust_api/03-事件流接口.md](../../../../../docs/core/rust_api/03-事件流接口.md). The Chinese original is authoritative.

# Event Stream API

This is a compatibility entry point for older links. The second event protocol is no longer being maintained.

There are now two ways to access the event stream:

- For frontend and third-party integrations: See [02-任务详情与事件.md](./02-任务详情与事件.md)
- For cursor v2, preservation, and migration: See [事件 v2](../api/event-feed-v2.md)
- For the internal Rust/Python protocol: See [11-阶段事件与失败协议.md](./11-%E9%98%B6%E6%AE%B5%E4%BA%8B%E4%BB%B6%E4%B8%8E%E5%A4%B1%E8%B4%A5%E5%8D%8F%E8%AE%AE.md)

## API Endpoint

Main task event stream:

`GET /api/v1/jobs/{job_id}/progress/events?start=tail&limit=50`

OCR sub-task events are merged into this main task event stream. OCR-only tasks (with `workflow=ocr`) also use the same endpoint. The original `/events` and `/ocr/jobs/{job_id}/events` endpoints have been removed as of 2026-10-18.

The response is always wrapped as follows:

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "protocol_version": 2,
    "items": [],
    "limit": 50,
    "next_cursor": "<opaque cursor>",
    "has_more": false
  }
}
```

The frontend should read from `data.items`, not the top-level `items`.
To retrieve the complete history, use `start=head`. For subsequent requests, pass the value of `cursor=data.next_cursor` as is. Do not use `offset` or construct the cursor yourself from `seq`. When `EVENT_CURSOR_EXPIRED` (HTTP 410) occurs, rebuild the task event window. The API and the first-party client must be upgraded together.

## Current Schema

The `progress/events` endpoint returns a Rust canonical event:

- `event_id`: A stable, unique identifier; `seq` is only used for delivery order.
- `display_stage`: A public stage, intended for display in the frontend; `stage` preserves the original stage.
- `substage`: A machine-readable sub-stage.
- `lane`: `main | background | artifact | diagnostic`.
- `event_type`: `progress | artifact | terminal | error | diagnostic`.
- `progress`: A public progress object.
- `message`: A human-readable log message that should not be used as the basis for machine decision-making.

The `progress_current` / `progress_total` / `progress_unit` fields mentioned in older documentation are internal source fields. The new frontend should prioritize reading the `progress` object.
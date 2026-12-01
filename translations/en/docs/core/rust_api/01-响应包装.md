> English translation of [docs/core/rust_api/01-响应包装.md](../../../../../docs/core/rust_api/01-响应包装.md). The Chinese original is authoritative.

# Rust API Response Packaging

## 1. Top-Level Structure

The Rust API currently uses a unified response packaging format.

Successful response:

```json
{
  "code": 0,
  "message": "ok",
  "data": {}
}
```

Failure response:

```json
{
  "code": 400,
  "message": "Specific error message"
}
```

The reading rules are simple:

- `code = 0` indicates success.
- `message` is for human consumption.
- Business data is always in the `data` field.

## 2. Common Pitfalls

Many blank pages, empty lists, and situations where fields "exist on the backend but are not displayed on the frontend" are often not due to the API not returning data, but rather to incorrect reading paths.

Typical error:

```json
{
  "items": [...]
}
```

This is not the structure of the current Rust API.

The correct structure is:

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "items": [...]
  }
}
```

In other words:

- You should not read `response.items`.
- You should not read `response.data.items`, especially if your HTTP client has an additional layer of objects.
- You should ultimately read the `data` field in the API response body.

## 3. Specific Example of an Event Stream API

`GET /api/v1/jobs/{job_id}/progress/events?start=tail&limit=50`

The actual return structure is:

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "protocol_version": 2,
    "items": [
      {
        "event_id": "<stable event identity>",
        "job_id": "20260404150516-75857c",
        "seq": 1,
        "ts": "2026-04-04T15:05:16Z",
        "level": "info",
        "stage": "queued",
        "event": "job_created",
        "message": "任务已创建",
        "payload": {
          "stage": "queued",
          "status": "queued",
          "workflow": "book"
        }
      }
    ],
    "limit": 50,
    "next_cursor": "<opaque cursor>",
    "has_more": false
  }
}
```

The key points are:

- The array of events is in `data.items`.
- `limit` is in `data.limit`.
- Use `data.next_cursor` for the next batch of requests, and `data.has_more` determines whether to continue the current batch.
- The old `offset` has been removed; see [Event v2](../api/event-feed-v2.md) for how to recover from a 410 `EVENT_CURSOR_EXPIRED` error.

## 4. Recommended Frontend Unpacking Order

Whether it's task details, lists, or event streams, it is recommended to follow this order:

1. First, check the HTTP status code.
2. Then, check the `code` field in the response body.
3. If `code === 0`, then read the `data` field.
4. Never directly assume that business fields are at the top level.

## 5. Suitable Logic for Direct Implementation in Frontend

- If the HTTP status code is not `2xx`, handle it as a network or service error.
- If the HTTP status code is `2xx` but `code !== 0`, handle it as a business error.
- If `code === 0` and `data == null`, handle it as "success, but no business payload."
- If a field should be in `data.xxx`, do not look for it at the top level.
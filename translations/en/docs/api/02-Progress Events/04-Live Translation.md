> English translation of [docs/api/02-进度事件/04-实时译文.md](../../../../../docs/api/02-进度事件/04-实时译文.md). The Chinese original is authoritative.

# Real-time Translation (Live Translation)

While the translation task is in progress, the reading page can display the translated text that has already been submitted. This section was merged from `backend/api/docs/api-spec/live-translation.md`, `reader-read-model.md`, and `docs/core/api/index.md` (section 6); information on how the worker submits page snapshots and the order in which it does so can be found in [Runtime and Implementation Notes](../../core/api/runtime.md#Production Requirements for Real-time Translation). The fields are defined by `backend/packages/retainpdf-jobs/src/views/live_translation.rs` and the contract `contracts/reader-data.v1.schema.json`.

```http
GET /api/v1/jobs/{job_id}/progress/layout
GET /api/v1/jobs/{job_id}/progress/pages/{page}
GET /api/v1/jobs/{job_id}/progress/stream?after_seq={seq}
```

All requests require the `X-API-Key` header. The old endpoints (e.g., `/live-events`) were removed on 2026-10-18; see [Task API Classification](../01-Jobs/04-Job%20Endpoint%20Categories.md) for a comparison.

## Layout: `progress/layout`

This endpoint returns the dimensions and text blocks of each page, projected from the normalized OCR document: `{ "pages": [ { "page_idx", "width", "height", "blocks": [...] } ] }`. The layout information may be available before the translated text for a page.

- `page_idx` **starts from 0** (the page number in the `reader/regions` area starts from 1; see [Reading API](../12-Reading/01-Reading API.md); it is converted only once at the interface boundary, so do not mix these values).
- Each block: `item_id`, `bbox` (PDF point, top-left corner origin), `source_text`, `kind`, and optionally `typography`.
  The `item_id` and the translated text entries use the same standardized numbering scheme, allowing for direct correlation. When a layout plan is available, the `bbox` is replaced with the background box from the plan, using the same coordinate system as `padding_*`.
- `typography` (available only when a rendering preheating list is present and all parameters are complete; this section is not displayed for old tasks or tasks with incomplete parameters; the client needs to adapt the font size):

```json
{
  "item_id": "p001-b0003",
  "bbox": [59, 176, 304, 445],
  "source_text": "Original text",
  "kind": "paragraph",
  "typography": {
    "font_family": "Source Han Serif SC",
    "font_size_pt": 9.82,
    "leading_em": 0.56,
    "font_weight": 400,
    "text_align": "justify",
    "padding_top_pt": 0,
    "padding_right_pt": 0,
    "padding_bottom_pt": 0,
    "padding_left_pt": 0,
    "fit_min_font_size_pt": 7,
    "fit_max_font_size_pt": 9.82
  }
}
```

  `bbox`, font size, and padding are in PDF points; `leading_em` is in em. This is the input plan and font size range for Typst; it does not represent the final compiled font size.
  Clients should not retrieve the `.typ` file. If the preheating list is missing or corrupted, the `layout` will still be available, but the `typography` information will be absent.

## Translated Text for a Page: `progress/pages/{page}`

`{page}` is the page number, starting from 0. This endpoint returns `attempt`, `generation`, `page_idx`, `page_hash`, and `items` (each item contains `item_id`, `translated_text`, and `status`).
Only submitted snapshots with matching hashes are returned (not the working files that are still being edited). Blocks that have not been translated are not included. The `translated_text` is returned as is; formulas within `$...$` and `$$...$$` are not converted to images or removed.

## Translation Notification: `progress/stream`

This is a Server-Sent Events (SSE) endpoint (`text/event-stream`). The response includes the `X-Accel-Buffering: no` header to prevent buffering by reverse proxies like Nginx. A keep-alive signal is sent every 15 seconds.

- For each page submitted, a `event: translation_units_committed` event is sent. The `id` in the SSE event is the authoritative sequence number of the task within the system, and the `data` contains: `{event, seq, attempt, generation, page_idx, page_hash, changed_item_ids}`. **This is only a notification that the page should be refreshed and does not contain the translated text.**
- To retrieve the translated text for the page, you need to fetch it.
- For reconnection, include the `after_seq` or `Last-Event-ID` header; if both are present, the higher value is used. Only the `after_seq` parameter is recognized in the query string; other parameters will result in a 400 error (``unknown field `<name>`, expected `after_seq` in the query string``; this behavior was introduced on 2026-11-24; previously, these parameters were ignored).
- If the backend encounters an error while the stream is open (e.g., the task is deleted, the database is unavailable), it will first send an `event: error` event and then close the stream (introduced on 2026-11-24; previously, the stream was disconnected directly).
  This event does not have an `id` and does not advance the read position. The `data` contains an error envelope similar to what is returned by regular API endpoints; a `500` error only includes `error.details.error_id`:

  ```text
  event: error
  data: {"code":40400,"message":"job not found: …","error":{"code":"NOT_FOUND","http_status":404,"details":{}}}
  ```

  Clients that do not recognize the `error` event should treat the stream as closed and reconnect.
- Authentication is still performed using the request header. The browser's native `EventSource` cannot include the `X-API-Key` header, so you need to use a streaming `fetch` request that can include headers.
- When a translated block is modified (using `PATCH /jobs/{job_id}/translations/{item_id}`, see [Translation Debug API](../08-Debugging%20and%20Diagnostics/02-translation-debug.md), the same event is sent after the modified page is registered, regardless of whether the task is successful, fails, or is cancelled. The `attempt` remains the same, but the `generation` increments; the client displaying the page should re-fetch it. Any uncommitted modifications will be registered when the layout for the page is requested while the task is not in a queued or running state.

Client-side handling of each `translation_units_committed` event:

1. Ignore duplicate or older `seq` values.
2. Fetch the translated text using `progress/pages/{page}`.
3. Compare the `attempt`, `generation`, and `page_hash` values; only replace the local version of the page if the values are new.
4. Only display the submitted snapshot.

This ensures that disconnected, reconnected, or restarted services do not display translated text that has since disappeared.

## Errors

| `error.code` | Meaning |
|---|---|
| `LIVE_TRANSLATION_LAYOUT_NOT_READY` | The OCR layout is not yet ready; retry with a delay. |
| `LIVE_TRANSLATION_LAYOUT_INVALID` | The layout data is invalid. |
| `LIVE_TRANSLATION_PAGE_NOT_COMMITTED` | The translated text for this page has not been submitted (404) - this is not a "missing translation"; the original text is still displayed, waiting for the translation. |
| `LIVE_TRANSLATION_SNAPSHOT_UNAVAILABLE` | The submitted snapshot is not available. |
| `LIVE_TRANSLATION_SNAPSHOT_INVALID` | The snapshot and the submitted hash do not match. |
| `LIVE_TRANSLATION_EVENT_INVALID` | The submitted event is invalid. |

These codes may appear in both `error.code` and the top-level `code` (for compatibility; the date of removal has not been determined). Use `error.code` to distinguish between "not submitted" and "corrupted snapshot" and do not match against the `message` to determine whether to retry. The error response does not include the checkpoint path, the original text of the snapshot, or the untranslated text. Parameter errors in the path, such as invalid `job_id` or page number, or a non-numeric `after_seq` value, result in a 400 error with a standard message (see [Response Format](../00-Conventions/01-Response Format.md)). These are not the codes listed above.

## How to Use the Reading Page

| Status | Action |
|---|---|
| Only the original text (pure OCR, not yet translated) | Display the original PDF; the area that would contain the translated text may already exist, but the translated PDF and metadata are `null`; do not create a placeholder for the translated text. |
| Translating, OCR layout not yet ready | Display the original text as usual; the `layout` may return `LIVE_TRANSLATION_LAYOUT_NOT_READY`; retry with a delay. |
| Layout is ready, but this page has not been translated | Display the original text as usual and wait. |
| This page has been translated | Display only the submitted snapshot with a matching hash. |
| Translation is complete | The final original and translated PDFs are available through the product links; the real-time snapshots can be used for debugging but do not replace the final product. |
| Translation fails or is cancelled | Display the original text as usual; the already submitted pages are still accessible; do not indicate that the reading page is broken just because the translation has stopped. |
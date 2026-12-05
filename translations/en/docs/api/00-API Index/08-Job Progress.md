> English translation of [docs/api/00-接口目录/08-任务-进度.md](../../../../../docs/api/00-接口目录/08-任务-进度.md). The Chinese original is authoritative.

# Tasks · Progress

<!-- Generated from the API registry (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs. Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

5 APIs. Belongs to the [API Directory](../00-API%20Index.md); see there for the values of "Who can use", "Responsible party", and "Who is using". The address prefix `/api/v1` is omitted.

| Method | Address | Who can use | Responsible party | Who is using | Description | Old Address | Handler function |
|---|---|---|---|---|---|---|---|
| GET | `/jobs/:job_id/progress/events` | signed | jobs | web | List of events (pagination, continuation by cursor) |  | `progress::get_job_events` |
| GET | `/jobs/:job_id/progress/stream` | signed | jobs | web | Real-time push (SSE): New translation being displayed as it's generated |  | `progress::get_live_translation_events` |
| GET | `/jobs/:job_id/progress/layout` | signed | jobs | web | Display as it's generated: Layout of text blocks on the page |  | `progress::get_live_translation_layout` |
| GET | `/jobs/:job_id/progress/pages/:page` | signed | jobs | web | Display as it's generated: The translated text for a specific page |  | `progress::get_live_translation_page` |
| GET | `/jobs/:job_id/progress/editorial` | signed | jobs | web | Editorial events from the translation agent (editorial.v1), continuation by number of items; empty list for legacy tasks |  | `progress::get_editorial_events` |
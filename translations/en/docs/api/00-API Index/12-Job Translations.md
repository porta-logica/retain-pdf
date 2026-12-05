> English translation of [docs/api/00-接口目录/12-任务-译文.md](../../../../../docs/api/00-接口目录/12-任务-译文.md). The Chinese original is authoritative.

# API Endpoints

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) using backend/api/src/api_tests/route_manifest.rs. Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

5 API endpoints.  See the "[API Directory](../00-API%20Index.md)" for details on "Who can use," "Responsible party," and "Current users."  The `/api/v1` prefix is omitted from the addresses.

| Method | Address | Who can use | Responsible | Current Users | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| GET | `/jobs/:job_id/translations` | signed | jobs | web | List of translation items |  | `translations::list_translation_items` |
| GET | `/jobs/:job_id/translations/:item_id` | signed | jobs | web, agent | A single translation item |  | `translations::get_translation_item` |
| PATCH | `/jobs/:job_id/translations/:item_id` | signed | jobs | web, agent | Manually modify a single translation item |  | `translations::revise_translation_item_route` |
| GET | `/jobs/:job_id/translations/:item_id/revisions` | signed | jobs | web | Revision history of a single translation item |  | `translations::get_translation_item_revisions` |
| POST | `/jobs/:job_id/translations/:item_id/replay` | signed | jobs | web | Re-translate a single item |  | `translations::replay_translation_item_route` |
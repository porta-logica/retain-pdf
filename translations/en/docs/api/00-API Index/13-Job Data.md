> English translation of [docs/api/00-接口目录/13-任务-数据.md](../../../../../docs/api/00-接口目录/13-任务-数据.md). The Chinese original is authoritative.

# Task · Data

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) using backend/api/src/api_tests/route_manifest.rs. Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

1 API endpoint.  Belongs to the [API Directory](../00-API%20Index.md); see that file for the possible values for "Who can use," "Responsible party," and "Who is using."  The address prefix `/api/v1` has been omitted.

| Method | Address | Who can use | Responsible | Who is using | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| GET | `/jobs/:job_id/data/:dataset` | signed | jobs | web | Query a table by name (fields, filtering, grouping, pagination). |  | `data::job_data_route` |
> English translation of [docs/api/00-接口目录/10-任务-报告.md](../../../../../docs/api/00-接口目录/10-任务-报告.md). The Chinese original is authoritative.

# Task · Report

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs. Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

4 APIs. Belongs to the [API Directory](../00-API%20Index.md); see that document for the values of "Who can use," "Responsible party," and "Who is using." The address prefix `/api/v1` is omitted.

| Method | Address | Who can use | Responsible party | Who is using | Description | Old Address | Handler function |
|---|---|---|---|---|---|---|---|
| GET | `/jobs/:job_id/reports/quality` | signed | jobs | web | Quality check report |  | `reports::quality_summary_route` |
| GET | `/jobs/:job_id/reports/translation` | signed | jobs | web | Translation diagnostics |  | `reports::get_translation_diagnostics` |
| GET | `/jobs/:job_id/reports/failure` | signed | jobs | web, cli, agent | Failure reason |  | `reports::get_job_diagnostics` |
| GET | `/jobs/:job_id/reports/usage` | signed | jobs | web | Model usage for this task |  | `reports::job_usage_route` |
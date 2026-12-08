> English translation of [docs/api/00-接口目录/07-任务-操作.md](../../../../../docs/api/00-接口目录/07-任务-操作.md). The Chinese original is authoritative.

# Tasks · Operations

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs. Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

7 APIs. Belongs to the [API Directory](../00-API%20Index.md); see that document for the possible values for "Who can use it," "Responsible party," and "Who is using it." The prefix `/api/v1` has been omitted from the addresses.

| Method | Address | Who can use it | Responsible party | Who is using it | Description | Old address | Handling function |
|---|---|---|---|---|---|---|---|
| GET | `/jobs/:job_id/actions` | signed | jobs | web | What operations are currently possible (can each stage be retried, how to write the retry request)? |  | `actions::get_stage_actions` |
| GET | `/jobs/:job_id/actions/resume` | signed | jobs | web | Where will the resumed run start from? |  | `actions::get_resume_plan` |
| POST | `/jobs/:job_id/actions/resume` | signed | jobs | web, cli, agent | Resume from a breakpoint. |  | `actions::resume_job` |
| POST | `/jobs/:job_id/actions/cancel` | signed | jobs | web, cli, agent | Cancel the task. |  | `actions::cancel_job` |
| POST | `/jobs/:job_id/actions/approve` | signed | jobs | cli | Approve starting a job submitted by an AI that is on hold for exceeding the page quota (AI-only keys cannot call this). |  | `actions::approve_job` |
| POST | `/jobs/:job_id/actions/retry-stage` | signed | jobs | web | Retry a specific stage (OCR, translation, rendering, retouching). |  | `actions::retry_stage` |
| POST | `/jobs/:job_id/actions/resolve-ocr-ambiguity` | signed | jobs | web | If the OCR is uncertain, the user selects the correct option. |  | `actions::resolve_ocr_ambiguity` |
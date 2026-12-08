> English translation of [docs/api/00-接口目录/06-任务.md](../../../../../docs/api/00-接口目录/06-任务.md). The Chinese original is authoritative.

# Tasks

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs. Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

4 APIs. Belongs to the [API Directory](../00-API%20Index.md); see that document for the possible values for "Who can use it," "Responsible party," and "Who is using it." The prefix `/api/v1` is omitted from the addresses.

| Method | Address | Who can use it | Responsible party | Who is using it | Description | Old Address | Handling function |
|---|---|---|---|---|---|---|---|
| POST | `/jobs` | signed | jobs | web | Creates a new task (translation, OCR only, re-rendering, etc., based on the workflow specified in the request). |  | `lifecycle::create_job` |
| GET | `/jobs` | signed | jobs | web, cli, agent | Lists tasks. |  | `lifecycle::list_jobs` |
| GET | `/jobs/:job_id` | signed | jobs | web, cli, agent | Task details: status, progress, output links, and available actions. |  | `lifecycle::get_job` |
| DELETE | `/jobs/:job_id` | signed | jobs | web | Deletes a task and its associated OCR sub-tasks. The original document is preserved (OCR tasks can also be deleted; a running task requires a forced deletion, and if the task is being used by another process, a 409 error will be returned). |  | `lifecycle::delete_job` |
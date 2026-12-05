> English translation of [docs/api/00-接口目录/22-内部-模型调用.md](../../../../../docs/api/00-接口目录/22-内部-模型调用.md). The Chinese original is authoritative.

# Internal: Model Calls

<!-- Generated from the API registry (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

3 APIs.  Belongs to the [API Directory](../00-API%20Index.md); see there for the values of "Who can use", "Responsible party", and "Who is using". The prefix `/api/v1` is omitted from the addresses.

| Method | Address | Who can use | Responsible party | Who is using | Description | Old Address | Handling Function |
|---|---|---|---|---|---|---|---|
| POST | `/internal/model/jobs/:job_id/requests` | closed | providers | worker | Submits a model call (requires a capability token, returns without an envelope). |  | `model_requests::submit` |
| GET | `/internal/model/jobs/:job_id/requests/:operation_id` | closed | providers | worker | Retrieves the status and results of a model call (returns without an envelope). |  | `model_requests::status` |
| POST | `/internal/model/jobs/:job_id/requests/:operation_id/cancel` | closed | providers | worker | Cancels a model call (returns without an envelope). |  | `model_requests::cancel` |
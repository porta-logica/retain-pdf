> English translation of [docs/ops/planning/api-reorg/20261125-规矩尾巴补完.md](../../../../../../docs/ops/planning/api-reorg/20261125-规矩尾巴补完.md). The Chinese original is authoritative.

# Rule Tail-End Fixes Completed

> Date: 2026-11-25
> Branch: `fix/api-rule-tail`
> Reason: To complete the remaining three items from the previous rule fix ("missing rules") [Rule Fixes Missing](20261124-fill-in-missed-rules.md). User: "Let's address the remaining 'tail-end' issues from the previous rule update first. The frontend team will handle the frontend-specific parts."

## 1. Adding `reason` to all remaining 409 errors

The 409 errors that were outside the previous audit scope and had empty `{}` details:

| Location | `reason` |
|---|---|
| Reading old layout tasks (`retainpdf-api-base/src/job_loading/mod.rs`) | `legacy_job_unsupported` |
| Event file is not a regular file (`retainpdf-jobs/src/progress/event_feed/files.rs`) | `event_source_not_file` |
| Specified `job_id` for task creation already exists (`retainpdf-jobs/src/lifecycle/creation/submit.rs`) | `job_exists` |
| Tag name clashes with another tag (`retainpdf-library/src/tags.rs`) | `tag_name_taken`, also includes `existing_tag_id` |
| Internal API for model executor: Task is not running (`retainpdf-providers/src/model_requests_api.rs`) | `job_not_active` (reusing an existing value from task operations) |
| Model executor: Frozen model connection changed, same `operation_id` with different content, task paused (requiring manual intervention), exceeded unit request limit | `model_connection_changed`, `operation_content_changed`, `job_paused`, `unit_budget_exceeded` |

`ModelExecutorError::Conflict` was changed from a single sentence to `{ reason, message }`, with the `message` remaining unchanged. (The Python `rust_executor.py` script only looks at the status code and treats all 409 errors as requiring manual intervention, so it is not affected).

After the fix, there are no more 409 errors without a `reason` in the production code. `AppError::conflict` (without a reason) is now only usable in tests within the `retainpdf-api-base` module (`#[cfg(test)]`).  For new 409 errors, only `conflict_because` / `conflict_because_with` can be used, and a reason must be provided; otherwise, the compilation will fail.

## 2. Query parameters not recognized by `GET /jobs` result in 400 errors

Added `deny_unknown_fields` to `ListJobsQuery`. Verified the calling clients: The frontend (`frontend/packages/api/src/jobs.ts`) only includes `limit`, `offset`, `status`, `workflow`, `provider`, `q`, `include_live_stage`, and `job_ids` (`scope` is replaced with `workflow` in the frontend function and is not sent). The desktop application (`backend-http.js`) only includes `limit` and `offset`. The Python script (`query_acceptance.py`) includes `limit` and `q`. The `owner` field is populated by the route based on the current user and is not included in the query string.

Added `additionalProperties: false` to the `ListJobsQuery` within the `job-status.v1` contract, which regenerates the type definition (only adding a description).

## 3. Changed translation content validation from 422 to 400

For `PATCH /jobs/{job_id}/translations/{item_id}`, if the new translation content fails validation (`validation_failed`, `item_not_translatable`), the response was previously 422. This was the last 422 error in the entire system. It has been changed to 400. The `error.code` and the top-level `code` remain the same (`TRANSLATION_REVISION_REJECTED`), and the `details` (`reason`, `validation`) remain unchanged. This is to differentiate it from 400 errors caused by incorrect data in the request body (which uses `error.code` of `BAD_REQUEST`).

Reason for changing from 422 to 400: On 2026-11-24, all problematic requests across the system were either 400 (incorrect data in the request body) or 409 (status not allowed). Clients determine the action based on `error.code` + `reason`.  Leaving a single 422 would require clients to make a special exception. The frontend `reviseTranslationItem` displays a message based on `details.reason` and does not look at the status code, so no changes are needed. The Python script uses local preflight checks and does not call this endpoint.

The `AppError::translation_revision` code, which previously selected `error.code` based on the status code, has been updated to specify that 409 is `CONFLICT` and all other errors are `REJECTED`.

## Frontend

No changes are required for continued use. Optional: The `legacy_job_unsupported` reason could be explained in plain language (e.g., "This task was created using an older version and cannot be read. Please upload the translation again."). The tag API has no calling clients yet. This information has been sent to the frontend team and can be found in the `docs/core/frontend/backend-changes-handoff.md` document, in the last section.

## Remaining tasks

None (all three items have been completed).
> English translation of [docs/ops/planning/api-reorg/20261023-任务列表契约补include_live_stage.md](../../../../../../docs/ops/planning/api-reorg/20261023-任务列表契约补include_live_stage.md). The Chinese original is authoritative.

# Task List Contract Supplement: `include_live_stage`

2026-10-23. This is a missing item discovered when the frontend changed the `listJobs` generation function.

## Problem

The `ListJobsQuery` query type for `GET /api/v1/jobs` (copied in `job-status.v1` and `library-books.v1`) is missing the `include_live_stage` parameter.
The backend has always recognized this parameter: `backend/packages/retainpdf-jobs/src/views/common.rs` defines `ListJobsQuery.include_live_stage: Option<bool>`.
The `presentation/listing.rs` file only skips the live stage when this parameter is `false`. Recently, the frontend's task list requests for "recent tasks" and the "task center" have been including `include_live_stage=false`.
However, the generated `listJobs` parameter type does not include this key, which is blocked by the redundant property check.

## Decision

- Add `include_live_stage` (boolean, optional) to the `ListJobsQuery` in both contract definitions: `false` means only the task summary from the library is displayed, without importing event history; omitting or setting it to `true` means the complete live stage is included. Both contracts will be updated together and synchronized by `contracts/tests/job-definitions-parity.test.mjs`.
- The interface behavior remains unchanged; only the contracts and generated types (`contracts/src`, `contracts/dist` in `job-status` and `library-books`) will be updated.
- Add `api_tests::job_view_contract::list_jobs_query_contract_names_every_accepted_param` to the `rust_api`: This test verifies that all properties of the `ListJobsQuery` contract correspond one-to-one with the fields recognized by Rust (verified in both contracts), ensuring that all parameters can be parsed. Avoid using the `..` syntax for destructuring to prevent compilation errors when Rust adds new fields in the future; this will also serve as a reminder to update the contract.
- The `ListJobsQuery` does not have `deny_unknown_fields`, so unrecognized parameters will continue to be ignored. We will not tighten this restriction in this iteration.

## Frontend

Regenerate `frontend/packages/api/src/generated` (frontend task). After regeneration, remove the "wide type" variables that were added to bypass the redundant property check when changing `listJobs`.
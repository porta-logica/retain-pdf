> English translation of [docs/ops/planning/api-reorg/20261125-删续跑旧名rerun.md](../../../../../../docs/ops/planning/api-reorg/20261125-删续跑旧名rerun.md). The Chinese original is authoritative.

# Dropping the "rerun" alias

> Date: 2026-11-25
> Branch: `chore/drop-rerun-alias`
> Reason: User "continuing work on the API section." This is the only remaining old address listed in the API documentation; [Task API rules and retention](20261019-task-interface-rules-and-removals.md).
> The plan was to remove it after the frontend was updated to read "resume" instead.

## Verification

- Route usage (using `route_usage_report.py`, from the main development library starting 2026-10-18): `POST /jobs/:job_id/actions/rerun` has been called 0 times, while `actions/resume` has been called 6 times.
- Clients: The frontend `@retainpdf/api` does not have a request function for "rerun"; it only uses `resumeJob` (which corresponds to `actions/resume`). The desktop shell, command line, and Python clients do not use it either.
- The button link in the task view, previously `actions.rerun`, pointed to the old address. The frontend `frontend/packages/domain/src/job/actions.ts` only falls back to reading the `enabled` property when `actions.resume` is missing, and doesn't use the old address.

## Changes Made

- The API documentation was updated to remove `POST /api/v1/jobs/:job_id/actions/rerun` (the same processing function, `resume_job`, is used; only this entry was removed). Now, accessing this address results in a standard "Not Found" (404) error.
- The number of API endpoints that accept the `Idempotency-Key` header has decreased from 7 to 6.
- The `actions.rerun` field in the task view was **retained** (it's a required field in the contract, and the frontend still reads it). Its value is identical to `actions.resume`, and the address has been changed to `actions/resume`. The frontend will remove this field after the fallback mechanism is removed.
- Tests that previously used `actions/rerun` are now updated to use `actions/resume`. A new test case has been added to verify the 404 error for the old address.
- The API documentation and directory were regenerated. The descriptions of the three copies of `JobActionsView` in the contract, and the description of "rerun" in `job-actions.v1`, were updated accordingly. All references to the old name were removed from `docs/api/`.

## Remaining Tasks

- `actions.rerun` field: This will be removed after the frontend removes the fallback mechanism in `domain/job/actions.ts` (this has been added to the frontend handover plan).

## Follow-up (same day)

The frontend #201 (`chore/drop-rerun-fallback`) removed the fallback mechanism in `domain/job/actions.ts` that allowed it to read `actions.rerun`. The backend `chore/drop-actions-rerun-field` then removed this field.
The `rerun` field was removed from `JobActionsView`, and the required status and properties were also removed from the contract copies `job-status.v1`, `job-actions.v1`, and `library-documents.v1`. These documents were then regenerated.
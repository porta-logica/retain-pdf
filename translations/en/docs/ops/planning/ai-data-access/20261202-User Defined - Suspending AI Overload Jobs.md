> English translation of [docs/ops/planning/ai-data-access/20261202-用户定：AI超额的任务挂起.md](../../../../../../docs/ops/planning/ai-data-access/20261202-用户定：AI超额的任务挂起.md). The Chinese original is authoritative.

# User Request: Suspending AI job When Exceeding Limits, Without Adding a New Status

> Date: 2026-12-02
> Solution: [Command-line and endpoint for AI use](20261130-Command-line%20and%20endpoint%20for%20AI%20applications.md) - Part 3 (page limits)

## What's Being Implemented

The original plan was to add a new status `awaiting_approval` to the job. After discussing with the user, the plan was changed to:

- The job will remain as is, with the status still being `queued`. A new field `hold` (`{reason, …}`) will be added. During scheduling, this job will be skipped.
- The existing frontend will still display "queued," avoiding confusion. The new frontend will display "pending your approval" and a button based on the `hold` status.
- Approving (using `POST /jobs/:job_id/actions/approve`, without providing the AI key) will remove the `hold` and start the job; declining will cancel it.

## Why

The job status currently has only 5 values, and is used in nearly 700 places in the code. The frontend, desktop application, and contracts all depend on these statuses. Adding a new status would require changes to the state machine, contracts, frontend, and desktop application, and would require a coordinated release.
Adding a field is a "least disruptive change" (CLAUDE.md "Backend changes should be additive, not disruptive, for the frontend"). Another option was "don't create a job when exceeding limits; instead, store a pending request." This request would include the translation key and would require importing it into a credential store, as well as creating new tables and endpoint, which was not chosen.

## Recommended Implementation (User Can Modify)

- **Page limits are located in `~/.retainpdf/config.toml` under the `[agent]` section:** `daily_pages` (default 200), `job_max_pages` (default 100). `retainpdf config set agent.daily_pages 300`
This can also be changed in the desktop application settings. The backend reads these values each time a job is submitted, so changes do not require a restart. A value of 0 indicates no limit.
- **Usage is tracked in a new table `agent_submissions`:** (job ID, page count, local date, reason for suspension, approval time). This does not affect the `jobs` table.
The daily quota is calculated based on the sum of pages from job submitted by the AI that were not suspended, and were not canceled. The page count algorithm is the same as the one used for multi-user billing (`billable_pages`).
- **Only AI-submitted job count:** The request uses an AI-specific key (`Principal::agent()`). User-submitted requests are not limited and are not included in the quota.

## To Be Implemented in the Frontend

The backend changes are in the `feat/agent-quota` branch (2026-12-02). The frontend implementation can wait; it will be scheduled based on user priorities

1. **Job** card, **job** details: When the `hold` field has a value (in contracts `job-status.v1`'s `JobListItemView.hold`, `JobDetailView.hold`, `job-actions.v1`, `library-documents.v1`'s `JobSubmissionView.hold`, defining `JobHoldView`), display "Submitted by AI, exceeding the quota, waiting for your approval." Clearly indicate the `reason` (whether a single **job** exceeds the limit or the total for today exceeds the limit), `pages`, `limit`, and `used_today`. Provide "Approve" and "Cancel" buttons. The status should remain `queued`, and do not display a spinning indicator indicating "queued."
2. **Approve** endpoint: `POST /api/v1/jobs/ {job_id} /actions/approve`, returns `JobSubmissionView`; a 409 `job_not_held` error indicates that the **job** has already been approved or canceled. Currently, the system records the approval as `by(cli)`. This information has not yet been added to the contract endpoint table. When the frontend receives the data, it should inform the backend. The backend should then add the endpoint ( `client_name: approveJob`) in `job-actions.v1` and change it to `by(web, cli)`. The frontend should then generate the request function.
3. **Configuration** file: In `~/.retainpdf/config.toml`, under the `[agent]` section, there are two settings: `daily_pages` (the total number of pages submitted by AI each day, default 200) and `job_max_pages` (the maximum number of pages for a single **job**, default 100). A value of 0 indicates no limit.
4. The generated type (`contracts/dist`) is already being updated on the backend, so the frontend does not need to generate it separately.

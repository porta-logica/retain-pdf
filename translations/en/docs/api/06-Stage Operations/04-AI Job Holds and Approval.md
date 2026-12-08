> English translation of [docs/api/06-阶段操作/04-AI交的任务挂起和同意.md](../../../../../docs/api/06-阶段操作/04-AI交的任务挂起和同意.md). The Chinese original is authoritative.

# Jobs submitted by AI: per-page quotas, holds and approval

Since 2026-12-02 (plan: [User decision: hold AI jobs that exceed the quota](../../ops/planning/ai-data-access/20261202-User%20Defined%20-%20Suspending%20AI%20Overload%20Jobs.md)).

Translations submitted with an AI-only key (see "AI-only keys" in [Authentication and errors](../00-Conventions/02-Authentication%20and%20Errors.md)) —
`POST /api/v1/documents/{document_id}/translate`,
`POST /api/v1/jobs/{job_id}/actions/resume` — are accounted by page count. Within the quota they run as usual; over the quota the job **is still created** and its status is still `queued`,
but it is held and does not start until the user approves it. Jobs submitted with the main key (web, desktop, the command line without `--agent`) are not limited and not counted.

## Quotas

In `[agent]` of `~/.retainpdf/config.toml` (`retainpdf config set agent.daily_pages 300`; also editable on the desktop app's settings page). Read on every job submission, so changes need no restart:

| Key | Default | Description |
|---|---|---|
| `agent.job_max_pages` | 100 | Maximum pages for a single job submitted by AI; 0 = unlimited |
| `agent.daily_pages` | 200 | Total pages AI may submit per day; 0 = unlimited |

- **Page count** uses the same algorithm as per-page billing in the multi-user edition: the smaller of the pages selected for OCR and the pages selected for translation, at least 1 page; a resume counts the whole document's page selection (errs high rather than low).
- **The day** is the backend's local date; today's usage = the total of jobs submitted by AI today that are not held and still exist (held jobs and jobs cancelled while held do not count; approved ones do).
- The per-job limit is checked first, then the daily total. Two requests arriving at the same time may both pass: this is bookkeeping for a well-behaved AI, not an exact quota.

## What a held job looks like

The submission response (`JobSubmissionView`), job detail (`JobDetailView`) and job list entries (`JobListItemView`) gain a `hold`; when the job is not held the key is absent altogether:

```json
{
  "job_id": "20261202103000-ab12cd",
  "status": "queued",
  "hold": {
    "reason": "agent_daily_pages",
    "pages": 60,
    "limit": 200,
    "used_today": 180,
    "local_date": "2026-12-02"
  }
}
```

| Field | Description |
|---|---|
| `reason` | `agent_job_max_pages`: this job's page count exceeds the per-job limit; `agent_daily_pages`: adding it exceeds the daily total |
| `pages` | This job's page count as accounted |
| `limit` | The quota that was exceeded |
| `used_today` | Pages already used that day at submission time (excluding this job) |
| `local_date` | That day, `YYYY-MM-DD` |

A held job is not launched; neither a backend restart nor the runtime patrol picks it up as a "stuck queued job". It occupies a queue slot (`RUST_API_MAX_QUEUED_JOBS`).

## Approve: `POST /api/v1/jobs/{job_id}/actions/approve`

No request body; returns `JobSubmissionView` (no longer with `hold`) and the job launches immediately. AI-only keys cannot call it (403 `agent_key_not_allowed`).

- Job not queued, or not held (already approved, or cancelled): 409, `error.details.reason = "job_not_held"`.
- Job does not exist: 404.
- To decline, [cancel](03-Resume,%20Cancel,%20and%20OCR%20Ambiguity.md#取消) it, the same as any queued job.

Command line: `retainpdf jobs approve <job>` (refused with `--agent`); when an AI submission is held, `translate`, `jobs resume` and `jobs wait` exit with code 4,
see "For AI use" in [Command line](../../core/cli/README.md).

## Where the bookkeeping is stored

Table `agent_submissions` (migration v49): job ID, page count, local date, submission time, hold reason and the quota at the time, approval time. Written before the job is persisted, and deleted along with the job.
Not included in multi-device sync.

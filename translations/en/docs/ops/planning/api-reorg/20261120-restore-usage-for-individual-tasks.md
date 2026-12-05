> English translation of [docs/ops/planning/api-reorg/20261120-加回单个任务的用量.md](../../../../../../docs/ops/planning/api-reorg/20261120-加回单个任务的用量.md). The Chinese original is authoritative.

# Re-adding Usage Metrics for Individual Tasks

2026-11-20

## Background

On the progress page for the task "The Interloper" (`20261120000035-8c802a`), the top section displays "10.402 million tokens, approximately ¥15.58". However, the Haiku pricing estimate shows "approximately ¥0.96-1.01", which seems to be a significantly lower estimate. Upon investigation, the pricing appears to be correct, and the numbers on the progress page do not reflect the usage for this specific instance:

| Numbers on Progress Page | Actual Meaning |
|---|---|
| 10.402 million / ¥15.58 | Total usage for 10 tasks of this book (e.g., page-by-page version, Qwen comparison, section-by-section version, etc.). |
| 999.5 million (Translation Node) | Total usage for the translation team for 10 tasks. |
| 40.7 million (Typesetting Node) | Total usage from previous revisions (the typesetting team was assigned to the revision tasks). |

For this specific instance, there were only 59 requests, with approximately 600,000 tokens in input and 160,000 tokens in output. Based on Haiku's estimate of $0.134 (¥0.96) per 5.5 million tokens, the estimate used is indeed accurate.

## Decision

- Re-add the `GET /jobs/:job_id/reports/usage` endpoint (formerly `getJobUsage`), which was removed on 2026-11-14 [Second Batch of Deleted Endpoints](20261114-second-batch-of-interface-removals.md).
  The functionality will be the same as before (using `load_supported_job` to determine the usage, the library remains unchanged, and the directory is still accessible), and the response will include the additional cost fields. The `scope` in the contract will be updated to include `job`.
- Use this endpoint for the progress page (for a single task). The total usage for the entire book will remain in the overview section, clearly labeled as "Total for the entire book." The frontend changes required are documented in [Backend Changes Handover](../../../core/frontend/backend-changes-handoff.md).
- The reason for removing this endpoint previously was "no calling party" – the interface only displayed usage for the book and the overall usage. Now that there is a real calling party (the individual task progress page), re-adding it does not violate the principles of the previous decision.
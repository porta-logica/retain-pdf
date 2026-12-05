> English translation of [docs/ops/planning/backend-review/20261031-阶段超时按进展计时.md](../../../../../../docs/ops/planning/backend-review/20261031-阶段超时按进展计时.md). The Chinese original is authoritative.

# Timeouts Based on Progress, Not Just Elapsed Time

2026-10-31. User: "It seems the maximum execution time is 30 minutes, which is definitely not enough. The agent translates page by page, and if it's 100 pages, it will exceed 30 minutes."

## Problem

- Previously, `runtime.timeout_seconds` calculated the total duration from the start of the stage process, and the process would be terminated at that point (in `retainpdf-runner/process_runner/execution.rs`). The backend default was 1800 seconds, and the frontend developers also defaulted to 1800 and explicitly sent it, so changing the backend default was ineffective.
- The translation agent processes pages sequentially (with terminology memorization). In the "low" mode, it takes approximately 14.5 seconds per page. Adding the initial reading and final review, 120-130 pages would easily exceed 30 minutes.
- The "no output" timeout, `no_output_timeout_seconds`, is disabled by default, with the frontend sending a value of 0.  This effectively provides a fallback of only 30 minutes.
- Incidentally: Tasks using the model execution engine have a model session validity period calculated as `timeout_seconds + 600` (at least 1 hour). If a request exceeds this hour, the model request will fail due to session expiration.

## Decision

- Change `timeout_seconds` to represent the **time since the last progress update**: calculated from the most recent progress event. Progress includes stage events (stage, sub-stage, progress, total), or if a checkpoint is submitted or a product is released. Simply changing the description text or repeatedly reporting the same progress does not constitute progress (otherwise, workers stuck in a loop, constantly printing, would never be considered hung). The frontend's 1800 will effectively become "the process is considered hung if no pages are output for half an hour," and the frontend doesn't need to be modified.
- Introduce an absolute maximum, `RUST_API_WORKER_MAX_RUNTIME_SECS`, defaulting to 24 hours, with `0` meaning no limit; requests will use the requested `timeout_seconds` if it's higher. This prevents infinite loops from consuming resources.
- Change the model session validity period to the absolute maximum + 600 seconds (at least 1 hour).
- `stage_detail`:  Use messages like `no progress for {N}s`, `max runtime {N}s exceeded`, and `no output for {N}s`. Previously, a lack of progress would result in messages like `provider timeout` or `normalization timeout`; however, the frontend does not use these strings for detection (a comprehensive search has been conducted).
- For stages that don't report progress events, the "last progress update" will remain at the start time, behaving the same as before and not becoming worse.
- Paddle and MinerU currently poll their own `ocr.poll_timeout` (default 1800 seconds), which is calculated as "how long the service provider hasn't responded," and this will not be changed in this iteration.

## Verification

- Add 3 new Rust test cases: a worker continuously outputting pages should run past `timeout_seconds` without being terminated (threshold of 2 seconds, running for 5 seconds); repeatedly reporting the same progress should still be considered a lack of progress; and even with progress, the absolute maximum runtime should be enforced. The existing timeout test cases will be updated with the new wording.
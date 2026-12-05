> English translation of [docs/core/api/jobs-internals.md](../../../../../docs/core/api/jobs-internals.md). The Chinese original is authoritative.

# Task Query, Retry, and Translation Revision: Internal Design

For external API usage, see [`docs/api/`](../../api/README.md): Task details [Query task details](../../api/01-Jobs/02-Get%20Job%20Details.md),
[Task list](../../api/01-Jobs/03-Job%20List.md), Stage operations [actions](../../api/06-Stage%20Operations/01-stage-actions.md) /
[retry-stage](../../api/06-Stage%20Operations/02-retry-stage.md) / [Resume, cancel, and OCR ambiguity handling](../../api/06-Stage%20Operations/03-Resume,%20Cancel,%20and%20OCR%20Ambiguity.md),
[Failure structure](../../api/08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md), [Translation Debug API](../../api/08-Debugging%20and%20Diagnostics/02-translation-debug.md),
[Translation report](../../api/08-Debugging%20and%20Diagnostics/06-Translation%20Reports.md). This document describes the implementation and design choices behind these APIs.

2026-11-24, Moved from `backend/api/docs/api-spec/` (`jobs-query.md`, `jobs-retry-and-control.md`, `translation-diagnostics.md`).
External usage is now covered in the documents mentioned above. The code resides in the `backend/packages/retainpdf-jobs/src/` package (logical path `services/jobs/…`).

## 1. List and Details Projections

- The list view (`JobListItemView`) is a stable card projection for the library homepage. The frontend no longer extracts card fields from the `request_payload`, raw artifacts, or internal events.
  A simplified `JobFailureBriefView` is used for failures: The library task list polls every 2 seconds. A full `JobFailureInfo` includes a traceback and `raw_excerpt`, which can be several KB. Retrieving the full error information on demand is more efficient.
- For simplified failures, the `category` and `stage` fields prioritize the official fields (`failure_category` and `failed_stage`). The old fields are `unknown` for some tasks.
- The current stage is only available in the `stage_snapshot`. `build_public_stage_snapshot` always returns `None` for terminal states (terminal state is determined by `status`, not whether a stage is `done`).
  The top-level fields `display_stage`, `stage`, `substage`, `lane`, `stage_detail`, `progress`, and `background_stages` are fixed by `backend/api/src/api_tests/jobs_live_stage.rs` using `assert_no_legacy_top_level_stage_fields` to prevent regressions.
- When a stage completes successfully, the "N content blocks preserved verbatim" message is written to `job.stage_detail` and sent as a `completion_note`.
- The `stage_snapshot` is the authoritative source for the current stage and progress. Historical events are only used for display and debugging and should not be used to determine the current stage (events may be out of order or from OCR subtasks).
- The `stages.ocr.state` for OCR tasks (running as subtasks `<job_id>-ocr`) follows the state of the subtask (starting 2026-11-02). Previously, it was inferred based on the stage sequence. This caused the translation to initially display as `completed` while the OCR was still running during the GLM-OCR process.
- `normalization_summary` is obtained from `document.v1.report.json`. `glossary_summary` and `invocation` are initially read from `translation-manifest.json`. If not found, the pipeline summary is used as a fallback. This allows tasks that were only re-rendered to still display the original glossary used for translation, as long as the translation artifact is present.
- `contracts` (`job_stage_contracts.v1`) are validation checks for stage boundaries, produced by Rust. If a worker claims success but the artifact is incomplete, Rust will reject the request, and the frontend uses this information to explain the reason.
- Tasks with checkpoints require `translation_ready_for_render` to be completed/submitted, and checkpoints in the `in_progress` state cannot be rendered.

## 2. In-Place Retry (`relaunch_in_place`)

The `render` + `create_new_job=false` and `refine` operations, as well as selected in-place retries, preserve the task ID and re-run the task. This is handled by `services/jobs/lifecycle/creation/submit.rs` (`submit_job` is used for creating new tasks).

- When a task is changed back to `queued`, this is an atomic operation: it only succeeds if the task is still in its final state and the run count matches the initial value. A concurrent request will either start the task or receive a 409 error (the winner is either queued/running, or stale resolution if the task has already completed). The row will not be reverted to `queued`.
- If the request is rejected (409, `503` model executor not running, insufficient quota, database write failure), nothing changes: the previous translation PDF, the `<id>-ocr` subtask, and its directory are preserved. The `files/output/translated.pdf` remains downloadable. Previously, the `rendered/` directory and the `-ocr` subtask were deleted before the retry check.
- After a successful database write, the previous PDF is renamed to `<name>.previous.pdf` in the same directory, and `artifacts.previous_output_pdf` points to it: The renderer overwrites `rendered/<name>.pdf` atomically. Renaming prevents data truncation of the old file. The merged reading continues to use the previous PDF. The `rendered/` directory's other files are not cleared. The outdated `-ocr` subtask is only deleted after the retry has started.
- If the task ends in a `failed` or `canceled` state and there is no new `output_pdf`, each task write points `artifacts.output_pdf` back to the previous PDF (if the file exists), so the `translated.pdf`, page previews, and Word exports remain available. Only during queueing and running is `translated.pdf` marked as `not ready`.

## 3. One-Time Refine Parameters

The parameters for `retry-stage stage=refine` are one-time overrides and are written to `<job>/specs/refine-override.json`, and are not written to the task's `translation.refine`.
They are deleted when the rendering process ends, and are preserved when the task is re-queued after a restart. The `params.refine` in the render stage spec is chosen by Rust: if a refinement override file exists, it is used (`trigger=manual`); if the rendering follows directly after translation (book/translate with `render_after_translation`, including its persistent retry), the task's `translation.refine` is used (`trigger=auto`); otherwise, it is `off`. Changes are tracked in the translation revision history (`source=refine`), and after the process ends (success, failure, or cancellation), the modified pages are registered in the "sidecar" view (`pipeline_unit_committed`, `source=translation_revision`).

## 4. Automatic Retry and Limits

- After a runtime restart, requests that are stuck in the translation stage and have a "pending" state in the request logs are not automatically retried (retrying would resubmit these requests). They are marked as `failed` / `translation_request_ambiguous` (`resume_from=translation`); requests with clean or missing logs are automatically retried. Rendering and refinement stages do not examine the logs.
- For in-transit requests (as of 2026-11-26, state management step 0 Z1):
  - When the runtime (rust_api in process mode, retain-jobsd) restarts, its workers are stopped: first, the tokio runtime is stopped, then a SIGTERM signal is sent to the worker. After a grace period of `RUST_API_WORKER_TERMINATE_GRACE_SECS` (default 3 seconds), a SIGKILL signal is sent. The desktop version uses jobsd, which was previously not stopped.
  - The Python translation process receives a SIGTERM signal and does not immediately terminate: it stops accepting new requests, waits for a maximum of `RETAIN_TRANSLATION_SHUTDOWN_DRAIN_SECONDS` (default 2 seconds) to allow in-transit requests to complete and write their final state to the request logs, and then exits (exit code 143). If the grace period expires without a response, the request is left as "unknown result" and, on the next startup, it will not be automatically retried and will require user confirmation (the user decides whether to retry). Cancellation and timeouts also follow this process (waiting for a maximum of 2 seconds).
  - Requests that failed to connect (connection refused, DNS failure, connection timeout, proxy connection failure) have their final state recorded as `failed_not_sent` and are not considered "unknown result". They are not required for user confirmation during network outages. Requests that are connected and then disconnected (remote connection closure, read timeout, TLS error) are recorded as `ambiguous`. The criteria are in `client.py`'s `_request_never_left`.
  - On Windows, Rust uses `taskkill /T /F` to stop the worker, which does not send a SIGTERM signal. In-transit requests are immediately marked as "unknown result" (as before).
- During startup, reconciliation is performed for each task in isolation (2026-11-26, state management Z5 / S10): If a write to the database fails during reconciliation for a task (e.g., database busy, disk full), a warning log is written (`runtime reconciliation failed for job …; skipped it`), and the task is skipped. This prevents the entire reconciliation round from being aborted, and subsequent tasks are not reconciled. Tasks that are skipped remain in their original state and are reconciled again during the next startup or runtime check.
- Startup recovery and runtime "no one is running" checks perform reconciliation based on the pipeline attempt count, checking for "several consecutive times being put back in the queue, with no new progress between attempts (no new units submitted, no new stages completed)".
  After `MAX_AUTO_RESUMES_WITHOUT_PROGRESS` (3) attempts, the next time it is encountered, it will be marked as `failed` / `auto_resume_limit_exceeded` (`failure_category=internal`, `failed_stage=startup_recovery`, `retryable=true`, `resume_from=null`) and will not be retried. Progress between two interruptions resets the counter. Manual retries and retries are new attempts and start from 0. The count is stored in `pipeline_attempts.auto_resume_count` / `auto_resume_progress` (migration v27).

## 5. OCR Dispatch Ambiguity

- Dispatch records are written to the task that actually invokes the service: For books and translations, the OCR runs in the `<job_id>-ocr` subtask, and the record belongs to the subtask. Separate OCR tasks record themselves.
- The `{job_id}` in the API is the user-visible ID. During parsing, it first looks for `<job_id>-ocr` and then for `<job_id>`, so OCR failures for book tasks are reported and intercepted on the book task.
- Recovery tasks created by `bind_existing_receipt` are also book tasks. The receipt is attached to its own `<recovery_job_id>-ocr` subtask, which continues to proceed through the polling process without submitting again.
- When is it considered "undetermined": The intent has been recorded, but the call has failed in a way that cannot prove the request stayed locally (e.g., timeout, connection reset, 5xx, unable to read the response), or the intent was not acknowledged during a runtime restart. If the request could not be sent or was rejected (e.g., connection failure, request failed, 4xx/authentication/quota rejection), the intent is dropped. Otherwise, it is retried normally.
- `resolution_revision` is the dispatch count, and it must match during processing to prevent binding the wrong dispatch. The values (especially `upload_url`), request hashes, existing receipt JSON, credentials, and the original request are not included in the diagnostics and processing results. Audit events only record which fields were bound.

## 6. Cancellation

Cancellation always terminates the worker process. Tasks that only perform OCR are exempted from process termination during the `normalizing` stage, because it was previously feared that this would corrupt the `document.v1.json` file. However, the complete normalization process always re-calculates the entire file, so retrying does not require resuming from the book record. The cost of this exemption is that processes that are still running will not be terminated, and the user will have to wait for them to complete. Therefore, the exemption has been removed. Before terminating, the worker verifies that the PID recorded in the database belongs to the task's worker (`terminate_job_worker`). OCR tasks have their final state written by the runner after the process exits. If cancellation occurs while the task is running, the cancellation flag is immediately cleared, and the entry is not left in the in-memory registry.

## 7. Translation Diagnostics and Revision

### Data Sources

- Translation diagnostics: `artifacts/translation_diagnostics.json`; three reports: `artifacts/translation_qa.v1.json`, `fit_report.v1.json`, and `refine_report.v1.json`.
- List, individual entries, re-translations, and revisions: `translated/translation-manifest.json` and the page files it points to. `artifacts/translation_debug_index.json` only provides a fallback list if the manifest is not found (it is written once when translation is complete and is not updated with revisions). The list is recalculated each time, so revisions are immediately reflected in previews and searches.
- Before returning, all data is redacted (`redact_json_value`) and sensitive values in task requests are removed.

### Re-translation

Use the `backend/pipeline/devtools/replay_translation_item.py` script to re-calculate the translation using the current strategy. If translation is required, run `translate_batch([item])`, but do not write the result back to the task directory. The process `kill_on_drop` has a 300-second timeout. The `candidate` determination rules are the same as the script's `--commit` (`_commit_replay_result`).

### Commit Protocol for Rewrites (PATCH)

Rust only manages "who can write, when can write": For tasks that are queued or running, a 409 `job_running` error is returned, and only the task's `translated/` directory can be written. (Rendering tasks that reuse translations from other tasks silently modify the source task, so a 409 `translations_owned_by_another_job` error is returned). Then, run `retainpdf-pipeline translation-revise`. On the Python side:

- A file lock is acquired to prevent workers from starting after the check (the worker is only started after the check). The check requires that the checkpoint has been submitted, the page hash and page file are consistent, and the translation item is checked using the same `review_translation_item` used during translation. Only errors of severity level are blocked.
- If successful, the affected page file is atomically overwritten (a member of a consecutive segment may rebuild the entire segment, potentially across multiple pages), the `translation-checkpoint.v1.json` is advanced (`page_hash`, `generation + 1`, new snapshot), and a new line is appended to `translated/revisions.v1.jsonl`. Any failure results in the original bytes being restored.
- For crash safety: Before writing to the page file, a commit record is written to `translated/.translation-revision-intent.v1.json` (previous checkpoint hash, new generation, complete revision record). The write order is: intent → page file → new snapshot → checkpoint (commit point) → `revisions.v1.jsonl` → delete intent. If any of these steps fail (e.g., process dies, power outage, API outage), the next revision (holding the checkpoint lock) will deterministically recover: if the checkpoint is still old, it will be rolled back (restore the page file from the previous snapshot and delete the new snapshot directory and temporary files); if the checkpoint has been advanced, it will be forwarded (missing log lines will be added). The result is always a complete old or complete new state. Stuck tasks (page file ahead of checkpoint, no intent record) are healed using the same process: the page file is restored based on the checkpoint, and only if the required snapshot is missing is it considered `publication_inconsistent`.
- The `translation-revise` subprocess is owned by a background task and is not associated with the request. If the client disconnects, the subprocess will not be terminated mid-commit. If a 120-second timeout occurs, Rust sends a SIGTERM signal (Python rolls back in the process), and after the grace period, a SIGKILL signal is sent. The partial commit left by SIGKILL is handled using the recovery process described above.

### Registration in Sidecar

After completion, Rust registers the modified pages in the sidecar view: it does not create a new pipeline attempt, the task status remains unchanged, and the current row for that page is updated in place (the row parsed by the real-time reader), and the `generation` for that attempt is incremented to ensure that the `(attempt, generation)` tuple seen by the reader is monotonically increasing. The page for the running attempt is left to its worker. Once all pages have the same hash as the checkpoint, old `generation-*` snapshot directories are deleted. Registration only accepts page hashes that are recorded in `revisions.v1.jsonl` and does not allow old checkpoint generations to overwrite new ones.

If `rerender: true` is set, a one-time in-place re-render is submitted, and the source cache is preserved in `artifacts/render_prewarm`, so if only the text is changed, it can still be hit.
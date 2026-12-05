> English translation of [docs/core/rust_api/12-job_runner 边界.md](../../../../../docs/core/rust_api/12-job_runner%20边界.md). The Chinese original is authoritative.

# job_runner boundaries

This document answers only one question:

**When changing `backend/packages/retainpdf-runner/src/job_runner`, where should the logic go?**

`job_runner` is the runtime execution layer. It is not the HTTP API layer, nor the view/presentation layer. It is responsible for actually running a job that has already been created: queueing, dispatching the workflow, starting the Python worker, consuming stdout/stderr, syncing runtime state, handling the OCR provider transport, and handling failure/cancellation/timeout.

## General rules

`job_runner` only does runtime execution; it does not do the following:

- It does not parse HTTP requests.
- It does not assemble external API views.
- It does not depend directly on `AppState`.
- It does not understand frontend display details.
- It does not expose raw private provider structures as published artifacts.
- It does not casually accept the whole `ProcessRuntimeDeps` bundle in leaf helpers.

Keep the dependency direction:

```text
services/jobs -> job_runner -> worker_command / ocr_provider / db facade
```

Inside `job_runner`, distinguish dependencies into two kinds as far as possible:

- `ProcessRuntimeDeps`
  Used by the orchestrator layer, e.g. workflow dispatch, the OCR flow, the main process runner entry point.
- `JobPersistDeps`
  Used by leaf helpers; when only `db + data_root + output_root` are needed, do not take the whole runtime deps bundle.

## Top-level modules

### `mod.rs`

Role:

- The `job_runner` facade.
- Exports the runner entry points and a few runtime helpers.
- Mounts the internal submodules.

Do not put here:

- Workflow business logic.
- Provider branch details.
- stdout rules.
- File download/unpacking implementation.

### `lifecycle.rs`

Role:

- Job queueing.
- Execution slot control.
- Cancel short-circuit.
- Dispatching by workflow to the OCR / translation / render / process runner.

Do not put here:

- Specific OCR provider logic.
- Python stdout parsing rules.
- Completion-state details of an individual worker.

### `runtime_owner.rs` / `worker_identity.rs`

Role:

- `runtime_owner.rs`: the exclusive runtime lock next to the job database (`jobs.db.runtime-owner.lock`). rust_api in in-process mode and retain-jobsd take it before startup reconciliation;
  if they cannot get it they exit, rather than reconciling jobs that another runtime is managing.
- `worker_identity.rs`: whether the worker pid recorded in the database is still our worker (whether the process identity recorded at spawn matches; old rows without identity information are roughly judged by start time).
- `shutdown_workers.rs`: when the job runtime exits, terminates the still-alive workers of jobs that are running in the database (verifying identity, terminating in parallel), without changing the database;
  the next startup's reconciliation takes over: jobs whose request log is clean are resumed automatically; translations that left requests with an unknown outcome are not resumed automatically and wait for user confirmation. Both forms go through
  `stop_owned_workers_after_runtime_shutdown`, and both first stop the tokio runtime (so the driver no longer writes to the database):
  - In-process mode: rust_api's `main.rs` calls it after `serve` returns; the runtime lock has already been released, so it re-acquires it (if it cannot get it, it doesn't touch anything);
  - retain-jobsd (packaged desktop version, dev stack): on receiving SIGTERM or Ctrl-C, or on noticing the supervisor is gone, `main.rs` calls it while holding the runtime lock (since 2026-11-26;
    previously jobsd just died or called `exit(0)`, and the workers became orphans that kept spending money). When rust_api's supervisor stops jobsd, it gives it `worker_terminate_grace_secs` + 3 seconds.
  Startup reconciliation, runtime patrol checks, cancellation, and jobsd's terminate all go through here before killing processes; do not kill a process group based solely on `worker_process_exists` any more.

For the trade-offs see `docs/ops/planning/api-reorg/20261019-worker进程身份与运行时独占.md`.

## process runner

Entry point:

- `process_runner.rs`

Boundaries:

- `process_runner.rs`
  Keeps only the worker execution orchestrator: start, collect the execution result, dispatch timeout/completion.
- `process_runner/startup.rs`
  Worker startup, persisting the pid and process identity (first `record_worker_identity`, then write the pid), cancel check before startup.
- `process_runner/execution.rs`
  Waits for the process, collects stdout/stderr, distinguishes completed/timed out. When the stdout reader task exits with an error (`ReaderFailed`),
  it immediately terminates the worker process tree and the job fails with that error, instead of keeping the worker running until the overall timeout.
- `process_runner/completion.rs`
  Completion-state classification, shutdown noise detection, applying the final state.
- `process_runner/completion_pipeline.rs`
  The overall wrap-up after completion: attaching stdout/stderr, validating the worker output contract, applying the completion state, failure AI diagnosis.
- `process_runner/timeout_support.rs`
  Recording the timeout failure state.
- `process_runner/io_support.rs`
  stdout/stderr consumption. Reads line by line; bytes that are not UTF-8 are decoded with the replacement character. Persisting the job for each line is throttled: when status, stage,
  stage detail, progress, error, failure, result or artifacts change, it is written immediately (no derived event is lost); lines where only `log_tail` changes are written
  at most once every 500ms; when there are unwritten lines it waits for the next line at most until the window ends, so even when the worker is silent they reach the database within half a second; before the reader task ends (on reaching the end or on an error)
  it writes the pending lines — on error the wrap-up re-reads the job from the database, since the last few lines are often the cause of the error; an occasional persistence failure is only logged, and only 3 consecutive failures count as a reader task error. Three kinds of
  persistence lines — stage observations, checkpoints and artifact publication — are not throttled, and any error is a reader task error.
- `process_runner/result_support.rs`
  Writing the process result back to the job.
- `process_runner/failure_ai_diagnosis.rs`
  Failure AI diagnosis.

Rules:

- New checks for artifacts required after a worker succeeds go in `process_contract.rs`, called by `completion_pipeline.rs`.
- New stdout label parsing does not go in the process runner; put it in `stdout_parser/*`.
- New Python worker command arguments do not go in the process runner; put them in `worker_command/*`.

## workflow flow

### `translation_flow.rs` + `translation_flow_*.rs`

Role:

- book / translate-only workflow orchestration.
- OCR child job creation and parent job state sync.
- Entering translation after OCR completes.
- After translation completes, deciding by `PipelinePlan` whether to enter render.

Boundaries:

- `translation_flow.rs`
  orchestrator.
- `translation_flow_child.rs`
  Reading the upload source, moving the parent job into OCR submitting, creating the OCR child.
- `translation_flow_artifacts.rs`
  Preparing input for continuing translation from existing OCR artifacts.
- `translation_flow_stage.rs`
  translation/render stage calls and the `ocr_child_finished` event.
- `translation_flow_executor.rs`
  Executing the plan that follows translation.
- `translation_flow_support.rs`
  OCR child final-state judgement and parent job wrap-up.

Rules:

- Do not read or write artifact details directly in `translation_flow.rs`; reuse of existing artifacts goes in `translation_flow_artifacts.rs`.
- Do not assemble Python commands here; command construction is in `worker_command/*`.

### `render_flow.rs` + `render_flow_artifacts.rs`

Role:

- render-only workflow orchestration.
- Preparing render input from existing translation artifacts.

Rules:

- `render_flow.rs` is only responsible for building the render command, setting the running/rendering state, and calling the process runner.
- Reading the source job, copying translation inputs, and validating the translations dir/source pdf go in `render_flow_artifacts.rs`.

## OCR flow

Entry point:

- `ocr_flow/mod.rs`

Boundaries:

- `ocr_flow/mod.rs`
  OCR child job orchestrator: initializing state, preparing the workspace, executing the provider transport, entering the normalize worker.
- `ocr_flow/provider_transport.rs`
  Local upload/remote URL, MinerU/Paddle provider dispatch.
- `ocr_flow/workspace.rs`
  OCR job paths and directory preparation.
- `ocr_flow/transport.rs`
  Source pdf preparation and remote source recovery.
- `ocr_flow/support.rs`
  Saving the OCR job, mirroring OCR state to the parent job, handling transport/source-pdf failures.
- `ocr_flow/status.rs`
  Mapping provider status to job stage/detail/progress.
- `ocr_flow/polling.rs`
  Generic poll waiting, timeout, cancel checks.

### MinerU

- `ocr_flow/mineru.rs`
  MinerU submit entry point; provider calls for the two chains, local batch and remote task.
- `ocr_flow/mineru_polling.rs`
  MinerU batch/task polling loop.
- `ocr_flow/mineru_status_handlers.rs`
  MinerU batch/task status handling; after done, records the provider result and enters the bundle download.
- `ocr_flow/mineru_retry.rs`
  MinerU query retry strategy, recognition of retryable errors.
- `ocr_flow/bundle_download.rs`
  Overall orchestration after a successful MinerU bundle: readiness wait, download retry, unpack, markdown export.
- `ocr_flow/bundle_ready_wait.rs`
  Bundle readiness probe waiting and degraded fallback.
- `ocr_flow/bundle_download_retry.rs`
  Retrying the actual bundle download.
- `ocr_flow/bundle_events.rs`
  Bundle retry/degraded events and the `ocr_result_ready` status flag.
- `ocr_flow/bundle_retry_policy.rs`
  Pure bundle retry/fallback/timeout policy.
- `ocr_flow/markdown_bundle.rs`
  Provider raw markdown export.

Rules:

- Provider API protocol fields go preferably in `ocr_provider/mineru/*`.
- Job state updates go in `ocr_flow/status.rs` or the status handler.
- Retry decisions go in the retry/policy modules; do not stuff them into the polling loop.
- Bundle download events all go through `bundle_events.rs`.

### Paddle

- `ocr_flow/paddle.rs`
  Paddle submit/poll/download main flow.
- `ocr_flow/paddle_payload.rs`
  Building the Paddle optional payload.
- `ocr_flow/paddle_errors.rs`
  Attaching Paddle provider errors to the job.
- `ocr_flow/paddle_markdown.rs`
  Paddle markdown artifact materialization.

Rules:

- Do not write Paddle request parameters in random places outside the transport orchestrator; keep them all in `paddle_payload.rs`.
- Do not scatter Paddle error mapping through the polling; it all goes through `paddle_errors.rs`.

## stdout parser

Entry point:

- `stdout_parser/mod.rs`

Boundaries:

- `labels.rs`
  stdout label constants.
- `state.rs`
  Shared state helpers for the stdout parser.
- `artifact_fields.rs`
  Mapping from stdout labels / structured artifact keys to internal artifact fields.
- `artifact_rules.rs`
  Writing artifact lines and `artifact_published` JSON events into job artifacts.
- `metric_rules.rs`
  `pages processed`, `translated items`, timing metrics.
- `stage_rules.rs`
  Stage changes triggered by stdout lines.
- `failure.rs`
  Provider failure attribution.

Rules:

- The artifact modules only write artifacts; they do not advance the stage.
- Stage advancement goes only in `stage_rules.rs`.
- Do not stuff metrics into artifacts.
- For a new stdout label, always consider whether it belongs to artifact, metric, stage or failure.

## Contract modules

### `process_contract.rs`

Role:

- Determining the worker type from the worker command.
- Validating the artifacts that must exist after a worker exits successfully.

Rules:

- If a Python worker exits successfully but key artifacts are missing, it should fail here.
- Do not hand-write artifact checks for a particular stage in the main process runner flow.

### `stage_contract.rs`

Role:

- Resolving, from existing job artifacts, the inputs needed for OCR -> translation and translation -> render.
- Validating stage-ready conditions such as the source pdf, normalized document, and translations manifest.

Rules:

- Retry, resume and from-artifacts workflows should reuse the ready input resolution here.
- Do not re-parse artifact paths in each flow.

### `artifact_requirements.rs`

Role:

- Shared artifact path resolution and file/dir existence checks.

Rules:

- Only does path and existence checks.
- Does not understand specific workflows.

## When not to split further

Do not keep splitting for the sake of line counts in these cases:

- The module already has a single algorithmic responsibility, e.g. page range parsing, retry strategy.
- After splitting, the call chain is harder to read than before.
- A trait/generic would have to be introduced to eliminate a small amount of duplication.
- Two poll loops merely look alike, but their parameters, error messages and state handling differ.

Prefer splitting in these cases:

- The same file contains both orchestration and provider protocol details.
- The same function does state judgement, event writing, file path resolution and process control all at once.
- A leaf helper takes the whole `ProcessRuntimeDeps` bundle for one path or one db write.
- artifact, stage, metric and failure rules are mixed together.

## Minimal verification

After changing `job_runner`, run at least:

```bash
cargo test --manifest-path backend/api/Cargo.toml ocr_flow -- --nocapture
cargo test --manifest-path backend/api/Cargo.toml stdout_parser -- --nocapture
cargo test --manifest-path backend/api/Cargo.toml process_runner -- --nocapture
cargo test --manifest-path backend/api/Cargo.toml
```

If you only change one small module, you can run the corresponding filter first, but before wrapping up it is recommended to run the full Rust API test suite.

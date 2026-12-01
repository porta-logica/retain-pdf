> English translation of [backend/api/STAGE_EXECUTION_CONTRACT.md](../../../../backend/api/STAGE_EXECUTION_CONTRACT.md). The Chinese original is authoritative.

# Stage Execution Contract

This document answers one question:

**How does `job_runner` drive each stage, and what semantics are part of the stable contract?**

Related documents:

- Overall architecture boundaries:
  [`RUST_API_ARCHITECTURE.md`](RUST_API_ARCHITECTURE.md)
- Current API map:
  [`CURRENT_API_MAP.md`](CURRENT_API_MAP.md)
- OCR provider contract:
  [`OCR_PROVIDER_CONTRACT.md`](OCR_PROVIDER_CONTRACT.md)

## 1. Goals

`job_runner` is responsible for connecting the Rust-side job state machine to the Python worker execution chain.

It is not responsible for:

- HTTP request parsing
- Job view assembly
- OCR provider transport details

It is responsible for:

- Selecting the execution chain
- Writing stage specifications
- Starting the Python worker
- Consuming stdout/stderr
- Updating the job runtime state
- Handling timeouts, cancellations, and failures

## 2. Current stage families

The current execution chains are divided into 4 categories:

1. OCR provider transport
2. `normalize`
3. `translate`
4. `render`

These correspond to the official specifications:

- `normalize.stage.v1`
- `translate.stage.v1`
- `render.stage.v1`

The official installation entry point is `retainpdf-pipeline normalize-ocr|translate-only|render-only`.
The script entry point is only for compatibility and fallback in environments without an installed package; `process_contract` recognizes both command forms,
so successful product validation will not be bypassed by the startup method.

There is also an **auxiliary process** (not a stage, and does not change the task status): `render_prepare.stage.v1`
(`python -m retainpdf_pipeline.render.workflow.prepare_stage`, specification is
`specs/render-prepare.spec.json`). After translation, when rendering, Rust launches this process along with the translation process,
to perform rendering preparations that are independent of the translation (cached in `artifacts/render_prepare/`; recycled after the job ends based on `RUST_API_DERIVED_CACHE_RETENTION_DAYS`, and rendering proceeds even if it's missing),
and waits for it to complete within a time limit after the translation is successful before proceeding to rendering; if it fails to start, fails, or times out, only a log is recorded (`logs/render-prepare.log`), and rendering proceeds normally.
In the `rpr_fit` route, it also assumes that each page is converted, first calculating and storing the background/font color for each page into a per-page cache (2026-11-02), and when rendering after translation, only re-sampling pages that do not match.
The parameters are taken from the same fields as `render.stage.v1` and do not include credentials. The entry point code is:
[render_prepare.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/render_prepare.rs).

`provider.stage.v1` is read using `python -m retainpdf_pipeline.ocr provider-ocr|provider-case`. In production, MinerU and Paddle HTTP
provider transports are directly orchestrated by Rust's `ocr_flow`, and only the normalization is passed to the Python worker; only local command-line OCR, Paddle
official CLI, and streaming OCR (GLM-OCR) are launched by Rust using `provider-ocr`. `provider-case` is only used locally.

## 3. Workflow to stage chain mapping

### 3.1 `workflow=book`

Chain:

```text
OCR child job
  -> provider transport
  -> normalize
parent job
  -> translate   (in parallel: `render prepare` auxiliary process)
  -> render
```

The provider transport here is the Rust runtime logic, not `retainpdf-pipeline provider-case`.

Entry point code:

- [translation_flow.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/translation_flow.rs)

### 3.2 `workflow=translate`

Chain:

```text
OCR child job
  -> provider transport
  -> normalize
parent job
  -> translate
```

Does not proceed to rendering.

### 3.3 `workflow=render`

Chain:

```text
reuse source.artifact_job_id
  -> render
```

Entry point code:

- [render_flow.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/render_flow.rs)

### 3.4 `workflow=ocr`

Chain:

```text
provider transport
  -> normalize
```

Entry point code:

- [ocr_flow/mod.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/ocr_flow/mod.rs)

Current additional constraints:

- `ocr_flow/mod.rs`
  is the only orchestrator for the OCR sub-process
- Only it can:
  - Select the local upload / remote URL transport branch
  - Assemble the provider client and distribute it to specific transport helpers
  - Assemble the normalize stage command
  - Pass the OCR sub-process back to the generic `process_runner`
- Other sub-modules under `ocr_flow/*` are only responsible for:
  - provider transport
  - workspace/path preparation
  - provider result/raw artifact handling
  - source PDF recovery
  - leaf helpers for files that are ready to be uploaded or remote source PDFs

## 4. Runtime main modules

### 4.1 `lifecycle`

File:

- [lifecycle.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/lifecycle.rs)

Responsibilities:

- Job enters the queue
- Acquires an execution slot
- Cancels short circuits and persists queued jobs
- Dispatches to:
  - `ocr_flow`
  - `translation_flow`
  - `render_flow`
  based on the workflow

Current conventions:

- `lifecycle.rs` only retains the top-level orchestration for the runner
- `should_skip_job_execution(...)`
  handles cancel/canceled short circuits
- `persist_queued_job(...)`
  handles queued state persistence
- `dispatch_workflow(...)`
  handles workflow -> runner flow dispatch
- `persist_failed_job(...)`
  handles failure cleanup
- `clear_job_cancel_request(...)`
  handles unified cleanup of the cancel registry

### 4.2 Stage command factory

File:

- [worker_command.rs](../../../../backend/packages/retainpdf-data/src/worker_command.rs)
- [worker_command/stage_specs.rs](../../../../backend/packages/retainpdf-data/src/worker_command/stage_specs.rs)
- [worker_command/entrypoints.rs](../../../../backend/packages/retainpdf-data/src/worker_command/entrypoints.rs)

Responsibilities:

- Writing stage specifications
- Selecting the Python entry point
- Generating the final command

### 4.3 `worker_process`

File:

- [worker_process.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/worker_process.rs)

Responsibilities:

- Starting the Python worker
- Injecting environment variables
- Terminating the process tree

### 4.4 `process_runner`

File:

- [process_runner.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner.rs)
- [process_runner/startup.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/startup.rs)
- [process_runner/execution.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/execution.rs)
- [process_runner/result_support.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/result_support.rs)
- [process_runner/timeout_support.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/timeout_support.rs)
- [process_runner/failure_ai_diagnosis.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/failure_ai_diagnosis.rs)
- [process_runner/io_support.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/io_support.rs)

Responsibilities:

- `process_runner.rs`
  only retains the orchestrator
- `startup.rs`
  starts the worker and writes the initial running state
- `execution.rs`
  reads stdout/stderr, waits for the process to finish, and handles timeout branches
- `result_support.rs`
  fills in the `ProcessResult`
- `timeout_support.rs`
  timeout state and persistence
- `failure_ai_diagnosis.rs`
  AI failure diagnosis
- `io_support.rs`
  stdout/stderr consumption strategy; leaf helpers only take `JobPersistDeps + canceled_jobs`

### 4.5 `runtime_state`

File:

- [runtime_state.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/runtime_state.rs)

Responsibilities:

- Maintains runtime changes for artifacts/runtime/failure.

## 5. Runtime state semantics

Current job status:

- `queued`
- `running`
- `succeeded`
- `failed`
- `canceled`

Current common stages:

- `queued`
- `ocr_submitting`
- `ocr_upload`
- `mineru_processing`
- `normalizing`
- `translating`
- `rendering`
- `finished`
- `failed`
- `canceled`

Rules:

- `status` is the final category
- `stage` is the current execution phase
- `stage_detail` is a human-readable description of the runtime state

Do not put business logic into the `stage` text.

## 6. stdout contract

The Python worker returns runtime hints through stdout.

The current important labels are in:

- [stdout_parser/mod.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/stdout_parser/mod.rs)

Examples:

- `job root`
- `source pdf`
- `layout json`
- `normalized document json`
- `normalization report json`
- `translations dir`
- `output pdf`
- `summary`

Rules:

- When adding new worker products that the Rust side needs to consume, prioritize the stdout label contract.
- Do not let the route/service layer directly guess the Python output directory.

## 7. Timeout / cancel contract

### 7.1 Cancel

Currently, the cancel process has two levels:

- cancel registry
- process termination

Modules:

- [cancel_registry.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/cancel_registry.rs)
- [worker_process.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/worker_process.rs)

Semantics:

- After a job is marked as canceled, the runner will try to terminate the process tree.
- The `normalizing` stage allows limited continuation to complete the process.

### 7.2 Timeout

Semantics:

- `request_payload.runtime.timeout_seconds`: How long without progress will it be judged as stuck (starting from the last new stage/progress, checkpoint, or artifact, see `process_runner/io_support.rs`'s `ProgressMark`); before 2026-10-31, the entire duration is calculated from the process start.
- Absolute maximum `RUST_API_WORKER_MAX_RUNTIME_SECS` (default 24 hours, `0` means unlimited; takes the smaller value if `timeout_seconds` is larger).
- `request_payload.runtime.no_output_timeout_seconds`: How long without any stdout (default is `0` to disable).
- After a timeout, the runner is responsible for killing the worker.
- Then, the job is marked as `failed`.

Current details:

- No progress -> `no progress for {N}s` (previously `normalization timeout` / `provider timeout`)
- Reached absolute maximum -> `max runtime {N}s exceeded`
- No output -> `no output for {N}s`

Currently, this is handled by:

- `process_runner/io_support.rs`
- `process_runner/timeout_support.rs`

## 8. Success and failure determination

`process_runner` currently categorizes the process result into 4 categories:

- `Canceled`
- `Succeeded`
- `SucceededWithShutdownNoise`
- `Failed`

That is:

- The process exit code is not the only standard.
- If the artifacts have been completely written, some Python shutdown noise will be considered as success.

This set of rules is concentrated in:

- [process_runner.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner.rs)

## 9. Artifacts contract

The core artifact fields that `job_runner` currently depends on include:

- `job_root`
- `source_pdf`
- `layout_json`
- `normalized_document_json`
- `normalization_report_json`
- `translations_dir`
- `output_pdf`
- `summary`
- `provider_raw_dir`
- `provider_zip`
- `provider_summary_json`

Rules:

- Try to pass the downstream input through artifacts when switching stages.
- Do not let the downstream guess the path.
- Readiness checks on the Rust side are concentrated in:
  - [stage_contract.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/stage_contract.rs)
  - [process_contract.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_contract.rs)
- `stage_contract.rs` determines whether it is possible to continue across stages:
  - OCR -> translate requires `source_pdf`, `normalized_document_json`
  - translate -> render requires `source_pdf`, `translations_dir`, `translation-manifest.json`
- `process_contract.rs` determines whether the Python worker successfully exits:
  - The normalize worker requires `normalized_document_json`, `normalization_report_json`
  - The translate worker requires `translations_dir`, `translation-manifest.json`, `summary`
  - The render worker requires `output_pdf`, `summary`
- The job detail API will expose these readiness checks through `data.contracts` for frontend display and debugging.
- The job events API will include the same readiness structure in the `payload.contracts` of the `failure_classified` / `job_terminal` events in the failure state, to avoid the frontend making additional requests for details when displaying failures.
- When a Python worker publishes an artifact, it should prioritize outputting a structured stdout JSON:
  `{"event_type":"artifact_published","payload":{"artifact_key":"...","path":"..."}}`.
  The Rust `stdout_parser` will consume this structured event and update the `JobArtifacts`; the old `xxx: path`
  label is still retained for compatibility.

## 10. Team collaboration red lines

### Red line 1

When adding a new stage field, first modify:

- `commands/stage_specs.rs`

Do not modify the route parameters first.

### Red line 2

When adding a new worker entry point, first modify:

- `commands/entrypoints.rs`

Do not create temporary commands in `process_runner`.

### Red line 3

When adding a new cancel/timeout semantic, prioritize modifying:

- `cancel_registry.rs`
- `worker_process.rs`
- `process_runner.rs`

Do not add a separate copy in `translation_flow` / `render_flow`.

### Red line 4

When adding a new artifacts path semantic:

- worker output -> stdout label contract
- Rust consumption -> `stdout_parser` + `runtime_state`

Do not directly parse the Python directory structure in the route/service layer.

## 11. Recommended modification path

### Scenario 1: Adding a new Python stage

Order:

1. `commands/stage_specs.rs`
2. `commands/entrypoints.rs`
3. Corresponding flow module
4. `stdout_parser`
5. `runtime_state`

### Scenario 2: Adjusting the OCR child -> parent handover fields

Order:

1. `ocr_flow/mod.rs`
2. `translation_flow.rs`
3. `runtime_state.rs`

### Scenario 3: Adjusting the input source for render-only

Order:

1. `render_flow.rs`
2. `storage_paths`
3. Optionally add presentation summary

## 12. One-sentence constraint

The stable boundary of `job_runner` should be:

- The upstream provides it with `JobRuntimeState`
- It drives the Python worker through specifications
- It collects the running results through stdout/artifacts
- It updates the job status to the Rust persistence layer

Any responsibilities other than these should not be added to it.
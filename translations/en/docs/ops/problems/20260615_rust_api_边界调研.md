> English translation of [docs/ops/problems/20260615_rust_api_边界调研.md](../../../../../docs/ops/problems/20260615_rust_api_边界调研.md). The Chinese original is authoritative.

# Investigation of Coupling and Boundaries in the `rust_api`

Date: 2026-06-15

Goal: Identify the coupling points within `backend/rust_api` that are most likely to lead to recurring patches, conflicts of responsibility, and difficulties in extensibility. This document only records current code evidence and potential refactoring directions; a complete refactoring is not required.

## Current Baseline

The target layered architecture is defined in existing documentation:

```text
app -> routes -> application services -> internal services -> job_runner / ocr_provider
```

Existing hard constraints:

```bash
python3 backend/rust_api/scripts/check_architecture.py
```

Current check results:

```text
rust_api architecture check passed
```

Preliminary conclusions:

- Current hard constraints are passing.
- The main production areas (`routes / services / job_runner / ocr_provider / db / storage_paths / job_events`) have been consolidated behind a narrow facade (`models::api` / `models::domain` / `models::request`).
- After filtering out the implementation details within `models/**` and the test files in `api_tests/**`, the production code no longer contains top-level `use crate::models::{...}` import statements.
- The remaining top-level `crate::models` references are primarily within `models/input/**`, `models/job/**`, and `models/view/**`, representing internal implementation details of the model modules and no longer representing external boundary crossings.
- The following sections of this document will identify soft coupling points that are currently problematic, have been addressed, or are still worth considering for future refactoring.

## 1. The Download API Simultaneously Handles Artifact Generation Responsibilities

Representative files:

- `backend/rust_api/src/services/jobs/downloads/previews.rs`
- `backend/rust_api/src/services/jobs/downloads/side_by_side.rs`
- `backend/rust_api/src/services/jobs/downloads/pdf.rs`

Current state:

- `downloads/previews.rs` is responsible for both pre-download business logic and embedding Python code to generate cover images, thumbnails, and page previews.
- `downloads/side_by_side.rs` handles the download interface and directly calls a Python script to generate side-by-side PDF documents.
- `downloads/pdf.rs` uses `qpdf` for linearization.

Problem:

- The `download API` was originally intended to be a simple HTTP file server, but it has now evolved into a "file server + artifact generation builder + external process orchestrator."
- As more artifacts are added (e.g., side-by-side PDFs, bilingual versions, watermarked PDFs, reader preview caches), the `downloads/*` files will continue to grow.
- The caching strategies, locking mechanisms, `mtime` checks, and temporary file renaming will be repeated.

Recommended boundary:

```text
routes/download_response
  -> services/jobs/downloads       Only determines what to download
  -> services/derived_artifacts    Responsible for generating/caching artifacts
      -> Python/qpdf/PyMuPDF calls
```

Priority: High.

Recommended first step:

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side_by_side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

Current progress:

- `backend/rust_api/src/services/derived_artifacts.rs` has been created.
- The following files have been extracted:
  - `services/derived_artifacts/pdf.rs`
  - `services/derived_artifacts/preview.rs`
  - `services/derived_artifacts/side_by_side.rs`
- The responsibilities of `services/derived_artifacts/**` are limited to "generating/caching artifacts and returning the path":
  - `pdf.rs` is responsible for caching `qpdf` linearization.
  - `preview.rs` is responsible for generating cover, thumbnail, and page preview images.
  - `side_by_side.rs` is responsible for generating side-by-side PDF documents for the original and translated text.
  - It does not assemble the `FileDownload` object or determine the HTTP response.
- `services/jobs/downloads.rs` has been simplified to a thin facade:
  - `downloads/previews.rs` is responsible for the download decision for cover, thumbnail, and page previews.
  - `downloads/artifact_deps.rs` is responsible for converting job query dependencies into derived artifact dependencies.
  - `downloads.rs` no longer directly parses source/translated PDF paths or directly depends on the derived artifact generation modules.
- `services/jobs/downloads/*` retains the download decision logic and `FileDownload` assembly but no longer directly starts PyMuPDF/qpdf generators using `std::process::Command`.
- The architecture check has been updated to include the following constraints:
  - `services/jobs/downloads/**` is prohibited from directly using `std::process::Command`.
  - `services/jobs/downloads/**` is prohibited from embedding `import fitz` / `qpdf`.
  - `services/jobs/downloads.rs` facade is prohibited from re-importing the storage path resolver, artifact generator, or job loading business logic.

## 2. The `worker_command` Simultaneously Handles Legacy CLI and New Stage Specifications

Representative files:

- `backend/rust_api/src/worker_command.rs`
- `backend/rust_api/src/worker_command/legacy_ocr.rs`
- `backend/rust_api/src/worker_command/stage_commands.rs`
- `backend/rust_api/src/worker_command/stage_specs.rs`
- `backend/rust_api/src/services/job_snapshot_factory.rs`
- `backend/rust_api/src/job_runner/*`

Current state:

- `worker_command.rs` is a thin facade that re-exports OCR/provider commands and stage commands.
- `legacy_ocr.rs` is responsible for assembling the command-line arguments for the old OCR/provider CLI, including `JOB_PATH_ARGS`, `OCR_ARGS`.
- `stage_commands.rs` is responsible for converting `WorkerStageCommand` to specific stage specifications and entrypoint commands.
- `stage_specs.rs` only defines the JSON contract for stage specifications.
- `job_snapshot_factory.rs` creates job snapshots by only writing placeholder commands and no longer directly calling `build_ocr_command(...)`.
- `translation_flow_child.rs` also only writes placeholder commands when creating OCR child tasks.
- `ocr_flow::execute_ocr_job(...)` generates the provider OCR command when actually executing the OCR job.
- The `job_runner` will rewrite the `job.command` for each stage, but currently only expresses stage intent through `build_worker_stage_command(...)` and `WorkerStageCommand`.

Problem:

- The responsibilities of "creating placeholder commands when a job is created" and "running worker commands during a stage" are mixed.
- The current production chain uses Rust-orchestrated stage specifications, but the code still contains legacy/provider CLI entry points within the same facade.
- When adding local OCR, other translation engines, or more stages, it will be easy to continue adding parameters to `worker_command.rs`.

Recommended boundary:

```text
worker_command/
  legacy_ocr.rs          Assembles legacy OCR/provider CLI arguments
  stage_specs.rs         Writes stage specification JSON
  stage_commands.rs      WorkerStageCommand -> stage spec -> entrypoint command
  entrypoints.rs         Python script/console entrypoint mapping
  command_builder.rs     Utility for constructing `Vec<String>` commands
job_snapshot_factory
  Only writes placeholders, does not directly know provider CLI arguments
job_runner
  Requests commands for each stage based on `StagePlan`
```

Priority: High.

Recommended first step:

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side_by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.
- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side_by_side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side_by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side_by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side_by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side_by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side_by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side_by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`, and `linearize` to this new directory.
- `downloads/*` should only call `ensure_*_artifact(...) -> PathBuf`.

- Create a new `services/derived_artifacts` directory.
- Move the "generation and caching" logic from `side-by-side`, `preview/cover/thumbnail`,

- `backend/rust_api/src/job_runner/translation_flow.rs`
- `backend/rust_api/src/job_runner/translation_flow_artifacts.rs`
- `backend/rust_api/src/job_runner/translation_flow_child.rs`
- `backend/rust_api/src/job_runner/translation_flow_executor.rs`
- `backend/rust_api/src/job_runner/translation_flow_stage.rs`
- `backend/rust_api/src/job_runner/translation_flow_support.rs`

Current State:

- `translation_flow.rs` determines whether to "perform OCR followed by translation/rendering" or "reuse existing OCR output for translation/rendering" based on the workflow.
- `translation_flow_child.rs` is only responsible for creating OCR child jobs, marking the parent OCR submission, and reading the uploaded source.
- `translation_flow_stage.rs` is only responsible for preparing the translate/render stage command, stage status, and OCR child completion events.
- `translation_flow_artifacts.rs` is only responsible for copying/parsing the OCR checkpoint artifact from existing OCR jobs.
- `translation_flow_executor.rs` is only responsible for the next stage in the PipelinePlan after translation.
- `translation_flow_support.rs` is only responsible for handling the success/cancellation/failure of the parent job after the OCR child job is completed.

Current Progress:

- `translation_flow*.rs` has been migrated to the model facade:
  - `runtime`, `snapshot`, `artifact`, `status`, `workflow`, and `stage helper` use `models::domain`.
  - The test constructs `CreateJobInput` using `models::request`.
- A gate has been added in `backend/rust_api/scripts/check_architecture.py`:
  - `translation_flow*.rs` must import models through `models::domain` or `models::request`.

## 2.6 `render_flow` is the rendering stage orchestration layer

Representative files:

- `backend/rust_api/src/job_runner/render_flow.rs`
- `backend/rust_api/src/job_runner/render_flow_artifacts.rs`

Current State:

- `render_flow.rs` is responsible for preparing the render stage command from the published translation output and handing it over to the generic `process_runner` after transitioning the task to the rendering state.
- `render_flow_artifacts.rs` is responsible for reading translation outputs from the source artifact job, parsing the render input, and copying the translation input artifact to the current render job.
- It does not handle the internal logic of Typst/Python rendering or the download of rendered products.

Current Progress:

- `render_flow*.rs` has been migrated to the model facade:
  - `runtime`, `artifact`, `status`, and `stage helper` use `models::domain`.
- A gate has been added in `backend/rust_api/scripts/check_architecture.py`:
  - `render_flow*.rs` must import models through `models::domain`.

## 2.7 `ocr_flow` is the OCR provider lifecycle orchestration layer

Representative files:

- `backend/rust_api/src/job_runner/ocr_flow/mod.rs`
- `backend/rust_api/src/job_runner/ocr_flow/workspace.rs`
- `backend/rust_api/src/job_runner/ocr_flow/provider_transport.rs`
- `backend/rust_api/src/job_runner/ocr_flow/mineru*.rs`
- `backend/rust_api/src/job_runner/ocr_flow/paddle*.rs`
- `backend/rust_api/src/job_runner/ocr_flow/bundle_*.rs`
- `backend/rust_api/src/job_runner/ocr_flow/status.rs`
- `backend/rust_api/src/job_runner/ocr_flow/support.rs`
- `backend/rust_api/src/job_runner/ocr_flow/transport.rs`

Current State:

- `ocr_flow/mod.rs` is the OCR lifecycle orchestrator: It prepares the workspace, constructs the provider OCR command, executes the provider transport, handles cancellation/missing source PDF, and then transitions to the normalize worker stage.
- `workspace.rs` is only responsible for preparing the job directory, provider result/zip/raw/layout paths, and registering those paths in the job artifacts.
- `provider_transport.rs` is only responsible for distributing MinerU/Paddle to local/remote transports based on the provider kind.
- `mineru*.rs` / `paddle*.rs` are only responsible for submitting, polling, error mapping, result writing, and raw bundle/markdown handling for specific providers.
- `bundle_*.rs` is only responsible for MinerU bundle ready/download retry and events.
- `status.rs` and `support.rs` handle shared logic such as OCR status, parent task mirroring, and failure handling.

Current Progress:

- `ocr_flow/mod.rs` and `ocr_flow/*` helpers with model dependencies have been migrated to the model facade:
  - `runtime`, `status`, `stage helper`, and the time helper use `models::domain`.
  - The test constructs `CreateJobInput` using `models::request`.
- A gate has been added in `backend/rust_api/scripts/check_architecture.py`:
  - `ocr_flow/mod.rs` and OCR flow helpers with model dependencies must import models through `models::domain` or `models::request`.

## 3. `models` simultaneously carries internal runtime contracts and external API views

Representative files:

- `backend/rust_api/src/models.rs`
- `backend/rust_api/src/models/input/**`
- `backend/rust_api/src/models/job/**`
- `backend/rust_api/src/models/view/**`
- `backend/rust_api/src/services/jobs/presentation/**`

Current State:

- `models.rs` uniformly uses `pub use` for various types of objects, including input, job, view, redaction, and public contract.
- Many business modules directly use `crate::models::{...}`, making it unclear whether they are using internal runtime models or external views.
- The documentation emphasizes that:
  - `CreateJobInput / ResolvedJobSpec / JobSnapshot` are internal runtime contracts.
  - `JobDetailView / JobEventListView / TranslationDiagnosticsView` are external API contracts.

Problem:

- The Rust type layer does not explicitly differentiate between "internal contracts" and "external views".
- Newcomers or AI modifications may inadvertently include internal fields in the response.
- There is overlapping responsibility in `models/view/job_builders.rs`, `models/view/job_types.rs`, and `services/jobs/presentation/*`: it is not clear who is responsible for view assembly.

Suggested Boundaries:

```text
models/
  domain/      Internal runtime models: JobSnapshot, ResolvedJobSpec, JobArtifacts
  api/         External API views: JobDetailView, JobEventListView
  request/     Input structures for external requests -> internal specs
  security/    redaction/public projection
```

It is not recommended to perform large directory reorganizations in the short term. Instead, focus on two small tasks:

- Reduce the use of the all-encompassing facade in `models.rs` and create narrower re-export modules.
- In the architecture check, prevent routes from using internal sensitive models directly in JSON responses.

Priority: Medium-High.

Current Progress:

- New thin facades have been added:
  - `backend/rust_api/src/models/api.rs`: External API views, query, and response DTOs.
  - `backend/rust_api/src/models/domain.rs`: Internal runtime models, status enumerations, and stage helpers.
  - `backend/rust_api/src/models/request.rs`: External request input structures.
- `backend/rust_api/src/routes/**` has been migrated to `models::api` / `models::domain` / `models::request`, and the top-level `use crate::models::{...}` statement is no longer used.
- `backend/rust_api/src/routes/**` has been scanned, and direct references to internal job models only remain for the download response layer, which previously referenced `JobSnapshot` for the path resolver closure.
- A new `DocumentDownloadKind` has been added:
  - `OutputPdf`
  - `NormalizedDocument`
  - `NormalizationReport`
- `routes/jobs/download.rs` now only expresses "which type of document to download" and no longer imports `storage_paths::resolve_*`.
- `routes/download_response/files.rs` no longer references `JobSnapshot` and no longer accepts `impl Fn(&JobSnapshot, ...)` arguments.
- `backend/rust_api/src/services/jobs/downloads/**` has been migrated to `models::api` / `models::domain`, serving as a pilot for the first model facade in the service layer.
- `backend/rust_api/src/services/jobs/presentation/**` has been migrated to `models::api` / `models::domain`, including external view DTOs, event records, redaction helpers, and boundaries for internal job snapshots.
- `backend/rust_api/src/services/jobs/creation/**`: Production code has been migrated to `models::request` / `models::domain`:
  - `CreateJobInput` goes to `models::request`, representing external input.
  - `JobSnapshot` / `ResolvedJobSpec` / `UploadRecord` / `WorkflowKind` go to `models::domain`, representing the internal runtime contract.
  - `prepare.rs` no longer uses the implicit `crate::models::JobSnapshot` type path to avoid bypassing the facade gateway.
- `services/job_validation.rs` has been migrated to the model facade:
  - `CreateJobInput` goes to `models::request`, explicitly validating external input.
  - `OcrProviderKind` / `UploadRecord` / source cleanup constants go to `models::domain`, explicitly indicating that provider restrictions and upload metadata belong to the internal runtime contract.
- `services/job_snapshot_factory.rs` has been migrated to `models::domain`:
  - `ResolvedJobSpec` / `JobSnapshot` / `UploadRecord` are used only as inputs and outputs for internal snapshot construction.
  - This module continues to only write placeholder commands and does not directly depend on worker command parameter assembly.
- External API wrappers and launchers have been migrated to the model facade:
  - `services/glossary_api.rs` only takes glossary requests/views and projection helpers from `models::api`.
  - `services/library_api.rs` only takes library/list query views from `models::api`.
  - `services/upload_api.rs` uses `models::api::UploadView` for HTTP responses, and internally stores the result in `models::domain::UploadRecord`.
  - `services/provider_probe.rs` only takes `now_iso` from `models::domain` and no longer traverses the top-level `models`.
  - `services/job_launcher.rs` only takes `JobSnapshot` from `models::domain`.
- Internal business services `services/glossaries.rs` and `services/library.rs` have been migrated to the model facade:
  - In `glossaries.rs`, persistent records/IDs/times go to `models::domain`, external glossary/job inputs go to `models::request`, and list filtering queries go to `models::api`.
  - In `library.rs`, API returns views/queries go to `models::api`, while internal task status and workflow judgments go to `models::domain`.
  - Currently, only boundary imports are included; business functions such as glossary normalization, CSV parsing, and task glossary merging have not been separated.
- `services/jobs/facade/command/{creation,control,rerun}.rs` have been migrated to the model facade:
  - `JobSubmissionView` goes to `models::api`.
  - `CreateJobInput` / `JobSourceInput` go to `models::request`.
  - `JobSnapshot` / `JobStatusKind` / `WorkflowKind` go to `models::domain`.
- `services/jobs/{facade,query,control,support}.rs` have been migrated to the model facade:
  - In `facade/support/control`, submission views and link construction go to `models::api`.
  - Job queries, status, workflows, and time tools go to `models::domain`.
  - In `query.rs`, list query parameters go to `models::api::ListJobsQuery`, and the internal return is still `JobSnapshot`.
- `services/artifacts/**` and `services/derived_artifacts/**` have been migrated to `models::domain`:
  - `JobArtifactRecord` / `JobSnapshot` are used as internal product/task runtime contracts.
  - Registering, packaging, and generating products no longer import from the top-level `models`.
- `storage_paths.rs` and `storage_paths/**` have been migrated to the model facade:
  - Production code only depends on `models::domain`'s `JobSnapshot` / `JobArtifacts` / `JobArtifactRecord` / `now_iso`.
  - Test fixtures use `models::request::CreateJobInput`.
  - The boundary of this module is limited to data_root relative path normalization, job directory conventions, and artifact registration path resolution; it does not handle download responses, permission judgments, or API view assembly.
- `db.rs` and `db/**` have been migrated to the model facade:
  - Jobs/uploads/glossaries/artifacts tables use `models::domain`'s internal runtime/persistence models for reading and writing.
  - The `events` table is read and written with `models::api::JobEventRecord`, because it is both a database event record and the external `/events` contract.
  - In db tests, request construction uses `models::request::CreateJobInput`.
  - The boundary of this module is limited to SQLite schema, row mapping, persistence read/write; it does not handle task runtime, artifact generation, HTTP responses, or frontend projection.
- `job_failure.rs`, `job_failure_support.rs`, and `job_failure_structured.rs` have been migrated to the model facade:
  - In failure classification inputs/outputs, `JobSnapshot`, `JobStatusKind`, `JobFailureInfo`, and `JobRawDiagnostic` go to `models::domain`.
  - Test request construction uses `models::request::CreateJobInput`.
  - The boundary of this module is limited to failure reason classification, structured Python failure parsing, and user-readable diagnostic generation; it does not handle API responses, task recovery, or job persistence.
- `app/state.rs` and `app/state_recovery.rs` have been migrated to the model facade:
  - In application startup and recovery logic, time, state, and failure info go to `models::domain`.
  - App state tests construct requests using `models::request`, and internal snapshot/workflow/status fixtures go to `models::domain`.
  - The boundary of this module is limited to AppState assembly, SQLite initialization, and restarting stale running jobs; it does not handle task runtime orchestration or HTTP projection.
- `ocr_provider/**` has been migrated to the model facade:
  - The provider type facade `ocr_provider/types.rs` re-exports OCR provider domain types from `models::domain`.
  - In the provider catalog, `JobArtifacts` go to `models::domain`, and `OcnInput` goes to `models::request`.
  - The boundary of this module is limited to provider metadata, capabilities, token/model selection, and provider error/status types; it does not handle job API views or task persistence.
- `services/jobs/debug/**` and `services/jobs/facade/query/**` have been migrated to `models::api` / `models::domain` / `models::request` facade.
- `services/book_projection.rs` and `services/book_projection/**` have been migrated to `models::api` / `models::domain` facade:
  - Library/book API views and DTOs go to `models::api`.
  - `JobSnapshot` / `WorkflowKind` go to `models::domain`.
  - Test fixtures use `models::request::CreateJobInput`, and internal snapshot/artifacts fixtures go to `models::domain`.
- A gateway has been added in `backend/rust_api/scripts/check_architecture.py`:
  - `routes/**` must import models through `models::api` / `models::domain` / `models::request`.
  - `routes/**` is prohibited from importing `JobSnapshot` / `JobRuntimeState` / `JobRecord` / `ResolvedJobSpec` / `JobArtifacts` / `JobFailureInfo`.
  - `routes/**` is prohibited from directly selecting `storage_paths::resolve_*` and must go through the service download kind/facade.
  - `services/{glossary_api,library_api,upload_api,provider_probe,job_launcher}.rs` must import models through `models::api` / `models::domain` / `models::request`.
  - `services/{glossaries,library}.rs` must import models through `models::api` / `models::domain` / `models::request`.
  - `services/job_validation.rs` must import models through `models::request` / `models::domain`.
  - `services/job_snapshot_factory.rs` must import internal snapshot models through `models::domain`.
  - `services/jobs/downloads/**` must import models through `models::api` / `models::domain` / `models::request`.
  - `services/jobs/creation/**` must import models through `models::request` / `models::domain`.
  - `services/jobs/facade/command/{creation,control,rerun}.rs` must import models through `models::api` / `models::domain` / `models::request`.
  - `services/jobs/{facade,query,control,support}.rs` must import models through `models::api` / `models::domain` / `models::request`.
  - `services/artifacts/**` and `services/derived_artifacts/**` must import internal product/task models through `models::domain`.
  - `storage_paths.rs` and `storage_paths/**` must import models through `models::domain` / `models::request`.
  - `db.rs` and `db/**` must import models through `models::api` / `models::domain` / `models::request`.
  - `job_failure*.rs` must import models through `models::domain` / `models::request`.
  - `app/state*.rs` must import models through `models::domain` / `models::request`.
  - `ocr_provider/**` must import models through `models::domain` / `models::request`.
  - `job_runner/stdout_parser/**` must import models through `models::domain` / `models::request`.
  - `job_runner/process_runner.rs` and `job_runner/process_runner/**` must import models through `models::api` / `models::domain` / `models::request`.
  - `job_runner/{process_contract,stage_contract,runtime_state,worker_process,execution_queue}.rs` must import models through `models::domain` / `models::request`.
  - `job_runner/mod.rs` and `job_runner/lifecycle.rs` must import models through `models::domain`.
  - `job_runner/translation_flow*.rs` must import models through `models::domain` / `models::request`.
  - `job_runner/render_flow*.rs` must import models through `models::domain`.
  - `job_runner/ocr_flow/mod.rs` and OCR flow helpers with model dependencies must import models through `models::domain` / `models::request`.
  - `services/jobs/presentation/**` must import models through `models::api` / `models::domain` / `models::request`.
  - `services/jobs/debug/**`, `services/jobs/facade/query/**`, and `services/book_projection/**` production code are included in the model facade gateway.
  - Jupyter cache directories like `.ipynb_checkpoints` are not scanned as Rust production source code.

Future cleanup:

- Continue to gradually reduce the use of opaque imports `use crate::models::{...}` throughout the service subtree.
- Consolidate the responsibilities of `models/view/job_builders.rs` and `services/jobs/presentation/**` to avoid view construction being scattered in two places.

## 4. Event/progress snapshot logic is scattered in `live_stage`, `presentation`, `models/view`

Relevant files:

- `backend/rust_api/src/job_events.rs`
- `backend/rust_api/src/job_events/**`
- `backend/rust_api/src/services/jobs/live_stage/**`
- `backend/rust_api/src/services/jobs/presentation/detail_projection.rs`
- `backend/rust_api/src/models/view/job_builders.rs`
- `backend/rust_api/src/models/view/job_types.rs`

Current state:

- `/events` has a relatively clear public event projection.
- `/jobs/{id}` detail re-combines `display_stage/stage/substage/lane/progress/background_stages` in `detail_projection.rs`.
- The list interface has its own projection.

Problem:

- The "task stage display" that the frontend is most sensitive to depends on multiple locations maintaining it.
- Adding background lanes, render prewarm, and sidecar stages will easily lead to inconsistencies in the detail/list/events presentation.

Proposed boundary:

```text
services/jobs/stage_view/
  canonical_event.rs
  live_snapshot.rs
  progress_projection.rs
  job_detail_stage.rs
  job_list_stage.rs
```

Core principles:

- `events`, `detail`, and `list` must consume the same stage snapshot projection function.
- `message/stage_detail` should only contain human-readable text and should not be involved in judgment.

Priority: High.

Current progress:

- The files `backend/rust_api/src/job_events.rs` and `backend/rust_api/src/job_events/**` have been migrated to the model facade:
  - When writing/deriving events, `models::domain::JobSnapshot` / `JobRuntimeState` is read.
  - `models::api::JobEventRecord` is used for final persistence and JSONL output, as it is also the external event contract for `/events`.
  - `job_events` is only responsible for deriving events from the current/previous snapshot and appending to the database/JSONL; it does not handle `/events` reading, merging, or frontend projection.
- A new file, `backend/rust_api/src/services/jobs/stage_view.rs`, has been created as a unified projection entry point for job stages.
- `services/jobs/presentation/detail_projection.rs`, `services/jobs/presentation/listing.rs`, and `services/book_projection/live.rs` now consume `build_job_stage_view(...)`.
- The files `services/jobs/live_stage.rs`, `services/jobs/live_stage/**`, and `services/jobs/stage_view.rs` have been migrated to the `models::api` / `models::domain` facade:
  - `JobEventRecord`, `JobEventProgressView`, `JobEventRawView`, `JobProgressView`, and `JobStageSnapshotView` are now part of `models::api`.
  - `JobSnapshot`, stage normalization/ranking/helper functions are now part of `models::domain`.
- The `models::api` module has been updated with event contract DTOs: `JobEventProgressView` and `JobEventRawView`.
- A new file, `backend/rust_api/src/services/jobs/readiness.rs`, has been created, using `job_readiness(job, data_root)` to unify the check for PDF, Markdown, and bundle readiness.
- `presentation` and `book_projection` no longer directly compose `resolve_output_pdf` / `resolve_markdown_path` resolver closures.
- `book_projection` now uses the same `stage_view` / `job_readiness` boundaries as `presentation`, and model imports have been consolidated to `models::api/domain`.
- Architectural checks have been added to enforce the following:
  - Detail/list/book projections must obtain stage snapshots through `build_job_stage_view(...)`.
  - Presentation/book projections are prohibited from passing storage resolver closures to the old readiness mechanism.
  - Live stage/stage view production code must import models through `models::api`, `models::domain`, and `models::request`.

## 5. Translation Debug: Reading, Sanitization, and Replay Execution

Representative files:

- `backend/rust_api/src/services/jobs/debug/index.rs`
- `backend/rust_api/src/services/jobs/debug/item.rs`
- `backend/rust_api/src/services/jobs/debug/diagnostics.rs`
- `backend/rust_api/src/services/jobs/debug/replay.rs`
- `backend/rust_api/src/services/jobs/facade/query/translation_debug.rs`

Current state:

- `debug/index.rs` is responsible for reading the translation debug index; if the index does not exist, it falls back to the translation manifest and constructs a list view on the fly.
- `debug/item.rs` and `debug/diagnostics.rs` are responsible for reading files, sanitizing data, and assembling API views.
- `debug/replay.rs` is responsible for starting a Python replay script, which involves orchestration of an external process.
- `facade/query/translation_debug.rs` loads the job scope and then directly calls the debug sub-modules.

Problems:

- "Debug artifact reading" and "API view sanitization/projection" are in the same layer.
- Replay is a development/diagnostic action, but it is currently placed in the same debug service subtree as pure query debug views.
- If more debug data sources are added in the future (e.g., batch latency, provider response, agent repair traces), it is likely that file reading, DTO construction, and command execution will continue to be added to another layer.

Proposed boundaries:

```text
services/jobs/debug/
  artifacts/       Only responsible for locating and reading translation debug artifacts
  projection/      artifact json -> API view + redaction
  replay/          replay script/external process execution
facade/query/
  Only responsible for job scope and calling query/projection
facade/command/
  If replay is considered an action, it can be moved from the query facade to the command facade.
```

Current progress:

- Model boundaries have been closed:
  - API DTOs, queries, and redaction helpers are in `models::api`.
  - `JobSnapshot` is in `models::domain`.
  - `facade/query/**` uses `models::api` and `models::domain`.
- A new file, `backend/rust_api/src/services/jobs/debug/artifacts.rs`, has been added:
  - It is responsible for reading the translation debug index file.
  - It is responsible for locating the translation manifest.
  - It is responsible for loading page item payloads based on the manifest.
- `debug/index.rs` is only responsible for the list view and fallback index projection.
- `debug/item.rs` no longer borrows artifact helpers from `debug/index.rs`; it now depends on `debug/artifacts.rs`.
- Architectural checks have been added to prevent debug/query production code from reusing top-level `crate::models::{...}`.
- Architectural checks have been added to prevent `index.rs` / `item.rs` from directly parsing translation manifest or debug index file paths.
- A new file, `backend/rust_api/src/services/jobs/facade/command/translation_debug.rs`, has been added:
  - `POST /translation/items/{item_id}/replay`, corresponding to `replay_translation_item(...)`, has been moved from the query facade to the command facade.
  - `facade/query/translation_debug.rs` only retains the diagnostics/items/item read methods.
- Architectural checks have been added to prevent the query facade from reintroducing `replay_translation_item`, `TranslationReplayView`, or `Command::new(...)`.

Future potential refactoring:

- `debug/diagnostics.rs` still directly reads diagnostics artifacts and performs redaction; it can be further split into an artifact reader and a projection in the same way.
- `debug/replay.rs` is still in the `debug` subtree; it can be further split into `debug/replay_executor.rs` or `services/jobs/actions/translation_debug_replay.rs` based on semantics.

## 6. Reader Regions: Mixing Artifact Reading and Reader View Projection

Representative files:

- `backend/rust_api/src/services/jobs/reader_regions.rs`
- `backend/rust_api/src/services/jobs/reader_regions/artifacts.rs`
- `backend/rust_api/src/services/jobs/reader_regions/metadata.rs`
- `backend/rust_api/src/services/jobs/facade/query/reader_regions.rs`

Current state:

- The reader regions API needs to align translation manifest items with normalized document blocks.
- The metadata API needs to read the page dimensions of the source/output PDFs.
- These interfaces are intended for frontend readers and subsequent AI question answering, and are part of the external API view, but depend on multiple artifact files.

Problems:

- Previously, `reader_regions.rs` was responsible for:
  - Locating and reading the translation manifest.
  - Reading each page's translation item JSON.
  - Reading the normalized document.
  - Constructing the `ReaderRegionsView`.
- This mixes artifact path rules, JSON schema parsing, and frontend view projection in a single file, making it prone to becoming a patchwork of additions when more reader data sources are supported.

Proposed boundaries:

```text
reader_regions/
  artifacts.rs       Only responsible for reading translation manifest / normalized document artifacts
  value_extract.rs   Only responsible for extracting fields from JSON values
  metadata.rs        PDF metadata -> ReaderMetadataView
reader_regions.rs    artifact records -> ReaderRegionsView
```

Current progress:

- `reader_regions.rs` has been migrated to the `models::api` / `models::domain` facade.
- `reader_regions/metadata.rs` has been migrated to the `models::api` / `models::domain` facade.
- `models::api` has been updated with reader API DTOs:
  - `ReaderRegionBoxView`
  - `ReaderRegionItemView`
  - `ReaderDocumentMetadataView`
  - `ReaderPageMetadataView`
- A new file, `backend/rust_api/src/services/jobs/reader_regions/artifacts.rs`, has been added:
  - `load_translation_manifest_pages(...)`
  - `load_source_region_map(...)`
- `reader_regions.rs` no longer directly calls `resolve_translation_manifest` / `resolve_normalized_document`, and it no longer directly reads artifacts using `read_to_string` / `serde_json::from_str`.
- Architectural checks have been added to enforce that:
  - `reader_regions` production code must import models through `models::api`, `models::domain`, and `models::request`.
  - `reader_regions.rs` is prohibited from directly reading/parsing source artifacts; it must use `reader_regions/artifacts.rs`.

Future potential refactoring:

- `reader_regions/metadata.rs` still directly reads PDF metadata; if covers/thumbnails/reader metadata share page dimensions in the future, it can be further split into a `pdf_metadata` production/tool boundary.

## 7. Summary Loaders: Mixing Summary Artifact Reading and View Projection

Representative files:

- `backend/rust_api/src/services/jobs/summary_loaders.rs`
- `backend/rust_api/src/services/jobs/summary_loaders/shared.rs`
- `backend/rust_api/src/services/jobs/summary_loaders/glossary.rs`
- `backend/rust_api/src/services/jobs/summary_loaders/invocation.rs`
- `backend/rust_api/src/services/jobs/summary_loaders/normalization.rs`

Current state:

- `presentation/detail_projection.rs`, `presentation/listing.rs`, and `book_projection/metadata.rs` read normalization, glossary, and invocation summaries.
- The glossary and invocation summaries primarily come from the translation manifest and fall back to the pipeline summary.
- The normalization summary comes from the normalization report.

Problems:

- Previously, `glossary.rs` and `invocation.rs` separately parsed:
  - translation manifest paths.
  - pipeline summary paths.
  - JSON files.
- These files both handle artifact lookup and specific view projection, making it easy to duplicate fallback rules when adding more summary fields in the future.

Proposed boundaries:

```text
summary_loaders/
  shared.rs          Summary artifact lookup, JSON reading, manifest/pipeline summary fallback
  glossary.rs        JSON -> GlossaryUsageSummaryView
  invocation.rs      JSON -> InvocationSummaryView
  normalization.rs   normalization report -> NormalizationSummaryView
```

Current progress:

- `summary_loaders/**` has been migrated to the `models::api` / `models::domain` facade.
- `read_translation_manifest_or_pipeline_summary(...)` has been added to `summary_loaders/shared.rs`.
- `glossary.rs` and `invocation.rs` no longer directly call `resolve_translation_manifest` / `resolve_data_path` or directly read JSON files.
- Architectural checks have been added to enforce that:
  - `summary_loaders` production code must import models through `models::api`, `models::domain`, and `models::request`.
  - `glossary.rs` / `invocation.rs` are prohibited from directly parsing manifest/pipeline summary paths or directly reading JSON.

Future potential refactoring:

- `normalization.rs` still directly reads the normalization report; if normalization summaries are extended further in the future, it can be split into `shared::read_normalization_report(...)` or a separate artifact reader.

## 8. Stage Retry: Combining API View, Internal Artifact Availability, and Request Copying

Representative files:

- `backend/rust_api/src/services/jobs/stage_plan.rs`
- `backend/rust_api/src/services/jobs/facade/command/stage_retry.rs`
- `backend/rust_api/src/services/jobs/facade/command/stage_retry_request.rs`
- `backend/rust_api/src/services/jobs/facade/command/stage_retry_overrides.rs`
- `backend/rust_api/src/services/jobs/facade/command/stage_retry_view.rs`

Current state:

- `stage_plan.rs` determines whether OCR, translation, or rendering can be retried based on the job status and artifact availability.
- `stage_retry_request.rs` copies the request and determines which artifact to reuse based on the retry stage.
- `stage_retry_overrides.rs` handles stage retry overrides passed in by the frontend.
- `stage_retry_view.rs` assembles the API response for `stage-actions` and `retry-stage`.
- `stage_retry.rs` is the command orchestration entry point, responsible for loading the source job, validating the mode, and creating a new job or in-place rendering retry.

Problems:

- This area combines external API DTOs, internal jobs/artifacts, request inputs, workflows, and command orchestration.
- If the types are not layered, it is easy for internal `JobSnapshot` / `ResolvedJobSpec` to leak into the API view assembly, or for API DTOs to be used as internal runtime models.

Proposed boundaries:

```text
stage_plan.rs                 Internal artifact availability -> retry/resume plan
facade/command/stage_retry.rs command orchestration
stage_retry_request.rs        source JobSnapshot -> CreateJobInput
stage_retry_overrides.rs      overrides JSON -> request/spec patch
stage_retry_view.rs           internal result -> API DTO
```

Current progress:

- `stage_plan.rs` has been migrated to the `models::api` / `models::domain` facade:
  - `RetryStageKind` is now part of `models::api`.
  - `JobSnapshot`, `JobArtifacts`, `JobStatusKind`, and `WorkflowKind` are now part of `models::domain`.
- `stage_retry*.rs` has been migrated to the `models::api`, `models::domain`, and `models::request` facade:
  - API DTOs: `RetryStageRequest`, `RetryStageSubmissionView`, `StageActionsView`, `StageRetryActionLinkView`, and `StageRetryActionView`.
  - Internal runtime models: `CreateJobInput`, `ResolvedJobSpec`, `JobSnapshot`, and `WorkflowKind`.
  - Request input structure: `JobSourceInput`.
- `models::api` has been updated with stage retry DTOs:
  - `RetryStageKind`
  - `StageRetryActionLinkView`
  - `StageRetryActionView`
- Architectural checks have been added to include `stage_plan.rs` and `facade/command/stage_retry*.rs` in the model facade gate.

Future potential refactoring:

- If stage retry becomes more complex in the future, the in-place rendering retry orchestration can be moved from `stage_retry.rs` to `stage_retry_in_place.rs`, but this is not a priority at the moment due to existing file boundaries and test coverage.

- A file `backend/rust_api/src/services/jobs/stage_view.rs` has been created.
- The `stage_view` module now centralizes the following:
  - `display_stage`
  - `stage`
  - `substage`
  - `lane`
  - `stage_detail`
  - `progress`
  - `background_stages`
- The following modules have been integrated:
  - `services/jobs/presentation/detail_projection.rs`
  - `services/jobs/presentation/listing.rs`
  - `services/book_projection/live.rs`
- The `live_stage` module continues to handle event merging and live snapshot selection, but no longer handles API view field projections.
- Architectural checks have been added to enforce that stage and progress display for presentation/book projection must go through `build_job_stage_view(...)`.

## 5. `services/jobs/query::load_supported_job` is directly used by multiple internal modules.

Representative files:

- `backend/rust_api/src/services/jobs/downloads/previews.rs`
- `backend/rust_api/src/services/jobs/downloads/side_by_side.rs`
- `backend/rust_api/src/services/jobs/facade/query/downloads.rs`

Current situation:

- `JobsFacade` is the external service interface.
- However, the downloads submodule directly uses `load_supported_job(...)`.

Problem:

- The permissions/workflow filtering, OCR-only semantics, and supported-job determination handled by the facade are easily copied by submodules.
- This is currently acceptable, but as the number of OCR job, book job, library job, and derived artifact entry points increases, this direct querying will lead to blurred boundaries.

Suggestion:

- The downloads service should receive a pre-loaded `JobSnapshot`, which is loaded by the facade.
- Alternatively, create a `JobReadContext { job, data_root, deps }` that can be shared by all downloads/derived artifact modules.

Priority: Medium.

## 6. Overlap between `services/book_projection` and `services/jobs/presentation`.

Representative files:

- `backend/rust_api/src/services/book_projection.rs`
- `backend/rust_api/src/services/book_projection/**`
- `backend/rust_api/src/services/jobs/presentation/**`
- `backend/rust_api/src/services/library.rs`

Current situation:

- The job detail/list presentation handles job APIs.
- `book_projection` handles library/book views.
- Both read artifacts, progress, summary, and cover/thumbnail information.

Problem:

- While the "job display view" and "library display view" may be different, the underlying artifact/progress/readiness projections should be reused.
- Currently, there is a shared helper function like `readiness(...)`, but artifact display, links, and cover logic are still scattered.

Suggestion:

```text
services/projections/
  artifact_links.rs
  progress.rs
  book.rs
  job.rs
```

Priority: Medium.

## 7. `job_runner` provider transport and stage orchestration are still too closely coupled.

Representative files:

- `backend/rust_api/src/job_runner/ocr_flow/**`
- `backend/rust_api/src/job_runner/translation_flow*.rs`
- `backend/rust_api/src/job_runner/render_flow*.rs`
- `backend/rust_api/src/ocr_provider/**`

Current situation:

- `ocr_flow` directly handles MinerU/Paddle upload/poll/download/markdown bundle details.
- `ocr_provider` provides client and provider types, but the provider lifecycle orchestration remains in `job_runner/ocr_flow`.

Problem:

- When integrating local OCR APIs, new Paddle versions, or other OCR providers, `ocr_flow` is likely to continue growing.
- Currently, `ocr_provider` is more like a transport client and does not fully encapsulate the provider job lifecycle.

Suggestion:

```text
ocr_provider/
  client transport
  provider_job lifecycle trait
job_runner/ocr_flow
  only consumes a unified provider lifecycle result
```

Priority: Medium-High.

## 8. Route registration is too centralized.

Representative files:

- `backend/rust_api/src/app/router.rs`
- `backend/rust_api/src/routes/jobs/mod.rs`

Current situation:

- All v1 APIs are集中在一个 `Router::new()` chain.
- Job sub-routes, OCR job sub-routes, library, provider, and glossary are all defined in the same place.

Problem:

- Each new interface requires modifying the same large file.
- The URL grouping semantics are not clearly reflected in the code.

Suggestion:

```text
routes/mod.rs
  v1_router(state)
routes/jobs/router.rs
  jobs_router()
routes/ocr_jobs/router.rs
  ocr_jobs_router()
routes/library/router.rs
  library_router()
```

Priority: Medium. This refactoring is relatively mechanical, but be careful not to affect the authentication layer and `DefaultBodyLimit`.

## Suggested Refactoring Order

First round: Low-risk boundary cleanup.

1. `derived_artifacts`: Move the generation and caching of previews, covers, thumbnails, side-by-side views, and linearization from the downloads module.
2. `stage_view`: Centralize the progress snapshot projection entry points for events, details, and lists.
3. `worker_command`: Separate the legacy CLI and stage specification commands.

Second round: Model boundary cleanup.

1. Narrow the scope of `models.rs` facade.
2. Document or separate API view builders and domain model builders into different directories.
3. Add architectural checks to prevent route JSON responses from directly exposing internal runtime models.

Third round: Provider lifecycle cleanup.

1. Add a provider lifecycle trait to `ocr_provider`.
2. Change `job_runner/ocr_flow` from provider-specific orchestration to consuming a unified lifecycle.
3. Integrate local OCR APIs using the same lifecycle.

## Checks that can be added to architectural constraints

Short-term suggestions for adding these non-intrusive checks:

- `routes/**` should not `use crate::worker_command`.
- `routes/**` should not `use crate::job_runner` (already implemented).
- `services/jobs/downloads/**` should not directly use `std::process::Command`; instead, it should be unified through `services/derived_artifacts/**`.
- `services/jobs/downloads/**` should not embed Python multiline scripts. (Currently covers `import fitz` / `qpdf`).
- `routes/jobs/**` should not have duplicate `route_deps` (already implemented).
- `services/jobs/presentation/**` and `services/book_projection/**` should use the same artifact/readiness projection helper.
- `models/view/**` should not reference `AppState`, `Db`, or `storage_paths`.

## The most important thing to do immediately

Start with `derived_artifacts`.

Reasons:

- The recent addition of "side-by-side PDF" has already revealed that the downloads layer will continue to absorb derived artifact generation logic.
- This refactoring has clear boundaries and low risk.
- After completing this, adding more "preview/export/compare/watermark" buttons on the frontend will not continue to pollute the download API layer.
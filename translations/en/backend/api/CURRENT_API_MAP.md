> English translation of [backend/api/CURRENT_API_MAP.md](../../../../backend/api/CURRENT_API_MAP.md). The Chinese original is authoritative.

```
# Current API Map

This document answers one question:

**How does this Rust API + Python worker system actually work?**

It doesn't cover historical details or compatibility specifics, but focuses on the current production main chain.

## Quick Navigation

- Main documentation entry point:
  [`README.md`](README.md)
- To view only the current running main chain:
  [`CURRENT_API_MAP.md`](CURRENT_API_MAP.md)
- To view only the Rust module boundaries:
  [`RUST_API_ARCHITECTURE.md`](RUST_API_ARCHITECTURE.md)
- To view only the OCR provider boundaries:
  [`OCR_PROVIDER_CONTRACT.md`](OCR_PROVIDER_CONTRACT.md)
- To view only the stage runtime contracts:
  [`STAGE_EXECUTION_CONTRACT.md`](STAGE_EXECUTION_CONTRACT.md)
- To view only the external API specifications:
  [`API_SPEC.md`](API_SPEC.md)
- To view only the rendering parameter specifications:
  [`RENDER_OPTIONS_CONTRACT.md`](RENDER_OPTIONS_CONTRACT.md)

## 1. Current System Architecture

The backend is currently divided into two layers:

### Rust Layer

Responsibilities:

- Exposes an HTTP API.
- Handles authentication.
- Creates, queues, and manages the state of jobs.
- Provides SQLite persistence.
- Queries artifacts and events.
- Starts Python workers.

Main code entry points:

- [`src/routes/jobs/mod.rs`](../../../../backend/api/src/routes/jobs/mod.rs)
- [`packages/retainpdf-jobs/src/*`](../../../../backend/packages/retainpdf-jobs/src)
- [`../packages/retainpdf-runner/src/job_runner/*`](../../../../backend/packages/retainpdf-runner/src/job_runner)

### Python Layer

Responsibilities:

- Calls OCR providers.
- Converts raw OCR output to a normalized `document.v1.json` format.
- Performs translations.
- Handles rendering.
- Merges and post-processes PDFs.

Main code entry points (primarily for `retainpdf-pipeline` in console mode):

- `retainpdf-pipeline provider-case --spec <job_root>/specs/provider.spec.json`
- `retainpdf-pipeline provider-ocr --spec <job_root>/specs/provider.spec.json`
- `retainpdf-pipeline normalize-ocr --spec <job_root>/specs/normalize.spec.json`
- `retainpdf-pipeline translate-only --spec <job_root>/specs/translate.spec.json`
- `retainpdf-pipeline render-only --spec <job_root>/specs/render.spec.json`

The Rust layer actually starts the stage workers using `python -m retainpdf_pipeline.<stage>` (the `RUST_API_PYTHON_ENTRYPOINT_MODE` is deprecated and ignored); the `backend/pipeline/retainpdf_pipeline/entrypoints/run_*.py` files are only for manual execution.

## 2. Current Production Workflow

The only truly stable workflows currently available are:

- `book`
  Meaning: Full workflow with provider support.
  Chain: OCR -> Normalize -> Translate -> Render

- `translate`
  Meaning: OCR -> Normalize -> Translate (no rendering).

- `render`
  Meaning: Reuses existing translated output for rendering only.

- `ocr`
  Meaning: OCR-only or provider-only subprocess.

Important notes:

- `book` is the official API identifier for the complete main chain.
- It is **not** `mineru`.
- The OCR provider selection is not based on the workflow, but on `ocr.provider`.

## 3. Current Provider Selection Method

The current provider distribution mechanism is:

- `workflow = book`
- `ocr.provider = mineru | paddle | local | <configured local_command provider>`

In other words:

- `workflow` determines the main process flow.
- `ocr.provider` determines which OCR provider is used.
- `GET /api/v1/providers/ocr` is the entry point for the frontend and external integrations to discover provider credentials, options, and capabilities.
- Provider-specific, non-credential parameters are unified under `ocr.options`; multipart helpers use the JSON string field `ocr_options`.
- The default transport for Paddle is still `ocr.options.transport=official_http`; the optional `official_cli` is only allowed for `workflow=ocr` in Markdown/coarse-grained extraction and does not enter the dependency chain for `bbox`/`prunedResult` (used for translation and rendering).

Key code:

- Rust: Spec definition
  - [`../packages/retainpdf-data/src/worker_command.rs`](../../../../backend/packages/retainpdf-data/src/worker_command.rs)
- Python: Provider distribution
  - [`backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/provider_pipeline.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/provider_pipeline.py)

Note: The production main chain's `book` job no longer starts with the `retainpdf-pipeline provider-case` command. When a `book` job is created, only a placeholder command `book-workflow-rust-orchestrated` is saved. The actual execution is handled by the Rust `job_runner`, which chains together the OCR child, normalize, translate, and render stages.

## 4. Current Official Protocol: Stage Spec

The official protocol between the Rust and Python workers is no longer a long CLI command, but rather:

```bash
retainpdf-pipeline <subcommand> --spec <job_root>/specs/<stage>.spec.json
```

The Rust layer actually starts the stage workers using `python -m retainpdf_pipeline.<stage> --spec <job_root>/specs/<stage>.spec.json` (`RUST_API_PYTHON_ENTRYPOINT_MODE` is deprecated and ignored); the `backend/pipeline/retainpdf_pipeline/entrypoints/run_*.py` files are only for manual execution.

Current official stages:

- `normalize.stage.v1`
- `translate.stage.v1`
- `render.stage.v1`

Legacy/local helper stages:

- `provider.stage.v1`
- `book.stage.v1`

Corresponding Python loaders:

- [`backend/pipeline/retainpdf_pipeline/foundation/shared/stage_specs.py`](../../../../backend/pipeline/retainpdf_pipeline/foundation/shared/stage_specs.py)

## 5. The Actual Execution Chain from Rust to Python

Taking the most important `book` workflow as an example:

### Step 1: Frontend/Caller Sends a Request

Typical entry point:

- `POST /api/v1/jobs`

Rust route:

- [`src/routes/jobs/lifecycle.rs`](../../../../backend/api/src/routes/jobs/lifecycle.rs)
- [`packages/retainpdf-jobs/src/facade.rs`](../../../../backend/packages/retainpdf-jobs/src/facade.rs)

### Step 2: Rust Creates a Job

Responsibilities:

- Validates the request.
- Generates a job snapshot.
- Persists it to the database.
- Enqueues the job.

Main code:

- [`packages/retainpdf-jobs/src/lifecycle/creation`](../../../../backend/packages/retainpdf-jobs/src/lifecycle/creation)
- [`packages/retainpdf-jobs/src/lifecycle/snapshot_factory.rs`](../../../../backend/packages/retainpdf-jobs/src/lifecycle/snapshot_factory.rs)
- [`packages/retainpdf-jobs/src/lifecycle/launcher.rs`](../../../../backend/packages/retainpdf-jobs/src/lifecycle/launcher.rs)

Note:

- The route layer now primarily focuses on HTTP adaptation.
- `jobs`-related use cases now consistently go through `JobsFacade`.
- `uploads` and `glossaries` also go through their respective `api` endpoints.

### Step 3: Rust Assembles the Workflow Plan

Rust selects the execution plan based on the workflow:

- `book`: Rust orchestrates `OCR child -> normalize -> translate -> render`.
- `translate`: Rust orchestrates `OCR child -> normalize -> translate`.
- `render`: Rust reuses existing translated output and starts the `render` stage.
- `ocr`: Rust orchestrates `provider transport -> normalize`.

Main code:

- [`../packages/retainpdf-runner/src/job_runner/lifecycle.rs`](../../../../backend/packages/retainpdf-runner/src/job_runner/lifecycle.rs)
- [`../packages/retainpdf-runner/src/job_runner/translation_flow.rs`](../../../../backend/packages/retainpdf-runner/src/job_runner/translation_flow.rs)
- [`../packages/retainpdf-runner/src/job_runner/ocr_flow/mod.rs`](../../../../backend/packages/retainpdf-runner/src/job_runner/ocr_flow/mod.rs)
- [`../packages/retainpdf-runner/src/job_runner/render_flow.rs`](../../../../backend/packages/retainpdf-runner/src/job_runner/render_flow.rs)

### Step 4: Rust Writes Stage Specs and Starts Workers

For the `book` main chain, the following stage specs are written:

- OCR child/provider transport: Rust's internal provider transport, not through `provider.stage.v1`.
- `DATA_ROOT/jobs/<job_id>/specs/normalize.spec.json`
- `DATA_ROOT/jobs/<job_id>/specs/translate.spec.json`
- `DATA_ROOT/jobs/<job_id>/specs/render.spec.json`

`provider.spec.json` / `provider.stage.v1` is used for the OCR-only provider worker and the legacy provider-case/local helper.
Currently, the `book` orchestrator still uses Rust's internal OCR child transport and then enters the normalize/translate/render stages.

The rendering strategy is also configured in the `render` stage. The default is:

- `render.source_cleanup_strategy = "pikepdf_text_strip"`
- Meaning: By default, pikepdf removes the original PDF content-stream text-op based on bounding boxes, and then Typst uses background colors to visually cover the text.
- Possible values: `typst_fill | pikepdf_text_strip | bbox_text_strip | legacy | redact_restore_formulas`
- `pikepdf_text_strip` means that pikepdf removes the content-stream text-op at the path level before rendering, and then Typst uses a background color to visually cover it; `bbox_text_strip`, `legacy`, and `redact_restore_formulas` are currently aliases that behave the same as `pikepdf_text_strip`.
- `render.engine = "rpr_fit"` (default) | `"rpr"` | `"typst"`: `rpr_fit` / `rpr` uses the self-developed rendering engine `retain-pdf-rendering`, which writes directly to PDF (`rpr_fit` determines font size based on measurements, `rpr` uses the font size rules of `retain-pdf`), and `typst` is the original Typst route. The `dual` mode, non-思源宋体 fonts, Node unavailability (requires ≥ 22.8), missing engine dependencies, or engine failures will automatically fall back to `typst`, and the reason for the fallback will be recorded in the warning in `pipeline_summary` and `fit_report.reason`. This is configured in `render.spec.json.params.engine` and `provider.spec.json.render.engine`; the task's value is used for local re-rendering/fine-tuning, and `overrides.render.engine` in the retry-stage can switch the engine.

### Step 5: The `job_runner` Enters the Runtime Main Chain

The current actual entry point is:

- [`src/app/jobs.rs`](../../../../backend/api/src/app/jobs.rs)
  Compresses the `AppState` into `ProcessRuntimeDeps`.
- [`../packages/retainpdf-runner/src/job_runner/lifecycle.rs`](../../../../backend/packages/retainpdf-runner/src/job_runner/lifecycle.rs)
  Responsible for queuing and execution slot management, and workflow distribution.

### Step 6: Rust Starts the Python Worker

Here, the necessary environment variables are injected:

- `RETAIN_TRANSLATION_API_KEY`
- `RETAIN_MINERU_API_TOKEN`
- `RETAIN_PADDLE_API_TOKEN`

Main code:

- [`../packages/retainpdf-runner/src/job_runner/process_runner.rs`](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner.rs)
- [`../packages/retainpdf-runner/src/job_runner/process_runner/startup.rs`](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/startup.rs)
- [`../packages/retainpdf-runner/src/job_runner/process_runner/execution.rs`](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/execution.rs)
- [`../packages/retainpdf-runner/src/job_runner/worker_process.rs`](../../../../backend/packages/retainpdf-runner/src/job_runner/worker_process.rs)

### Step 7: The Python Stage Worker Executes

The following stage workers are used in the current production main chain:

- `retainpdf-pipeline normalize-ocr --spec specs/normalize.spec.json`
- `retainpdf-pipeline translate-only --spec specs/translate.spec.json`
- `retainpdf-pipeline render-only --spec specs/render.spec.json`

The Rust layer actually starts the stage workers using `python -m retainpdf_pipeline.<stage> --spec <job_root>/specs/<stage>.spec.json` (`RUST_API_PYTHON_ENTRYPOINT_MODE` is deprecated and ignored); the `retainpdf-pipeline` command and `python -m` consume the same stage spec, and the product verification does not depend on the physical script path.

The `retainpdf-pipeline provider-case` is still available as a legacy/local wrapper for local one-time verification of the full provider-backed workflow; do not treat it as the Rust API production main chain entry point.

## 6. The Most Important Output Directories Currently

The standard directory for each job is:

- `DATA_ROOT/jobs/<job_id>/source`
- `DATA_ROOT/jobs/<job_id>/ocr`
- `DATA_ROOT/jobs/<job_id>/translated`
- `DATA_ROOT/jobs/<job_id>/rendered`
- `DATA_ROOT/jobs/<job_id>/artifacts`
- `DATA_ROOT/jobs/<job_id>/logs`
- `DATA_ROOT/jobs/<job_id>/specs`

The most important files are:

- `specs/normalize.spec.json`
- `specs/translate.spec.json`
- `specs/render.spec.json`
- `ocr/result.json`
- `ocr/normalized/document.v1.json`
- `ocr/normalized/document.v1.report.json`
- `translated/translation-manifest.json`
- `artifacts/render_config.json`
- `artifacts/pipeline_summary.json`
- `rendered/*.pdf`

## 7. The Most Important Data Contracts Currently

The normalized document is currently the most important artifact for the translation/rendering main chain.

Official field contracts:

- `geometry`
- `content`
- `layout_role`
- `semantic_role`
- `structure_role`
- `policy`
- `provenance`

Compatible fields may also exist:

- `type`
- `sub_type`
- `bbox`
- `text`
- `lines`
- `segments`

However, these are not the recommended main contracts.

## 8. Current Entry Points

Production main chain entry points:

- Rust `job_runner` orchestrates the workflow.
- Python stage workers execute individual stages.

Legacy/local wrappers:

- `retainpdf-pipeline provider-case` (used locally only).

Current principle:

- The main entry point is the Rust `job_runner`.
- The main protocol is `normalize.stage.v1`, `translate.stage.v1`, and `render.stage.v1`.
- `provider.stage.v1` is only a legacy provider-case/local helper contract.
- The main summary file is `pipeline_summary.json`.

## 9. Current Event Handling and Error Reporting

The current official event flow is:
```

- The Python worker writes to `DATA_ROOT/jobs/<job_id>/logs/pipeline_events.jsonl`.
- The Rust layer merges DB events and `pipeline_events.jsonl`.
- For main tasks that create OCR child tasks (e.g., `book` / `translate`), the `GET /api/v1/jobs/<job_id>/progress/events` endpoint (the old `/events` endpoint was removed on 2026-10-18) also merges OCR child task events for `{job_id}-ocr`.
- OCR child task events are mapped to the main task's `job_id`. The original source is found in `payload.source_job_id` and `payload.source_event`.
- The Rust detail/list view prioritizes live pipeline stage snapshots over outdated DB `job.stage` values.

Recommended entry points for frontend progress display:

- The current state is read-only from `GET /api/v1/jobs/<job_id>` or `GET /api/v1/jobs` in the `stage_snapshot` field.
- `events` are only used for historical data, timelines, and troubleshooting, and do not participate in determining the current stage.
- No separate polling of `{job_id}-ocr` is required.
- Historical OCR / translation / rendering events are still available in the `events` section:
  - `display_stage`
  - `stage`
  - `substage`
  - `lane`
  - `stage_detail`
  - `event_type`
  - `progress.unit`
  - `progress.current`
  - `progress.total`

Currently recommended progress units:

- OCR provider page progress: `display_stage=ocr`, `stage=ocr_processing`, `progress.unit=page`
- Translation batch progress: `display_stage=translation`, `stage=translating`, `progress.unit=batch`
- Translation page-level substage: `continuation_review`, `page_policies`, `domain_inference`, `garbled_repair`, `progress.unit=page`
- Rendering page progress: `display_stage=render`, `stage=rendering`, `progress.unit=page`
- Typst compile / overlay / saving: Use `progress.unit=step` when progress cannot be reported per page.

The current official failure status is:

- `data.failure`

The compatibility fields are still retained, but their roles are fixed:

- `data.failure_diagnostic`
  Only used as a compatible projection of `failure`.
- `events[*].event`
  For compatibility with older clients; new clients should prioritize reading `event_type`.
- `events[*].message`
  Used for debugging/compatibility text; the official meaning is prioritized by `stage_detail` + `event_type`.
- `events[*].raw`
  Stores source information from the DB / pipeline jsonl / OCR child; the frontend should not use it to determine the stage.

The stage hierarchy rules are also fixed:

- The current stage displayed on the frontend is in `stage_snapshot.display_stage`.
- The machine-level stage is in `stage`.
- `stage_snapshot` is the single source of truth for the current stage and progress.
- `background_snapshots` only display background helper progress, such as `render_prewarm` during translation.
- Provider-specific states are in `provider_stage`.
- `message` / `stage_detail` are only used for text and do not participate in stage determination.

## 10. Three things to remember now

1. `workflow=book` is the provider-backed full process, not `mineru`.
2. To choose an OCR provider, look at `ocr.provider`, not the workflow name.
3. The stable boundary between Rust and Python is `--spec <stage>.spec.json`.

## 11. Which files to check for troubleshooting

If you want to quickly locate the problem, check these files in order:

### See what the API requests look like

- [`API_SPEC.md`](API_SPEC.md)

### See which Python script the Rust code actually runs

- [`../packages/retainpdf-data/src/worker_command.rs`](../../../../backend/packages/retainpdf-data/src/worker_command.rs)

### See how the Python provider distributes tasks

- [`backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/provider_pipeline.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/provider_pipeline.py)

### See what a stage spec looks like

- [`backend/pipeline/retainpdf_pipeline/foundation/shared/stage_specs.py`](../../../../backend/pipeline/retainpdf_pipeline/foundation/shared/stage_specs.py)

### See the final main chain result

- `DATA_ROOT/jobs/<job_id>/artifacts/pipeline_summary.json`

## 12. Local Agent document-operation chain (deprecated)

The local Agent document-operation chain, along with RetainPDF's own AI services, was removed on 2026-11-03 (only the AI for Studio remains in the product): `/api/v1/ai/*`, `/api/v1/internal/agent/*`, document operations, and Agent calculations are no longer available. The tables for dialogue, operations, and calculations in the library have been retained and not deleted.
> English translation of [backend/pipeline/PIPELINE_DIRECTORY_MAP.md](../../../../backend/pipeline/PIPELINE_DIRECTORY_MAP.md). The Chinese original is authoritative.

# Python Pipeline Directory Map

This document answers one question:

**When modifying `backend/pipeline`, which directory should you enter first?**

The package namespace is `retainpdf_pipeline`. The translation logic is in the separate package [`backend/translation/`](../translation/README.md) (`retainpdf_translation`). The top level of the source tree contains only `retainpdf_pipeline/` and `devtools/`.

## How Rust calls Python in production

The overall orchestration is handled in Rust (`retainpdf-runner`'s `job_runner`), with each Python stage running as an independent process. Communication occurs through file transfers (spec input, output product). The command for each stage is consistently `python -m <module> [subcommand] --spec <job_root>/specs/<stage>.spec.json`. This is defined in `backend/packages/retainpdf-data/src/worker_command/entrypoints.rs`:

```text
OCR        Rust submits, polls, downloads (MinerU, Paddle official HTTP)
           or python -m retainpdf_pipeline.ocr provider-ocr     Local command-line OCR, Paddle official CLI,
             -> ocr/ocr_provider/provider_pipeline.py          OCR and translation run in parallel (currently only GLM-OCR)
Normalization  python -m retainpdf_pipeline.ocr normalize-ocr
             -> ocr/document_schema/normalize_pipeline.py
Domain Preheating  python -m retainpdf_pipeline.translate.entrypoints.domain_prewarm
Translation      python -m retainpdf_pipeline.translate
             -> translate/entrypoints/translate_only_pipeline.py
                -> translate/translation_stage.py -> retainpdf_translation
Rendering Preparation  python -m retainpdf_pipeline.render.workflow.prepare_stage
Rendering      python -m retainpdf_pipeline.render
             -> runtime/pipeline/render_only_pipeline.py      Run refine before rendering, refresh translation quality control after rendering
                -> render/workflow/render_only.py -> render/render_stage.py
```

Rendering *must* go through `runtime/pipeline/render_only_pipeline.py`: Directly calling `render/workflow/render_only.py` will silently skip the refine and quality control steps (`render/__main__.py` explains this).

Helper tasks are executed using the installed command `retainpdf-pipeline <subcommand>` (the command name can be changed using `RUST_API_PIPELINE_COMMAND`):
`merge-translated-artifacts`, `merge-translated-pdf` (merging the library), `side-by-side-pdf`, `layout-docx` (derivative products),
`translation-revise` (revising a translation), `diagnose-failure` (diagnosing failures).
`RUST_API_PYTHON_ENTRYPOINT_MODE` is deprecated and will only issue a warning if set.

## Entry points for local use only

The following subcommands of `retainpdf-pipeline` are not called by Rust, but are only used for local manual execution:

- `book` / `translate-from-ocr`: `translate/entrypoints/from_ocr_pipeline.py` -> `runtime/pipeline/book_pipeline.py`,
  chains normalized OCR -> translation -> rendering in a single process.
- `provider-case`: OCR to rendering, all-in-one.
- `provider-ocr`, `normalize-ocr`, `translate-only`, `render-only`: Uses the same implementation as the production stages for easy individual testing.

Subcommand dispatch is handled in [`retainpdf_pipeline/entrypoints/console.py`](../../../../backend/pipeline/retainpdf_pipeline/entrypoints/console.py).

## Most common entry points

- To modify the command-line entry point:
  [`retainpdf_pipeline/entrypoints/`](../../../../backend/pipeline/retainpdf_pipeline/entrypoints), and the `__main__.py` file for each stage
- To modify OCR provider integration:
  [`retainpdf_pipeline/ocr/ocr_provider/`](./retainpdf_pipeline/ocr/ocr_provider)
- To modify the unified OCR contract:
  [`retainpdf_pipeline/ocr/document_schema/`](./retainpdf_pipeline/ocr/document_schema)
- To modify the translation pipeline: The independent package [`backend/translation/`](../translation/README.md);
  The [`retainpdf_pipeline/translate/`](./retainpdf_pipeline/translate) directory within the pipeline only contains the worker shell
- To modify the rendering pipeline:
  [`retainpdf_pipeline/render/`](./retainpdf_pipeline/render)
- To modify the refine and quality control steps before and after rendering:
  [`retainpdf_pipeline/runtime/pipeline/`](./retainpdf_pipeline/runtime/pipeline)

## Top-level directory map

### `retainpdf_pipeline/entrypoints/`

- Purpose:
  Dispatching of the `retainpdf-pipeline` command (`console.py`) and several command-line entry points (`revise_translation_item.py`,
  `diagnose_failure_with_ai.py`).
- What not to do:
  Do not create service provider flows yourself, and do not directly interact with the deep implementation of translation or rendering.

### `retainpdf_pipeline/runtime/pipeline/`

- Purpose:
  - [`render_only_pipeline.py`](../../../../backend/pipeline/retainpdf_pipeline/runtime/pipeline/render_only_pipeline.py):
    Entry point for the production rendering process. Runs refine before rendering and refreshes translation quality control after rendering.
  - [`book_pipeline.py`](../../../../backend/pipeline/retainpdf_pipeline/runtime/pipeline/book_pipeline.py):
    The local `book` command chains translation and rendering in a single process; not used in production.
- What not to do:
  Do not understand the original service provider JSON, do not absorb translation strategy details, and do not implement the low-level rendering of PDFs.

### `retainpdf_pipeline/ocr/document_schema/`

- Purpose:
  OCR unified intermediate contract layer.
- Entry condition:
  Enter when modifying the original OCR -> `document.v1.json` adaptation, default field values, and schema validation.
- Key files:
  - [`normalize_pipeline.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/document_schema/normalize_pipeline.py)
    Normalization worker (`python -m retainpdf_pipeline.ocr normalize-ocr`).
  - [`adapters.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/document_schema/adapters.py)
    The main adapter from original results to normalized documents; each provider's adapter is in `provider_adapters/`.
  - [`pdf_geometry.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/document_schema/pdf_geometry.py)
    Common geometry for all providers: scaling to the original PDF, filling in missing rows for blocks without real rows.
  - [`estimated_lines.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/document_schema/estimated_lines.py)
    Estimating and splitting lines, including formula fragments within lines.
  - [`finalize.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/document_schema/finalize.py)
    The final steps of normalization (scaling -> filling rows -> refreshing report), used by all normalization paths.
  - [`page_bounds.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/document_schema/page_bounds.py)
    Blocks slightly exceeding the page boundaries are clipped back into the page.
  - [`reporting.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/document_schema/reporting.py)
    Reading and summarizing the normalization report.

### `retainpdf_pipeline/ocr/ocr_provider/`

- Purpose:
  Entry point and provider dispatch for `provider-ocr`.
- Entry condition:
  Enter when modifying provider dispatch, Paddle / GLM-OCR calls on the Python side, and when OCR is streamed.
- Key files:
  - [`provider_pipeline.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/provider_pipeline.py)
    Implementation of `python -m retainpdf_pipeline.ocr provider-ocr`.
  - [`drivers.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/drivers.py)
    Provider dispatch based on the spec.
  - [`paddle_api.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_api.py)
    Paddle asynchronous API integration.
  - [`paddle_normalize.py`](../../../../backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_normalize.py)
    Normalization of Paddle documents, geometry is in `document_schema/pdf_geometry.py`.

### `retainpdf_pipeline/ocr/mineru_provider/`

- Purpose:
  Python implementation for MinerU: product path and filename conventions (used in the normalization stage), and manual execution of `provider-ocr` for submission and download.
  In production, MinerU submission, polling, and download are handled by Rust (`retainpdf-runner`'s `ocr_flow/mineru*.rs`).

### `retainpdf_pipeline/translate/` (Translation worker shell)

- Purpose:
  The Rust-called translation worker shell: reads the stage spec, creates the task directory, writes events, and stdout tags.
  The logic for converting `document.v1.json` into translation products is in the translation package.
- Entry condition:
  Enter when modifying the worker spec reading, stdout protocol, and task directory; modify the translation strategy, LLM scheduling, continuation, payload storage, and failure diagnosis in the translation package.
- Key files:
  - [`__main__.py`](../../../../backend/pipeline/retainpdf_pipeline/translate/__main__.py)
    Process entry point for `python -m retainpdf_pipeline.translate`.
  - [`translation_stage.py`](../../../../backend/pipeline/retainpdf_pipeline/translate/translation_stage.py)
    Translation stage facade.
  - [`entrypoints/translate_only_pipeline.py`](../../../../backend/pipeline/retainpdf_pipeline/translate/entrypoints/translate_only_pipeline.py)
    Translation worker wrapper entry point.
  - [`entrypoints/domain_prewarm.py`](../../../../backend/pipeline/retainpdf_pipeline/translate/entrypoints/domain_prewarm.py)
    Domain preheating process entry point.
  - [`entrypoints/from_ocr_pipeline.py`](../../../../backend/pipeline/retainpdf_pipeline/translate/entrypoints/from_ocr_pipeline.py)
    Entry point for the local `book` / `translate-from-ocr` command.

### `retainpdf_pipeline/render/`

- Purpose:
  Converts translation products and the source PDF into the final PDF.
- Entry condition:
  Enter when modifying overlays, Typst, background repair, compression, and the render-only protocol. See
  [`render/README.md`](./retainpdf_pipeline/render/README.md) for directory details.
- Key files:
  - [`__main__.py`](../../../../backend/pipeline/retainpdf_pipeline/render/__main__.py)
    Process entry point for `python -m retainpdf_pipeline.render` (redirects to `runtime/pipeline/render_only_pipeline.py`).
  - [`render_stage.py`](../../../../backend/pipeline/retainpdf_pipeline/render/render_stage.py)
    Rendering stage facade.
  - [`translation_loader.py`](../../../../backend/pipeline/retainpdf_pipeline/render/translation_loader.py)
    Reads `translation-manifest.json` and each page payload.
  - [`render_inputs.py`](../../../../backend/pipeline/retainpdf_pipeline/render/render_inputs.py)
    Render-only input protocol interface.
  - [`workflow/render_only.py`](../../../../backend/pipeline/retainpdf_pipeline/render/workflow/render_only.py)
    Rendering worker core.
  - [`workflow/prepare_stage.py`](../../../../backend/pipeline/retainpdf_pipeline/render/workflow/prepare_stage.py)
    Rendering preparation process entry point.
  - [`output/typst/`](../../../../backend/pipeline/retainpdf_pipeline/render/output/typst)
    Typst output main chain.

### `retainpdf_pipeline/services/pipeline_shared/`

- Purpose:
  Only the pipeline summary dependent on OCR normalization (`summary.py`). stdout tags, events, and JSON IO
  are in the base package [`backend/base`](../base/README.md) (`retainpdf_base`), and both the pipeline and translation use it.
  The `retainpdf_pipeline/services/` directory only contains this subdirectory.

### `retainpdf_pipeline/foundation/`

- Purpose:
  Configuration (`config/`), shared tools (`shared/`: task directory, stage spec, structured errors, etc.).
- Entry condition:
  Enter when modifying the shared configuration or stage spec protocol.

### `devtools/`

- Purpose:
  Tests, architecture checks, debugging, regression, probes, and experimental scripts.
- What not to do:
  Cannot be a dependency of the main pipeline.

## Quick reference

- "Is this a change in how the worker is started?"
  First, check the Rust `worker_command/entrypoints.rs`, and then check the `__main__.py` file for each stage and the `retainpdf_pipeline/entrypoints/` directory.
- "Is this a change in the sequence of stages or the inputs and outputs between stages?"
  First, check the Rust `retainpdf-runner` `job_runner`; production behavior is determined by the Rust side.
- "Is this a change to the original OCR adaptation or schema?"
  First, check `retainpdf_pipeline/ocr/document_schema/`.
- "Is this a problem with OCR provider integration?"
  First, check the Rust `ocr_flow/` (MinerU, Paddle HTTP), then check `retainpdf_pipeline/ocr/ocr_provider/` (GLM-OCR, Paddle CLI, local command).
- "Is the translation result incorrect?"
  First, check the translation package `backend/translation/retainpdf_translation`; the worker shell is in `retainpdf_pipeline/translate/`.
- "Is the PDF rendering incorrect?"
  First, check `retainpdf_pipeline/render/`.

## Three red lines

- The orchestration (Rust `job_runner`, local `runtime/pipeline/book_pipeline.py`) does not understand the original service provider JSON and does not directly import service provider private implementations.
- The `translate/` and `render/` directories, and the translation package, do not consume the original service provider structure, but only consume the `document.v1.json` and translation product interfaces.
- The OCR, translation, and rendering stages do not import each other; shared read and write contracts are copied and the `devtools/architecture_checks/stage_contract_duplicates.py` script checks for unintended forks.

## Reading order for new users

1. [`README.md`](./README.md)
   Overall directory, stage contracts, and product specifications.
2. This directory map
   Know where to make changes.
3. [`retainpdf_pipeline/runtime/pipeline/README.md`](./retainpdf_pipeline/runtime/pipeline/README.md)
   Details about the rendering process, including pre and post processing, and local chaining.
4. Then, enter the README files for each module, such as `ocr/ocr_provider/`, `ocr/document_schema/`, `render/`, and the README file for the translation package.
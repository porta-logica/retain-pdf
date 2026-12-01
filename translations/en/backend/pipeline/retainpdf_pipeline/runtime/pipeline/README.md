> English translation of [backend/pipeline/retainpdf_pipeline/runtime/pipeline/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/runtime/pipeline/README.md). The Chinese original is authoritative.

# Pipeline Directory Structure

The `retainpdf_pipeline/runtime/pipeline/` directory contains components that span multiple stages (components in the render stage cannot import translation packages, and cross-stage orchestration must be placed in this layer):

- `render_only_pipeline.py`: **Entry point for the rendering process.** `python -m retainpdf_pipeline.render` will direct execution here. Before rendering, the translation is refined based on the specification (if `refine.mode != off`). A render-only process is executed, and after successful completion, translation quality assurance (QA) is recalculated. Refinement and QA failures are logged but do not affect the rendering result.
- `book_pipeline.py`: Locally, `retainpdf-pipeline book` chains translation and rendering in a single process. In production, the stage order is orchestrated by Rust, so this file is not used.

This directory does not contain specific implementations for OCR provider parsing, translation model calls, or low-level PDF rendering details.

## Stage Contracts

### 1. OCR / Normalize Stage

Responsibilities:

- **Input:** Raw OCR results from the provider, the source PDF, and provider metadata.
- **Output:** A unified intermediate file (`document.v1.json`) and a report file (`document.v1.report.json`).
- **Limitations:** The stage stops at this point; it does not continue with translation or final PDF rendering.

Stable Interfaces:

- The translation/rendering pipeline should treat `document.v1.json` as the finalized output after the OCR stage.
- Raw JSON files, ZIP archives, and unpacked directories from the provider are reserved for adapter implementation, error diagnosis, and debugging.

### 2. Translation Stage

Responsibilities:

- **Input:** `document.v1.json`, translation strategy parameters, and a translation output directory.
- **Output:** Per-page translation payloads, `translation-manifest.json`, translation summaries, and diagnostic information.
- **Limitations:** This stage is not responsible for parsing raw data from the provider, writing the source PDF back, or delivering the final PDF.

Stable Interfaces:

- The rendering stage should only consume the translation product protocol and should not reverse-read the raw OCR structure from the provider.
- The current default translation product protocol consists of per-page translation payloads and `translation-manifest.json`.
- The render-only pipeline now requires only the manifest file; it no longer falls back to scanning old per-page JSON files.
- The translation stage can read the source PDF for domain inference or strategy assistance but does not have control over rendering the source PDF.
- If a glossary is enabled, the translation stage will write the glossary summary to `translation-manifest.json`, diagnostic files, and the pipeline summary. These fields are metadata and do not change the rendering input protocol.
- The pipeline summary and translation manifest now include an `invocation` field to declare the schema version of the current stage.
- Each stage's worker now appends unified stage events to `logs/pipeline_events.jsonl`. This file serves as a transitional landing point for the future Rust API event protocol.

### 3. Rendering Stage

Responsibilities:

- **Input:** Source PDF, translation products, and rendering parameters.
- **Output:** The final PDF, along with necessary intermediate overlay/Typst/compressed files.
- **Limitations:** This stage is not responsible for identifying the OCR provider or initiating requests to the translation model.

Stable Interfaces:

- The rendering pipeline only accepts a set of inputs: "source PDF + translation products."
- OCR structure issues should be investigated by examining `document.v1.json` / `document.v1.report.json` instead of adding provider-specific handling in the rendering layer.

## Module Responsibilities

- `render_only_pipeline.py`:
  Entry point for the rendering process: Refinement -> `render/workflow/render_only.py` -> Recalculation of translation QA (the latter two are handled by `retainpdf_translation.public`).
- `book_pipeline.py`:
  Locally chains the entire book process, with `run_book_pipeline(...)` combining the translation and rendering stages and returning aggregated results.
- `__init__.py`:
  Lazy-loads and forwards names from `book_pipeline` (see "Public Stable Interfaces" below).

Stage facades are not located here. The translation stage facade is in `translate/translation_stage.py`, and the rendering stage facade, translation product reading, render-only input protocol, page range, and mode determination are in `render/` (`render_stage.py`, `translation_loader.py`, `render_inputs.py`, `render_mode.py`).
Cross-stage shared summaries are in `services/pipeline_shared/`, stdout protocols, `pipeline_events.jsonl` event streams, and JSON IO are in the base package `retainpdf_base`.

## Collaboration

The standard process is:

`OCR JSON -> translation_stage -> translation JSON -> translation_loader/render_stage -> final PDF`

Here, `OCR JSON` refers to `document.v1.json` by default.

The complete provider-backed workflow in the Rust API also follows this boundary:

- The OCR sub-task first generates `document.v1.json`.
- The translate-only entry point only generates per-page translation payloads and `translation-manifest.json`.
- The render-only entry point consumes the source PDF and translation products to generate the final PDF.

Additional Agreements:

- If the entry point receives raw provider JSON, it should be explicitly normalized outside the pipeline or at the translation entry point.
- The pipeline is not responsible for understanding provider-specific raw structures.
- If only probing the provider, providing defaults, completing defaults, or schema validation summaries are needed, prioritize reading `document.v1.report.json`.
- A complete task can chain all three stages, but the input/output boundaries of each stage must remain independent and should not be implicitly coupled through private memory objects.
- If only re-running the rendering stage, reuse the existing job's `source_pdf` and `translations_dir` instead of re-entering the OCR or translation stages.

## Public Stable Interfaces

`retainpdf_pipeline.runtime.pipeline` lazily loads and forwards these names (implementations are in `book_pipeline.py`, `translate/translation_stage.py`, `render/render_stage.py`, `render/render_mode.py`, and `resolve_page_range` is from `retainpdf_translation.public`):

- `run_book_pipeline(...)`
- `translate_book_pipeline(...)`
- `build_book_pipeline(...)`
- `build_book_from_translations(...)`
- `resolve_page_range(...)`
- `is_editable_pdf(...)`

`run_render_stage(...)` is in `render/render_stage.py` and should be imported directly from there.

Additional Agreements:

- Stage entry points are now fixed to the `--spec <stage-spec.json>` protocol.
- The normalize stage corresponds to `normalize.stage.v1`.
- The translate-only stage corresponds to `translate.stage.v1`.
- The render-only stage corresponds to `render.stage.v1`.
- The provider-backed complete workflow currently corresponds to `provider.stage.v1`.
  This is a current implementation detail and is not a requirement for the upper-level process naming.
- The complete chain entry point for normalized OCR corresponds to `book.stage.v1`.
- The worker entry point called by the Rust main workflow now requires `--spec`.
- Local development entry points have also been unified to be driven by the stage spec.

## Usage Recommendations

- For local CLI and integration layers that chain the entire book process, use `book_pipeline.py`. Production environments use the individual stage processes launched by Rust.
- After the OCR stage is complete, enter `runtime/pipeline/`. Do not put provider-raw processing logic in this directory.
- To only translate, call `translate_book_pipeline(...)`.
- To only render, call `build_book_pipeline(...)` or `run_render_stage(...)`.
  When calling, you must provide `source_pdf_path` and one of the following translation inputs:
  - `translations_dir`
  - `translation_manifest_path`
- If neither is provided, or if the directory does not contain `translation-manifest.json`, the entry point will directly raise a fixed `Render-only input error`.
- The rendering stage will no longer "guess" old task directories or old page file names.
- It is not recommended to have the upper layers manually combine page ranges, mode determinations, and translation directory readings.

## Decoupling and Regression Testing

The current dedicated regression tests cover:

- Python: Manifest-only translation product loading, Render-only input protocol.
- Rust: OCR-only job snapshot, Translate workflow, Render workflow, complete task entry point, artifact manifest discovery.

Common check commands:

```bash
PYTHONPATH=backend/pipeline python -m pytest backend/pipeline/devtools/tests -q
cargo test --manifest-path backend/api/Cargo.toml -q
```

## Collaboration Guidelines

The `runtime/pipeline/` directory should be maintained separately by a designated "orchestration lead," but the responsibilities must be limited to the organization of stages.

- This directory is only responsible for stage order, entry protocols, task directories, and cross-stage result aggregation.
- Do not put provider-specific adapter logic in this directory.
- Do not roll translation strategy details or rendering implementation details into this directory.
- If you modify the stage input/output contracts, you must also update the README files for the upstream and downstream modules, the CLI/API entry points, and the regression tests.
- If there is only a bug within a module, fix it within that module first; the pipeline should only contain the necessary orchestration and adapter layers.
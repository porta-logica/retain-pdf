> English translation of [docs/core/python/architecture.md](../../../../../docs/core/python/architecture.md). The Chinese original is authoritative.

# Python Backend Architecture Boundaries

This document describes the long-term maintenance boundaries for `backend/pipeline/retainpdf_pipeline`. The goal is not to reduce the number of files, but to ensure that the code remains maintainable, testable, and modifiable as it grows.

## Overall Layering

```text
entrypoints
  -> runtime/pipeline
    -> services/*
      -> foundation
```

Responsibilities:

- `entrypoints/`:
  Command-line entry points. Parses arguments and calls stable service entry points.
- `runtime/pipeline/`:
  Orchestration layer. Responsible for the order of OCR, translation, and rendering, stage specifications, event handling, and artifact passing.
- `services/`:
  Specific capability layer. Includes OCR providers, document schema, translation, rendering, and other business capabilities.
- `foundation/`:
  Configuration, shared utilities, and cross-service low-level capabilities.

## Stable Subsystems

```text
ocr/document_schema
ocr/ocr_provider
ocr/mineru_provider
translate
render
services/pipeline_shared
backend/base (retainpdf_base: stage events, stdout tags, JSON IO, paths, secrets)
runtime/pipeline
```

Core Rules:

- The raw payload from the OCR provider must first go through `document_schema` and produce `document.v1`.
- The translation pipeline only consumes `document.v1` and the translation stage specification.
- The rendering pipeline only consumes the source PDF, the translation manifest, the per-page translation payload, and the rendering stage specification.
- `runtime/pipeline` is only responsible for orchestration and does not absorb the details of providers, LLMs, Typst, or redaction.

## Rendering Layer Boundaries

```text
render/workflow
  -> document / analysis
  -> source
  -> layout
  -> output
```

Responsibilities:

- `workflow/`:
  Orchestrates rendering modes, selecting paths such as overlay, dual, or background Typst.
- `analysis/`:
  Page profiling, page classification, and page rendering route decision.
- `document/`:
  Page mapping, table of contents/bookmark copying, and document-level utilities.
- `source/background/`:
  Generates a cleaned background PDF.
- `source/cleanup/`:
  Directly manipulates PDF pages, responsible for deleting or covering original text areas.
- `layout/`:
  Converts translated items into `RenderBlock` / page specifications.
- `output/typst/`:
  Generates Typst source, compiles the overlay PDF, and executes the overlay merge.
- `source/compression/`:
  PDF compression.
- `layout/model/`:
  Rendering common data models.

Forbidden Dependencies:

- `output/typst` must not import `source/cleanup`.
- `layout` must not import `output/typst`, `source/cleanup`, or `source/prepare`.
- `source/cleanup` must not import `output/typst` or high-level layout logic.
- `runtime/pipeline` must not directly import `render.output.typst`, `render.source.cleanup`, or `render.layout`.

## Translation Layer Boundaries

```text
retainpdf_translation/workflow
  -> context
  -> policy
  -> memory
  -> llm
  -> payload
```

Responsibilities:

- `workflow/`:
  Translation request entry point and execution facade.
- `context/`:
  Domain guidance and memory guidance combinations.
- `policy/`:
  Policies for whether to translate and how to handle layout preservation.
- `memory/`:
  Job-level terminology and layout preservation memory.
- `llm/`:
  Provider calls, retries, validation, and fallbacks.
- `payload/`:
  Translation product contracts.

Forbidden Dependencies:

- `translate/translation_stage.py` must not directly import the internal details of `policy`, `llm`, or `diagnostics`.
- `translation` must not import `render`.
- `translation` must not consume provider raw JSON.

## OCR Boundaries

```text
ocr_provider / mineru
  -> document_schema
  -> document.v1
```

Forbidden Dependencies:

- `ocr_provider` must not import `translate`.
- `ocr_provider` must not import `render`.
- `translation` and `rendering` must not import `ocr.ocr_provider` or `ocr.mineru_provider`.

## Public Entry Points

Upper layers should only call these entry points:

- `ocr.ocr_provider.provider_pipeline`
- `ocr.document_schema.normalize_pipeline`
- `translate.workflow`
- `render.workflow.execute_render_plan`
- `runtime.pipeline.book_pipeline`

If new entry points are added, the following must also be updated:

- This document.
- The corresponding directory README.
- `backend/pipeline/devtools/check_pipeline_architecture.py`.

## When to Split Files Further

Split files if any of the following conditions are met:

- A file exceeds 300 lines and contains more than 3 responsibilities.
- Changing a small feature requires crossing more than 5 directories.
- Circular dependencies exist.
- The same logic is duplicated in multiple modules.
- Testing is difficult because IO, policies, and data structures are mixed in a single function.

If none of these conditions are met, prioritize adding tests, documentation, and architecture checks before further splitting files.
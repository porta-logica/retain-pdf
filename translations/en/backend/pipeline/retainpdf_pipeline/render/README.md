> English translation of [backend/pipeline/retainpdf_pipeline/render/README.md](../../../../../../backend/pipeline/retainpdf_pipeline/render/README.md). The Chinese original is authoritative.

## Rendering Explanation

The `retainpdf_pipeline/render` component is responsible for converting translated page data into a final PDF.

It does not handle translation or OCR parsing; it only focuses on "rendering, layout, and output."

### Stage Boundaries

The formal inputs and outputs for the rendering stage are fixed as follows:

- Inputs:
  - Source PDF
  - Translated content
  - Rendering parameters
- Outputs:
  - Final PDF
  - Necessary overlay/Typst/compressed intermediate files

The following are explicitly excluded:

- Directly consuming raw OCR JSON from providers.
- Converting raw OCR data into the `document.v1.json` format.
- Making requests to translation models or generating translated text.

Current stable interfaces:

- The rendering pipeline only accepts "source PDF + translated content" as input.
- The rendering stage always reads `translation-manifest.json`; older translation directories without a manifest are no longer directly supported.
- The render-only invocation protocol is fixed as: `source_pdf_path + translations_dir` or `source_pdf_path + translation_manifest_path`.
- The render-only entry point now supports `job_root/specs/render.spec.json` (`render.stage.v1`).
- If the input does not meet the protocol, the entry point will consistently raise a `Render-only input error` instead of reporting a vague error later in the Typst/PDF stage.
- If there are concerns about the OCR structure, the issue should first be investigated in the `document.v1.json` / `document.v1.report.json` files.
- If there are concerns about the translated content or terminology, the issue should first be investigated in the translation payload, rather than adding translation logic within the rendering layer.
- API credentials are not included in the render stage specifications; instead, `credential_ref` is used, which is injected with the actual key at runtime.

### Stage Contract Duplication

Importing between stages is prohibited. Shared read/write contracts between stages are therefore implemented as "**duplicate files**." The header of each file indicates the source module using `Duplicated from retainpdf_pipeline.xxx.yyy`. This duplication is intentional and should not be merged back into the original file.

When modifying these files, **both copies must be updated**. Failing to update both files will result in errors, as downstream processes will be unable to read the new fields.

The `devtools/architecture_checks/stage_contract_duplicates.py` script compares the duplicate files with the corresponding top-level symbols in the source file, checking for literal contracts (dictionary keys, vocabulary members, scalar constants, and regular expression patterns). Branching will result in an error. Symbols that exist only in one copy are ignored, so intentionally creating a partial duplicate is still valid.

## Current Directory Structure

```text
retainpdf_pipeline/render/
  __init__.py
  __main__.py      python -m retainpdf_pipeline.render (entry point, redirects to runtime/pipeline/render_only_pipeline)
  README.md
  workflow/        Rendering stage orchestration; schedules tasks but does not handle specific PDF/Typst details.
  analysis/        Page profiling, classification, and route decision.
  contracts/       Data structures for rendering analysis results (document/page analysis).
  document/        Document-level helpers for the source PDF, page mappings, bookmarks/table of contents.
  semantics/       Normalized semantic view of document entries for rendering.
  policy/          Page/entry rendering decisions shared by cleanup, watermarks, layout, and Typst output.
  prepare/         Rendering preparation steps: inputs, outputs, fingerprints, and caching (store.py).
  pdf_structure_profile/  Structural boxes included in the original PDF (not OCR boxes).
  visual_profile/  Page pixel sampling: background color and text color for each entry.
  source/          Source PDF preparation, background reconstruction, and compression; `source/cleanup/` is the legacy PyMuPDF cleanup (for fallback).
  source_cleanup/  Removes original text from the PDF before rendering (Pikepdf, main branch).
  layout/          Layout calculation of translated blocks to renderable blocks (used as a fallback for Typst).
  output/          rpr engine invocation, Typst source generation and compilation, overlay synthesis, and PDF writing.
  tools/           Rendering helper tools.
```

Recommended learning order:

`workflow -> document/analysis -> source/layout -> output`

## Main Rendering Path

The current main path can be summarized as:

`translation JSON -> layout/payload -> output/typst -> PDF`

This functionality is typically called from `render_stage.py`.

Input boundaries:

- The rendering pipeline consumes translated page payloads and the source PDF.
- The current page payload and `translation-manifest.json` are the default deliverables from the upstream process; the rendering layer only reads them and does not define the OCR/translation stage protocol.
- If the upstream process only wants to re-run the rendering, it can explicitly pass the `translation_manifest_path` instead of relying on directory scanning.
- Raw JSON from OCR providers should not directly flow into this component.
- If the upstream OCR structure is problematic, the issue should first be investigated in the `document.v1.json` / `document.v1.report.json` files, rather than adding provider-specific logic in the rendering layer.

## Module Responsibilities

- `workflow/`
  Orchestrates the rendering process, responsible for selecting modes, chaining Typst/background/redaction, and avoiding complex algorithms.
- `workflow/render_only.py`
  Render-only worker wrapper entry point.
- `analysis/profile/`
  Single-page factual data collection layer. Only answers "what does this page look like" and does not determine how to render it.
- `analysis/route/`
  Single-page route decision layer. Determines the route based on the profile but does not directly manipulate the PDF.
- `layout/payload/`
  Converts translated OCR payloads into renderable blocks.
- `layout/typography/`
  Layout measurement and geometry tools.
- `layout/inline_content/`
  Normalization of inline content such as formulas, Markdown, and Typst.
- `source/render_source.py`
  Source PDF preparation before rendering, including text stripping and replica selection.
- `source/cleanup/`
  Directly manipulates PDF page objects to remove text, add watermarks, and write back to the PDF.
- `source/background/`
  Reconstruction of local backgrounds for pages with large background images.
- `source/compression/`
  PDF image compression.
- `output/typst/`
  Converts renderable blocks into Typst source code and compiles it into a PDF.
- `output/pdf_writer.py`
  Re-exports old imports; new code should prioritize using `document/pdf_ops.py`.
- `document/pdf_ops.py`
  General PDF saving and page linking helper functions. This belongs to the document-level foundation and is not part of the Typst output layer.
- `document/pikepdf_overlay.py` / `document/pikepdf_pages.py`
  Primary entry points for writing the formal PDF structure. Used for content stream overlay merging, full/partial page copying, and path-level optimization.
- `layout/model/`
  Common data structures and layout text helpers for the rendering layer.
- `layout/page_specs.py`
  Page-level rendering specification assembly, connecting translated payloads, page geometry, and the output layer.
- `output/tables/`
  Places translated table content back into the translated PDF: reads `tables.v1.json`, after layout of the main text, uses the rpr engine (`rpr-table.js`) to re-layout the entire table based on the original table's boxes, replacing the original table.

## Background Overlay Strategy

The Typst overlay path prioritizes using "built-in background for text containers":

```typst
place(...,
  block(width: ..., height: ..., fill: ...)[
    Translated content
  ]
)
```

Avoid creating a separate `rect(...)` white block for each translated block and then outputting the text. Built-in background for text containers allows for a natural binding between the background and text, reducing the number of layers, misalignments, and covering order issues.

It is important to distinguish between two things:

- Visual overlay: Achieved by the Typst block's `fill` or the Word white text box.
- Text layer cleanup: Still handled by `source/cleanup` and redaction policies; visual overlay cannot be used as a replacement.

## PDF Writing Principles

Modifications to the formal PDF structure should prioritize using `pikepdf`:

- Content stream text-op removal
- Hidden text stripping
- Full Typst overlay merging
- Per-page Typst fallback overlay merging for pages without source content
- Single-PDF overlay merging for pages with modifications but without source content
- Path-level bbox rect text-op removal
- PDF copying, page extraction, and structure rewriting
- Image object compression / replacement

PyMuPDF is primarily used for reading and analysis:

- Page size, text, bbox, and drawing analysis
- Screenshots and debugging previews
- Color sampling, first-line indent detection, and other visual aids

Do not add new PyMuPDF destructive writes to the main branch:

- Do not add `apply_redactions`.
- Do not add `show_pdf_page` as a formal overlay merging method.
- Do not add `insert_pdf + doc.save` as a structure copy path.

Existing PyMuPDF writes are reserved for legacy/fallback purposes. When migrating, prioritize using the `document/pikepdf_*` or `source_cleanup` path-level tools instead.
The `remove_text_under_rects_with_pymupdf_redaction` function is part of the legacy redaction boundary; new text layer cleanup should prioritize using the path-level pikepdf rect-strip capability in the `source_cleanup` package. Pikepdf text strip only removes translatable text blocks; the `formula` / `display_formula` bbox is preserved as a protected area for the original PDF formula. Text/notes in formula pages can still be deleted; an entire page is not skipped just because it contains a formula.
Pre-processing will pass `source_text_precleaned_page_indices` to the workflow, including pages where text-ops have been deleted and pages where no original text overlaps have been detected; the overlay stage uses this to determine whether to skip the old page-level visual cover/redaction.
`source_cleanup_strategy=pikepdf_text_strip` is the formal strategy name; new configurations should use this name.
Rendering diagnostics will record `legacy_pymupdf_redaction_pages`, `legacy_pymupdf_overlay_pages`, and `legacy_pdf_write_reasons`; when performing real-world regression tests, prioritize observing whether these values are still non-zero.

## Typst Compilation Speed

Avoid degrading the full Typst compilation path for large documents into per-page Typst compilation. Per-page PDFs repeat font and resource embedding, which can easily increase the final file size.

Chunking is an explicit opt-in strategy for books with fewer than 2000 pages; the full Typst compilation is usually the smallest size, and many large documents can be compiled as a whole without significant performance issues.

For books with more than 2000 pages (`AUTO_CHUNKED_OVERLAY_PAGES`), chunking is enabled automatically, with each chunk containing 1024 pages (`AUTO_CHUNK_PAGE_COUNT`):
A 6574-page manual will cause a Typst stack overflow (`thread 'main' has overflowed its stack` followed by SIGABRT), while a 3287-page manual can be compiled in half (2026-11-03).
This requires the ability to merge overlays using `pikepdf`; very large books that cannot be merged will still use full compilation.

When explicitly enabled, the strategy is controlled chunking for volume:

- Chunking is only enabled for large documents with `RETAIN_TYPST_OVERLAY_CHUNKED=1` and the ability to merge overlays using `pikepdf`.
- By default, chunking is enabled for documents larger than 256 pages, with each chunk containing 128 pages (the same for large books with the switch enabled).
- A multi-page overlay PDF is generated for each chunk, which is then merged back into the source PDF in one go using `pikepdf`.
- Smaller documents continue to use full Typst compilation to achieve the smallest possible size.

Tunable environment variables:

- `RETAIN_TYPST_OVERLAY_CHUNKED=1` enables chunked compilation.
- `RETAIN_TYPST_OVERLAY_CHUNK_MIN_PAGES` adjusts the enable threshold.
- `RETAIN_TYPST_OVERLAY_CHUNK_PAGES` adjusts the number of pages per chunk (also used for automatic chunking). Do not set this value too small unless you have confirmed that the file size is acceptable.

## render_prewarm Reuse

`render_prewarm` carries two types of outputs:

- Source outputs: Preprocessed source PDF, bbox text-strip candidates.
- Payload outputs: First-line indents, effective inner bbox, color profiles, background mode page specs.

The render-only stage must reuse both types of outputs. Pay special attention: Refreshing the source manifest should not clear existing `payload_prewarm`, otherwise the overlay rendering will re-run the payload preparation and color sampling.

In a real 635-page sample, after payload prewarm:

- `color_adapt_elapsed_seconds` dropped from approximately 14.1s to approximately 0.1s.
- `payload_prepare_elapsed_seconds` dropped from approximately 22.3s to approximately 9.9s.
- The total render-only time dropped from approximately 49s to approximately 23s.

## Failure, Caching, and Page Selection Boundaries

- Typst content errors trigger formula cleanup, block-level probing, and per-page fallbacks. Startup failures, timeouts, or process termination must pass the original `TypstCompileError` upstream without retrying; parallel compilations that have not started are canceled, and running tasks are still subject to their compilation timeouts.
- Overlay source cache includes fonts, page sizes, content, and overlay modes. Source code can be reused for the same font; old caches that do not have a complete fingerprint should not be considered reusable based solely on page size.
- Page rendering must synchronize mapping of runtime page indices, preprocessed data, and visual sampling data. The original PDF sampling window must correspond to the rendered page being extracted, and the original image should not be replaced with a cleaned page for sampling; stable item/document IDs must not be changed, and the payload should not be modified by the caller. `RETAINPDF_RENDER_NO_CACHE` also applies to the page rendering path.

## Real PDF Regression

Real-world samples are located at [tests/fixtures/pdfs](../../../../tests/fixtures/pdfs).

Common commands:

```bash
python3 backend/pipeline/devtools/run_golden_flow.py --check-manifest
python3 backend/pipeline/devtools/run_golden_flow.py --list-samples
python3 backend/pipeline/devtools/run_golden_flow.py \
  --job-root data/jobs/golden-fullflow-book-20260511170519 \
  --render-only \
  --bbox-item p001-b013
python3 backend/pipeline/devtools/run_golden_flow.py \
  --job-root data/jobs/golden-pseudo-20260512-full \
  --render-only \
  --bbox-item p001-b013
```

Current minimum regression set:

- `editable-paper-formula`: Editable paper PDF, covering text layer, formula, and regular Typst background rendering.
- `pseudo-editable`: Pseudo-editable PDF, covering risks of scanning/background images and text layer retention.

The regression script checks:

- The sample list is valid.
- The final PDF page count matches the source PDF.
- There are no unresolved items in the translation diagnostics.
- The Typst placement coordinates of sampled blocks match the top-left corner of the OCR bbox.

## Import Boundaries

- `runtime/pipeline` should only call stable entry points in `workflow/`.
- `analysis/route/` can depend on `analysis/profile/`, but `analysis/profile/` should not depend on `analysis/route/`.
- `layout/` should not directly call source cleanup; it only generates layout/renderable blocks.
- `output/typst/` should not re-evaluate OCR/translation decisions; if page facts are needed, they should be passed from `profile/route`.
- `source/cleanup/` can manipulate PDF page objects, but should not generate Typst source code.
- New code should prioritize importing specific modules rather than relying on the package root `__init__.py` re-exports.

## Recommended Entry Points

- [render_stage.py](../../../../../../backend/pipeline/retainpdf_pipeline/render/render_stage.py)
- [render/workflow](workflow)

## Formula Regression

If a new formula normalization rule is added, add failing examples to the parameterized regression test in [`devtools/tests/translation/test_formula_math_markers.py`](../../../../../../backend/pipeline/devtools/tests/translation/test_formula_math_markers.py).

## Collaboration Rules

If the rendering module is maintained separately, the focus is solely on "reading translated content and generating the final PDF."

- Changes are allowed to overlays, Typst, background handling, compression, watermarks, and layout filling.
- Do not add provider-specific logic in this layer, and do not add translation requests or terminology replacement logic.
- The formal input boundary is `source_pdf_path + translations_dir/translation_manifest_path`.
- If the rendering input protocol, manifest reading method, or final output naming is modified, it must be synchronized with `runtime/pipeline`, the calling entry point, the README, and the tests.
- If there are upstream OCR or translation issues, prioritize returning the issue to the corresponding module for fixing, rather than adding patches in the rendering layer.

## Rendering Engine Switch: `render.engine`

`render.engine = "rpr_fit"` (default) uses the custom rendering engine (`backend/rendering-engine`, see README there) that measures characters and writes the overlay PDF directly (without going through Typst). This is implemented in `output/rpr_fit/`.  `"typst"` uses the Typst path as a fallback when the engine is unavailable.
The old value `"rpr"` (same engine, font rules from retain-pdf, only used for comparison) was removed on 2026-11-02, but the interface still accepts it and treats it as `rpr_fit`:

- The dispatch is in `workflow/engine_dispatch.py`; only the common parts are in `output/rpr`: `engine_cli.py` calls a subprocess, and `text.py` converts cmarker Markdown into engine text.
- First-line indent: The engine can only estimate the indent based on the block frame (Paddle and GLM only have block-level frames), so both rendering paths use the values measured by retain-pdf (reads the original PDF text layer; if not found, estimates based on the ink on scanned pages: finds the left edge of each line in a small grayscale image of each block; this feature is enabled by default and has a time limit of 0.1 seconds per page, with a minimum of 8 seconds for a 481-page scanned book; `RETAIN_RENDER_PIXMAP_INDENT=0` disables it).  `rpr_fit` does not have a layout payload and receives the first-line indent from `engine_dispatch._first_line_indents`, which is passed to the engine. If the calculation fails, no indent is applied, and the Typst path is used as a fallback; `render_diagnostics` records `rpr_fit_indent_source` and how many blocks were affected.
- Formula check (in `rpr_fit`, `output/rpr_fit/formula_check.py`, 2026-11-02): after merging, check if the translated PDF **visually** contains LaTeX commands (e.g., `\frac`, `^{`); the engine reports failures for MathJax; the matching text entry is changed to preserve the original text, and the entire book is re-rendered once (5 seconds for 481 pages, other blocks are skipped); the original file (with the text layer) is then covered. The results are in `render_diagnostics.rpr_fit_formula_check` and `fit_report.v1.json`: `math.failed` indicates the number of failures on the first pass, `math.kept_origin` indicates the number of entries that were changed to preserve the original text (and why), `math.visible_latex` indicates the LaTeX that is still visible after re-rendering, and the `summary` includes `math_failed`, `math_kept_origin`, and `math_visible_latex`. If the text is not a complete pair, or if it is not recognized as a formula, the engine will not report it, so this method can only detect these cases. The entries that are changed to preserve the original text are also marked as such in the engine.
- Dual, only selected pages, fonts other than 思源宋体, engine not installed / Node < 22.8 / engine fails → fall back to Typst; the reason is written to `pipeline_summary.render_engine`, `render_diagnostics`, and `fit_report.v1.json`.
- Old import re-exports are in `output/pdf_writer.py`; new code should prioritize using `document/pdf_ops.py`.
- `document/pdf_ops.py` is a general PDF saving and page linking helper function. This belongs to the document-level foundation and is not part of the Typst output layer.
- `document/pikepdf_overlay.py` / `document/pikepdf_pages.py` is the primary entry point for writing the formal PDF structure. Used for content stream overlay merging, full/partial page copying, and path-level optimization.
- `layout/model/` is a common data structure and layout text helper for the rendering layer.
- `layout/page_specs.py` assembles page-level rendering specifications, connecting translated payloads, page geometry, and the output layer.
- `output/tables/` places translated table content back into the translated PDF: reads `tables.v1.json`, after layout of the main text, uses the rpr engine (`rpr-table.js`) to re-layout the entire table based on the original table's boxes, replacing the original table.

## Background Overlay Strategy

The Typst overlay path prioritizes using "built-in background for text containers":

```typst
place(...,
  block(width: ..., height: ..., fill: ...)[
    Translated content
  ]
)
```

Avoid creating a separate `rect(...)` white block for each translated block and then outputting the text. Built-in background for text containers allows for a natural binding between the background and text, reducing the number of layers, misalignments, and covering order issues.

It is important to distinguish between two things:

- Visual overlay: Achieved by the Typst block's `fill` or the Word white text box.
- Text layer cleanup: Still handled by `source/cleanup` and redaction policies; visual overlay cannot be used as a replacement.

## PDF Writing Principles

Modifications to the formal PDF structure should prioritize using `pikepdf`:

- Content stream text-op removal
- Hidden text stripping
- Full Typst overlay merging
- Per-page Typst fallback overlay merging for pages without source content
- Single-PDF overlay merging for pages with modifications but without source content
- Path-level bbox rect text-op removal
- PDF copying, page extraction, and structure rewriting
- Image object compression / replacement

PyMuPDF is primarily used for reading and analysis:

- Page size, text, bbox, and drawing analysis
- Screenshots and debugging previews
- Color sampling, first-line indent detection, and other visual aids

Do not add new PyMuPDF destructive writes to the main branch:

- Do not add `apply_redactions`.
- Do not
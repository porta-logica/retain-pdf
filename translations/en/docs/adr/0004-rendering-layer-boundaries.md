> English translation of [docs/adr/0004-rendering-layer-boundaries.md](../../../../../docs/adr/0004-rendering-layer-boundaries.md). The Chinese original is authoritative.

# 0004 Layering of the Rendering Layer based on workflow/analysis/source/layout/output

> Current status: The decision is still valid. The original refactoring occurred within the historical `backend/scripts` layout; the current implementation, along with its validation entry points, are located in `backend/pipeline`. The following commands have been updated to reflect the current executable paths.

## Background

The rendering layer currently handles page analysis, original PDF cleanup, background reconstruction, text layout, Typst generation, and PDF output. The previous structure grew organically, leading to a buildup of bridging logic between `source`, `layout`, and `output`, making it difficult to maintain and potentially impacting font handling, redaction, or overlay functionality.

Common problems included:

- The `source/background` component was responsible for both building layout blocks, performing redaction, and merging overlays.
- Generic PDF saving capabilities were located in `output/pdf_writer.py`, creating a dependency from the source layer to the output layer.
- `layout/typography/measurement.py` contained a mix of bounding box measurement, line count prediction, compactness calculations, candidate text regions, and page-level font sizes.
- The existence of both `RenderLayoutBlock` and `RenderBlock` resulted in redundant field calculations.

## Decision

The rendering layer is now organized into top-level directories based on well-defined responsibilities:

- `workflow`: Workflow orchestration.
- `analysis`: Page/document analysis and decision-making.
- `document`: Document-level generic capabilities, such as metadata, page maps, and PDF saving utilities.
- `source`: Original PDF preparation, cleanup, background reconstruction, and compression.
- `layout`: Text layout, fonts, line spacing, bounding box fitting, and rendering block models.
- `output`: Typst/PDF overlay output.
- `legacy`: Compatibility with older entry points; no new business logic is added here.

This refactoring enforces several boundaries:

- `source/background/redaction_plan.py` now only consumes `RenderBlock` and no longer calls `layout.payload.blocks`.
- The `build_render_blocks` function has been moved to `output/typst/source_page_overlay.py`, a bridging layer.
- `save_optimized_pdf` and `strip_page_links` have been moved down to `document/pdf_ops.py`.
- `layout/model/block_view.py` provides a unified view for `RenderLayoutBlock -> RenderBlock`.
- `output/typst/block_fields.py` unifies the calculation of bounding box, font, and color fields for Typst output.
- Typst overlays now use the "text container with background" approach, avoiding the creation of separate `rect(...)` blocks for plain text regions.
- The `layout/typography/measurement.py` file preserves compatibility for export, while the actual logic has been moved to single-responsibility modules.

## Consequences

- New code must not freely import across layers; it must be checked using `backend/pipeline/devtools/check_pipeline_architecture.py`.
- The `legacy/` directory can only be used for re-exporting or maintaining compatibility with older clients; it should not contain new logic.
- The `source` component can operate on PDF page objects but should not be aware of Typst output details or responsible for building the layout payload.
- The `layout` component only produces layout models and does not directly clean up PDFs or generate Typst output.
- The `output` layer can provide bridging functionality, but it should avoid incorporating OCR/translation logic.
- Visual overlays and text layer cleanup are handled separately. The Typst/Word text container background is responsible only for the visual layer, while the PDF's original text layer remains under the responsibility of the `source/cleanup` and redaction strategies.

## Verification

Current basic verification steps:

```bash
PYTHONPATH=backend/pipeline uv run --project backend python -m pytest backend/pipeline/devtools/tests/rendering -q
PYTHONPATH=backend/pipeline uv run --project backend python -m pytest backend/pipeline/devtools/tests/text_layout -q
uv run --project backend python -m compileall -q backend/pipeline/retainpdf_pipeline
PYTHONPATH=backend/pipeline uv run --project backend python backend/pipeline/devtools/check_pipeline_architecture.py
```

Real PDF render-only regression tests:

```bash
PYTHONPATH=backend/pipeline uv run --project backend python backend/pipeline/devtools/run_golden_flow.py \
  --job-root data/jobs/golden-fullflow-book-20260511170519 \
  --render-only \
  --bbox-item p001-b013

PYTHONPATH=backend/pipeline uv run --project backend python backend/pipeline/devtools/run_golden_flow.py \
  --job-root data/jobs/golden-pseudo-20260512-full \
  --render-only \
  --bbox-item p001-b013
```

These tests cover both editable PDF documents and pseudo-editable PDF documents.

## Alternatives

- Continue to decompose the code based on file structure without enforcing boundaries. This would be quick in the short term but would lead to the accumulation of cross-layer patches.
- Directly introduce `tach` or `import-linter`. This would be more systematic, but the existing `check_pipeline_architecture.py` script is sufficient to maintain the key boundaries for now.
- Merge `RenderLayoutBlock` and `RenderBlock` in a single step. This would theoretically be cleaner but would also impact Typst output, redaction, and page specifications, posing a high risk; a gradual unification using `block_view` is preferred.
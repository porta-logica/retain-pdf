> English translation of [backend/pipeline/retainpdf_pipeline/render/source_cleanup/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/render/source_cleanup/README.md). The Chinese original is authoritative.

# Source Cleanup

This package handles PDF source text cleanup before Typst/overlay rendering.

The current mainline behavior uses the `v4.1.6-beta10` cleanup model:

- `planning/planner.py` creates page-level `BBoxTextStripCandidates` based on translated items and PDF page information.
- `executor.py` applies a `SourceCleanupRequest` and returns a `SourceCleanupResult`.
- `pdf/document.py` modifies matching PDF content streams using pikepdf.
- `contracts.py` and `types.py` define the stable runtime interface for callers.

## Current Contract

- Physical deletion is an optimization for editable PDF text streams.
- Pages with visual backgrounds or that are pseudo-editable may skip physical deletion and instead use a render cover fallback.
- Display/formula regions are protected by designated rectangular areas.
- `formula` / `display_formula` blocks are not treated as regular body text to be deleted.
- Items without translated replacement text should preserve the original source text.
- The render prewarm process may cache `BBoxTextStripCandidates`, but the execution still uses the beta10 candidate shape.
- Compatibility with newer manifest fields should be handled in `source/prewarm_manifest_io.py`, not in the execution layer.

## Main Entry Points

- `plan_source_cleanup(...)`
- `execute_source_cleanup(SourceCleanupRequest(...))`
- `build_bbox_text_stripped_pdf_copy(...)`
- `strip_bbox_text_rects_from_pdf_copy(...)`

External callers should use these package-level interfaces instead of importing older `render.source.preparation.bbox_text_strip_*` modules.

## Fallback Rules

When a page is classified as a visual background or is otherwise unsuitable for exact text stripping, the cleanup process should report a "skip" metadata flag and allow the rendering workflow to apply a visual cover fallback. Do not force physical deletion on pseudo-editable or image-backed pages in the current mainline.

## Experimental Cleanup

The newer pdf-structure-profile / item-decision cleanup design is not part of the current mainline. Its experimental tests were
deleted on 2026-10-30 (they imported `build_source_cleanup_plan`, which no longer exists, and nothing executed them); see the git history.

Do not reintroduce `build_source_cleanup_plan`, `decision_builder`, `deletion_contract`, `formula_adjacency`, `document_pages`, or `document_parallel` into the mainline unless the cleanup engine is explicitly switched away from the beta10 behavior.
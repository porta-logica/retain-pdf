> English translation of [backend/pipeline/retainpdf_pipeline/render/source/cleanup/README.md](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/source/cleanup/README.md). The Chinese original is authoritative.

# rendering/source/cleanup

## Responsibilities

This module handles the cleanup of the original page layer in PDF documents. It directly manipulates PyMuPDF page objects to address issues such as original text removal, visual obscuration, background filling, and related diagnostics. It does *not* handle Typst source code, translated text layout, OCR provider raw data, or workflow orchestration.

## Stable Entry Points

External code should primarily use the `source` layer facade:

- `render.source.redaction.redact_source_text_areas`
- `render.source.redaction.redact_translated_text_areas`

Within the `cleanup` submodule, the stable entry points are:

- `redaction.py`: The main redaction entry point.
- `strategy.py`: Defines the user-visible/configurable redaction strategy parsing.
- `routes.py`: Distributes processing based on the parsed route to specific execution branches.

Other modules are considered implementation details. When adding new code, prioritize using specific implementation modules rather than relying on the aggregate facade.

## Deprecated Legacy Entry Points

The following legacy aggregation/compatibility modules have been removed. Code that previously used them must now use the specific implementation modules or `source` layer primitives:

- `analysis.py`
- `document_ops.py`
- `fill.py`
- `geometry.py`
- `math_protection.py`
- `ops.py`
- `plan.py`
- `route_selection.py`
- `shared.py`
- `text_analysis.py`
- `text_draw.py`
- `text_match.py`
- `vector_analysis.py`

Common functionalities are located at:

- Background filling: `source/background/fill.py`
- Basic rectangle tools: `source/rects.py`
- Translated item reading: `source/items.py`
- PDF document operations: `source/document_ops.py`

## Implementation Groupings

### Text Matching
- `text_matching.py`: The main matching process for determining which text rectangles can be redacted.
- `text_safe_direct.py`: Determines if a span can be safely redacted directly when it is close enough to an OCR bounding box.
- `text_ownership.py`: Determines the ownership (word/span/block) in overlapping bounding box scenarios.
- `text_math_guard.py`: Filters out math protection areas and detects intrusions into display math.
- `text_rects.py`: Converts word/block matching results into redaction rectangles.
- `text_extract.py`: Extracts text blocks, spans, and words from PyMuPDF.

### Route And Plan
- `auto.py`: Contains the implementation details of the automatic cleanup route; `routes.py` only handles route selection and distribution.
- `valid_items.py`: Converts translated items into a list of cleanup-executable items.
- `route_decision.py`: Defines the types used for redaction route decisions.
- `route_context.py`: Generates the image/drawing facts needed for route selection from the plan/page.
- `route_decider.py`: Selects the specific execution branch based on the route, context, and fill policy.
- `plan_types.py`: Defines the `RedactionPlan` type.
- `page_facts.py`: Collects image page, drawing rectangles, and drawing count information.
- `plan_builder.py`: Constructs a `RedactionPlan` from the page and translated items.
- `empty_result.py`: Provides a stable diagnostic result for redaction inputs with no content.
- `redaction_flow.py`: Orchestrates the process behind the main redaction entry point.

### Execution Routes
- `standard.py`: The standard entry point for text layer cleanup, preserving legacy monkeypatch/debug entry points.
- `standard_policy.py`: Defines item/page-level policies for the standard route.
- `standard_thresholds.py`: Defines constant thresholds for the standard route.
- `standard_execution.py`: Provides helper functions for page-level cover+text cleanup and redaction annotation execution.
- `cover_only.py`: An execution branch for pages with a high number of drawings that only performs visual obscuration and text layer cleanup.
- `image_page.py`: The cleanup route for image pages, which first prepares background obscuration, then removes the text layer, and finally restores the background.
- `vector_heavy.py`: The cleanup route for pages with complex vector graphics, which directly obscures and removes text layers that can be safely redacted.
- `visual_cover_execution.py`: Provides helper functions for the visual obscuration route, including flat/normal obscuration and optional text layer removal.
- `layer_items.py`: Extracts visual cover rectangles and bounding box text strip rectangles based on the cleanup item plan.

### Math And Vector Guards
- `math_fonts.py`: Recognizes special math fonts.
- `math_spans.py`: Collects math protection rectangles and the height of regular text from page text spans.
- `math_intrusion.py`: Determines if a math protection rectangle intrudes into a region of text that can be redacted.

### Legacy / Dev Overlay
- The old `text_layer.py` / `visual_cover.py` compatibility wrappers have been removed.  Code must now use `routes.py` or specific execution modules.
- The old PyMuPDF direct text drawing (from `text_draw.py`, `builders.py`, and `source/dev_overlay/`) has been completely removed and should not be reintroduced.

## Boundary Rules

- `source/background/` is *not* directly importable; background functionality can only be accessed through the `source` layer facade or primitives.
- No reverse imports from `layout/output/workflow` layers; only accepts input from `source/page/item` layers.
- New code should *not* import legacy entry points; the architecture will prevent dependencies on these facades.
- Shared geometry, item reading, and PDF document operations should be moved to `source/rects.py`, `source/items.py`, and `source/document_ops.py`, respectively.
> English translation of [backend/pipeline/retainpdf_pipeline/render/analysis/profile/README.md](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/analysis/profile/README.md). The Chinese original is authoritative.

# Rendering/Analysis/Profiling

## Responsibilities

This module handles the single-page fact profile layer. It only collects factual information, such as page dimensions, text layers, background images, vector objects, and OCR bounding box summaries.

Pseudo-editable PDFs, image-based PDFs, complex mixed-content pages, and vector-based repeated pages must all be normalized to a `RenderPageProfile.kind` value here. Rendering layers should not re-combine elements like "background image + text layers + vector objects," as this would create unnecessary branching in subsequent processes such as source cleanup, hidden text removal, and overlay handling.

## Public Interfaces

- `builder.py`
- `models.py`

## What Not to Do

- Do not determine redaction strategies.
- Do not manipulate PDF page content.
- Do not generate Typst code or layout blocks.
- Do not change the classification of a page based on the calling context.

When adding new profile dimensions, prioritize creating a separate `.py` file and then aggregate them within `builder.py`.
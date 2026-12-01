> English translation of [backend/pipeline/retainpdf_pipeline/render/layout/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/render/layout/README.md). The Chinese original is authoritative.

# Rendering/Layout

## Responsibilities

This layer handles the layout. It converts the translated content into renderable blocks, calculates font sizes, line spacing, bounding box adjustments, and arranges the main text blocks.

## External Interfaces

- `page_specs.py`
- `font_fit.py`
- `title_fit.py`
- `title_source_size.py`:  The original font size of the title (based on the original PDF text layer; if not available, it's calculated to fit the text within the bounding box). The title should not exceed this value, and only then should it be scaled down. This value is the same as that used by the Typst engine and the `rpr_fit` engine (passed as `source_font_size_pt` with each entry) (as of 2026-11-09).
- `payload/`
- `typography/`

## What Not to Do

- Do not modify the original PDF pages.
- Do not delete the original English text.
- Do not call OCR providers or translation models.
- Do not determine the redaction/background settings for the entire page.
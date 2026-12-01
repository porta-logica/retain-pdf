> English translation of [backend/pipeline/retainpdf_pipeline/render/analysis/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/render/analysis/README.md). The Chinese original is authoritative.

# Rendering/Analysis

## Responsibilities

This layer is responsible for analyzing pages and documents. Its primary functions are to answer questions like "What is the content of this page?" and "What rendering approach is recommended for this page?"

## External Interfaces

- `profile/`
- `route/`

## Things to Avoid

- Do not manipulate PDF content.
- Do not generate Typst code.
- Do not perform redaction.
- Do not handle the layout of bounding boxes for translated text.
> English translation of [backend/pipeline/retainpdf_pipeline/render/layout/model/README.md](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/layout/model/README.md). The Chinese original is authoritative.

# Rendering/Layout/Model

## Responsibilities

This section includes data models and text protection helpers used during the rendering and layout phases, such as `RenderBlock`, `RenderLayoutBlock`, and `RenderPageSpec`.

## Public Interfaces

- `models.py`
- `render_text.py`

## Things to Avoid

- Do not manipulate PDF files.
- Do not generate Typst code.
- Do not perform redaction.
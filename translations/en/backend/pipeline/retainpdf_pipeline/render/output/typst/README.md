> English translation of [backend/pipeline/retainpdf_pipeline/render/output/typst/README.md](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/output/typst/README.md). The Chinese original is authoritative.

# rendering/output/typst

## Responsibilities

This module implements the rendering and output layer for Typst. It is responsible for generating Typst source code, invoking the Typst compiler, and handling the Typst/PDF support logic required for overlay merging.

## Public Interfaces

- `book_renderer.py`
- `book_support.py`
- `compiler.py`
- `source_builder.py`
- `overlay_ops.py`
- `source_page_overlay.py`

## What Not To Do

- Do not perform OCR or translation.
- Do not implement PDF cleanup strategies.
- Do not calculate font adaptation for translated text bounding boxes.

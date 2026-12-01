> English translation of [backend/pipeline/retainpdf_pipeline/render/source/compression/README.md](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/source/compression/README.md). The Chinese original is authoritative.

# Rendering/Source/Compression

## Responsibilities

This module handles the PDF compression process. It is responsible for image compression, Ghostscript compression, and pre-compression analysis.

## External Interfaces

- `image_pipeline.py`
- `ghostscript.py`
- `analysis.py`

## What Not To Do

- Do not modify the page content.
- Do not perform redaction.
- Do not participate in OCR, translation, or layout decisions.
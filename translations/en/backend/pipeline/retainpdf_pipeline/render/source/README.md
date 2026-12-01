> English translation of [backend/pipeline/retainpdf_pipeline/render/source/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/render/source/README.md). The Chinese original is authoritative.

# Rendering/Source

## Responsibilities

This module is responsible for the PDF modification layer. Its purpose is to transform the original PDF into a base layer that can accommodate translated text.

## External Interfaces

- `render_source.py`
- `rects.py`
- `items.py`
- `document_ops.py`
- `redaction.py`
- `text_redaction.py`
- `vector_profile.py`
- `vector_text.py`
- `preparation/`
- `cleanup/`
- `background/`
- `compression/`

## What Not to Do

- Do not generate Typst code.
- Do not perform layout calculations for the translated text.
- Do not call the translation model.
- Do not handle workflow orchestration.

## Boundary Agreements

- `rects.py` contains basic rectangle-related tools shared by the source layer; `background/`, `cleanup/`, and `preparation/` can depend on it.
- `items.py` contains helper functions for reading translated items, tokenizing, and normalizing text, which are shared by the source layer.
- `document_ops.py` contains primitive PDF document operations shared by the source layer.
- `redaction.py` provides an interface for the source layer to implement cleanup redaction policies; external sub-modules should not directly import `cleanup.redaction`.
- `text_redaction.py` contains primitive functions for removing text layers, shared by the source layer.
- `vector_profile.py` contains primitive functions for calculating page vector drawing statistics, shared by the source layer.
- `vector_text.py` contains primitive functions for detecting vector text; the specific removal and background patching are determined by the cleanup/background execution layers.
- Sub-modules should not mutually import each other to share basic geometry; if sharing is required, move the functionality to `rects.py` first.
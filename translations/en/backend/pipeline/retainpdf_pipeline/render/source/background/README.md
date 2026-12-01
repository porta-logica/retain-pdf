> English translation of [backend/pipeline/retainpdf_pipeline/render/source/background/README.md](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/source/background/README.md). The Chinese original is authoritative.

# rendering/source/background

## Responsibilities

This module handles background processing. It is responsible for detecting large background images, extracting images, reconstructing local backgrounds, and overlaying background pages.

## Public Interfaces

- `detect.py`
- `extract.py`
- `fill.py`
- `patch.py`
- `config.py`
- `sampling.py`
- `stage.py`
- `redaction_items.py`

## Things to Avoid

- Do not determine the layout of translated text.
- Do not implement text layer deletion strategies.
- Do not call Typst compilation.
- Do not replace the `analysis/profile/` module for global page classification.
- Do not borrow background reconstruction parameters or sampling helpers from `source.cleanup`; parameters for background image paths should be placed within this directory.
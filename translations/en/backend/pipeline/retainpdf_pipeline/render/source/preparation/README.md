> English translation of [backend/pipeline/retainpdf_pipeline/render/source/preparation/README.md](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/source/preparation/README.md). The Chinese original is authoritative.

# rendering/source/preparation

## Responsibilities

This module provides a pre-processing layer for PDFs before rendering. Currently, it only includes general PDF pre-processing capabilities, such as hiding text layers, redacting formulas, and cleaning up XObjects.

The bounding box (bbox) text stripping functionality has been moved to `render.source_cleanup`. Do not add any more bbox stripping planning, hit detection, or content stream rewriting logic in this directory.

## Public Interfaces

- `hidden_text_strip.py`
- `xobject_sanitize.py`

## Boundaries with `source_cleanup`

- `source_cleanup/planning` is responsible for generating deletion candidates and protected areas from translated items.
- `source_cleanup/pdf` is responsible for deleting content streams and recursively processing Form XObjects using pikepdf.
- `source_cleanup/executor.py` is the entry point for the rendering process to call the source cleanup module.
- If this directory needs to use bbox stripping, it should only be done through the public entry point of the `source_cleanup` package, and not by directly importing its internal `planning/pdf` modules.

## What Should Not Be Done

- Do not perform final redaction.
- Do not generate Typst code.
- Do not modify the translation payload.
- Do not add new bbox text stripping rules; rules should be added to the `render.policy` or the corresponding layer in `render.source_cleanup` first.
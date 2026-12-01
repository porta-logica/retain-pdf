> English translation of [backend/pipeline/retainpdf_pipeline/render/workflow/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/render/workflow/README.md). The Chinese original is authoritative.

# Rendering/Workflow

## Responsibilities

This layer is responsible for orchestrating the rendering process. It handles organizing rendering tasks, selecting rendering modes, preparing the context, and scheduling specific modules.

## External Interfaces

- `executor.py`
- `modes.py`
- `context.py`

## What should not be done

- Implement specific redaction algorithms.
- Implement details of Typst source code templates.
- Implement bbox font adaptation algorithms.
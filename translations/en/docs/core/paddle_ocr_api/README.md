> English translation of [docs/core/paddle_ocr_api/README.md](../../../../../docs/core/paddle_ocr_api/README.md). The Chinese original is authoritative.

# Paddle OCR Integration Documentation

This document provides instructions for integrating with Paddle OCR, specifically for RetainPDF. It is not the official Paddle documentation.
If you need to modify how "the original Paddle JSON is converted into `document.v1`," please refer to this document first.

This documentation focuses on a single task:

- Consistently and reliably converting the raw output from Paddle OCR into a standardized `normalized_document_v1` format.

This document should not be used as a translation rule document, nor should rendering strategies be included.

## Integration Boundaries

Developers integrating with Paddle OCR are responsible for:

1. Understanding the Paddle API and JSON structure.
2. Implementing the provider discovery and adapter.
3. Mapping Paddle-specific fields to the `document.v1` format.
4. Providing test fixtures, regression tests, and documentation.

Specifically excluded from these responsibilities are:

1. Modifying the translation layer (`backend/translation/retainpdf_translation/*`) or its worker shell (`backend/pipeline/retainpdf_pipeline/translate/*`).
2. Modifying the rendering layer (`backend/pipeline/retainpdf_pipeline/render/*`).
3. Implementing Paddle-specific logic within the runtime pipeline (`backend/pipeline/retainpdf_pipeline/runtime/pipeline/*`).
4. Allowing downstream systems to directly read the raw Paddle JSON.

## Current Code Entry Points

- Provider registration entry point:
  `backend/pipeline/retainpdf_pipeline/ocr/document_schema/adapters.py`
- Provider constants:
  `backend/pipeline/retainpdf_pipeline/ocr/document_schema/providers.py`
- Paddle adapter entry point:
  `backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/paddle/adapter.py`
- Paddle page reader:
  `backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/paddle/page_reader.py`
- Paddle block reader:
  `backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/paddle/block_reader.py`
- General contract documentation:
  `backend/pipeline/retainpdf_pipeline/ocr/document_schema/README.md`

## Reading Order

1. [00_overview.md](./00_overview.md)
2. [01_response_shape.md](./01_response_shape.md)
3. [02_field_mapping.md](./02_field_mapping.md)
4. [03_semantics_rules.md](./03_semantics_rules.md)
5. [04_continuation_hint.md](./04_continuation_hint.md)
6. [05_adapter_checklist.md](./05_adapter_checklist.md)
7. [06_job_artifact_boundary.md](./06_job_artifact_boundary.md)
8. [official/README.md](./official/README.md)

## Integration Principles

1. Paddle-specific fields should only reside in the adapter layer and the tracing layer.
2. The main downstream pipeline should only consume the `document.v1.json` file.
3. If Paddle has already identified continuous paragraph groups, include the `continuation_hint`, and avoid directly exposing Paddle-specific fields like `group_id` to the translation layer.
4. Ensure the schema is correct before implementing semantic enhancements; avoid adding rules prematurely.
5. The flow `provider raw -> normalized_document -> artifact export -> download API` represents four distinct layers, and should not be mixed.
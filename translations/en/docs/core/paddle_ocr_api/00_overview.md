> English translation of [docs/core/paddle_ocr_api/00_overview.md](../../../../../docs/core/paddle_ocr_api/00_overview.md). The Chinese original is authoritative.

# 00 Overview

## Goals

The goal of the Paddle OCR integration layer is to:

- Input: Raw JSON data from Paddle OCR.
- Output: A `normalized_document_v1` object that conforms to the current main contract.

In other words:

`Paddle raw payload -> provider adapter -> document.v1 -> translation/rendering`

## Current Recognition Criteria

The current code identifies payloads as coming from Paddle if they:

- Have a top-level structure that is a `dict`.
- Contain a `layoutParsingResults` key.
- Contain a `dataInfo` key.

Code Location:

- `backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/paddle/adapter.py`
- `backend/pipeline/retainpdf_pipeline/ocr/document_schema/adapters.py`

## Current Directory Structure and Responsibilities

The `provider_adapters/paddle/` directory is currently divided into the following modules based on responsibility:

- `adapter.py`:
  The main entry point for the Paddle provider.
- `payload_reader.py`:
  Reads the top-level payload and constructs page specifications.
- `page_reader.py`:
  Constructs page context and page specifications.
- `block_reader.py`:
  Constructs block context and block specifications.
- `block_labels.py`:
  Maps `block_label` values to their corresponding types, subtypes, and tags.
- `trace.py`:
  Constructs `metadata/source/derived` information.
- `continuation.py`:
  Maps Paddle's grouping information to `continuation_hint`.
- `page_trace.py`:
  Performs page-level tracing and layout detection matching.
- `rich_content.py` and related files:
  Aggregates rich content tracing information.

## Scope of Responsibilities for Adapters

Individuals responsible for adapting Paddle only need to focus on the following layers:

1. Interpretation of raw fields from Paddle.
2. Rules for mapping fields.
3. Semantic mapping of `block_label`.
4. Mapping of `continuation_hint`.
5. Creating and maintaining test fixtures and regression tests.

The following tasks should *not* be included in this scope:

1. Translating prompts.
2. Layout and formatting.
3. Writing data back to PDF files.
4. Frontend display logic.

## Delivery Standards

The following must be met:

1. The `adapt_path_to_document_v1()` function must be able to convert raw JSON data from Paddle into a `document.v1` object.
2. The `validate_document_payload()` function must pass.
3. The `extract_text_items()` function must pass basic smoke tests.
4. Test fixtures must be registered in the regression test suite.
5. Documentation must be updated.
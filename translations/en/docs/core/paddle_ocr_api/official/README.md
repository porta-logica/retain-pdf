> English translation of [docs/core/paddle_ocr_api/official/README.md](../../../../../../docs/core/paddle_ocr_api/official/README.md). The Chinese original is authoritative.

# PaddleOCR Official Documentation Archive

This section contains links to the official PaddleOCR documentation most relevant to this repository. All resources are organized within the `docs/` directory for easy access, rather than being scattered throughout the source code.

## Official Sources

- PaddleOCR-VL Official User Guide:
  <https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/pipeline_usage/PaddleOCR-VL.md>
- PaddleOCR-VL Official Online Documentation:
  <https://www.paddleocr.ai/latest/version3.x/pipeline_usage/PaddleOCR-VL.html>

## Key Focus Areas for This Repository

The most important aspects of this project are not the complete deployment tutorials, but rather the following official facts:

1. `layoutParsingResults[*].markdown.text` is the official Markdown content returned.
2. `layoutParsingResults[*].markdown.images` maps images referenced within the Markdown.
3. Multi-page PDFs can be restructured across pages using `restructurePages`.
4. `showFormulaNumber` and `prettifyMarkdown` directly affect the format of the Markdown output.

## Repository Organization

- Service-oriented interfaces and asynchronous call excerpts:
  [async_parse_official_excerpt.md](./async_parse_official_excerpt.md)

## Usage Guidelines

1. This repository stores internal links to the official documentation and organized excerpts.
2. Implementations should adhere to the official field semantics, not historical compatibility logic.
3. If the official documentation is updated, modify this repository first, then the provider code and internal documentation.
> English translation of [docs/adr/0001-use-document-v1-as-ir.md](../../../../../docs/adr/0001-use-document-v1-as-ir.md). The Chinese original is authoritative.

# 0001 Using `document.v1` as an intermediate representation for OCR to downstream processes

## Background

RetainPDF supports PaddleOCR, MinerU, and potentially other OCR providers in the future. Each provider has different raw JSON fields, file structures, and semantic tags. If translation and rendering directly read the raw payload from each provider, every new provider would introduce its private fields into the entire pipeline.

## Decision

After the OCR stage, a unified output of `ocr/normalized/document.v1.json` will be generated.

The translation and rendering pipeline should only consume the stable fields of `document.v1` and should not directly consume the raw JSON from the provider.

The raw files from the provider should only be retained in the provider, adapter, debugging, and tracing layers.

## Consequences

- New OCR providers must first create an adapter to convert the raw payload into `document.v1`.
- Translation and rendering should not read raw fields for the sake of a specific provider.
- If the expressive power of `document.v1` is insufficient, the schema should be upgraded instead of allowing downstream processes to bypass it.

## Alternative Solutions

- Allow translation and rendering to directly support the raw JSON of each provider. This solution is fast in the short term, but it will permanently pollute the main pipeline with provider-specific fields.
- Maintain a separate, complete pipeline for each provider. This solution would result in duplicated implementation of translation, rendering, and diagnostic capabilities.
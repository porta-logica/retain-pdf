> English translation of [docs/core/paddle_ocr_api/03_semantics_rules.md](../../../../../docs/core/paddle_ocr_api/03_semantics_rules.md). The Chinese original is authoritative.

# 03 Semantic Rules

## General Principles

When adapting to Paddle, first determine which category a field belongs to:

1. Stable Structure
2. Stable Semantics
3. Raw trace for debugging only

## What Goes into the Core Structure Layer

Only content that is likely to be stable across providers should be included in the core structure layer:

- `type`
- `sub_type`
- `bbox`
- `text`
- `lines`
- `segments`
- `tags`
- `derived`
- `continuation_hint`

## What Goes into `tags`

The `tags` field is suitable for lightweight, composable, and potentially useful structural hints for downstream applications.

Current examples used in Paddle:

- `title`
- `abstract`
- `heading`
- `caption`
- `image_caption`
- `table_caption`
- `reference_zone`
- `skip_translation`
- `image`
- `table`
- `formula`

## What Goes into `derived`

The `derived` field is suitable for storing more robust semantic conclusions, along with an indication of who provided the conclusion.

Current format:

```json
{
  "role": "title",
  "by": "provider_rule",
  "confidence": 0.98
}
```

Examples suitable for `derived`:

- title
- abstract
- reference_entry
- formula_number
- header/footer
- caption/footnote - roles explicitly identified by the provider.

## What Stays in `metadata/source`

Paddle's private fields should initially remain in the trace layer:

- `raw_group_id`
- `raw_global_group_id`
- `raw_global_block_id`
- `raw_block_order`
- `raw_polygon`
- `layout_det_*`
- `model_settings`
- `markdown.images`

Only consider moving these fields to a higher level if multiple providers consistently produce them and downstream applications actually require them.

## Current Trace Layer Structure

The recommended trace layer structure for Paddle is:

1. Core Structure Layer
2. General Trace Layer
3. Provider Raw Trace Layer

Where:

- `content_format / asset_* / markdown_match_*` are more aligned with the "General Trace Layer".
- `layout_det_* / model_settings / raw group id` are more aligned with the "Provider Raw Trace Layer".

## Requirements for Rule Changes

If changes are made to `block_label -> type/sub_type/tags/derived`, the following must be updated simultaneously:

1. This documentation
2. Relevant fixtures
3. Regression checks
4. If necessary, the translation extractor smoke test.
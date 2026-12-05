> English translation of [docs/api/05-渲染/02-source-cleanup策略.md](../../../../../docs/api/05-渲染/02-source-cleanup策略.md). The Chinese original is authoritative.

# Source Cleanup Strategy

The `render.source_cleanup_strategy` setting controls how the original text within the source PDF is handled before rendering.

## Available Options

- `pikepdf_text_strip`
- `typst_fill`
- `bbox_text_strip`
- `legacy`
- `redact_restore_formulas`

## Current Semantics

- `pikepdf_text_strip`: The default strategy. It first removes the text from the content stream using `pikepdf` and then uses Typst's background blocks to visually cover the original text.
- `typst_fill`: This option does not physically delete the text, but instead uses Typst's background blocks to cover the original text.
- `bbox_text_strip`, `legacy`, `redact_restore_formulas`: These are aliases for compatibility, and their behavior is currently the same as `pikepdf_text_strip`.

## Frontend Rules

- The default setting uses the backend's default value, so ordinary users do not need to understand the details of the strategy.
- The `typst_fill` option can be exposed in the debugging or advanced settings for handling PDFs where the default deletion strategy is not suitable.
- Do not present the compatibility aliases as new UI options.
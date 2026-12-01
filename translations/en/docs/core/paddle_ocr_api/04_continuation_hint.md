> English translation of [docs/core/paddle_ocr_api/04_continuation_hint.md](../../../../../docs/core/paddle_ocr_api/04_continuation_hint.md). The Chinese original is authoritative.

# 04 Continuation Hint

## Goal

If Paddle already knows which blocks belong to the same segment, the adapter should map this information to a unified contract:

- `continuation_hint`

The translation layer should not directly read Paddle's `group_id`, `global_group_id`, or `block_order`.

## Current Fields

The current structure of `continuation_hint` is:

```json
{
  "source": "provider",
  "group_id": "provider-paddle-global-xxx",
  "role": "head",
  "scope": "cross_page",
  "reading_order": 0,
  "confidence": 0.98
}
```

Field Descriptions:

- `source`:
  Currently fixed to "provider" when written by the provider.
- `group_id`:
  A stable ID for a group of blocks.
- `role`:
  `single/head/middle/tail`
- `scope`:
  `intra_page` or `cross_page`
- `reading_order`:
  Order within the group.
- `confidence`:
  The provider's confidence in this group.

## Current Paddle Mapping Rules

The current code is located in:

- `backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/paddle/continuation.py`

Current Rules:

1. Prioritize using `raw_global_group_id`.
2. If a global group ID is not available, fall back to `page_index + raw_group_id`.
3. If a multi-block group does not have a reliable `raw_block_order`, do not generate a continuation hint.
4. Groups within the same page are marked as `intra_page`.
5. Groups spanning multiple pages are marked as `cross_page`.

## Downstream Consumption Agreement

The translation layer currently uses a "provider-first" approach:

1. `intra_page` hints are consumed directly and prioritized.
2. `cross_page` hints are consumed only when certain safety conditions are met.
3. If the safety conditions are not met, the hint is retained but does not directly trigger concatenation.

In other words:

- The adapter is responsible for "accurately expressing what the provider knows."
- The translation layer is responsible for "deciding when it is safe to trust the provider."

## Important Considerations for Implementers

1. `group_id` only needs to be stable within the group, not necessarily across different versions.
2. `reading_order` must be unique and monotonically increasing within the group.
3. If group information is unstable in a particular version of Paddle, it is better not to write a `continuation_hint` than to write an incorrect one.
4. Do not fabricate cross-page continuity relationships simply to pass a specific test case.
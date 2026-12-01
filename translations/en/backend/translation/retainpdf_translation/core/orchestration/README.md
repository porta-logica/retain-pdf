> English translation of [backend/translation/retainpdf_translation/core/orchestration/README.md](../../../../../../../backend/translation/retainpdf_translation/core/orchestration/README.md). The Chinese original is authoritative.

# Orchestration Explanation

The `retainpdf_translation/core/orchestration` module is responsible for adding "orchestration metadata" to the OCR payload.

It does not directly perform translation or rendering; its role is to organize the raw OCR blocks into an intermediate state that is more suitable for translation and layout.

## Key Files

- `zones.py`:
  Performs page layout analysis, identifying single-column/double-column layouts and layout regions.
- `units.py`:
  Generates and organizes standard fields such as `translation_unit_id` and `skip_reason`.
  The first step involves separating "mixed groups" that contain both translated and untranslated blocks (using `keep_translated_blocks_out_of_mixed_groups`, used for continuation processing, see `services/continuation/README.md`).  Units that were translated together in the previous round are kept together, and only the untranslated blocks are moved out.  Blocks that cannot be rejoined to their original units will have only their corresponding translated segments retained.
Cross-page continuation review has been moved to `services/continuation/orchestrator.py`. This layer only handles pure layout and metadata organization.

## Position in the Overall Process

`OCR payload -> orchestration -> translation policy / continuation / translation unit -> translation`
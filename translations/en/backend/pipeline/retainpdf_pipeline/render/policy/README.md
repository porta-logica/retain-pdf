> English translation of [backend/pipeline/retainpdf_pipeline/render/policy/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/render/policy/README.md). The Chinese original is authoritative.

# Rendering Policy Layer

This package centralizes page/item rendering decisions that need to be shared by
source cleanup, bounding box text stripping, layout, and Typst output generation.

The policy code should determine what actions should be taken:

- `cleanup_mode`: whether the original PDF text can be deleted, visually obscured, or skipped.
- `overlay_fill`: whether Typst text blocks require an explicit background fill.
- `formula_protection_role`: the reason why an item is protected around display formulas.

The execution code should only utilize these decisions:

- `source_cleanup/planning` creates stripping and protection regions based on the policy decisions. Currently, the pikepdf implementation protects the bounding box of `formula` and `display_formula` elements instead of skipping an entire page simply because it contains a formula.
- `source/background/stage.py` selects the redaction strategy based on the page policy.
- `source/background/redaction_items.py` only creates redaction items from layout blocks; the logic for splitting formula guards is located in `policy/formula_guard.py`.
- `output/typst/emitter.py` writes block fills only based on fields propagated by the policy.

When adding a new rule, it is preferable to add it here and define compatibility fields using `apply_render_page_policy_fields()` rather than introducing another stage-specific flag.
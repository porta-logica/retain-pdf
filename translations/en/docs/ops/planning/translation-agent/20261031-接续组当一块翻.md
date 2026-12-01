> English translation of [docs/ops/planning/translation-agent/20261031-接续组当一块翻.md](../../../../../../docs/ops/planning/translation-agent/20261031-接续组当一块翻.md). The Chinese original is authoritative.

# Connecting Segments as a Single Unit

2026-10-31. User: "We also need to consider how to make the cross-column and cross-page transitions more elegant." After reviewing the proposal: "Okay, let's proceed with this approach."

## Previous Issues

Previously, a continuous segment of text (a connecting group) that spanned columns or pages was divided into three parts: OCR and rule-based identification of the segment, the entire segment was translated by the model, and the program split the segment back into pieces based on the original text's proportions at punctuation marks.

The problem was that after being split, each piece was treated as an independent unit:

- **Piece-by-piece validation:** The Chinese word order could shift content across the split points, resulting in a piece being "too short" or a footnote marker being "lost." To address this, a series of patches were added: a "too short" segment within a group was downgraded to a `group_share` warning, a marker that was moved within a group was flagged as a `mark_moved` warning, a segment with a disproportionate ratio was marked as `group_share`, and overlapping segments were flagged as `group_overlap` (excluding overlaps that existed in the original text). A significant portion of the cross-page issue fixes involved these patches.
- **Piece-by-piece rollback:** If a piece was incorrectly identified, only that piece was rolled back to the original text, resulting in a situation where the first half of a sentence was in Chinese and the second half was in English.
- There was a set of code in the rendering stage (located in `render/layout/payload/prepare.py` and `continuation_split.py`) that split entire segments based on frame capacity, but it was skipped when each piece already had a translation. Both translation processes generated translations for each piece, so this code was never used; the reader also displays translations piece by piece.

## Implementation

- A new module `units.py`: `merge_groups` combines the connecting segments on a page into a single unit (using the group number as the ID, concatenating the original text into a single segment, placing the unit within the first piece, and storing the original pieces in the `members` list). If a group contains only one piece to be translated, it is treated as a regular piece. `split_units` splits the combined unit back into individual pieces based on the original text's proportions (using `breaks.split_by_ratio` to avoid splitting formulas or markers). The problem, status, and history information for each piece are copied from the entire segment, and `meta.unit_id` stores the group number. When an entire group is rolled back, all pieces are rolled back.
- `TranslationAgent.translate_units` translates the combined page: the combined unit is treated as a regular piece, and the validation, re-translation, rescue, and rollback processes are performed on the entire segment. If a piece (including the combined unit) is deemed unqualified, it triggers a single request for re-translation. `translate_page` continues to operate externally (combine -> translate -> split), using `DocumentRun` to split the units. **Proofreading is performed before the split**, so the proofreader sees the entire segment.
- The editor's event reporting remains the same, reporting the IDs of the original pieces and calculating the number of pieces (the `blocks` in `translate_call` and `retry` are expanded into individual pieces, and each piece in a group that is rolled back has a `fallback` entry). No changes are required on the front end.
- The following were removed: `check_group` (`group_overlap`, `group_share`), `_apply_group_checks`, `_forgive_moved_marks` (`mark_moved`, downgrading "too short" to a warning), separate re-translation by group, and the splitting logic in `expand_translations` (replaced with `clean_translations`, which only removes whitespace and the `[[BREAK]]` marker).
- Only the following fields were added to the format: `BlockInput.members` (filled in by the agent internally) and `BlockResult.meta.unit_id`. The request for the combined unit contains the same information as before (`members`, the concatenated `text`).
- `CHECKS_VERSION` was updated to 5; the prompt remains unchanged.

## Not Implemented

- The rendering code for splitting based on frame capacity was not enabled. The ratio of capacities between two frames is essentially the same as the ratio of the original text length. Enabling this would cause PDF and reader splitting to differ. The splitting method will need to be changed in the future, and only `split_units` needs to be modified.
- Highlighting the second half of a group when the mouse hovers over it in the reader—this is a front-end issue and can be addressed separately.

## Verification

Testing was performed on the agent package, the test system, and the formal process. A real-world answer from page 12 of a paid test was processed offline: `p012-b012` was split into "relative to the parameter values shown in Table V..., which may further improve search efficiency." `p013-b003` started with "However...", and both splits occurred at the end of the sentence, preserving the integrity of the formula.
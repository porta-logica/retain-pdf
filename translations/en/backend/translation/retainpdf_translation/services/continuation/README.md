> English translation of [backend/translation/retainpdf_translation/services/continuation/README.md](../../../../../../../backend/translation/retainpdf_translation/services/continuation/README.md). The Chinese original is authoritative.

# Continuation Subpackage Description

This subpackage contains the logic specifically related to paragraph continuity, which determines which OCR blocks should be joined into a single translation unit.

## Responsibilities

- `rules.py`: Contains rules for determining text start and end characteristics, bounding box (bbox) geometric relationships, and scoring for joining/breaking.
- `state.py`:  Handles provider hints, writes rule results to the payload, manages continuation groups, and marks candidate blocks.
- `pairs.py`:  Exports candidate pairs and writes approved joins back to the payload.
- `review.py`:  Sends candidate pairs to a model for review.

## Current Strategy

The current continuation strategy prioritizes provider hints, but doesn't rely solely on them:

- If the payload already contains `ocr_continuation_*` fields and these fields indicate an "intra-page" provider hint (meaning the blocks are on the same page), `state.py` will prioritize creating a group directly.
- If the hint indicates a "cross-page" connection, the logic will only consume the hint under specific conditions: "adjacent pages," "unique reading order," "layout zone matches page beginning/end reading boundaries," and "sufficient text length."
- Blocks that match these conditions are marked as `provider_joined` and will not be processed again by subsequent rules.
- For blocks where no provider hint is available, the local rules are still used to attempt to join them.
- `cross_page` provider hints that don't meet the required conditions will remain in the payload but will not directly trigger the joining process.
- The rule engine will not be interrupted by missing pages (indicated by non-consecutive `page_idx` values in the payload). The `pair_join_score` still only allows direct joining of adjacent `page_idx` values.
- For double-column layouts, the "right-to-left" direction is prioritized based on the `layout_zone`. Narrow column gaps (less than 8pt) are also considered when determining bbox relationships.
- Sections that resemble chapter headings (e.g., "2.2.1 Title") will be hard-broken to prevent them from being joined with incomplete sentences in a new section.
- Only main body text is considered for cross-page connections: the previous block must be the last block of the previous page's main body, and the subsequent block must be the first block of the next page's main body.  The beginning and end of the document only consider main body blocks that can be joined (`state._body_boundary_roles`). Page headers that are captions or images are still considered part of the page's beginning.  If the partitioning order is incomplete, the `layout_boundary_role` is still used.
- If the rules indicate that two blocks should be joined, but the cross-page boundaries are incorrect, these blocks will be marked as candidates and sent to the model for review, rather than being silently broken apart.
- When a pair is approved by the model for joining, the entire group containing the original blocks is merged together (joined in reading order using `pairs.apply_candidate_pair_joins`). This prevents overwriting existing content.
- The model's decisions (whether to join or not join) are written to the `continuation-review-memo.json` file in the translation directory (`workflow/phases/continuation_memo.py`).
- During retries, the runner copies this file along with the `domain-context.json` file into the new task. The decisions made by the model are reused directly, and only newly identified pairs are sent to the model for review. For each pair, a summary of the two original text blocks is recorded. If the original text changes (e.g., due to OCR reprocessing), the decision is re-evaluated. If the model's response cannot be parsed, the decision is not recorded, and the pair will be re-evaluated in the next iteration.
- During restarts (retries or resuming from a breakpoint), the grouping process is re-executed from the beginning, which may result in different groupings compared to the previous iteration. If the previous iteration failed to parse a particular set of blocks, this iteration will attempt to join them, and if the rules have changed, the input may be different.
- Translated blocks are not joined with untranslated blocks:  `core/orchestration/units.py`'s `keep_translated_blocks_out_of_mixed_groups` ensures this.
- In the `finalize_payload_orchestration_metadata` step, any translated blocks within a mixed group are moved out (`continuation_decision=kept_translated`), and the untranslated blocks are grouped together. If untranslated blocks are not grouped, the entire group is added to the to-do list.  The breakpoint guard will report "completed items regressed to pending," and the entire document will fail. The decision to join or not join has already been recorded in the memo. Each retry will fail at the same point (e.g., a book with over 1000 pages on a desktop environment). Groups that contain all translated blocks or all untranslated blocks are not moved.
  - If a group was translated together in the previous iteration (meaning the translation records the same entire group on the members), the group is not split. The members retain the record of the same group translation, and those blocks remain in the same group. Only the untranslated blocks are moved out.
  - In the past, blocks were moved out individually, and if a member's translated content was empty (meaning the entire section was placed in another member during the previous segmentation), moving it out would cause the entire group translation to be rendered back (see rule #8).
  - When blocks that cannot be moved back to the original unit are moved out, the unit's translation is replaced with the translation of its own section. If its own section is empty, it is still considered to be translated (meaning the content is in another member's section).  Changing it to a to-do item will cause the guard to report a regression.
  - Members that are not to be translated (`should_translate=False`) are not allowed to form a group with two blocks. When writing back, the segmentation is only performed based on members that are to be translated (`core/payload/parts/apply.py`'s `apply_group_translated_entry`).  A section that was previously assigned to a non-translatable member is discarded, resulting in a missing segment of the translation (see rule #7).

The purpose of this approach is clear:

- Existing OCR models that can already handle intra-page joining do not need to be re-evaluated by local rules.
- Models that cannot yet perform cross-page joining can continue to leverage existing rules.
- In the future, if a new model that can reliably provide cross-page continuity becomes available, only the hint consumption strategy needs to be extended, rather than injecting provider-specific structures into the main translation pipeline.

## Public Interface

```python
from translate.services.continuation import annotate_continuation_context
from translate.services.continuation import candidate_continuation_pairs
```
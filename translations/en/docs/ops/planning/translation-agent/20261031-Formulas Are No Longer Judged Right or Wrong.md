> English translation of [docs/ops/planning/translation-agent/20261031-公式不再判对错.md](../../../../../../docs/ops/planning/translation-agent/20261031-公式不再判对错.md). The Chinese original is authoritative.

# Formula Checks No Longer Determine Correctness

2026-10-31. After the user retried the translation of the paper, they pointed out that the section spanning pages 12 and 13 ( `p012-b012`, `p013-b003`) was still not translated, and asked if there was a missing agent for pre-segmentation and detection of cross-page breaks.

## Findings

- **The cross-page segmentation was correct this time.** The entire segment was translated, and the program split it into two parts based on the proportions of the original text: the part from the previous page ended at "relative to the parameter values given in Table V... which may further improve search efficiency," and the part from the next page started with "However..." and ended at the end of the sentence, matching the original text.
- **The two parts were returned to the original text because of the formula checks.** The parameters in the original text were written as `$n_{\mathrm{L}}^{\mathrm{max}}$` and `$ \delta F_{\mathrm{D}} $`, but the model wrote them as plain text `n_L^max` and `δF_D` (and it was the same error the second time).
  `formula_changed` was incorrectly flagged, leading to a re-translation, which still resulted in the same error, and both parts were returned to the original text. It seems like a cross-page error, but it's actually due to the overly strict formula checks.
- The other two parts on the same page (`p012-b005` and `p012-b010`) were also returned for similar reasons: one part incorrectly wrote `$\Delta x^{ran}$` as `Δx^ran`, and the other part moved the number `0.001` into the formula.
  Out of the 147 sections in the entire text, 6 were returned to the original text, 4 of which were due to this formula issue (the other 2 were author names, which were preserved as is, resulting in the same outcome).

Therefore, there is no missing agent for detecting cross-page breaks: the segments are identified by OCR and the program, the model translates the entire segment, and the segmentation is handled by the program. This system worked correctly this time.

## User Feedback

"The formula checks are not good; they are too strict and unnecessary for judging formulas."

## Proposed Changes

- `checks.check_block` will no longer compare the formulas in the translated text with the original text one by one. Remove `formula_changed` (incorrectly flagged) and `formula_merged` (warning). Even if the formulas are written in plain text, changed, added, or removed, they will not trigger a re-translation or a return to the original text.
- Only keep `formula_unbalanced`: unmatched `$` symbols are still considered an error because they can cause formatting issues if the entire segment is treated as a formula.
- For sections where the model has slightly modified the formulas (similarity ≥ 0.85), the program will still revert to the original formula format (`restore_formulas`), and the `formula_restored` flag will be changed from a warning to an informational message, so the section will no longer display a warning.
- Remove the `MOVABLE` list for sections that have "moved breakpoints" to exclude formulas; remove `formula_changed` from the `BLOCK_CHECK_CODES` code used for review and recalculation.
- Do not change the prompt (which still requires preserving the original formulas), and continue to use the existing caching mechanism. Upgrade `CHECKS_VERSION` to 4, and the formal process will no longer use the old progress.

## Trade-offs

Sections where formulas are written in plain text will display text like `n_L^max` in the reader, instead of properly formatted formulas. This is better than the entire section being returned to the original text, and in the future, this plain text can be converted back to the original formulas within the program (without relying on the model).

## Verification

The first translation of the 4 sections that were returned to the original text in this task (`translation-agent-checks-3`) was re-evaluated using the new rules: none of them were incorrect. The first translation of `p012-b012` and `p013-b003` will now be accepted directly, without re-translation.
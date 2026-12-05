> English translation of [docs/ops/planning/translation-agent/20261031-接续组跨独立公式.md](../../../../../../docs/ops/planning/translation-agent/20261031-接续组跨独立公式.md). The Chinese original is authoritative.

# Handling Standalone Formulas Within Segments: Placing Formulas Within Segments, Splitting at the Formula

2026-10-31: During analysis of recent "legacy" translation tasks, it was found that users are willing to implement this approach. Both engines will be modified (the connection group will be split, with a copy of each side).

## Issue

In the three "legacy" tasks (Jensen, Chapter 12, page 41; Geometry optimization, page 20; Quantum chemistry-14, page 34; claude-haiku-5-5), the original text was not returned, tags were missing, and dollar sign (`$`) blocks were not paired. The problem is concentrated within the connection group:

| Task | Block | Issue |
|---|---|---|
| Quantum chemistry-14 | p003-b022 / p004-b004 | The original text "whose $x$ component is [standalone formula] with similar expressions" was misinterpreted. The model failed to recognize the formula and inserted `$ \mu_x = \sum_i q_i x_i $` into the main text (original: `\mu_{x,cl}=\sum Q_i x_i`), causing the same formula to appear twice on the page. |
| Quantum chemistry-14 | p002-b013 / p003-b002 | The phrase "where φ is the spatial factor" following the formula was incorrectly moved to the part containing the formula, resulting in a reversed order. |
| Quantum chemistry-14 | p029-b019 / p030-b004 | The model treated the inline formula in the second sentence as a multi-line formula using `$$`, splitting the block at the `$$\n\` location, which resulted in rendering errors on both sides. |
| Jensen, Chapter 12 | p035-b008 / p036-b002 | The sequence `。$^{55}$` was split and placed at the beginning of the next page. |

Of the 17 connection groups in Quantum chemistry-14, 10 have standalone formulas between the two blocks. Of the 22 connection groups in Geometry optimization, 2 have standalone formulas.

## Cause

* The segmentation process only joins the two text blocks with spaces, without including the standalone formula block in between.
* The legacy segmentation's regular expression for recognizing formulas does not handle multi-line formulas (`$$…$$`).
* The legacy segmentation does not recognize trailing punctuation marks; the agent-side code was modified on 2026-10-31 ( `breaks.TRAILING_MARKS_RE`), but the legacy code was not updated.

## Solution

* For standalone formulas that are positioned between the two text blocks (in reading order), the original text should be written as `$$ … $$` on a single line, placed between the two blocks ( `core/payload/parts/formula_gaps.py`). In the legacy system, this is calculated in `pending_translation_items` and recorded in the member's `translation_unit_formula_before`; in the agent system, it is filled in as `BlockInput.formula_before` by the `agent_flow`. This should only be applied when the formula is written directly ( `direct_typst`); placeholder formulas are represented as `<f1-abc/>`.
* A hint (`DISPLAY_FORMULA_IN_TEXT_HINT`) is added to the request for this block only when the original text contains `$$` in the legacy system; the request for other blocks remains unchanged, and the cache is still used.
* In the agent system, this is written into the system hint number 5 (`translation-agent-16`).
* When splitting the blocks, first find the formulas in the translated text (based on content; spaces are ignored; `$$` is recognized as `$`); split at the formula location and remove the formula (which is a separate block on the page); remove the punctuation mark at the beginning of the section following the formula; for blocks containing multiple formulas, split them proportionally.
* If a formula cannot be recognized, remove the standalone formula and split the entire segment proportionally.
* In the legacy system: `$$…$$` is treated as a single marker; if a block in the original text does not contain `$$` but the translation contains a standalone formula, it should be converted back to an inline `$…$`; trailing punctuation marks following a superscript should be attached to the preceding sentence.
* In the agent system: `$$…$$` is treated as a single formula in both the check and split processes (`translation-agent-checks-7`).

A new placeholder was not created: this would require modifying a protected set of markers (`<[futnvc]N-xxx/>`), and the model would need to see the original formula to understand what "where φ is" refers to.

## Additional Information

In each legacy task, the first 4-9 requests are often followed by a "temperature" error (`` `temperature` is deprecated for this model``), causing them to be retried. While the system remembers this, the initial requests are sent simultaneously. The documentation specifies that Claude models (Opus 5.5 / 5, Fable 5 / 5.1, Opus 4.8 / 4.7, Haiku 5.5) no longer accept the `temperature` parameter ( `model_wire._NO_TEMPERATURE_MODEL_RE`), but other models still receive this error before it is remembered.

## Verification

* Offline: The payload of the three tasks was re-calculated. In Quantum chemistry-14, 10 groups of standalone formulas were correctly identified, as were 2 groups in Geometry optimization, which is consistent with manual calculations.
* Unit tests: New tests were added to `legacy test_group_split_formula_gaps.py`, `agent test_translation_agent.py`, and `test_model_protocol.py`, which does not initially include the `temperature` parameter.
* A paid re-run of Quantum chemistry-14 (legacy, claude-haiku-5-5) was performed. Blocks that did not change used the shared cache. Out of 112 requests, 4 were retried due to a 429 error, and none were retried due to the "temperature" error. All 10 groups of standalone formulas were correctly split at the formula location, no fabricated formulas were generated, the "where" clause remained after the formula block, and the block at p029-b019 / p030-b004 was no longer incorrectly split by `$$`.
* Remaining legacy issues: A few sets of incomplete English sentences were removed (p017-b028 "which was verified", p018-b002 "for the ground state in", p021-b019 "and Eq. (14.93)"). The number of unpaired dollar signs (`$`) decreased from 0 to 0, the number of `$$` appearing in the main text decreased from 2 to 0, and the number of formulas appearing outside the designated block decreased from 1 to 0.
* During the re-run, two model errors unrelated to this change occurred: at the beginning of p003-b022, the English word "where" was left behind (this block is at the beginning of the group, before any formulas); in p014-b022, "which has the same form as Eq. (8.94)." was returned as the original text and treated as a "keep original" instruction (this was translated in the previous version). The legacy system does not re-translate plain English sentences, but the agent system would flag them as "untranslated" and re-translate them.
> English translation of [docs/ops/planning/translation-agent/20261120-规则整理.md](../../../../../../docs/ops/planning/translation-agent/20261120-规则整理.md). The Chinese original is authoritative.

# Rule Refinement

2026-11-20. Phase 3, Step 1 (3a).

## Background

The 7th rule reviewed by Sonnet, along with the structure diagram I created, both highlight that the same rule is repeated in different sections: the translator's notes for each section, the per-page notes, and the proofreading process. The wording differs in each instance, making it easy to overlook changes.

Many examples come from "The Interloper" (so many doors had been slammed → encountering rejection; no access materialized → he remained unyielding; obstructing → hindering). All books used as examples are included. The proofreading note "set is for spacing, points are for font size" comes from a typesetting paper and is also included. The section-by-section translation guidelines do not explicitly state "use the Chinese convention for word variations," nor do they clarify which names should be considered the first occurrence.

The rules "do not include English" and "write the translated name (original) for the first instance" are contradictory. The reviewer's comments on writing style indicate a need to rewrite the name rules and numbering conventions, and the phrasing of the translator's rules is inconsistent.

## Changes Made

- New file `retainpdf_translation_agent/rules.py`: Seven translator rules (free translation and restructuring, meaning without addition or subtraction, idioms, distinguishing between idioms and terminology, nominalization, names, no inclusion of English).
  This section now includes all of these rules in one place. The `SECTION_NARRATIVE_PROMPT` and `NARRATIVE_PROMPT` are derived from here (the per-page notes do not include the rule about names; the first occurrence of names in per-page translations relies on context).
  The proofreading note "do not translate idioms literally; translate technical terms literally and count them as 'number_term'" is also taken from here.
- Examples have been changed to avoid using common phrases found in translated books (the elephant in the room, her refusal to cooperate, replication →复现).
- The polysemy of words (set, points, fitting) from the typesetting paper has been moved to `review.SCIENCE_NOTE`, which is only used for science and technology books.
- The name rules are clarified: only the Chinese name is written for names that have "already appeared"; for names that have not been marked as such, the Chinese translated name (original) is written for the first occurrence in that section; the original name in parentheses is not considered the inclusion of English.
- The reviewer's prompt now includes: only writing style notes specific to this book, and no longer including general rules such as name annotations, footnote markings, quotation marks, no inclusion of English, or translation of idioms.
- Versions: `agent-section-8`, `translation-agent-22`.

## Blind Review (Haiku)

Three examples were provided: one using the old rules and one using the new rules, each for X and Y. The examples are from "The Interloper" pages 12-17 and 46-51 (reusing the original review), and "Handbook of the Clinical Treatment of Infidelity" pages 70-75 (starting the review from scratch). Users rated example 1 and 3 as "X is clearly better," and example 2 as "Y is better."
All three were based on the new rules. The new version of example 2 also had issues (the sentence "Granted, I didn't do that" had the addition "just as I didn't do it," and there were three instances of "numbers may be lost"). Despite this, users still chose the new version after reviewing it.
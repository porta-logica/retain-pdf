> English translation of [docs/ops/planning/translation-agent/20261120-意思闸门.md](../../../../../../docs/ops/planning/translation-agent/20261120-意思闸门.md). The Chinese original is authoritative.

# Meaning Gate

2026-11-20. The second batch, the latter half (the first half focused on cross-sentence memory).

## Origin

After translating by section, the program only checks for tags, numbers, and length, missing things like dropped clauses, extra evaluations, or missed nuances. A full review of each section reveals that the input token count is 1.7 times higher than the section translation. Haiku only catches about a third of the subtle tone errors (as noted in Sonnet's review, points 1 and 13). The original idea was to have the program flag suspicious passages, allowing translators to also indicate "uncertainty," and then have the reviewer only focus on those flagged passages.

## What was done

- `checks.meaning_flags`: Based on the number of instances, the program flags instances of speculation (perhaps, probably, seem, I suspect...), negation (not, never, n't...), and sentences that are longer in the original than in the translation. It also flags missing numbers. `checks.short_outliers`: If the ratio of Chinese characters to English words in a section is below the median for 70% of the sections, the program flags it as potentially missing a sentence.
- Translators can add "@@ uncertain" (with a line indicating "¶ number Reason") to each line, which is parsed by `split_tail`.
- `section.section_flags` combines the three types of flags. `review_page` adds `hints` (review the entire page, with prompts for flagged sections) and `only` (only review sections with flags; if there are no flagged sections, don't send the request). The review prompts include "verify each flag individually."
- By default, when translating by section, the system uses `hints`. Versions `agent-section-7` and `translation-agent-21`.

## Misleading Evaluation (Haiku, the translation from pages 60-100, 40 paragraphs, with 10 intentionally misleading examples)

Five types of errors, two instances of each: removing speculative words, removing negations, changing numbers, removing a sentence, and adding an evaluation not present in the original. Each review method was run three times:

| Review Method | Detected (Total 10) | False Positives | Review Input Tokens |
|---|---|---|---|
| A Full page review (original prompt) | 2, 4, 0 | 0 | Approximately 20,000 |
| A Full page review (with "verify each flag individually") | 4, 3, 4 | 1, 0, 0 | Approximately 20,000 |
| B Only review flagged sections | 2, 2, 2 | 0 | Approximately 5,500 |
| C Full page review + flags as prompts | 4, 3, 3 | 1, 0, 0 | Approximately 20,000 |

- The program only flagged 4 instances (both the first and second versions, based on "presence/absence" and "number of instances," respectively, yielded the same result): In one section, removing a single "not" or phrases like "not only" or "regardless of" increased the count of negation words, which the program couldn't detect. The same applies to speculative words.
- Only reviewing flagged sections resulted in a maximum of 4 detected errors, and the reviewer only corrected half of those. A full-page review caught more errors, and using flags as prompts didn't catch significantly more.
- With Haiku as the reviewer, the upper limit is approximately 10 errors, with 3-4 being caught, and the type of prompt doesn't seem to make a significant difference.

Therefore, by default, the system will perform a full-page review and use flags as prompts (without changing the cost), and the "only review flagged sections" option will be reserved for when a more powerful review model is available.

## Next steps, to be decided by the user

Switch to a more powerful review model: Sonnet 5.5 costs $2 per million input tokens, which is 20 times the cost of Haiku. The review for "The Interloper" involved approximately 275,000 tokens, costing about $5 for a full-page review and approximately $1.50 to only review flagged sections (the translation itself costs about $1 for the entire book). We will first try this with the same set of intentionally misleading examples before making a final decision.
> English translation of [docs/ops/planning/translation-agent/20261118-审校改法重复前后文.md](../../../../../../docs/ops/planning/translation-agent/20261118-审校改法重复前后文.md). The Chinese original is authoritative.

# Review and Revision of Repeated Content in Translation

2026-11-18. User: The translation quality for humanities texts still has issues. See task 20261118103126-246003.

## About This Book and This Translation Run

- A 209-page monograph on sociology/ethnography (the author uses the first person to describe their fieldwork experiences), `engine=agent`, qwen3.8-flash, interface protocol `openai_responses`, thinking `auto`.
- Reached page 67 during the run: 212 out of 249 segments were deemed OK, 31 were flagged for review, and 1 was returned to the original text.
- After a full review, the genre was correctly identified (humanities, transliteration of names), 24 terms were defined, and style guidelines were established (first-person "I," preservation of speculative tone). The main text is accurate and fluent, and all footnote markers `{{fn:N}}` are present.

## The Biggest Problem: Repetition in the Second Half of Sentences

Approximately 6% of the revised segments contained repetition. For example:

> "...which attracted me as a field researcher because of the moral ambiguity it contained. because of the moral ambiguity it contained. But by then..."

Reason: The review task only included the first half of the sentence in the `translation_quote` field, while the `fix` field contained the entire sentence. The system replaced the first half with the entire sentence, leaving the original second half.
The review process (`review.py`'s `_apply` function) only checks if the quoted text is present and if the changes made during revision do not invalidate the original text. It does not check for repetition or overlap with surrounding text.

Proposed Solutions (without changing the prompt or increasing the number of requests):

1. **Remove Overlap:** When revising, if the end of the revised segment overlaps with the text immediately following it by 4 or more characters, remove the overlap. The same applies to overlap with the preceding text. After removing the overlap, ensure that the revised segment ends with a punctuation mark, and the subsequent text also begins with a punctuation mark, and remove one of them (otherwise, it may result in phrases like "I mean...").
2. **Remove Duplicates After Revision:** If a revised segment contains a phrase of 12 or more characters that appears more than once in the translated text (and is incorrectly associated with the original quote), and this is not a genuine repetition, then this segment should not be accepted (`duplicates_context`).

Analysis of Completed Pages (each segment's `history` contains the original translation and the task): 165 replacements were made, 36 instances of repetition were removed, and 14 segments were rejected. The number of segments with repetition and double punctuation marks decreased from 23 to 0. The 14 rejected segments were reviewed, and it was determined that the revisions were incorrectly applied to sections that were not actually related to the original quote, and accepting them would have introduced repetition.

## Changes Made with Convenience

- On the copyright page, the original text `press.princeton.edu` was returned as "not translated," indicating that it should be returned to the original text for review. This is because URLs should include `http` or `www`.
- The rule check was raised to 8. The fingerprint of the table of contents includes this rule, so when retrying this book, the agent's progress will be cleared, and the process will restart. The request cache will be used, and the review replacements will be redone according to the new rules.
- If subsequent pages include the translation from previous pages in the request, and the request body changes, a new request will be made, which will incur additional costs.

## Issues Noted But Not Resolved

- Some phrasing is awkward, such as translating "thick skin" as "thick-skinned" and "the cohesive power inherent in the unique implications of these obstructive forms" as "the cohesive power inherent in the unique implications of these obstructive forms." The review process only accepts segments that are definitively incorrect, regardless of writing quality. To improve the translation, either relax the review criteria (which would increase costs) or use a more powerful model.
- During the full review, the concept of gerunds was defined as a term (hiding → hidden, obstructing → obstructive), but the subtitle "Obstructing's Implications" was translated as "Obstructing," and the term check did not flag this.
- The pre-translation domain identification (`domain-context.json`) only showed a single line of the preview and was misclassified as "literary/narrative theory." The agent does not use this information, and only the terms page displays it.
- The `mode` for the task is still set to `sci`. The agent does not use this setting, and the genre is determined by the full review.
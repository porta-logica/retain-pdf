> English translation of [docs/ops/planning/translation-agent/20261119-人文书审校分两轮.md](../../../../../../docs/ops/planning/translation-agent/20261119-人文书审校分两轮.md). The Chinese original is authoritative.

# Two-Stage Human Review for Literary Texts: Focus on Meaning First, Then Refine Style

2026-11-19.

## Background

A user raised concerns about the quality of agent-based translations and suggested a change to the workflow. The user argued that literary translations require multiple review rounds: an initial draft, comparison with the original text, stylistic refinement for the target audience, and editorial review.  They proposed separating the tasks of "accuracy checking" and "literary polishing" into two distinct stages, which would be more effective than a single instruction like "translate fluently and idiomatically."

Our current process: For humanities, social sciences, and popular literature, the second pass was previously a "one-stop" process (`rewrite.py`), combining accuracy checking and stylistic refinement in a single request. For technical books, the second pass involved only accuracy checking, creating issue lists. The user suggested, "Let's try the first approach and compare the results experimentally."

## Experiment

The experiment used the same 12-17 pages (22 sections) from an ethnographic text. The initial translation was generated only once using `qwen3.8-flash` with a prompt of 18 and without the access term list.  Four different approaches were used for the second pass, allowing us to isolate the effect of the two-stage process. The concatenated segments were then reviewed in a single pass in the formal workflow to simulate the original process. However, the first pass experiment did not concatenate the segments, so the reviewer saw only fragmented portions of the text. This resulted in rejections and re-runs.

| Group | Second Pass Method | Model | Requests | Input / Output Tokens |
|---|---|---|---|---|
| R-qwen | One-stop | qwen | 6 | 13.5k / 3.6k |
| S-qwen | Two-stage | qwen | 12 | 26.8k / 5.5k |
| R-haiku | One-stop | Haiku | 6 | 21.5k / 6.1k |
| S-haiku | Two-stage | Haiku | 12 | 42.6k / 8.6k |

Results:

1. **One-stop approach: Editing focused solely on style.**
   - R-haiku made 15 changes, all related to style, with no changes to the meaning. R-qwen made only 5 changes.
   - In several cases, the initial translation contained meaning errors that were left uncorrected by both one-stop approaches:
     - "Seemed to be about the size of a baseball" (The original text did not use the word "only").
     - "Seemed like a good sign" (The original text was a statement, not a speculation).
     - "In fact, it constituted" (The original text used "might seemingly... yet," implying uncertainty, while the translation made a definitive statement).
     - "Even joked" (The original text used "often," implying frequency, not a progression).
2. **Two-stage approach with Haiku: More effective at catching these types of errors.**
   - The two-stage process generated approximately 6 "meaning" issues in the first round, such as "Seemed like a good sign" being corrected to "Seemed like a promising opportunity," and "Even joked" being corrected to "Often joked together."  One correction changed "They could not cooperate with him" (passive voice) to "They said they could not cooperate with him" (active voice, reflecting the original's indirect reporting).
   - The types of errors caught in the two rounds were not identical, indicating variability in the results.
3. **Two-stage approach with qwen:  More harm than good.**
   - It was able to correct some factual errors: "about the size of a baseball" was corrected, as were the untranslated terms "elusive" and "HBS."
   - However, it often altered fluent sentences to be more literal: "Not even allowed to initiate a conversation about the possibility of collaborating on research" (added unnecessary words and changed the meaning). "It evolved into a more ambiguous state."
   - The second-stage qwen editor was unable to fix these issues.
4. **Three problems with the initial two-stage approach were resolved after re-running the experiment:**
   - Idioms were translated literally: "Knocked on every door, but found no one willing to help" was changed to "Many doors were closed, so..."
   - Names and book titles in parentheses were removed during the first pass, as per the instruction "only write Chinese after the name/title."
   - The English word "elusive" was flagged as a stylistic issue and discarded, and it was not corrected in the second round.

## User's Choice: A

The user chose option A: "For humanities and social sciences, and popular literature, the second pass should default to a two-stage process." They also suggested that the accuracy checking model should be set to "flash" when possible, and that the documentation should state this. They recommended using Haiku for the accuracy checking stage.  The system cannot currently determine the relative strength of models, so it will not route based on model.

## Implementation

- **`runner.py`**: When `review=True`, books classified as `REWRITE_GENRES` will go through the `split_review` process (two-stage). Technical books will continue to undergo only accuracy checking. The `review="rewrite"` flag can still be used to force the one-stop approach, and `"split"` and `"tickets"` have the same effect.
   - The returned record combines the issues from both rounds, but the counting methods for the editorial department and logs remain unchanged. The individual records for each round are stored in `accuracy` and `polish`.
- **`review.py`**:
  - `review_page(accuracy_only=True)` is the first round. The prompt includes `ACCURACY_NOTE`: "Focus only on meaning; translations that accurately convey the meaning of idioms are acceptable; do not remove the original text in parentheses for names and book titles; untranslated English words are considered missing translations."
  - The first round only collects issues related to meaning (misinterpretations, omissions, additions, numbers, or terminology, or tone). Fluency issues are not collected, but sections containing English words are still flagged.
  - Two fallback mechanisms are added to the accuracy checking process for technical books:
    - If the revised text is shorter than the original paragraph and removes the original text in parentheses, it is rejected (`original_removed`).
    - If words like "actually," "obviously," or "approximately" are added to the translated text that were not present in the original (and not part of a stylistic issue), it is rejected (`added_words`, stored in the same table as editorial rewrites).
- **`rewrite.py`**: `rewrite_page(polish=True)` is the second round.  The phrase "read it in two steps" is replaced with `POLISH_STEPS`: "After ensuring the meaning is accurate, treat the translation as if it were a piece of Chinese writing. Focus only on style. After revising, confirm that the meaning has not changed. Do not revert to a literal translation to be closer to the English."  The request tag is `polish <page>`.

## Verification

- `backend/translation-agent/tests/test_split_review.py`:
  - First round: Only meaning-related issues and issues with embedded English are collected; standard accuracy checking is unaffected.
  - Fallback mechanisms: Removal of original text in parentheses and addition of words are rejected.
  - Second round: Uses `POLISH_STEPS` and the correct request tag.
  - Two-stage process: The editor receives the already-reviewed translation, and the records are merged correctly.
  - Routing: Humanities texts go through the two-stage process, technical texts go through only accuracy checking, and `review="rewrite"` still forces the one-stop approach.
- Experiment scripts and individual section results are not committed to the repository.
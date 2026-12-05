> English translation of [docs/ops/planning/translation-agent/20261120-学科术语别按字面译.md](../../../../../../docs/ops/planning/translation-agent/20261120-学科术语别按字面译.md). The Chinese original is authoritative.

# Avoid Literal Translations of Academic Terms

2026-11-20.

## Cause

In "The Interloper," page 14 (`p014-b001`):

> …alternating for months between a "foot in the door" and "door in the face" strategy to find access…

Was translated as "alternating between a strategy of 'putting one foot in the door' and 'slamming the door in the face'." These are persuasion techniques in social psychology, and their standard English translations are "foot-in-the-door technique" and "door-in-the-face technique," also known as "reciprocity" or "give and take." The next sentence mentions "social psychology of entry in ethnographic research."

## Why It Wasn't Prevented

*   **Reader:** The candidate terms are selected by the program based on frequency of appearance. Terms that appear only once or twice are not included in the list, and the reader cannot see them.
*   **Section Translator:** The prompt only instructs to "replace English idioms and metaphors with equivalent Chinese idioms," without mentioning the opposite (that terminology should not be treated as idioms). Haiku treats everything as an idiom.
*   **Reviewer:** The instructions primarily focus on preventing "back-translation from meaning to literal translation," but do not explicitly state that "literal translation of terminology" is also incorrect.

## Changes Made

*   The section translator (`SECTION_NARRATIVE_PROMPT`) and the page-by-page humanities addendum (`NARRATIVE_PROMPT`) now include the instruction: "Distinguish between idioms and terminology." When the author cites established phrases from other disciplines, use the standard Chinese academic translation. The first time you use a term, write "Translation (Original)." Avoid using common Chinese expressions if you are unsure. The examples provided do not use the terminology from this book (e.g., "tragedy of the commons," "learned helplessness").
*   The reviewer now flags literal translations of established phrases from other disciplines as `number_term`, and creates a list for review even if the translation is only mentioned once.
*   The program (`section.quoted_phrases`) now extracts phrases of 2-6 words enclosed in quotation marks from the original text and lists them in the request, allowing the model to individually determine whether each phrase is a term or simply emphasis or irony used by the author.
    Phrases consisting of a single word, or phrases where each word is capitalized (mostly book titles), are not included, and the list is limited to a maximum of 20 items.
*   Versions: `translation-agent-19`, `agent-section-3`.

## Test Results (Haiku, section on pages 12-17, reusing the original reader)

| Approach | Result |
|---|---|
| Before changes (formal translation) | Foot in the door / Door in the face |
| Added prompt rules only, 1st attempt | 登门 (dēng mén) / 闭门羹 (bì mén gēng) (the latter has the meaning reversed) |
| Added rules only, requested original text, 2nd attempt | Foot in the door / Shut out |
| Rules + program listing quoted phrases, 3 attempts | Foot-in-the-door technique (foot in the door) / Give and take (door in the face); Foot-in-the-door / Give face; Foot-in-the-door technique / Give and take |

Haiku sometimes recognized the terms and sometimes did not, solely based on the prompt. When the program provided the clues, it was correct in all 3 attempts.

## Future Improvements

The overall issues with the prompts (duplicate rules, rules placed directly next to the original sentence, lack of feedback channel for the section translator) will be addressed in a separate branch, as described in the "Prompt Design Issues" section of the diagram.
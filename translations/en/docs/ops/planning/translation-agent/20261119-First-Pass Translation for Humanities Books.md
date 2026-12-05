> English translation of [docs/ops/planning/translation-agent/20261119-人文书初译写法.md](../../../../../../docs/ops/planning/translation-agent/20261119-人文书初译写法.md). The Chinese original is authoritative.

# Initial Translation Approach for Humanities Texts: Reorganizing by Sentence Group, Avoiding Common Words, and Using Small Caps at the Beginning of Chapters

2026-11-19.

## Background

A user posted the first three paragraphs of a published ethnographic text and asked why the published translation was noticeably better than ours. The question was whether the model was inadequate or if the process was flawed. Our version, task 20261118122219-8976b1, was an initial translation using deepseek-v4-flash, with the same model used for editing.

I compared each sentence of the original text, our initial translation, the editor's final version, and the published translation:

- **Published Translation:** The translation flowed well but contained errors.
  - It incorrectly translated "feels like it should be allowed" as "I finally got permission to enter the field," which contradicted the subsequent paragraph.
  - "flown" was translated as "rushed."
  - The sentence "Nor did he commit to access after I caught..." was omitted.
  - Phrases like "perfect timing, location, and opportunity" and "even worse" were added.
- **Our Version:** The meaning was correct, and nothing was omitted or added. There were three issues:
  - The translation followed the English sentence structure literally.
  - Metaphors were translated literally (e.g., "so many doors slammed shut in front of me").
  - The word "access" was consistently translated as "entry," leading to phrases like "the entry never materialized" and "he never agreed to let me in."
- **Editor's Revision:** (Using the same flash model) The main change was breaking the sentences down further, but the writing quality didn't improve significantly.

## Experiment

With the user's consent, a set of experiments was conducted using the same book (pages 12-14), the same reading analysis, and the same glossary, divided into four groups. The test key did not include deepseek, and qwen3.8-flash was used for the initial translation.

| Group | Initial Translation | Editing | Process | Input / Output Tokens |
|---|---|---|---|---|
| A | qwen | qwen | Current | 17.9k / 2.6k |
| B | qwen | Haiku | Current | 21.6k / 4.0k |
| C | qwen | qwen | Humanities Style + Glossary (excluding "access") | 18.4k / 2.0k |
| D | Haiku | Haiku | Humanities Style + Glossary (excluding "access") | 27.1k / 6.5k |

Results:

- **A → C:** The idioms and some sentences improved slightly (e.g., "faced rejection everywhere," "seemed like a good sign"), but the sentence structure remained literal. Even with the glossary excluding "access," qwen still produced phrases like "agreed to the entry" and "promised to let me in."
- **B:** The editor changed a few words but couldn't change the sentence structure.
- **D:** This version had a rhythm closest to the published translation (e.g., "couldn't see clearly at first," "he didn't back down because of that," "this was the key"), and it didn't make the same mistakes as the published translation. However, there was one significant error: "CATCH," HE CALLED OUT LOUDLY was initially translated by Haiku as "With a click, he shouted at me," and the editor didn't correct it. The small caps at the beginning of chapters were rendered as all caps by the OCR, and the model misinterpreted "CATCH" as an onomatopoeia.

Conclusion: The model is the primary cause, and the process acts as an amplifier. Simply changing the process, the flash model can only improve to the level of C. To achieve the quality of D, the initial translation for humanities texts needs to use a model of Haiku's caliber (with costs determined by the user).

## User-Defined Changes: Three Modifications

1. **Initial Translation Approach for Humanities Texts:** For books identified as humanities and social sciences or popular literature through the reading analysis (`rewrite.REWRITE_GENRES`), the initial translation and re-translation should include a `NARRATIVE_PROMPT` segment after the system prompt. This segment should include:
   - Reorganize sentences into sentence groups using Chinese word order, allowing for sentence splitting and combining, without necessarily matching the original length.
   - Replace metaphors and idioms with common Chinese equivalents.
   - Convert abstract nouns into verbs and concrete terms, avoiding nominal constructions like "the issue of access," and only use the glossary for the intended concepts.
   - Preserve the meaning and tone without revealing information that the author was not yet aware of at the time.

   For revised versions (reduced character count), this segment should not be included to avoid conflicts with "max_chars." The request for technical books remains unchanged byte-by-byte. The `agent.narrative` setting should be used for scheduling, and the value should be read back from `reading.json` when resuming the process.
2. **Avoiding Common Words in Reading Analysis:** The reading analysis prompt's glossary section should include the following requirement: for humanities and social sciences and popular literature, only use discipline-specific jargon (e.g., "field" translated as "field," "gatekeeper" translated as "gatekeeper") and proper nouns. Frequently occurring common words (access, handling, commitment, donation, support) should not be included. This change only affects the prompt and does not include any programmatic safeguards: a reliable list of common words is needed, and the reading analysis model will determine which words qualify.
3. **Small Caps at the Beginning of Chapters:** (New module `typography.py`) During scheduling, the beginning of paragraphs should convert any sequence of two or more all-uppercase words into sentence-case, for example, "CATCH," HE CALLED → "Catch," he called. The initial translation, editing, and reading analysis will then see the modified original text.
   - This only applies if there are at least three lowercase letters following the uppercase sequence.
   - Titles, table of contents entries, and headers/footers are not affected.
   - If a word that appears in all caps at the beginning of a section also appears later in the text in all caps, it should be treated as an abbreviation and preserved (e.g., FBI).
   - The letter "I" should remain capitalized.

The prompt version has been updated to `translation-agent-18` (changes have been made to the reading analysis and initial translation requests for humanities texts). The rules have not been changed.

## Verification

- `backend/translation-agent/tests/test_humanities.py`:
  - Small caps conversion: quotes, "I," numbers, and abbreviations that appear later in the text.
  - Titles, single abbreviations, and entire blocks of all-caps text are not modified, and unchanged sections are reused.
  - The initial translation and re-translation for humanities texts include the style requirements. The revised version and technical books do not.
  - The `agent.narrative` setting is used to start the process, and it is closed after completion. The value is read back from `reading.json` when resuming the process.
  - The small caps conversion is performed before the request is sent.
  - The reading analysis prompt includes the requirement to avoid common words.
- After making these changes, the actual model has not been run. The prompts used in the previous experiment and the style requirements included here are the same. The changes to the reading analysis need to be run on the entire book to see the effect.
> English translation of [docs/ops/planning/translation-agent/20261120-按节翻的跨节记忆.md](../../../../../../docs/ops/planning/translation-agent/20261120-按节翻的跨节记忆.md). The Chinese original is authoritative.

# Cross-Chapter Memory with Section-Based Translation

2026-11-20. This is the first branch of the second batch (the other half of the second batch focuses on semantic gates and will be a separate branch).

## Rationale

The terminology used for translating the entire book section by section is only derived from the initial read-through; no one can add to it afterward. Only proper names are recorded with the phrase "mentioned in previous text"; abbreviations are not included. Only the last two paragraphs of each section are passed on to the next.
In "The Interloper," AGVA is translated in three different ways across three sections (American Guild of Variety Artists, American Federation of Television and Radio Artists, etc.). TSA was initially written as "TSA (Transportation Security Administration)" (the line for abbreviations provides the full English name), and the original text for the same person's name is annotated separately in different sections. The review process also lists "consistent source and static" as one of the three structural issues.

## Changes Made

- **Section translator provides information for two sections** (`SECTION_NARRATIVE_PROMPT`, not included if not applicable): For each section, the first occurrence of "@@ New Term" includes the person's name, organization, abbreviation, and specific terminology, along with the translation. Each line is formatted as "Original Text | Translation," with abbreviations written out in full in Chinese. The "@@ Summary" section provides a one-sentence summary of the section. `section.split_tail` first separates these two sections before parsing the paragraphs.
- **Records only when verified** (`section.learn_section`): The original text must be present in a specific paragraph within the section, and the translation must be in that paragraph's translation.  Capitalization is used to differentiate: all-uppercase indicates an abbreviation, which is recorded with its full Chinese translation (`Term.zh_full`, using the first instance; `Glossary.learn_abbreviation`); each word starting with a capital letter indicates a proper noun (`NAME`), while the rest are considered terms and are passed to `Glossary.propose` (candidates, with different blocks being reviewed twice before being finalized; `propose` now also handles `NAME`).
- **Records revisions for short proper nouns and abbreviations that have been approved** (original text ≤ 4 words, revision ≤ 16 characters).
- **For the line with abbreviations:** If the full Chinese name is known, it's written as "First written as 'Transportation Security Administration (TSA)', and thereafter only 'TSA'." If the full name is unknown, the model translates it into Chinese. If it has appeared before, it's written as "mentioned in previous text, only 'TSA'."
- **Scheduling** (`runner._run_sections`): Person names and abbreviations are re-assigned in each section (including newly learned ones). The glossary is saved for each section. The summaries of each section in a chapter are combined and passed on to the subsequent sections in the same chapter (maximum 6 sentences, 600 characters), and when resuming, the page records are read from the saved data.
- Version: `agent-section-6` (prompt has changed).

## Empirical Results (Haiku)

- Pages 60-100 (5 sections, reusing the initial read-through): Learned over 60 person names, organizations, and abbreviations, most of which appear for the first time in these chapters (Jim Henson, National Labor Relations Board (NLRB), etc.). AGVA was initially written as "American Guild of Variety Artists (AGVA)" and then only as AGVA (both times in the formal version, with two different translations in two places), TSA was written with the full name once and as an abbreviation in 9 places, and HBS was written with the full name once and as an abbreviation in 4 places. The summaries are passed on from section to section.
- In this batch of 3 sections, the first pass missed the footnote markers, which were added after resubmission (the formal version also had this issue in several sections).  It's suspected that the requirement to provide information for two sections was a distraction.  The section on pages 79-87 was translated three times with the new requirements and three times without the new requirements: all six times it passed on the first attempt, with no missing markers, and each time with the new requirements, 7-15 new terms were reported, and each had a summary. This is likely a coincidence, not a result of the new requirements.
- Some of the learned terms were poorly translated directly (talking head → "speaking head"), but these were candidates and only finalized after two reviews.

## For the Next Branch

Semantic Gates: The program first filters out suspicious passages (numbers, negations, speculative language, sentence length). The section translator reports "unsure," and the reviewer only looks at these passages.
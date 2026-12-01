> English translation of [docs/ops/planning/translation-agent/20261030-译文质量问题和修法.md](../../../../../../docs/ops/planning/translation-agent/20261030-译文质量问题和修法.md). The Chinese original is authoritative.

# Translation Quality Issues and Refinement (2026-10-30)

After the first version was merged into the main branch, the user stated: "Next, we need to fix the translation agent to address current issues and find ways to improve it."

## How to Check

- **Program Statistics:** For 6 sample documents (21-page booklet + 4 new 7-8 page samples, totaling 513 segments to translate), the program tracks the percentage of segments that are correct on the first attempt, the reasons for re-translation, and the number of tokens.
- **Sonnet Review:** 3 Sonnet reviewers read the translated text segment by segment (reading only, no editing) to identify issues that the program might miss. They categorize errors as incorrect translation, omission, addition, terminology/proper nouns, stylistic issues, structure, and reasons for re-translation. Each category includes examples of the original text and the translated text, along with an analysis of which part of the agent caused the error.

## Program Statistics

| Sample | Segments | Correct on First Attempt | Re-translated Segments | Main Reasons for Re-translation |
|---|---|---|---|---|
| Booklet | 121 | 99% | 1 | Abbreviation not annotated on first occurrence |
| Conference Paper | 110 | 96% | 4 | Continuation group breakpoints |
| Textbook | 81 | 100% | 0 | - |
| Technical Manual | 137 | 99% | 1 | Proper noun retained and flagged as "not translated" |
| Humanities Article | 64 | 80% | 13 | Continuation group breakpoints (6), missing footnote annotations (4), footnote marker issues (2) |

In 15 continuation groups, 4 did not have breakpoints, and all breakpoints were placed in the middle of phrases ("the first of the eight parts", "'Kept it four days too long'"). One re-translated segment was identical to the first attempt, suggesting that re-asking the model without any changes is not effective.

## Review Scores (5 = Ready for Publication)

Booklet: 4, Textbook: 4, Technical Manual: 4, Conference Paper: 3.5, 3-page paper: 3.5, Humanities Article: 3. The sentences are mostly fluent. The translation is generally grammatically correct, but the issues lie in areas that the program cannot detect.

## Issues, Ranked by Frequency

1. **Terminology/Proper Noun Inconsistency:** (Top issue in all 3 reviews)
   - Conference Paper: "fitting" translated as "adapter," "fitting," "insertion," or "return"; "rewrite" translated as "rewrite" or "revision"; "fallback" translated in 3 ways; "box" translated in 4 ways.
   - Textbook: "mean" translated as "mean," "average," or "average value"; "sample size" translated as "capacity." Technical Manual: "agent" translated as "agent" or "agent program," and also conflicts with "proxy" (proxy server); mixing of "you" (formal) and "you" (informal).
   - Humanities Article: "Agnes Pellew" translated in 4 ways (2 transliterations, 1 misspelling, 1 English original); "ledger" translated as "ledger" or "account book," each 50%.
   - Root Cause: The glossary only includes "professional terms" submitted by the translator, leaving gaps. Core concept words (e.g., "fitting," "ledger," "mean") are not recognized as "terms" by the model and are therefore not included. The rule "do not translate proper nouns" for technical papers is applied to humanities articles, where the model attempts transliteration without being registered.

2. **Inconsistent Translation of Table of Contents and Section Titles:** Technical Manual: 6 out of 24 section titles are inconsistent ("restore" vs. "recovery," "troubleshooting" vs. "fault diagnosis"); 3 in the booklet. The table of contents was translated first, before the section titles were available. The prompt also states "do not translate titles."

3. **Incorrect Semantic Interpretation:** (Program cannot detect) "set" (typesetting) translated as "setting"; "points" (points/percentages) translated as "point"; "a hundred times as much" translated as "a hundred times more"; "could not afford to let lapse" translated as "could not afford"; "sorry" (in the dedication) translated as "regret"; "not because it settles anything" translated as "not because it can solve the problem."

4. **Loss of Tone:** The preface ("like chatting over coffee") is translated in a formal style. "Proportions are means in disguise" in the textbook is translated as "proportions are essentially means." "Suggest" is strengthened to "indicate." The context packages do not include style guides (available in version 3), so the tone relies solely on a vague rule in the prompt.

5. **Chinese Style Conventions:** "section (3.2)," "Figure 3.1(a)," "subplot," "pt" translated as "point," "percentage"; inconsistent numbering style (I, II, IV); continuation segments start with a period; English idioms are annotated in English; isolated English words appear in the text ("actually, those crashed," which the checker did not catch).

6. **Technical Issues:** Continuation group breakpoints (see above). Proper nouns should be translated literally, but are flagged as "not translated," forcing re-translation ("Tidewater backup agent").

7. **Requires Product Decision:** Entire tables are not translated (the explanation column in the technical manual). Foreign language quotations (French, German) are translated into Chinese, and the original English translation by the author is translated again, resulting in the reader seeing the text twice.

## Refinement (Ranked by Potential Benefit)

| # | Action | Issue Addressed | Cost |
|---|---|---|---|
| 1 | **Pre-Translation Read-Through:** (Light version of version 3's human reader and terminology expert) Read the entire document (chapter-by-chapter for long documents), generating: (1) Genre and Domain (technical paper, textbook, technical manual, humanities, etc.); (2) Style Guide (within 300 words, with 2-3 example sentences); (3) List of Key Concepts and Terminology (including transliteration of names, book titles, and frequently occurring common concepts), to be registered as approved and used consistently throughout the book; (4) Translation of all titles (title list). | 1, 2, 4 | Increased request cost (10-20% more tokens per book for long documents, per chapter); Potential for incorrect categorization - can be corrected by humans and translators can declare exceptions. |
| 2 | **Copy Table of Contents from Title List:** Use the pre-defined translations in the title list for table of contents entries. | 2 | Saves on request cost. |
| 3 | **Post-Translation Consistency Check (Program):** Identify segments with multiple translations of the same original phrase, or segments that do not match the terminology list. Focus on re-translating only the minority of these segments in a single request. | 1 | Fewer requests. |
| 4 | **Review (Version 2 Pre-Review):** Review only the high-risk segments identified by the program (segments with numbers, units, negations, comparisons, multiples, dedications, and quotations). Use a stronger model (Sonnet) to compare the translated text to the original and create a list of issues, with revisions limited to the identified segments. | 3 | Sonnet only reviews a small portion of the segments, estimated to increase cost by 20-40%. |
| 5 | **Add Chinese Style Conventions to Prompt:** Explicitly define the translation of "section (3.2)," "Figure 3.1(a)," "subplot," "pt" (point, percentage), consistent numbering style, avoid English annotations for idioms, clarify "probably/likely," and differentiate between "you" (formal) and "you" (informal) based on the style guide. | 4, 5 | Increases prompt length. |
| 6 | **Add More Checks:** Check for isolated English words in the text, ensure continuation segments do not start with punctuation, enforce consistent numbering style, and ensure that proper nouns (from the approved list) are translated literally and not flagged as "not translated." | 5, 6 | No cost. |
| 7 | **Breakpoints:** If the model doesn't add a breakpoint, the program will find the nearest Chinese punctuation mark in the original text and split the segment there. Provide the original text before and after the breakpoint when re-translation is required. | 6 | Reduces request cost. |

Implement steps 1, 2, 5, 6, and 7 first (pre-translation or program-side, lower cost), and compare the results with the 6 sample documents. Then, proceed with steps 3 and 4 (post-translation rounds).
Evaluation: Program metrics (term consistency rate based on all recurring noun phrases in the samples, not just the pre-defined ones) + Sonnet blind review using the same criteria to score and count the number of issues.

## User-Defined (10-30)

- **Define Proper Noun Handling by Genre:** Retain the original text for technical papers and technical documentation. For humanities and popular literature, use the Chinese transliteration first, followed by the same Chinese transliteration throughout the book.
- **Create a Separate Agent for Tables (Postpone):** Tables will be handled by a separate agent later; for now, maintain the existing policy of not translating entire tables.
- **Retain Original Text for Foreign Language Quotations:** Do not translate foreign language quotations (French, German). The original author usually provides a translation, which will be used by the main translation agent.
- **Use Haiku for Review (Instead of Sonnet):** Use Haiku for the initial review phase, not Sonnet.

Therefore, modify step 4 to use Haiku for the review model. Tables are not within the scope of this refinement.

## Actions Taken (Prompt `translation-agent-12`)

| Refinement | Applied to | Changes Made |
|---|---|---|
| Pre-Translation Read-Through | `reader.py` | The program selects candidates (repeated phrases, capitalized proper nouns, with 1-2 example sentences, one for each chapter) + all titles and table of contents + initial sample documents. The user provides the genre, domain, name rules, style guide, key concepts, and terminology list, which are registered as approved and used consistently throughout the book (only for the specified chapters). The style guide is added to the context package for each page. |
| Table of Contents Copy | `BlockInput.fixed_translation` | Adds a field to the handover format to directly use the pre-defined translations for table of contents entries that match the title. |
| Proper Noun Handling | Terminology List: Adds a category `name` (Chinese transliteration). | Incorrectly flagged re-translations for proper nouns (e.g., place names, book titles). Requiring original text for names in bibliographic footnotes resulted in too many re-translations. |
| Retain Foreign Language Quotations | Test System | Non-English, non-Chinese blocks are not translated (`foreign_language_kept`). |
| Breakpoints | `breaks.py` | If fewer breakpoints are added or if they are placed at the beginning or end (creating empty segments), the program splits the segment at the nearest Chinese punctuation mark based on the length ratio of the original text, without re-translation. Re-translation occurs only if too many breakpoints are added, and the original text before and after the breakpoint is provided during re-translation. Sentences starting with punctuation in continuation segments are moved to the previous segment. `[[BREAK]]` in segments not intended for continuation is deleted. | An instance of `[[BREAK]]` was inadvertently included in the final version of the textbook. |
| Add Chinese Style Conventions to Prompt | - | Defined translations for "section (3.2)," "Figure 3.1(a)," "subplot," "pt" (point, percentage), consistent numbering style, avoid English annotations for idioms, clarify "probably/likely," and differentiate between "you" (formal) and "you" (informal) based on the style guide. |
| Add More Checks | - | Checks for isolated English words in the text (`stray_english`), changes to footnote numbering (`footnote_number_changed`), recognition of numbers adjacent to Chinese characters ("Figure 1.1," "Chapter 4"), and flags when the original text is an entire proper noun as "not translated." | The number check originally treated numbers adjacent to Chinese characters as part of a word, but the new prompt corrected this. |
| Review (Haiku) | `review.py` | Each main text segment (8 words or more) is sent to the review agent. Only five types of issues are flagged, and the translated text is quoted verbatim alongside the original. The suggested correction is to change only the identified segment. The program verifies the quotes, replacements, and re-runs the checks, allowing only a reduction in errors and warnings, with a maximum of 2 changes per segment. Revisions do not trigger a model change. | The original reviewer only compared for errors and missed warnings like missing digits. |

## Results

Program Statistics (6 sample documents, 551 segments; "Old" refers to the results after the first version was merged):

| Sample | Correct | Warnings | Re-translated | Reviewed Changes | Requests (Old) | Input Tokens (Old) |
|---|---|---|---|---|---|---|
| Booklet | 121 | 0 | 0 | 7 | 37 (22) | 172,000 (98,000) |
| Conference Paper | 76 | 34 | 0 | 1 | 16 (9) | 141,000 (71,000) |
| Textbook | 75 | 6 | 0 | 4 | 18 (8) | 101,000 (43,000) |
| Technical Manual | 136 | 1 | 0 | 2 | 15 (9) | 85,000 (52,000) |
| Humanities Article | 37 | 25 | 0 | 4 | 22 (13) | 174,000 (85,000) |
| 3-page paper | 38 | 2 | 0 | 0 | 5 (3) | 37,000 (16,000) |

The warnings are mostly for "terminology not followed" (e.g., "block" was defined as "text block," and the translator wrote "chunk," both were considered valid) and "proper nouns not annotated on first occurrence," which do not affect the translation quality.
**The cost increased approximately 2x** (1.95x for input, 1.3x for output, 1.77x for requests), including the cost of reading each document once and reviewing each page.

Sonnet Blind Review (compared version 1 with this version, A and B are randomly assigned):

| Sample | Version 1 | This Version | Reviewer Comments |
|---|---|---|---|
| Conference Paper | 3.6 | **4.2** | Terminology is consistent, reduced translation errors from 3 to 1. |
| Technical Manual | 3 | **4** | Table of contents is now fully accurate, reduced terminology inconsistencies from 6 to 1. |
| Humanities Article | 3.0 | **3.8** | Proper nouns and book titles are now consistent, reduced inconsistencies from 10 to 4. |
| Booklet | 3.7 | **3.9** | Table of contents is accurate, no isolated English words; however, the model's translation of "token" was translated as "令牌" (token), which is incorrect. |
| Textbook | **4.0** | 3.6 | Two instances of `[[BREAK]]` were inadvertently included in the final version (now corrected). One translation error. |
| 3-page paper | **4** | 3.5 | One translation error, the program shifted a sentence segment. |

Average score increased from 3.55 to 3.83. After the review, 18 additional changes were made (e.g., "we" translated back to "我们" (we), added "probably/likely," "Listing 2" translated as "chart," corrected the inadvertently included `[[BREAK]]`, added the missing "random," and corrected the thousands separator for 1,200). Most of these changes were correct, but some issues were not detected (e.g., the logic error in the textbook was not caught).

## Unresolved Issues

- The read-through process can incorrectly define a term, which then propagates throughout the entire document (e.g., the "token" issue in the booklet). This can be addressed by having a human review the terminology list before translation or by waiting for the version 3 terminology expert to review it.
- The review process does not catch all errors. The Haiku model is reviewing Haiku, and errors such as negated statements or reversed logic are often missed. Using a stronger model for high-risk segments could help.
- The program can shift sentence segments across breakpoints (e.g., in the 3-page paper). In the future, the model could be instructed to only add the breakpoint when re-translating, based on the provided anchor points.
- The cost has doubled. This can be mitigated by skipping the read-through for smaller documents and only reviewing segments with numbers, negations, and comparisons.
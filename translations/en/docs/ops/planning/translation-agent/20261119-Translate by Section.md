> English translation of [docs/ops/planning/translation-agent/20261119-按节翻译.md](../../../../../../docs/ops/planning/translation-agent/20261119-按节翻译.md). The Chinese original is authoritative.

# Translation Agent, Version 2: Section-Based Translation, Separating Translation and Formatting

2026-11-19. Following up on [Initial Translation Methods for Humanities Texts](20261119-First-Pass%20Translation%20for%20Humanities%20Books.md) and [Two-Round Review Process for Humanities Texts](20261119-Two-Round%20Review%20for%20Humanities%20Books.md).

## Motivation

A user used the most powerful model (without naming it, blind evaluation) to translate pages 12-17 of an ethnographic study using the current process (reading, initial translation page by page, two rounds of review) and compared it to the original official translation of the book (qwen3.8-flash, process from 11-18). The user found that "Version A is slightly better, but there's no qualitative difference." The user stated, "Fable is currently the most advanced model, so the problem must be with our process," and "The main issue is structural, and it needs to be translated section by section."

## Problems with Version 1

In a single request, the model plays three roles simultaneously:
- Translator: Understands the original text and produces good Chinese.
- Formatter: Ensures each piece of text is a single line, prohibits merging or splitting, uses `$` for formulas, includes one backslash, preserves footnotes and citation marks, and includes figure/table numbering.
- Quality Control: Provides a glossary of terms, declares exceptions, and considers length.

The system prompt, which is 12 rules long, mostly covers the latter two roles. The introduction states "You are a translation agent for academic documents," and the writing style for humanities texts is covered at the end, overriding other instructions.
Rule 8, "The length should be comparable to the original and reflect the author's style," conflicts directly with the requirement for "reorganization" in narrative texts. The unit of translation is a page, naturally translating sentence by sentence.
The process also checks for the preservation of particles and the use of "we," and the review process focuses on staying close to the original text (penalizing deviations in tone or added words).

## Experiment

Using the same 6 pages (16 paragraphs, with paragraphs spanning pages), three translations were created using blind evaluation, and an excerpt from the translation published by a translation company (provided by the user, with some deletions and reordering) was used as a reference:

| Translation | Model | Structure | Requests | Cost |
|---|---|---|---|---|
| 1 | Most powerful model | Version 1 (page-by-page, piece-by-piece submission, two rounds of review) | 18 | Approximately $2.30 |
| 2 | Most powerful model | Section-based: entire section at once, using about 10-20 prompting words, paragraph numbers correspond | 1 | Approximately $0.42 |
| 3 | Haiku | Section-based | 1 | Less than $0.01 |

The user selected version 3 ("Version C is slightly better"). The most powerful model, when using the section-based structure, performed better than the most powerful model using Version 1. There was not a significant difference between the most powerful model and Haiku when using the section-based structure.
Both section-based versions returned the entire 16 paragraphs in a single request, with the paragraph numbers matching exactly.

The translation from the translation company read most like the original author's writing, but contained instances of excessive wording and additions ("finally approved for fieldwork" - the original implied that it should have been approved, "certainly being tested" - the original implied it could only be guessed). It also had paragraphs split, reordered, and four paragraphs deleted. We need to restore the original layout, where paragraphs must correspond one-to-one. The key takeaway is how to write within each paragraph.

## How Version 2 Works (What was implemented)

`DocumentRun(structure="section")`, `section.py`:

1. **Sectioning** (`plan_sections`): Section boundaries are placed at page boundaries. Sections are created until they reach approximately 2500 words, or the next page begins with a title and the section has already reached 600 words.
   Paragraphs that span pages are not split. Breakpoints, rewrites, and editorial events are still tracked by page (a section is only considered complete when all pages of that section are processed).
2. **Manuscript Creation** (`build_manuscript`): The pages of a section are combined to create a continuous text block. Each paragraph is numbered ¶1, ¶2, etc. Titles, footnotes, and figure captions are noted after the number.
   Placeholders ⟦F1⟧ and ⟦C1⟧ are used for formulas and inline code, footnotes and citation marks are preserved, and established translations of titles are written as § followed by a single line to provide context.
3. **Single Request per Section**: The system prompt provides instructions on how a publisher's translator should translate humanities texts (`SECTION_NARRATIVE_PROMPT`) along with the book title and style. The message includes the names and terms that appear in this section (names that have appeared in previous sections are marked as "previously mentioned"), the original text and translation of the last two paragraphs of the previous section, and the manuscript.
4. **Retrieval and Replacement**: Paragraphs are retrieved by paragraph number, placeholders are replaced with the original text, and checks are performed (`check_block`). If a paragraph is missing or incorrect, it is re-submitted within the same conversation. If it still fails, it is reverted to the page-by-page process ( `structure="section_fallback"`). Paragraphs that were combined are split back into their original blocks according to the original proportion (`split_units`).

This version applies to humanities and social sciences, as well as popular literature (the genre is determined by a full read). Other genres remain page-by-page. This version does not include a second round of review (the version selected by the user in the blind evaluation was not reviewed), and `review` and `tools` are disabled.

Configuration: To enable the formal process, set the environment variable `RETAIN_AGENT_STRUCTURE=section` (this is included in the fingerprint for tracking changes, and switching will start from the beginning). Alternatively, use `agent_lab --structure section`.
By default, the system uses Version 1. The default will be changed only if evaluation sets demonstrate that the new version is superior.

## Verification

- Unit tests (with a dummy model): Sectioning (based on word count, based on titles, paragraphs spanning pages); Manuscript creation (joining paragraphs across pages, placeholders, § lines, page numbers not included in the manuscript); Completing a request and reverting to individual blocks, restoring placeholders, marking previously mentioned names; Missing or placeholder paragraphs are re-submitted, and if they still fail, they are reverted to the page-by-page process; Scheduling writes breakpoints by page, triggers events, continues without further requests, and the document remains processed page by page.
- Live run (Haiku, same 6 pages, using `DocumentRun`): 1 request, all 22 blocks have translations, all are translated section by section; 2 blocks had footnotes that the OCR did not recognize, and the number "3" was marked as potentially missing (the same issue occurred in Version 1).

## Next Steps

1. **Review**: The second round of review after section-based translation. The plan is to follow the publisher's process: review for meaning only (already implemented), and then add a final round of **blind reading by a native speaker**. This will be implemented as an experiment first.
2. **Academic Papers and Textbooks**: Implement different prompts based on the genre (academic papers require strict adherence, terminology must be consistent, and tone must be preserved). Test the placement of placeholders for formulas in academic papers.
3. **Evaluation Set**: Add the translation from the translation company as a reference, and then add a few pages from an academic paper and a textbook, each containing formulas. Run blind evaluations after implementing any changes to the process.
4. **OpenAI Protocol**: The response for a section may be very long (`max_tokens` 32000). The limits of qwen and deepseek need to be tested. Start with Anthropic.
5. **Terminology**: The model should not provide terminology during section-based translation. The glossary of terms will only come from the full read and user input.
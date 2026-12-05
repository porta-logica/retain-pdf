> English translation of [docs/ops/planning/translation-agent/20261030-第1版记忆和长样例.md](../../../../../../docs/ops/planning/translation-agent/20261030-第1版记忆和长样例.md). The Chinese original is authoritative.

# Translation Agent, Version 1: Terminology Memory, Context Packs, Ledger, and Long Samples (2026-10-30)

This document outlines the first version of the translation agent, building upon the architecture described in the "[Multi-Role, Multi-Turn Translation and Memory System](20261029-Multi-Role-Multiround-Translation-and-Memory-System.md)" document. User 10-30 initiated development after the keyword "合" (meaning "OK" or "agreed") was used.

## Functionality

| Component | Description |
|---|---|
| Terminology Table (`memory.py`) | Each entry contains: the original text, the translation, the category (term, keep original, abbreviation), the scope (entire document or specific chapters), the status (candidate, approved, locked), and the first occurrence (page, original sentence). The table has a version number; each change increments the version and includes a reason for the change. Older versions are stored as read-only snapshots. Translators report their proposed translations (candidates) for each page. A translation is promoted to "approved" only when it appears twice without any other translations competing with it. If two translations conflict, a "disambiguation note" is created; resolution is deferred to a later version (Version 3), which will include a terminology specialist or human reviewer. User-provided terms are locked. Abbreviations are extracted by the system based on the pattern "full name (abbr)". |
| Context Pack (`context.py`) | Each page has a fixed token budget (defaulting to approximately 7000 tokens), divided into sections: style guide, terms appearing on the page, text to keep as is, abbreviations, the ending of the previous page and the beginning of the next page, and a chapter summary (provided by the calling component, available in Version 3). If the token limit is exceeded, the content is truncated in the order: terms > abbreviations > text to keep as is > adjacent pages > summary. A hash of the context pack content is recorded in the ledger. |
| Terminology Check | Approved and locked terms (reported by translators and promoted to approved status, as described below) must be used when they appear in the original text of a block. Text that is designated to be kept as is must appear unchanged. Deviations from this are considered errors and should be reported to the model during re-translation. If a term has multiple meanings, the model can declare during submission "this translation should not be used here" and provide a reason. This is not considered an error but creates a disambiguation note. |
| Tone Check | If the original text contains words like "may," "might," "suggest," "appear," "likely," or "perhaps," the translation should include words like "potentially," "perhaps," "seemingly," or "indicates." If the original text uses "we," the translation should include "we." These are recorded as "hints" (info) and do not affect the status, but are used for metrics. |
| Scheduler (`runner.py`) | The entire document is translated page by page: for each page, a context pack is created, translation is performed, the terminology table is updated, and the results, ledger entries, and progress are recorded. If the process is interrupted, it resumes from where it left off. Completed pages are not re-requested. The process stops if the token quota is exhausted, the API key is invalid, or the rate limit is consistently reached, preserving the progress. |
| Ledger (`ledger.jsonl`) | The ledger is an append-only file. Each line represents a request and includes: page number, role, model, prompt version, terminology table version, context pack hash, token count, processing time, whether caching was used, and the result. Each change to the terminology table is also recorded as a separate entry. |
| Input/Output Format (only adds fields) | `PageInput.context`, `PageInput.chapter`; `BlockResult.meta` (model, prompt version, format version, role, turn, terminology table version, `used_terms`, context pack hash); The status field includes `fallback_source`: If a translation is re-translated and still not acceptable, the original text is preserved, and a human reviewer is notified without submitting the translation. |
| Model Selection by Role | `TranslationAgent(models={"reviser": ...})`: If a role is not specified, the default model is used. |
| Rate Limiting and Throttling | 429 (Too Many Requests), 5xx errors are handled according to the `Retry-After` header, with exponential backoff and jitter. 401 (Unauthorized), 403 (Forbidden) errors, and quota exhaustion immediately stop the process (`StopRun`), saving the progress before exiting. |
| Long Sample | A test system includes a synthetic, 21-page (A5) "book" used for long sample testing: a preface (conversational, first-person) + 7 chapters (with varying writing styles) + a bibliography for each chapter. Potential issues include: terms used across chapters, multiple meanings for the same term (e.g., "kernel" meaning "convolutional kernel" in one chapter and "kernel" meaning "core" in another; "token" meaning "subword unit" or "token"), abbreviations defined before use, multiple writing styles by the same person and tool, cross-chapter citations (see Figure 2.1), preserving the original text of journal names and people's names, subtle discussions, and corrections appearing later in the text. |
| Metrics | Term consistency (within chapter, across chapters), accuracy of disambiguation by chapter, accuracy of keeping original text, rate of first-use abbreviation annotation, preservation rate of modal adverbs, preservation rate of pronouns, tokens per page, number of requests. The system is run twice, once with memory and once without memory, for comparison. |

## Not Implemented (for later versions)

Proofreading and revision (Version 2); chapter summaries written by a model, terminology specialist (Version 3); translation memory and relationship tables (Version 4); reviewing the original text (Version 5).

## Initial Testing (Haiku 5.5, 21-page long sample with 121 blocks to translate)

The first round (prompt `translation-agent-8`) with memory **performed worse** than without memory:

- The translator reported that the term "词元" (cízhuán, meaning "subword unit") appeared twice in Chapter 2 and was automatically approved, forcing its use throughout the entire document. Without memory, these instances were correctly translated as "访问令牌" (fǎngwèn tōngkuǎn, "access token"). One block was translated as "令牌" (tōngkuǎn, "token") twice, but was rejected as incorrect because it did not match the approved term.
- A paragraph with a dangling participle in English ("the one I | wish someone had handed me") was split incorrectly, resulting in the entire paragraph being rejected and replaced with the original text.
- The terminology table contained entries for titles, book names, and abbreviations enclosed in parentheses (e.g., "光学字符识别（OCR）").

Five changes were made (prompt updated to `translation-agent-9`):

1.  Terms that are approved by the translator **only count for the chapters in which they are used**. They serve as references for other chapters (displayed as candidates). User-provided (locked) terms still require consistent use throughout the document.
2.  The validation process searches for the longest match within the entire list of entries in the context pack. Candidate translations of "access token" that obscure the underlying "token" are not considered.
3.  After re-translation, if only the terminology is not used (or if the original text is kept or the abbreviation is not annotated on first use), a warning is issued, the translation is preserved, and it is sent to a terminology specialist or human reviewer. This avoids rejecting the entire translation. Errors such as missing formulas or markers still result in the original text being used.
4.  The sentence break point was placed incorrectly in two instances of a multi-page paragraph. The entire paragraph was placed into the first block, the remaining blocks were left empty and flagged with a warning. The prompt was updated to include "if the break point cannot be placed in the correct position, place it at the nearest sentence boundary."
5.  Parentheses are removed from reported terms, and registered abbreviations are no longer recorded. The prompt also specifies that titles, book names, and abbreviations should not be reported.

An additional check was added: for the first occurrence of each abbreviation in the entire document (marked as `first_use` in the context pack), the translator must write the Chinese full name followed by the abbreviation (e.g., "Optical Character Recognition (OCR)"). If this is not done, the text must be re-translated.

Second round testing (same prompt, with and without memory):

| Metric | With Memory | Without Memory |
|---|---|---|
| Term Consistency | 98.2% | 92.9% |
| Accuracy of Disambiguation (kernel, token in Chapters 2 & 3) | 100% | 100% |
| Accuracy of Keeping Original Text | 100% | 100% |
| Rate of First-Use Annotation | 100% (after adding the first-use check; previously 50%) | 50% |
| Preservation Rate of Modal Adverbs | 92.9% | 85.7% |
| Preservation Rate of Pronouns | 96.7% | 93.3% |
| Accuracy of Cross-Chapter Citations | 100% | 100% |
| Acceptable / Rejected | 120 + 1 Warning | 120 + 1 Warning |
| Requests, Input/Output Tokens | 22, ~980,000 | 22, ~860,000 |

Conclusion:

- The long sample is relatively easy for Haiku, and the results are largely consistent whether memory is used or not, so the difference is not significant. The main benefit of memory is in term consistency and abbreviation annotation, but it increases input tokens by 8-13%.
- **Automatically enforcing a term throughout the entire document is risky** (as demonstrated in the first round), so consistency is limited to each chapter. Terms provided by the user or approved by a terminology specialist (Version 3) should be consistently used throughout the entire document.
- The next step is to use a more difficult sample (longer, with more terms, and more likely to cause translation errors) and to run the test multiple times to observe variations.

## 4 New Samples (User 10-30: "Let Sonnet create a few more PDFs, preferably over 5 pages")

Sonnet has created four samples, all located in `backend/pipeline/devtools/agent_lab/`, registered in the test system's sample table (`--sample <name>`), and each includes offline testing:

| Sample | Pages/Blocks | Potential Issues |
|---|---|---|
| `conference` (Conference Paper) | A4, double-column, 7 pages, 194 blocks | Paragraphs spanning columns and pages, floating figures appearing after their citation, a large table spanning an entire page, two sub-figures with a shared caption, two blocks of pseudocode, in-line numbered equations and Eq. (3) reference, cross-page bibliography with one entry split across pages, full name and person names kept as original text, subtle discussions, corrections appearing later. |
| `textbook` (Textbook Chapter) | B5, 8 pages, 114 blocks | Mirror-image page notes on odd and even pages, a figure spanning a page with floating figures in the middle, exercises 3.1-3.12 spanning pages, numbering of definitions, theorems, and examples, 92 in-line equations, terms bolded on first use. |
| `manual` (Technical Manual) | A4, 8 pages, 181 blocks | Approximately 65 blocks of in-line code, page numbers in the table of contents must match the actual page numbers, a table with repeated headers spanning pages, nested lists, code blocks and captions, warning boxes following code blocks or tables, Note paragraphs in the main text resembling warning boxes. |
| `essay` (Humanities Journal Article) | Letter, 8 pages, 108 blocks | 27 footnotes (2-4 per page, some spanning pages), a dedication, chunks of French and German text with language annotations, Roman numeral section headings, long sentences broken at the page margin, preservation of book names in references. |

Changes made during translation of these samples:

- In-line code is registered in a separate category (`inline_code` and is not translated) and enclosed in backticks when reported to the agent. The validation requirement is to preserve the original formatting. (prompt `translation-agent-10`).
- The description of the position of page notes is changed to "page margin" (previously, coordinate-based descriptions like "left margin" or "right margin" were used).

Haiku 5.5 testing (with memory) revealed three instances where the validation rules were too strict, resulting in the rejections of otherwise correct translations:

1. The translation added the original formula (e.g., "when $b$ is 0.002") and was rejected as "formula changed" - adding an existing formula is not considered an error, only adding a formula that wasn't originally there.
2. The `$` symbol within in-line code was treated as half of a dollar sign in the formula check. The in-line code should be removed before checking for formulas.
3. When a footnote marker was moved past a sentence break, the entire sentence was considered "missing" - if the entire block is present, only a warning is issued (`mark_moved`).

In addition, "English residue" no longer includes words within brackets, quotation marks, or parentheses (the preservation of original text for book names in humanities articles is correct).

After the changes:

| Sample | Blocks to Translate | Acceptable | Warnings | Rejected | Re-translated | Requests | Input / Output Tokens |
|---|---|---|---|---|---|---|---|
| conference | 110 | 110 | 0 | 0 | 4 | 9 | 710,000 / 130,000 |
| textbook | 81 | 80 | 1 | 0 | 0 | 8 | 430,000 / 80,000 |
| manual | 137 | 137 | 0 | 0 | 1 | 9 | 520,000 / 80,000 |
| essay | 64 | 58 | 6 | 0 | 13 | 13 | 850,000 / 160,000 |

The humanities article had a high number of re-translations: 6 blocks were due to long sentences being broken in the middle of the page (the model failed to place the break point), and 4 blocks were due to missing footnotes at the end of a page (re-translations fixed this).

The placement of sentence breaks in long sentences is a significant additional overhead for this type of text, and it may be possible to consider providing the model with the original words before and after the break point during re-translation.
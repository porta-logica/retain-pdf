> English translation of [docs/ops/planning/translation-agent/20261120-书里的边界情况.md](../../../../../../docs/ops/planning/translation-agent/20261120-书里的边界情况.md). The Chinese original is authoritative.

# Edge Cases Encountered in the Book

2026-11-20.

## Background

The user opened a Sonnet translation workflow for the task `20261120000035-8c802a` of "The Interloper" (209 pages, Haiku, translated by section).
The workflow generated 14 issues, ranked by the potential harm to the translation. Each issue was reviewed against the code and logs, and all were confirmed. Of these, 7 represent definite programming issues, which the user will address first. (Issues related to "meaning gates" and inter-section consistency will be addressed in the second batch, while those related to prompt conflicts, genre determination, and reasoning levels will be addressed in the third batch. Serial translation will be put on hold for now.)

## Seven Issues and Proposed Solutions

| Issue | Evidence (Verified) | Proposed Solution |
|---|---|---|
| The `$` sign for prices is being treated as a formula. | On page 178, "from $12.59 to $17" - the "to" is not translated. | `checks.CURRENCY_RE`: The `$` sign immediately followed by a number is likely a price. Before passing the text to the model, the `$` sign should be written as `\$` (which is recognized as a literal dollar sign). Add a check to ensure that the model does not miss the backslash. The `FORMULA_RE` should no longer treat `\$` as a formula boundary, and `$` should be checked in pairs to avoid mistaking escaped dollar signs. |
| Superscript numbers are sometimes being inserted with spaces in between. | In two instances, `$ ^{1 1} $` and `$ ^{2 8} $`, the spaces are not being removed. | `agent_flow.CITATION_SUPERSCRIPT_RE`: Allow a single space between digits in superscript numbers. |
| Only footnotes that are citations are being marked as untranslated. | Footnotes on page 4 (e.g., "35. Keenan 2013, xxiv.") are being returned as untranslated, even after multiple re-submissions of the original text. The task ends with a reminder that they are untranslated. | `checks.is_citation_only`: If a footnote consists only of the author, year, page number, or "Ibid.", returning it as the original text should not be marked as untranslated. When translating by section, if the English explanation line is completely removed, the entire section should be preserved (as it is a bibliography, not model-generated text). |
| Mixed usage of single and double quotation marks. | Throughout the book, there are 251 single quotation marks and 79 double quotation marks. | `checks.normalize_quotes`: In translated text, replace paired single quotation marks with " ", and replace single quotation marks used for citations with ‘…’. Do not modify quotation marks within formulas, code, or footnote markers, and do not modify single quotation marks that appear alone. |
| The system is not taking into account truncation when translating by section. | In page-by-page mode, the `stop_reason` is checked. In section-by-section mode, it is not. The shared request layer for the OpenAI API cannot retrieve the truncation flag. | `section.cut_paragraph`: For the section with the highest ID, if the translation reaches the `max_tokens` limit, or if the original sentence ends with punctuation but the translation does not, mark it as `truncated` and re-submit. |
| Headers are being treated as titles, and then not being reviewed. | The system identifies "[170] NOTES" as "[170] 注释" (notes), but no further review is performed. | `agent_flow.skip_back_matter`: If the number in a title exactly matches the page number being printed, it is a header and should be preserved in its original form (first check the PDF page number tag, then calculate the difference from the page footer). |
| The index at the end of the book is being translated as part of the main text. | On pages 201-203, the index is translated as "Keenan, Marie: 92-93", with the page numbers in English and the sorting completely out of order. | For the last quarter of the book, if a title such as "Index" appears, preserve the original text after that title (this book has 95 such sections). Translate the title itself. |
| Terminology is not being divided by chapter when translating by chapter. | When translating by section, the system does not consider the chapter when retrieving terminology. The translation method used in one chapter is being forced onto other chapters. | Use `Glossary.lookup` to retrieve terminology based on the chapter in which the section is located. |

Version: Check rules `translation-agent-checks-9`, section translation `agent-section-5`. Prompts have not been modified.

## Testing (Haiku, pages 172-185, using the original full-text approach)

- 6 requests, no re-submissions, no fallback mechanisms (for the official run, each section on these pages was re-submitted twice, and the last 4 sections were returned to the original text).
- For prices, the translation was "from $12.59 to $17". All 4 footnotes passed (the model translated the citation author's name as "Keenan, 2013, xxiv").
- The header "[170] NOTES" was preserved in its original form and was not included in the full-text translation. There were 0 single quotation marks and 138 double quotation marks. There were no remaining superscript formulas.
- There were 6 instances of "numbers may be lost", the same number as in the official run, and these were not introduced by this change. It now only records these as warnings and does not trigger a re-submission, which means they are in the second tier of "meaning gates."
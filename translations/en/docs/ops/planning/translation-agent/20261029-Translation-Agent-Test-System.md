> English translation of [docs/ops/planning/translation-agent/20261029-翻译agent测试系统.md](../../../../../../docs/ops/planning/translation-agent/20261029-翻译agent测试系统.md). The Chinese original is authoritative.

# Translation Agent Testing System (2026-10-29)

User: Let's build a testing system for the translation agent first, without initially imposing a word limit. The allocated resources should be sufficient. The code is located in `backend/pipeline/devtools/agent_lab/` (see the README for details). We will not be modifying the current official translation process. The input will be 3 pages of sample data from the OCR classification viewer (including the table of contents page and 2 pages of two-column text, containing 41 segments to be translated), using the `claude-haiku-5-5` model.

## Testing System

- The system will submit one entire page at a time. For each segment, the input will include the category, approximate location, original text, whether it needs to be translated, the continuation group, and relationships. Each page will also include the document title and section path.
- The model will return the translated text using a fixed-format tool call, preventing JSON errors.
- Each segment will be validated, and if it fails, it will be re-translated (a single request for each segment, and a complete re-translation for the entire continuation group).
- Offline report: The translated text will be overlaid on the original page, with the font size reduced in the browser. The goal is to shrink the font to 5.5pt, but even then, some text may not fit.
- Each request and response will be cached, making the results reproducible. There are 7 offline tests for the mock model.

## Four Rounds of Testing

| Prompt | Result | Findings |
|---|---|---|
| v1 | 39/41 segments passed, 4 requests | The model translated the first half of a paragraph that spans across pages, and then translated the second half again, repeating the ending – **content duplication**. This was not caught by the validation process. A short title "致谢" (Acknowledgments) was incorrectly identified as being truncated, and "level-2 → 二级" (level-2 -> secondary level) was incorrectly identified as having missing digits. |
| v2: Added checks for continuation group repetition, full group re-translation, and specified in the prompt "translate only your portion." | 40/41 segments, 5 requests | The prompt alone is not enough: the model often stops in the middle of a sentence and tries to complete it. After re-translation, only 9 characters remained in the second half of the sentence. |
| v3: Combined the continuation group into a single string, marked breakpoints in the original text using `[[BREAK]]`, and placed the same marker at the corresponding location in the translated text before resuming. | 41/41 segments, 7 requests | The model correctly segmented across pages and columns ("the pre-section (from the title to / keywords) and the main text are processed separately"). However, it missed one or two segments per page (e.g., captions, short titles), resulting in 4 additional re-translations. |
| v4: Included `required_ids` in the request to require verification before submission; re-translated any missing segments in a single request. | **41/41 segments, 3 requests, no re-translations**; caching is not required, as running the test twice yields the same result; each run takes approximately 24-30 seconds, with about 15,000 input tokens and 3,500 output tokens. | — |

The screenshot of the report shows that all 41 segments were placed within the original frame (no segments were omitted), and the references, footnotes, and numbering of "Figure 1," "Table 1," and "Algorithm 1" were preserved.

## Conclusion

- "Translating each segment separately" is unreliable. It is more reliable to **combine them into a single string and use breakpoints to resume**. This is different from the current official process, which "translates a complete segment and cuts it back based on the original text length ratio," with the cutting point determined by the model based on semantics.
- For requests for an entire page, a "mandatory list of IDs" must be included; otherwise, the model will miss segments.
- The validation process needs to check for duplicate content within the continuation group, as individual segment checks may not detect it.

## To Do

- Replace the input with real OCR data (`document.v1`) instead of sample data (currently, it only accepts sample data as the correct answer).
- Implement the functionality to have the agent shorten text when it doesn't fit (the report can already identify which segments don't fit).
- Translate tables, images (requires image analysis), and decide whether to translate algorithm blocks (for now, treat them as if they are not translated during testing).
- Ensure terminology consistency across pages: pass the translation from the previous page to the next page; handle longer documents (e.g., books).
- Compare the results side-by-side with the current official translation process for the same document.
- Render formulas in the report (currently, they are displayed as `$…$` in the original text).
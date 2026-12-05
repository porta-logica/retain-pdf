> English translation of [docs/ops/planning/toc-agent/20261125-线1：目录agent翻译.md](../../../../../../docs/ops/planning/toc-agent/20261125-线1：目录agent翻译.md). The Chinese original is authoritative.

# Line 1: Directory Agent Translation (Running in parallel with regular translation)

2026-11-25. This document outlines the implementation of the directory agent for Line 1, which runs in parallel with the regular translation process.  The user suggested, "The directory agent should run in parallel with regular translation."
The chosen approach reverses the usual process: instead of copying the title from the main text into the table of contents, the translation of the table of contents is determined first, and the main text titles are then aligned with the table of contents. This avoids waiting for the entire main text to be translated and prevents the need to rewrite translations later.

## What has been done

1. **New package `backend/toc-agent`** (`retainpdf-toc-agent`):  This package follows the structure of the table agent. The core component, `retainpdf_toc_agent`, uses only standard libraries, and is connected to `retainpdf_toc_agent_engine` (which handles model calls, translation requests, retrieval of entries and titles from `document.v1`, and caching).
    - A book's table of contents is translated in one go: The same source text is queried only once, with a maximum of 80 entries per segment. The model returns a response in the format `{"translations": [{"k", "zh"}]}`.
    - Each entry is checked: Entries are rejected if they are empty, not translated (original text with more than two words has no Chinese translation; names and abbreviations of single words can be retained), contain numbers that are not present in the original text (e.g., chapter numbers and page numbers mixed in), are missing numbers, are too long, do not follow the terminology table, or are written on multiple lines. Rejected entries are returned with the reason for rejection, and the process is repeated up to 3 times. Entries that still fail to pass are not translated.
    - Main text titles are aligned with the table of contents:  `heading` and `document_title` (chapter titles from GLM-OCR) blocks use the same translation as the corresponding entries in the table of contents if the original text is the same. When comparing, case, whitespace, leading/trailing punctuation, and accents (e.g., "ö" is separated into "o" and a separate diacritic) are ignored. Prefixes such as "1.2", "Chapter 1:", and "Appendix A" are removed before comparison. The translation for entries with these prefixes will be "1.2 Translation", "Chapter 1: Translation", and "Appendix A: Translation", respectively.
2. **Backend: Pre-defined translations** (`retainpdf_translation/workflow/fixed_translations.py`).  The translation request now includes `fixed_translations_fn`. This function is called in a separate thread during plan creation, along with domain recognition and pre-translation preparation, and is executed before the engine starts translating. The results are written to the `metadata.fixed_translation` field of the block and are pulled into the entry via the metadata bridge during extraction (this is also added to the rendering replica). The `core/execution_policy.item_fixed_translation` reads this value:
    - Regular translation:  This is treated as a direct result of not sending a translation request (similar to the direct translation of individual conjunctions and dictionary terms, using `fast_path_fixed_translation`).
    - Translation agent:  `BlockInput.fixed_translation` prevents the defined title translations from being overwritten.
    - Only blocks that form a single translation unit are provided with pre-defined translations. Segments and blocks containing formulas are translated independently.
    - The hash of the pre-defined translation is included in the translation checkpoint fingerprint (`fixed_translations_sha256`); if no pre-defined translation is available, the parameters and byte values are the same as before.
    - If a pre-defined translation fails, only a log message is generated, and the translation proceeds as normal.
3. **Pipeline switch** `translation.toc`:  This switch can be set to `translate` (default, same as before) or `agent`. When set to `agent`, `translate/toc_stage.py` passes the directory agent to the translation request.
    - Results and cache: `translated/toc-agent.v1.json` (if the input is the same, the cached version is used directly; failed requests are not cached). The usage is recorded as `toc_translation`.
    - The task parameters on the Rust side have not yet been updated with this key (tasks created through the interface currently cannot use `agent`), and this will be added when the default is defined.

## Testing (Haiku, local, minimal cost)

- `20261125022856-16ddda` (3-page table of contents, entire process: splitting entries -> translation -> `rpr_fit` layout): 62 entries were translated in a single request (approximately 3.6k tokens), with 0 rejections.
    - In the regular translation process, all 62 entries used pre-defined translations and no requests were sent. This ensures that the same word has the same translation throughout the book (previously, the same English word could have two different translations when translated individually). The layout process is the same as the first step.
- For 6 other books, only the directory agent was run (copying the document, splitting entries at the text layer, without creating task directories):

| Task | Entries | Requests | Rejections | Matched Main Text Titles |
|---|---|---|---|---|
| 20261125011331-d4f8c4 | 19 | 1 | 0 | Chapter titles all matched (`document_title`) |
| 20261107112510-8e0722 | 12 | 2 | 0 | 5 |
| 20261102084544-02eb34 | 23 | 1 | 0 | 10 ("Chapter N:", "Appendix A:") |
| 20261102003842-3bfb0b | 348 | 4 | 0 | 326 / 351 |
| 20261102054308-d41f5f | 83 | 3 | 15 | 60 |
| 20261102093422-80c3ad | 98 | 6 | 51 | 41 |

The rejections were due to **incorrect splitting of entries in the first step**: For task d41f5f, the table of contents used dotted lines ("...") and chapter numbers in the format "4-2", and an entire page of entries was combined into a single entry. For task 80c3ad, the page numbers were not extracted and remained in the title. The directory agent's checks rejected these entries (due to mismatched numbers), and these entries were then passed to the regular translation process, which would not make them worse. The rule for fixing the entry splitting is "examine 13 books individually".

## Not yet implemented

- The default is still `translate`; whether to change it to `agent` and whether to add this key to the Rust task parameters will be determined by the user.
- Table of contents pages from scanned documents (no text layer, entries not extracted): Entries will be recognized from screenshots.
- Rules for the first step of entry splitting: Handling dotted lines, chapter numbers in the format "4-2", and tables of contents where page numbers are not in the right-hand column.
- When translating based on OCR output, the main text titles on subsequent pages are not available for pre-defined translations.
> English translation of [backend/toc-agent/README.md](../../../../backend/toc-agent/README.md). The Chinese original is authoritative.

# retainpdf-toc-agent

The RetainPDF table of contents agent: Processes the entire table of contents of a book at once, checking each entry. Titles in the main text that have the same name are translated using the same translation.
The solution is described in [Agent translation and formatting for tables of contents](../../docs/ops/planning/toc-agent/20261125-User-Decision-Agent-Translation-and-Layout-for-Tables-and-TOCs.md).

## How to Run

Synchronized with regular translation: When a task's `translation.toc` is set to `agent`, the pipeline (`retainpdf_pipeline/translate/toc_stage.py`) provides the translation request with a `fixed_translations_fn`. At the beginning of the translation, the base system (`retainpdf_translation/workflow/fixed_translations.py`) calls this function in a separate thread, running it concurrently with domain identification, and waits for it to complete before the engine starts translating. It returns a dictionary {block number: fixed translation} – the translations for table of contents entries ("chapter number translation") and matching titles in the main text are written into the block's metadata. Both engines then refrain from sending further requests.
If it fails (due to network issues, incorrect API keys, or incorrect model responses), it only logs the error and continues the translation as if the function were not present.

1. Extract entries: Table of contents entries are extracted as text layers during normalization (`structure_role = toc_entry`). Entries containing formulas or those that should not be translated are skipped.
2. One round: The same source text is queried only once (e.g., "References" appears at the beginning of each chapter). The model returns `{"translations": [{"k", "zh"}]}`. Each entry is checked individually (for empty entries, untranslated entries, entries containing numbers not present in the original text – chapter numbers and page numbers mixed together, missing numbers, entries that are too long, entries that do not follow the glossary, or entries written on multiple lines). If an entry fails the check, the reason is returned, and the entry is resubmitted. A maximum of 3 rounds of checks are performed. Entries that still fail to pass are not translated.
3. Main text headings: If the original text is the same (ignoring case, whitespace, and leading/trailing punctuation), the same translation is used. If the heading includes a chapter number, the chapter number is preserved in the translation.
4. Results and cache: The results are stored in `translated/toc-agent.v1.json`. If the input is the same (entries, headings, glossary, model, prompt version), the process can be resumed directly, and the fixed translations remain unchanged. Fixed translations are not included in the translation checkpoint fingerprint (starting November 26, 2026; previously, the entire book would be re-translated if the table of contents agent failed for the first time and then succeeded on a retry).

The package contains two Python packages:

- `retainpdf_toc_agent`: Core functionality (looping, checking, heading comparison, and the format contract `contract.py`). It uses **only standard libraries** and is currently under testing.
  `translate_toc(entries, headings, chat_fn=…, glossary=…)`: The `chat_fn(messages, *, purpose, response_format)` function returns a `ChatResult` or a string.
- `retainpdf_toc_agent_engine`: Provides the interface for connecting to the translation base. The `toc_chat_fn` function receives the translation base's `request_chat_content` function (using the same retry mechanisms, protocols, Rust executor, and usage tracking). It records the stage as `toc_translation`. The `toc_fixed_translations(document, …)` function extracts entries and headings from `document.v1` and reads and writes to the cache.

## To Do

- Table of contents pages from scanned documents (without text layers, where entries have not been extracted): Recognize entries by analyzing screenshots of the pages (the executor can already receive images).
- When translating with OCR (`ocr_stream_dir`), the main text headings on pages that are received later cannot be linked to the fixed translations (the table of contents is on the first few pages, but the entries are still present).

## Testing

```bash
python -m pytest backend/toc-agent/tests
```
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

- `retainpdf_toc_agent`: Core functionality (looping, checking, heading comparison, and the format contract `contract.py`; context recognition is in the subpackage `context`). It uses **only standard libraries** and is currently under testing.
  `translate_toc(entries, headings, chat_fn=…, glossary=…)`: The `chat_fn(messages, *, purpose, response_format)` function returns a `ChatResult` or a string.
- `retainpdf_toc_agent_engine`: Provides the interface for connecting to the translation base. The `toc_chat_fn` function receives the translation base's `request_chat_content` function (using the same retry mechanisms, protocols, Rust executor, and usage tracking). It records the stage as `toc_translation`. The `toc_fixed_translations(document, …)` function extracts entries and headings from `document.v1` and reads and writes to the cache.

## Symbol tables (2026-11-29)

A paper's symbol table (Nomenclature / Notation / List of Symbols / Abbreviations) is replaced in place just like the table of contents: the descriptions are translated, and the translated names are also treated as this book's terms.
The plan is in [User decision: in-place replacement of symbol tables and terms](../../docs/ops/planning/toc-agent/20261129-User%20Defined%20-%20In-Place%20Replacement%20of%20Symbol%20Tables%20and%20Terminology.md).

- It follows the same switch `translation.toc = agent` and the same `fixed_translations_fn`: the table of contents and the symbol table are translated separately, and if one fails it does not drag down the other.
- Extract entries: symbol table entry blocks split out from the text layer during normalization (`structure_role = symbol_entry`, pipeline `ocr/document_schema/symbol_pages.py`);
  only the description is translated (`symbol_entry_description`, without the unit); symbols and units are given to the model only as reference. Entries whose description contains a formula are already marked as not to be translated during normalization.
- Core `translate_symbols(entries, chat_fn=…, glossary=…)` (`symbols.py`, prompt `symbol_translate.v1`): the same description is queried only once;
  the checks are the same as for the table of contents (is Chinese, no numbers lost or added, not too long, follows the glossary), at most 3 rounds. Wiring: `symbol_fixed_translations(document, …)`;
  results and cache in `translated/symbol-agent.v1.json` (separate from the table of contents cache); request label `toc-translate-symbols`, usage still recorded in the ledger as `toc_translation`.
- After the fixed translations are handed to the translation base, the base treats "description source text → translated name" as this book's terms (`retainpdf_translation/workflow/fixed_translations.book_terms`;
  source texts already in the user's glossary are not added), so they are in the translation context before the main text starts being translated.

## Context recognition (R2, 2026-11-28)

In-place replacement only swaps the text of headings, so it first has to work out which text fragments belong to the same entry and what each fragment is. The plan is in
[R2: the context recognition agent](../../docs/ops/planning/toc-agent/20261128-R2%20-%20Context-Aware%20Agent.md).

- Before translation starts (pipeline `translate/toc_context_stage.py`): the pipeline produces a draft using the entry-splitting rules (`toc_pages.page_draft`: each fragment's role
  title / number / label / leader / page / author / header / other and which entry it belongs to; blocks the rules don't recognize also get candidates). For scanned documents (no text layer, or the text layer
  is invisible), rapidocr detects text lines on the image to use as boxes (`toc_scan_lines.py`; boxes and fragment ids are drawn on the screenshot); if rapidocr is not installed, that page is skipped and the reason recorded.
- Core `retainpdf_toc_agent.context`: computes "uncertain" signals (few entries, few page numbers, page numbers going backwards, two columns, page numbers on the left, many font families, unrecognized author lines,
  multi-line entries without page numbers, scanned document, mismatch with main text headings, rejected by the translation check, not recognized by the rules). On 2026-11-29 the user decided "let the model look at the boxes in a loop on every page": **in the model tier every page is queried**,
  and the signals are only hints (`hints`: 「规则觉得这里可能有问题：…」 ("The rules think there may be a problem here: …")). The model looks at the screenshot and line fragments and may only change roles and membership via tools (`set_role`, `merge`, `split`, `attach`, `keep`, `set_level`, `continue_from_prev_page`,
  `move` (orders entries; in two columns left first, then right), `not_toc`, `done`, `give_up`); each change is checked, at most 3 rounds; if it fails, the rule draft is used, and if the rule draft also fails, the whole page keeps the original text.
  On scanned documents, page numbers misrecognized by OCR (in the page number column, short like a number) still count as page numbers; for index pages the prompt has the model answer `not_toc` directly (prompt `toc_context.v3`).
  R3 (2026-11-29): Haiku ran 15 pages, 21 requests, about 250,000 input tokens; results are in the plan document.
- Wiring `retainpdf_toc_agent_engine.context`: whether the text layer is visible, screenshots (long side 1400 pixels, with line numbers overlaid), results and cache in `translated/toc-context.v1.json`
  (same input is replayed without calling the model again); request label `toc-translate-context`. Changed entries are written back to the normalized document by the pipeline (`toc_pages.apply_toc_context`),
  with the same fields as when splitting entries, plus `toc_entry_keep_original`, `toc_entry_author_lines`, `toc_entry_text_layer` and others.
- Sub-switch `RETAINPDF_TOC_CONTEXT` (under `translation.toc = agent`): `off` (default; not enabled before the R3 measurements) / `rules` (only records signals, sends no requests) / `model` (queries every page).

## To Do

- Symbol tables are not yet wired to the context recognition model (tables the rules are unsure about — no separators, two columns, lines missed by OCR — are currently left untouched as a whole).

- Table of contents pages from scanned documents (without text layers, where entries have not been extracted): Recognize entries by analyzing screenshots of the pages (the executor can already receive images). Context recognition uses line boxes detected by rapidocr and does not recognize entries from the image.
- When translating with OCR (`ocr_stream_dir`), the main text headings on pages that are received later cannot be linked to the fixed translations (the table of contents is on the first few pages, but the entries are still present).

## Testing

```bash
python -m pytest backend/toc-agent/tests
```
> English translation of [docs/ops/planning/table-translation/20261112-表格翻译方案.md](../../../../../../docs/ops/planning/table-translation/20261112-表格翻译方案.md). The Chinese original is authoritative.

# Table Translation Plan

**Status:** Defined (The first draft was pointed out by the user as "too simplistic," so this draft was rewritten; the third item in Section 8 has been defined by the user). Each branch in Section 7 will be addressed sequentially.
**Date:** 2026-11-12
**Scope:** Pipeline (table understanding, translation, and placement), translation agent package, a new switch for creating tasks, translated table text on reading pages; the frontend interface will be handled by the frontend team.

## 1. Why and What

The main text is already translated into Chinese, but the tables are still in English. The user has decided that table translation should precede layout agent processing, **and that this should be handled by an agent**.
(Layout agent is on hold, see [layout-agent](../layout-agent/README.md)).

## 2. Current Situation (Code verified line by line)

- **OCR provides tables as a single HTML block** (rows, columns, merged cells), **without specifying the position of each cell on the page**, but rather as a single frame for the entire table (document.v1 `type=table`, `bbox_precision=block_fallback`). MinerU also provides screenshots of the tables (`provider_image_paths`).
- **Translation of the entire block is skipped**: `policy.translate=false`, `provider_non_text:table` (`retainpdf_translation/core/classification.py`).
  Table titles and captions are translated as usual.
- **Tables in PDF and Word documents are in the original language**: The rendering process does not modify the table frames; Word exports the table as a "background image of the original page + text boxes in the layout layer" (`retainpdf2doc/src/body.mjs`). The table follows the PDF; a table exists in Word only if it exists in the PDF.
- **Reading Page**: Translated table text is displayed in floating boxes based on the region, reading the `translated_markdown` fields (e.g., `reader_regions/value_extract.rs`).
  The floating boxes can display the entire translated table without waiting for the PDF to be placed.
- **Model Requests**: The Rust model executor can only receive text messages. The translation agent package sends requests independently and already uses strict tool calls (`call_tool`, `strict_tool`).
  Adding image support is possible but would only use the Anthropic protocol.
- **Reusable Components**: The code can reuse the text layers' words and positions (`get_text("words")`), measure the original text size (`title_source_size.py`), cover the original text (`render/source/cleanup`), handle text shrinking (`rpr_fit`, Typst approach), create a translation list / single-item modification (PATCH) / re-translation, and editor events.

## 3. Challenges (Omitted in the first draft)

### 3.1 Table Recognition: OCR structure cannot be directly trusted

- OCR's HTML can be inaccurate: missing cells, incorrect merging of cells, misaligned columns, multi-level headers compressed into one, two adjacent tables recognized as one, diagrams recognized as tables.
- **Tables are often images**: No text layer exists, so cell positions and the original text can only be obtained from the image.
- Rotated tables (landscape orientation), **tables that continue on the next page** ("Table 2 (continued)"), and very long tables (hundreds of cells).

### 3.2 What to Translate and How

- To be translated: table headers, row labels, text cells. Not to be translated: numbers, units, sample codes (`SB-3`), chemical formulas, abbreviations defined in the table notes, `n.d.`, `N/A`, and `—` (a rule needs to be defined for how to handle these).
- **Footnotes and inline formulas** within cells, as well as chemical formulas, must be preserved and treated accordingly.
- Table headers containing units: `Temperature (°C)` should be translated to `温度 (°C)`.
- **Consistency**: The same terminology in the main text, table headers, and other tables must have the same translation; the meaning of abbreviations is often written in the table notes, so they must be considered together.
- For long tables that cannot fit on a single page, they must be divided into segments, but the table header must follow each segment.

### 3.3 Placement in PDF

- Chinese characters are wider, and columns are very narrow. **The line height is fixed** and cannot be increased.
- **The font size must be uniform throughout the table** (each cell should not be shrunk individually, as it looks messy); the alignment must be preserved (left, center, right, or decimal point alignment).
- Table lines and background colors must not be covered. **The text in number cells must not be modified** (to maintain alignment and reduce errors).
- For tables that are images, the original text in the cells must be removed (replaced with the background color) before adding the translated text.
- If the translated table still doesn't fit, there should be multiple fallback options, rather than simply abandoning the translation.

### 3.4 Product

- Table translations should appear in: PDF, Word (following the PDF), reading page floating boxes, and copy-paste functionality.
- Users should be able to modify individual cells (using single-item modification), see which tables have been translated and which have not, and understand the reasons why.
- Progress tracking, resuming (restarting without repeating the cost), and cost calculation (hundreds of tables per book).

## 4. Overall Design: Three Layers + One Agent

```
OCR HTML ─┐
Text Layer Words ──┼─► ① Table Model `table.v1` ──► ② Table Agent Translation ──► ③ Placement
Table Screenshot ────┘ (structure, cell roles, content types, confidence) (translated cell text attached to the model) PDF/Word: Overlay on original → Re-layout entire table → Preserve original table
                                                                    Reading Page: Entire translated table (no need to wait for PDF placement)
```

### 4.1 ① Table Model `table.v1` (one file per table)

- Grid: Cell number, spanning rows/columns, **role** (header / row label / data / empty), **content type** (text / number / unit / chemical formula / formula / mixed).
- Geometry: Frame for each cell and original text size (obtained from the text layer; `geometry=none` for image tables), alignment, approximate position of table lines and background colors.
- Source and Confidence: Structure from OCR HTML, text layer, or agent-corrected from the image; alignment ratio.
- Initial Merging: OCR HTML defines the structure, the text layer defines the position and original text, and any cells that do not match are flagged. **Only cells that do not match or have no text layer should be evaluated by the agent** (to save costs and allow for reproducibility).

### 4.2 ② Table Agent (one task per table, with a limit on the number of iterations)

The agent does not directly modify files but performs actions through tools. The tools are deterministic code:

| Tool | Description |
|---|---|
| `view_table` | Displays the table screenshot (provided by MinerU or extracted from the original PDF). |
| `read_table` | Reads the table model (grid, role, content type, and cells that do not match). |
| `read_context` | Reads the table title, table notes (including abbreviation definitions), and paragraphs in the main text that reference the table. |
| `lookup_terms` | Checks the terminology table and the already translated terms in the main text and other tables. |
| `fix_structure` | Submits structural corrections (merging/splitting cells, modifying header levels), but only for cells that do not match. |
| `try_fit` | Attempts to fit the translated text and returns whether each cell fits and what the uniform font size for the entire table would be. |
| `submit` | Submits the translated text for each cell (`{cell: translation | keep}`), with code validation to ensure that no cells are missing, the original numbers are preserved, the footnotes and formulas are not corrupted, and the translation is consistent within the same table. |

- Limit: A maximum number of iterations per table (initially set to 6), and a token limit. If either limit is exceeded or validation fails, the original text is preserved for the entire table, and the reason is recorded in the report.
- Rules before model: Cells containing numbers, units, and chemical formulas are initially marked as `keep`, and the agent can override this, but must provide a reason.
- Long tables: Break down into rows and pass each segment to the agent, including the table header and any already defined translations.
- **Cross-table consistency**: A shared "table terminology memory" is used for tables in the same book (reusing the translation agent's memory mechanism) so that translations of later tables can access translations of earlier tables.
- Engine (user-defined: **must support all protocols**): The table agent is placed in the **translation package** and uses the shared model request layer (`request_chat_content`, which also supports the Rust executor), not in the translation agent package that only uses Anthropic. The loop uses the pattern of "the model returns a JSON action per round, and the corresponding tool is executed based on the action" to avoid reliance on any specific native tool calls, so it can work with OpenAI, OpenAI Responses, and Anthropic, and will stop immediately if the key is invalid, log request logs, and track usage.
- Precondition: The shared model request layer must first support images (Section 7, T2) - Python request bodies with the three protocol-specific image formats, the Rust model executor message must be segmented as "text + image" (only adding, not changing), and the cache key and request logs should only record the hash of the image. If the model does not support image processing (service provider error), the table will be returned as a text-based table (table with a text layer) or the entire table will be preserved (image-based table), and the reason will be recorded in the report.
- Model: Only Haiku (`claude-haiku-5-5`) is used for testing, and qwen3.8-flash is used for text-based tables.

### 4.3 ③ Placement (Try in order, move to the next tier if the previous one fails)

1. **Overlay on Original**: Only the original text of the cells to be translated is covered; the text in number cells is not modified; the entire table has a uniform font size (taking the largest size that allows all cells to fit, but not less than the minimum), and the alignment is preserved.
2. **Re-layout Entire Table**: If the table cannot fit using the original overlay method, or if it is an image-based table, a new Chinese table is created within the original table frame (lines and background colors are approximately the same), but the structure may change.
3. **Preserve Original Table**: If the table still cannot fit even after re-layout (or if the structural confidence is too low), the original table is preserved, and an optional Chinese translation table can be added below it (depending on available space).

The report will indicate which tier was used for each table and why. The translated table on the reading page is independent of the placement process and is only available if step ② is successful.

### 4.4 Interfaces and Data (Only additions, no changes)

- Add `translation.tables` to the task creation: `keep` (default, no change in behavior) / `translate`. Change the default after the evaluation meets the requirements.
- Output: `table.v1` (one file per book, containing the model, translations, which tier was used for placement, and the reasons).
- Translation List: Each translated cell has an entry (`<table block_id>:<cell number>`), with a list of existing translations and the ability to make single-item modifications and re-translations. The entire translated table (`translated_markdown`) is added to the table block (used directly by the floating box on the reading page).
- Quality Report: Number of tables translated, distribution of each placement tier, number of tables with the original text preserved and the reasons; the table agent's progress is included in editor events.
- Resuming: The results for each table are cached based on the table content hash, so restarting does not incur repeated costs.

## 5. Evaluation

- **Initial Assessment**: On existing task outputs (read-only, not submitted), statistics are collected on the average number of tables per book, the distribution of text-based and image-based tables, and the percentage of OCR structure errors. The initial assessment determines which type of table to prioritize.
- Evaluation Set (only uses examples in the repository and public papers, not user files): Simple tables, multi-level headers, merged cells, tables with chemical formulas and units, tables with footnote superscripts, narrow columns, long tables, and tables that continue on the next page. Each category has several examples, with "should be translated / not translated" and reference translations.
- Layered Metrics: Structure accuracy (cells, header levels); accuracy of "should translate / not translate" judgments; **100% preservation of numbers**; consistency of terminology; distribution of placement tiers; uniformity of font size throughout the table; and final visual inspection by a human.
- Replay: The model responses are recorded and replayed offline to allow for code modifications without incurring costs (reusing the translation agent's testing system).

## 6. What Not To Do

- Do not modify the structure or semantics of tables (no adding or deleting rows or columns); the agent can only correct errors in the OCR recognition.
- Do not translate the text in images; this will be handled separately.
- Do not perform translations within formulas.

## 7. Branches (A useful result is achieved at each step, and you can stop at any step)

| Step | Task | Behavior Change | Completion Indicator |
|---|---|---|---|
| T0 | Initial Assessment + Evaluation Set | None | Statistics on table types, OCR structure error rate are available; the evaluation set is fully annotated. |
| T1 | Table Model `table.v1`: Merging OCR HTML and the text layer, roles, content types, and confidence. | No new outputs. | Structure accuracy and mismatch rate on the evaluation set. |
| T2 | Model Request support for images: Python request bodies for the three protocols, segmentation of the Rust model executor message, and caching keys and request logs for image hashes. | No actual image processing. | Successful image processing with a real model for each of the three protocols (paid real-world test after asking the user). |
| T3 | Table Agent: JSON action loop, tools, validation, cross-table terminology memory; image-based structure verification; translated text attached to the table model and the translation list; `translation.tables` switch defaults to `keep`. | The switch is enabled for translation. | Accuracy of "should translate / not translate" judgments, 100% preservation of numbers, consistency, and accuracy of structural corrections. |
| T4 | Reading Page: Translated table text is displayed on the reading page, and the floating box and copy function work. | The switch is enabled for translation. | The frontend can display the translated table (floating box reads existing fields) without changes. |
| T5 | PDF Placement: Overlay on the original (uniform font size for the entire table, no modification of number cells, preservation of alignment) → Re-layout of the entire table (including image-based tables) → Preservation of the original table. | The switch is enabled for translation. | Distribution of each placement tier, and human visual inspection. |
| T6 | Segmentation of long tables, merging of translations for tables that continue on the next page, and optional inclusion of a translation table below the original table. | The switch is enabled for translation. | Achievement of the target metrics for each table type. |
| T7 | Interfaces and Frontend: Adding the switch to the contract, quality report, and handover to the frontend team; changing the default to `translate` after the evaluation meets the requirements. | The default is to translate tables. | The user has reviewed the evaluation results and given approval. |

## 8. User-Defined (2026-11-12)

1. If the translated table does not fit using the overlay method, **re-layout the entire table** (the appearance will change); if re-layout is not possible, preserve the original table.
2. **All protocols must be supported** for image processing. Therefore, the shared model request layer must first support images (T2), and the table agent must use the shared request layer.
3. **The reading page should display the translated table text first**, and PDF placement should come later.
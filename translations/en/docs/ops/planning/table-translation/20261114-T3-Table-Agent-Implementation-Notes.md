> English translation of [docs/ops/planning/table-translation/20261114-T3表格agent实现记录.md](../../../../../../docs/ops/planning/table-translation/20261114-T3表格agent实现记录.md). The Chinese original is authoritative.

# Translation of Tables: Implementation Log for the Table Agent (Focusing on Text)

**Date:** 2026-11-14
**Code:** Translation package `backend/translation/retainpdf_translation/services/tables/` (agent, validation, terminology management, full table translation, model invocation),
Pipeline `backend/pipeline/retainpdf_pipeline/translate/tables_stage.py` (translates tables after translating the main text).
**Configuration:** Create a task `translation.tables`: `keep` (default, no change in behavior) / `translate`.

## What was done

Following section 4.2 of the plan, we initially focused on the text-only version (in the order defined by users 11-12: T1 -> T3, focusing only on text -> T4, reading the page -> T5, returning to the PDF, moving the image afterward):

- **Looping:** A limited number of loops for each table (6 rounds). In each round, the model returns a JSON action, and the code executes:
  - `lookup_terms`: Checks for existing translations in this book.
  - `submit`: Submits the translated text for the grid (either the translation or `keep`), and optionally submits "terminology that should be standardized throughout the entire book."
  This does not rely on specific native tools; it can use openai, openai_responses, and anthropic.  The request uses the shared `request_chat_content` for translation and works with the Rust executor (opening a stable unit range for each request).
- **Rules first, then model:** The table model identifies numbers, chemical formulas, numbering, and blank cells as "do not translate" (`=`), and passes text cells to the model for translation (`?`). The model can also translate cells marked as `=` if desired, and the translation will still pass validation.
- **Cell-by-cell validation:** (If a cell fails validation, the reason is provided, and only those cells are re-submitted): Numbers are kept as is (quantity and value). `<sup>`/`<sub>` content is kept as is.  If the translation is marked as `keep`, the Chinese version must be present in the translation. If the original text is the same, the translation should also be the same. If, after the maximum number of rounds, some cells are still not translated, the **entire table is kept in its original form** (not partially translated).
- **Tables with unreliable structure are skipped:** Tables marked by the table model as `ocr_html_missing`, `no_text_layer`, `columns_not_found`, or `row_swallows_rows` are skipped. The decision to process them is made after viewing the image (T2).  In T1, these flags can identify tables with structural errors based on PaddleOCR (5/5) and GLM-OCR (3/5).
- **Long tables are segmented:** If the number of cells to be translated exceeds 80, the table is split into rows. Each segment includes the table header (the first segment includes the table header, and subsequent segments only display the translated table header).  If a cell in a segment is the same as the corresponding cell in the previous segment, it is directly carried over and no new request is made.
- **Terminology management (one file per book):** Task terminology table > 正文翻译的 `job-memory.json` > Previous tables; lower-level entries override higher-level entries. Known translations that appear in the table text are directly included in the prompt, and others can be looked up using `lookup_terms`.
- **Output:** `translated/tables.v1.json`:  For each table, this file contains the table model information, the results (original text, translation, who provided the translation), the number of rounds, and the full table translation in HTML format (preserving rows and columns). This file is written once after each table is translated.
- **Resumption:** For the same table (same engine, same prompt version, same cells, same table headers and notes), the results from the previous run are used directly. Tables that failed due to request errors are retried.
- **Errors:** If the upstream server rejects the request (401/402/403), the entire task is stopped. For other request errors, only the original text of the problematic table is kept ( `request_failed:<error type>`).
- **Usage:** The request tag is `table-translate`, the stage is `table_translation`, and "Table Translation" is displayed on the usage page.

Table headers and notes are extracted from the `table_caption` and `table_footnote` blocks that are immediately adjacent to the table in the `document.v1` file (the table notes often contain definitions of abbreviations).

## Not included in the translation plan

As mentioned in section 4.4 of the plan, each cell should be represented by a separate entry in the translation list (`<table block_id>:<cell number>`) for easy reuse and modification. This was not implemented in this version: Each record in the page translation file (`translated/page-NNN.json`) has a complete set of fields, and the rendering, quality control, and reading page all read it.  Including cell records would introduce too much complexity.  Instead, `tables.v1.json` is created first, and the reading page (T4) directly reads from it.  Single-cell modifications and re-translations will be addressed after the reading page can display the translated table.

## Evaluation

- Offline testing: 9 test cases for the table agent (cell rendering, validation, terminology lookup, full table preservation, skipping tables with unreliable structure, segmenting long tables, full table HTML generation, caching keys), and 4 test cases for the pipeline (using a single real table from the evaluation set: including table headers and notes in the prompt, running twice to reuse results, stopping if a key is rejected / only preserving the table if other errors occur, not processing tables without the original PDF).
- Real model evaluation script: `backend/pipeline/devtools/table_agent_eval.py`: 55 tables (GLM-OCR structure) are processed using the table model + agent, and each cell is compared to the ground truth for "translation vs. no translation" and "number preservation". The `--record` flag records the model's responses, and the `--replay` flag allows for offline re-running without incurring costs.

### Real model evaluation (2026-11-14, after user consent)

55 tables (GLM-OCR structure) are used for evaluation. Tables with the same number of rows and columns as the ground truth are compared cell by cell, totaling 5092 cells:

| | Accuracy of "Translate/Keep" | Translated when should not have been | Kept when should have been translated | Numbers preserved as is | Full table: Translated / Skipped / Kept | Requests | Tokens |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | **98.9%** | 24 | 34 | 791/791 | 49 / 6 / 0 | 70 (17 re-submissions) | 31.4 million |
| qwen3.8-flash | 93.5% | 183 | 148 | 746/746 | 47 / 6 / 2 | 83 (30 re-submissions) | 30.8 million |

Comparison: The table model, relying only on rules, suggests "translate/keep" with approximately 80% accuracy.

- The 6 skipped tables were identified by the table model as having an unreliable structure (5 with `row_swallows_rows`, 1 with `columns_not_found`), which matches the evaluation criteria.
- The errors with Haiku were mostly due to differences in annotation conventions: Table headers containing abbreviations like `EQE`, `CE`, and `PE` were translated to "outer quantum efficiency" and "current efficiency" (the ground truth considered keeping the abbreviations as is).
- In 12 cases, a cell should have been translated but was not (all in the same table), because the rule incorrectly identified it as a number cell and did not pass it to the model. There were also two cells where the original text was incorrectly extracted by the table model (a problem in T1).
- qwen3.8-flash sometimes translated entire rows as "keep" and translated `rt` as "room temperature" (the prompt says to keep abbreviations), and in two tables, it failed to translate all cells and the entire table was kept in its original form after 6 rounds.
- Conclusion: The Haiku model provides sufficient quality for text-only translation; qwen3.8-flash can be used, but its performance is significantly lower.

## Next steps

- The rule that incorrectly identifies cells containing "numbers + common words" (e.g., `37 and 105`) as number cells should be changed to pass them to the model.
- The criteria for whether to translate abbreviations in table headers (e.g., `EQE`, `PE`) needs to be defined (Haiku currently tends to translate them to the full term).
- T4: The reading page should read `tables.v1.json` and display the entire translated table.
- After viewing the image (T2): Handle tables with unreliable structure and tables without a text layer.
- Add the configuration option to the front-end interface: Display the effect on the reading page or PDF after the user has seen it.
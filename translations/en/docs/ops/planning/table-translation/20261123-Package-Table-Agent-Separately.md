> English translation of [docs/ops/planning/table-translation/20261123-表格agent独立成包.md](../../../../../../docs/ops/planning/table-translation/20261123-表格agent独立成包.md). The Chinese original is authoritative.

# Table Agent: Independent Package

**Status:** Plan, user has defined the direction (see Section 1), proceed step-by-step according to Section 6, and ask before each paid evaluation.
**Date:** 2026-11-23

## 1. User Requirements

The user wants us to develop a dedicated agent to handle table translation. They specified three key requirements:

1. **Replace T3 with a New Package:** Create a new package for the table translation agent (similar to `backend/translation-agent`). Migrate the validation and terminology memory features from the existing table agent (T3, located at `retainpdf_translation_classic/services/tables/`, approximately 700 lines of code) to the new package. Once the new package is stable, T3 will be removed, leaving only one table agent.
2. **Image-Based First Pass:** Use screenshots of the tables for initial review and structural adjustments. Use screenshots of the rendered table for layout verification.
3. **Claude-Haiku-5-5 for Evaluation:** Use `claude-haiku-5-5` for evaluation and testing. Always ask for user approval before incurring any costs.

## 2. Current Status and Roadblocks

| Layer | Current Status | Issue |
|---|---|---|
| T1 Table Model | OCR output: HTML + text layer. Accuracy: 97.3% / 94.7% for original text matching. | Only structural errors (e.g., `row_swallows_rows`, `columns_not_found`) are flagged.  No text layer for some tables (14% text converted to curves, 5% images). This results in missing original text for those cells. |
| T3 Table Agent | Only processes text. Uses a JSON-based iterative approach to process cells. Accuracy: 98.9% for translation determination using Haiku.  100% accuracy for numerical values. | Skips entire tables with unreliable structure (6 out of 55 tables in the evaluation set).  Does not display the original table structure. |
| T5 PDF Reconstruction | Uses rules and style definitions.  `rpr-table.js` engine rearranges cells based on the original table's borders. | Subscripts and superscripts are lost (e.g., LiFePO₄ → LiFePO4). Tables that cannot be rendered are retained in their original form.  Rendered tables are sometimes shorter than the original, leaving blank space. Automatic column width adjustments can sometimes consume all available space in a single column. |

Each layer handles a specific aspect, and problems often result in either "skipping" the table or "retaining the original table."  A comprehensive solution requires an agent that can handle the entire process, including image processing and structural modifications.

## 3. Workflow for a Single Table

A dedicated agent processes each table in a four-step iterative loop:

1. **Rule-based processing:** Rules are applied first.
2. **Rule-based verification:** If the rules fail, a model is invoked.
3. **Model-driven modifications:** The model can only make changes using predefined tools.
4. **Iterative Refinement:**  This approach, inspired by the table layout agent, emphasizes small, verifiable changes at each step (good/bad determined by rule checks, with image analysis as a supplementary aid).

1. **Table Reading:** The agent reads the table using the T1 table model, retrieves a screenshot of the original table (cropped to the table's boundaries, approximately 1000 pixels on the longest edge), table headers and notes, and relevant terminology from the document's terminology database.
2. **Structure Definition:** If the T1 table model does not flag any structural issues, the agent uses the defined structure directly. If structural issues are flagged, or if there is no text layer, the agent sends the screenshot and the current structure to the model. The model can only use structural modification tools:
   - `set_header_rows`: Defines header rows.
   - `merge_cells` / `split_cell`: Merges or splits cells.
   - `move_row_to_caption`: Moves a row to the table caption (when incorrectly treated as a row).
   - `set_cell_source`:  Fills in the original text for cells without a text layer (using image recognition).
   - The agent verifies the changes against the text layer (if available). If the text does not match, the agent reverts the changes.  A maximum of 3 rounds of modification are allowed; otherwise, the original table is retained.
3. **Cell Translation:** The agent iterates through the cells, similar to the T3 agent, using:
   - `lookup_terms`:  Retrieves translations from the terminology database.
   - `submit`: Submits the cell for translation.
   - Cell-by-cell verification: Checks for correct numerical values, proper handling of subscripts and superscripts, consistency in translations within the same table, and splits long tables into segments.
   - `search_book`: Searches the entire document for the original text and existing translations (a tool already available in the translation agent).  This step does not involve image processing and is therefore inexpensive.
4. **Layout:** The agent uses the A1-A5 components from the table layout agent ([layout-agent](../layout-agent/20261122-Table-Layout-Agent-Plan.md)):
   - **Rule-based rendering:** The agent first attempts to render the table based on predefined rules.
   - **Rule Check:** The agent checks if the rendered table is within the original table boundaries, if the text and numbers are correctly placed, if the subscripts and superscripts are rendered correctly, if the font size is at least 0.8 times the original font size, and if there are no single-character-per-line columns.
   - If the rules are satisfied, the agent uses the rendered output.
   - If the rules are not satisfied, the agent sends the original table screenshot, the rendered screenshot, and the list of failed checks to the model. The model can only modify the layout description using tools such as:
     - `set_columns`: Adjusts column settings.
     - `set_font`: Adjusts font settings.
     - `set_cell`: Adjusts cell settings (only allowed to add formatting).
     - `shorten`: Requests the model to shorten the translated text in a specific cell.
     - `keep_original`: Requests the model to retain the original formatting.
     - The engine then re-renders the table, and the checks are repeated. A maximum of 3 rounds of modification are allowed. The agent selects the best rendering based on rule scores.

**Output:**

- `translated/tables.v1.json`: Remains the same (read by the T4 reading page), but adds a new `agent` field to each table record, indicating the number of rounds used and the changes made in each step.
- `translated/table-layouts.v1.json`: Stores the selected layout description for each table and the results of each round of checks.  Only this file is used for rendering. Re-rendering does not invoke the model.

## 4. Package Structure

The package structure follows the pattern of the translation agent:

- `backend/table-agent`:  The main package.  Publishing name: `retainpdf-table-agent`.
  - `retainpdf_table_agent`: The core component. Contains the iterative loop, tools, validation, rule checks, and format handling (`contract.py`, only adds and does not modify).  **Uses only standard libraries** and is thoroughly tested.
    The core component receives the model calls, screenshots, and engine rendering as function arguments. It is not aware of the specific model being used or the files involved.
  - `retainpdf_table_agent_engine`:  Handles model calls from the translation base, terminology memory, PyMuPDF screenshot, and calls the `rpr-table.js` engine.  `extra: [engine]`.
- The pipeline `translate/tables_stage.py` is modified to call the new package. The T1 table model remains in the pipeline's `ocr/tables` module.  The connection converts the T1 model's output into the input format required by the core component.
- The agent runs in the same environment as the existing translation pipeline, after the main text has been translated (requiring the terminology memory from the main text). Screenshot functionality requires the original PDF.  Rendering requires the engine.  This step is already part of the pipeline.

## 5. Handling Image Requests

The Python model calling layer already supports image input (`model_wire.image_part`, supports three protocols), but the **Rust model executor only accepts text input**.  Image requests sent from the Python layer will result in an error.

Tasks that include "model connection" use the executor (`uses_model_executor`), which is common for tasks created through the UI. Therefore, the image fragment (request body, cache key, request log with the image hash, but not the content) needs to be added to the request body of the executor. This change does not affect the translation behavior itself.

## 6. Phased Implementation

| Phase | Task | Cost Involved |
|---|---|---|
| G1 | Create the package: Build the core framework and connection interface; Migrate the loop, validation, and terminology memory from T3 to the core (ensure offline testing passes with the same results as T3: `table_agent_eval.py --replay`); Modify the pipeline to call the new package; Remove T3. | No cost |
| G2 | Implement the rule-based layout section: Rule checks (A1), engine knobs `columns` / `noWrap` and `table-layouts.v1.json` (A2); Fix any rules that need modification (A3: restore subscripts and superscripts from the text layer, prevent line breaks in narrow columns, handle tables that cannot be rendered by reducing line spacing and margins). | No cost |
| G3 | Enable the Rust model executor to receive image fragments. | No cost |
| G4 | Implement the image-based sections: Structure definition (Section 3, paragraph 2) and layout loop (Section 4, model components); Use pre-recorded responses for offline testing. | No cost |
| G5 | Evaluate using Claude-Haiku-5-5: Evaluate the evaluation set (55 tables) + a regression set (7 tables), measuring the number of tables with correctly defined structure, the percentage of tables rendered correctly, the number of cells with lost subscripts and superscripts, and the overall cost. | **Requires user approval** |
| G6 | After meeting the evaluation criteria: Remove the "experimental" label from the "Translate Tables (experimental)" toggle in the frontend and decide whether to enable table translation by default. | User approval required |

Phases G1-G4 do not involve calling the model. Each phase can be integrated independently, and integration does not change the default behavior (the toggle is默认 `keep`).

## 7. Evaluation Metrics

- **Structure:** Measure the number of tables with unreliable structure (currently skipped, 6 out of 55) that are correctly processed. Measure the accuracy of image-based text recognition (compare each cell with the standard answer).
- **Translation:** Ensure that the translation quality is at least as good as T3 (correct translation determination, accurate numerical values).
- **Layout:** Measure the percentage of tables rendered correctly within the original table boundaries, the number of cells with lost subscripts and superscripts, the degree of font size reduction, and the amount of whitespace.  Also track the number of image requests and the number of tokens used.
- **Rule Checks:**  Before evaluation, manually label a subset of the evaluation set as "well-rendered" to determine how well the rule checks align with human judgment.  Fix any rules that do not align with human judgment before using the model as a judge.

## 8. Risks

- **Inaccurate Image-Based Text Recognition:** Errors in image-based text recognition can lead to incorrect data.  Ensure that numerical values recognized through image processing are verified against the OCR results.  Flag any cells with discrepancies and retain the original table.
- **Model-Induced Structural Errors:** Ensure that any structural changes made by the model are verified against the text layer.  Avoid completely rewriting tables.  Use only tools to make incremental changes.
- **Cost:** Most tables can be processed using only the rules.  Only use the model for tables that require more complex processing.  Measure the cost per table using the evaluation set and use this data to determine the default setting.
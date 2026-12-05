> English translation of [backend/table-agent/README.md](../../../../backend/table-agent/README.md). The Chinese original is authoritative.

# retainpdf-table-agent

This module provides a table agent for RetainPDF. The agent uses a looping process with a defined limit, checking each cell (numbers, superscripts, proper translation of text, consistent translation within the same table). If the defined limit is reached and not all cells have been processed, the entire table is preserved in its original form, without partial translation. For tables where the structure is deemed unreliable by the model, a screenshot of the original table is taken, and a structure tool is used to define the structure before translation. This process is documented in [Table Agent - Independent Package](../../docs/ops/planning/table-translation/20261123-Package-Table-Agent-Separately.md).

The package contains two Python packages:

- `retainpdf_table_agent`: This is the core package (looping, actions, validation, terminology memory, complete table translation, structure definition, and contract formatting via `contract.py`). It uses only standard libraries and is thoroughly tested.
  The model is invoked by the caller using the following function: `translate_table(table_model, chat_fn=..., memory=..., context=...)`, where `chat_fn(messages, *, purpose, response_format)` returns a `ChatResult` or a string. The prompts are located in `retainpdf_table_agent/prompts/`.
- `retainpdf_table_agent_engine`: This package handles the connection to the translation model. It uses the function `table_chat_fn(model=..., base_url=..., api_key=...)` to connect to the translation model's `request_chat_content` endpoint. It also includes retry mechanisms, protocol handling, a Rust execution switch, and usage tracking. The `table_screenshot_part(page, bbox)` function captures a screenshot of the original table (PyMuPDF pages are provided by the caller).
  To install, use the following command, which includes the "engine" extra: `retainpdf-table-agent[engine]` (the pipeline relies heavily on this).

The caller modules are: the table translation stage of the pipeline (`retainpdf_pipeline/translate/tables_stage.py`) and the evaluation script (`backend/pipeline/devtools/table_agent_eval.py`).

## Structure Definition (G4, `structure.py`)

The `fix_structure(table_model, source=StructureSource(...), chat_fn=...)` function is used to define the structure of tables that have text layers and where the OCR provides a grid. This function only modifies tables that have a text layer and a grid provided by OCR (`row_swallows_rows`, `columns_not_found`). Tables without a text layer or without a grid provided by OCR are skipped.

- The caller provides a `StructureSource` object, which includes the text for each row, a draft of the structure (the starting row and span of each cell, and the rows occupied by each table row in the text), and a `rebuild(draft)` function (used by the pipeline to re-extract the text from the text layer based on the modified structure and recalculate issues; located in `ocr/tables/structure.py`). The `screenshot()` function captures a screenshot of the original table (approximately 1000 pixels on the long edge). The original table is added to the user's message without modification.
- The model provides either an "edit" (a set of changes plus "done") or a "give_up" response for each iteration. The available tools are: `move_to_caption`, `split_row`, `confirm_rows`, `set_span`, `delete_cell`, `delete_column`, `merge_cells`, and `set_header_rows`. The structure provided to the model for each iteration is the structure from the previous iteration.
- After each change, the table is rebuilt and validated against the text layer. No text can be lost (either within a cell or moved to a caption or footer). If any text is lost, the change is reverted, and the reason for the reversion is provided. The table is considered successfully modified only after all rules have been passed (`row_swallows_rows`, `columns_not_found`) and no text is missing. The process is limited to a maximum of 3 iterations; if the structure cannot be defined within 3 iterations, the entire original table is preserved.
- The prompt version used is `table_structure.v1`. The cache key for tables with a defined structure includes the draft and the text layer fingerprint (`structure_fingerprint`), while the cache key for tables without a defined structure remains unchanged.
- The `purpose` parameter is set to `table_structure`, and the connection uses the label `table-translate-structure` (usage is tracked as part of table translation).

## Origin

This module was created on 2026-11-25 (G1) by porting the table functionality from `retainpdf_translation_classic/services/tables` (T3). The prompts, prompt version (`table_translate.v1`), and cache keys remain unchanged, and existing table caches are still used. Because the core component cannot import the translation model directly, a copy of the JSON parsing function from the model's response was created (located in `json_text.py`). The `tests/test_engine_wiring.py` file compares the results of the table agent with the results from the translation model using the same input. On the same day (G4), the structure definition functionality was added (see [Record of G4 Structure Definition Implementation](../../docs/ops/planning/table-translation/20261125-G4-Implement-Structural-Definition.md)).

## Testing

```bash
python -m pytest backend/table-agent/tests
```
> English translation of [backend/pipeline/retainpdf_pipeline/ocr/tables/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/ocr/tables/README.md). The Chinese original is authoritative.

# ocr/tables

## Responsibilities

The table model (Table Translation T1): Takes the OCR result of a table (document.v1's table block) and the original PDF page, and outputs a `table.v1` object.
The structure (rows, columns, merged cells) is derived from the OCR's HTML. The position of each cell and the original text come from the PDF text layer.  The object also includes information about content type, role, and suggested rules for translation ("translate" or "do not translate").
See the solution proposal at [Table Translation](../../../../../docs/ops/planning/table-translation/README.md).

## External Interfaces

- `build_table_model(block, page)`: Returns a `table.v1` dictionary.  Each cell in the `cells` list has attributes including: `id`, `row`, `col`, `rowspan`, `colspan`, `text`, `ocr_text`, `bbox`, `font_size`, `content_kind`, `suggested_action`, and `role`. The entire table object includes `confidence` and `issues`.
- `content_kind(text)` / `suggested_action(kind)`: Provides preliminary classification of content types (numbers, chemical formulas, enumerated items, text) and corresponding suggestions for whether or not to translate.
- `table_structure(block, page)` (in `structure.py`, used by the table agent, G4): Creates an initial draft of the table structure (starting row and column indices, and the number of text lines each row occupies).
  Also includes `rebuild(draft)`:  Reconstructs the table from the text layer based on modifications made by the agent. This recalculates issues and may include `suspect_rows` and `caption_lines`, which are then excluded to focus on the core table content. The initial draft is returned unchanged for reconstruction and is identical to the output of `build_table_model` (verified with a test set of 110 images).

## Implementation Details

1. `html_grid.py`: Converts HTML into a logical grid structure. The OCR process treats table headers and captions as the first and last rows and removes them (using `dropped_caption_row`).
2. `text_layer.py`: Extracts the text layer within the table frame, word by word, and assembles them into words, including superscripts and subscripts (small font sizes or slightly raised/lowered text fragments). Text is broken into lines based on the baseline.  Diagonal or vertical text (e.g., watermarks) is ignored. `symbol_fonts.py` replaces incorrectly rendered symbols with characters drawn on the page (each symbol is visually inspected and verified).
3. `assemble.py`:  Maps text lines to table rows (using dynamic programming). Column boundaries are determined by vertical blank spaces (areas with almost no text). If insufficient spaces are found, the table is split based on gaps. Each word is then placed into its corresponding cell based on its position.
4. `model.py`:  Combines the extracted information into a `table.v1` object (`assemble_table_model`, used for both table creation and structure determination).  If there are structural errors or rules that cannot be applied, they are flagged as `issues` (e.g., `empty_column`, `row_swallows_rows`, `unassigned_text_lines`, `row_without_text`, `columns_not_found`), and the table object is passed to the table agent for further refinement (the agent can fix `row_swallows_rows` and `columns_not_found`).

## What Not to Do

- Do not use the OCR text within cells as the original text (verified by a test set: approximately 40% of the time the OCR text does not match the original).
- Do not process tables without a text layer (e.g., tables that are vector graphics or images).  Mark these as `no_text_layer` and handle them visually later.
- Do not invoke models or write files.

## Performance Metrics

Scoring is based on a test set (`tests/fixtures/tables/`) using `backend/pipeline/devtools/table_model_eval.py`.  The tests in `devtools/tests/document_schema/test_table_model.py` are fixed and must not be regressed.
> English translation of [docs/ops/planning/table-translation/20261122-T5译文PDF放回表格.md](../../../../../../docs/ops/planning/table-translation/20261122-T5译文PDF放回表格.md). The Chinese original is authoritative.

# T5: Table Translation - Re-inserting Tables into the PDF (Re-arranging the entire table within the original frame)

2026-11-22.

## Why Now?

User 11-22: "Why can't the translated tables be displayed and formatted properly?"  After T4, the reading page's block interface already includes the translated table content. However, the tables in the translated PDF are still in the original language:
The main text rendering engine (using both the `rpr_fit` engine and Typst) treats tables as preserved elements and doesn't modify them.  The translated table content is only available in the `tables.v1.json` file.

## Approaches Tried and Abandoned

1. **Direct Character Replacement within Each Cell** (Approach Tier 1):  Replacing characters within each cell of the original table with the translated text, using a uniform font size across the entire table. This works for tables with a single row of cells, but is difficult to implement for tables with multiple rows of descriptive text (e.g., sample table 2):  line breaks are incorrect, punctuation ends up at the beginning of lines, and the vertical alignment is messed up.  User suggestion: "Use HTML rendering directly."
2. **MuPDF HTML Rendering (`fitz.Story`)**:  Does not support row spanning (`rowspan`), does not recognize table width, and renders tables 3 and 4 incorrectly.  It also embeds the entire Source Han Serif font, resulting in a 50 MB PDF for a single table.
3. **Writing Text Directly using PyMuPDF**:  Subsetting the OTF font using MuPDF resulted in an error, and the PDF size increased from 400 KB to 20 MB for just 5 pages.

The user chose the option of "**Using the rpr engine**" from the following choices: "Typst tables / Native browser / Writing your own code / Using the rpr engine".

## What Was Done

**Engine** (`retain-pdf-rendering` main, commit a8b1602, synchronized with `backend/rendering-engine/engine`):

- `src/table/layout.js`:  Renders the table like an HTML `<table>` element – column widths are automatically determined based on min/max content, supporting row and column spanning.  Line breaks within cells are handled (using the same `Text` measurement engine as the main text, ensuring consistent Chinese line breaking).  The engine attempts to find the largest font size that will fit within the original table's height (up to a maximum reduction of 0.7x).  Three-line tables and tables with full borders are rendered as thin, solid rectangular lines.
- `bin/rpr-table.js`:  Takes `rpr_table_input_v1` as input and produces `overlay.pdf` (one table per page, with a subset of fonts embedded), `layout.json`, and `report.json` (containing information about whether each table was rendered, font size, dimensions, and column widths).

**`retain-pdf`** (`render/output/tables/overlay.py`, called after the main text rendering and link processing):

- **Verification**:  Less than half of the characters and cells in the tables match the original text.  The entire table is processed.
- **Original Table Analysis**:  Determines the font size (median font size of cells), the number of header rows (prioritizing the bottom line of the header for three-line tables; then continuous bold rows at the top; the `role` attribute of the table model is unreliable, and tables that are entirely text will have the first few rows marked as headers), bold text in the header, left/center/right alignment for each column, line spacing (inferred from the top and bottom margins of cells), table borders, and colors.
- **Engine Input Creation**:  Cells containing translated text are used; cells containing numbers or codes are copied directly from the original text.  `<sup>` and `<sub>` tags are converted into inline formulas.
- **Re-insertion into the Original Table Frame**:  The original text and lines within the original table frame are removed (the background color is not changed, and images are not moved), and the rendered layer from the engine is placed on top.  If a table cannot be rendered or the engine cannot be used, the original table is preserved, and the issue is noted in `render_diagnostics.table_overlay`.

## Results

The `editable-tables.pdf` sample (8 tables; table 2 uses the re-translated text after correcting the misidentification of `row_swallows_rows`) has all 8 tables replaced:
Row spanning in table 4, column spanning in table 3, and the multi-row descriptive text in table 2 are rendered correctly.  7 tables maintain the original font size, and 1 table is slightly reduced in size (from 8.5pt to 8.25pt).
The resulting PDF is 0.8 MB in size.

## What Remains to Be Done

- The original formatting of cells is lost if the text is not translated:  Text that does not have superscripts or subscripts (e.g., `LiFePO₄` in table 5) is rendered as flat text after re-rendering;  superscripts are also lost in the translated text itself (e.g., `g⁻¹` in the header of table 1).
- When a rendered table is shorter than the original table, a blank space is left below it (the following main text is not shifted).
- Tables with text converted to curves, image tables, and multi-page tables (T6).
- Layout agent:  For tables that cannot be rendered or are rendered incorrectly, a loop will display the image and allow for manual correction of the rendering description (see [layout-agent](../layout-agent/README.md)).  (The user 11-22 agrees to prioritize developing this approach).
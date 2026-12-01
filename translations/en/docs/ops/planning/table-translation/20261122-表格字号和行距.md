> English translation of [docs/ops/planning/table-translation/20261122-表格字号和行距.md](../../../../../../docs/ops/planning/table-translation/20261122-表格字号和行距.md). The Chinese original is authoritative.

# Table font size should be one point smaller than the body text, with extra space allocated to line spacing.

2026-11-22.

## User Requirements

- "The text within the table should be smaller than the body text." The initial font size of the table should not exceed 0.9 times the font size of the body text. The body text font size should be the one used consistently throughout the document by the rpr engine (report `body_font.shared`); if this is unavailable (Typst fallback), use 0.9 times the original table font size. If the original table font size is already small, maintain it.
- "Prioritize increasing line spacing before adding text; this is more suitable for Chinese." When the table fits within the allocated space and there is extra room, first increase the line spacing within the cells to 1.6 times the font size, then increase the top and bottom padding of the cells to 0.6 times the font size, keeping the font size constant. If there is still extra space, leave it blank.

Reasoning: Tables in academic papers and books are typically smaller than the body text. Using the original table font size for Chinese characters makes the text appear cramped because Chinese characters occupy more visual space than English characters at the same font size. Translating longer English sentences into Chinese often results in shorter text, making the table appear taller. Therefore, allocating extra space for line spacing improves readability.

## Implementation

- Engine (commit 42f787b in the `retain-pdf-rendering` main branch, merged into the `feat/table-fill` branch): Added `fill: {lineHeightMax, paddingYMax}` to the table input. When the table fits within the allocated space, the algorithm prioritizes increasing line spacing before adding padding. Reports now include `line_height` and `padding_y` parameters.
- `render/output/tables/overlay.py`: `table_start_size` (sets the maximum initial font size). The top and bottom padding of the cells is calculated based on the actual font size, and the line spacing remains consistent with the original table. The `fill` parameter (1.6 times line spacing, 0.6 times padding) is passed. The rendering process passes the engine's body text font size to the table.

## Results

Regression testing: The body text is 10.21 pt. The table font size changed from 10.5 / 9.5 pt to 9.19 pt (a table with an initial font size of 8.5 pt was reduced to 8.25 pt when fitted). 7 out of 10 tables filled the entire allocated height. Table 2 (containing several lines of text per cell) was still shorter than the allocated height even after increasing the line spacing to 1.6 times and the padding to 0.6 times the font size, so extra blank space was added below it.

## Next Steps

Apply the same approach to the body text: first increase line spacing, then increase font size (the `underfill` stage in the engine's `fit-model/passes/retain-body.js` currently increases the font size first). The user requires a more precise analysis of the difference in the number of lines and characters between English and Chinese translations for paragraphs, and then determine when to increase line spacing and when to increase font size.
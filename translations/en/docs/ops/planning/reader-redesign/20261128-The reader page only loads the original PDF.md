> English translation of [docs/ops/planning/reader-redesign/20261128-阅读页只加载原文PDF.md](../../../../../../docs/ops/planning/reader-redesign/20261128-阅读页只加载原文PDF.md). The Chinese original is authoritative.

# Reading Page Only Loads the Original PDF

2026-11-28. After the layout engine renders the HTML page, a user said: "I think another advantage is that we only need to load one PDF!"

## Download a Few Now

When rendering the layout, the reading page downloads three PDF files. Let's take the JACS book (rendering job `20261128084736-08ff64`) as an example:

| File | Size | Purpose |
|---|---|---|
| Original PDF | Approximately 6.5 MB | Used for the original text section and the bottom of the HTML page (when there is no background image). |
| Translation PDF (`rendered/*-translated.pdf`) | 7.0 MB | Used for the translation section. |
| Background Image (`rendered/reader-layout/background.pdf`) | 6.5 MB | Used for the bottom of the HTML page. |

The total is approximately 20 MB. If the translation section is also rendered with the original text + layout, it would only be the original PDF, which is about one-third of the size. This would also improve loading times and reduce memory usage.

The translation PDF is still generated, and is used for downloading, printing, and exporting, but it is no longer loaded when reading.

## To Do

### 1. Backend: Specify "Original Text to Be Removed" in the Layout

- The difference between the background image and the original text page is the original text that was removed from the text-only PDF during rendering (`source-bbox-text-stripped`), such as the English subheadings "INTRODUCTION" and "COMPUTATIONAL METHODS." This information is currently only available in the background image.
- Please provide the locations of these original text elements in each page of the layout. This can be added to the `covers` (with an estimated background color), or in a separate field, such as `erase: [{ rect, fill }]`. Only add the field; do not modify existing content.
- The frontend can use the original text page as a background, draw these boxes, and then draw the `covers` and text, just like the translation PDF.
- The trade-off is that the estimated background color is used. The text may not be completely removed from colored or gradient backgrounds, and it may not be visible on white backgrounds. The frontend will retain the option to use the background image. The backend can decide whether to stop generating background images in the future.

### 2. Backend: Include Tables in the Layout

- Tables in the translation are added to the PDF after the main text is rendered (`rpr-table`), and are not included in `layout.json` (backend comment from 2026-11-28).
- If the tables are not included, the table in the translation section will be the original text table.
- Please also include the rendered result of the table in the layout: draw the border of the original table, and add the font for each cell (just like the main text: `x / baseline / font`). If the table lines are newly drawn, include them as well (e.g., `rules: [{ x0, y0, x1, y1, width, color }]`). The backend will define the field names and document them in `docs/api/12-阅读`.

### 3. Frontend: Convert the Translation Section to HTML

- In the Translation and "Comparison" modes, when the book has a complete layout:
- The right-hand section will no longer load the translation PDF, but will instead use the original text PDF page with the layout (background: original text page + boxes to be removed, then draw `covers`, text, tables, and formulas).
- Only one original text PDF will be downloaded, and it will be used for both sections.
- For books without a layout (Typst format, two-column comparison, font is not Source Han Serif, merged reading, backend is still being updated), the translation PDF will still be loaded.
- The current functionality for text selection, searching, hovering, and editing the translation, which is implemented using pdf.js text layers, needs to be implemented in the HTML page. Text selection has already been implemented. Search and hover boxes need to be updated.
- Acceptance criteria:
- For the same book, the HTML section and the translation PDF should be compared pixel by pixel, and the only difference should be the edges of the text.
- There should be only one PDF file in the network panel.
- The loading time and memory usage should be reduced.

## Order

1. The backend team will complete items 1 and 2 (only adding fields). Once completed, they will notify the frontend team.
2. The frontend team will work on item 3. They will first perform a pixel-by-pixel comparison of the JACS book and the book with tables on the development environment, and then implement the default version.

> English translation of [docs/ops/planning/reader-redesign/20261128-阅读页只加载原文PDF.md](../../../../../../docs/ops/planning/reader-redesign/20261128-阅读页只加载原文PDF.md). The Chinese original is authoritative.

# Reader Page Loads Only the Original PDF

2026-11-28. After the HTML page uses the layout engine to render the page, a user said: "I think another benefit is that we only need to load one PDF!"

## Download a Few Now

When rendering the layout, the reader page downloads three PDF files. For example, consider the JACS book (rendering job `20261128084736-08ff64`):

| File | Size | Purpose |
|---|---|---|
| Original PDF | Approximately 6.5 MB | Used for the original text section and the bottom of the HTML page (when there's no background image). |
| Translation PDF (`rendered/*-translated.pdf`) | 7.0 MB | Used for the translation section. |
| Background Image (`rendered/reader-layout/background.pdf`) | 6.5 MB | Used for the bottom of the HTML page. |

The total is approximately 20 MB. If the translation section is also rendered as "original page + layout," it would only be the original PDF, which is about one-third of the size, and the page would open faster, and there would be two fewer PDF files in memory.

The translation PDF is still generated, and it's still used for downloading, printing, and exporting, but it's not loaded when reading.

## To Do

### 1. Backend: Specify "Characters to Remove" in the Layout and No Longer Need Background Images

- The difference between the background image and the original page is the original text that was removed from the "source-bbox-text-stripped" PDF during rendering, such as the English subheadings "INTRODUCTION" and "COMPUTATIONAL METHODS." They are not in the `covers` section, and currently, only the background image contains this information.
- Please also provide the positions of these characters to be removed in each page of the layout. This can be integrated into `covers` (with an estimated background color) or a separate field, such as `erase: [{ rect, fill }]`. Only add the field; do not modify existing fields.
- The frontend can use the original page as a background, draw these boxes, and then draw `covers` and the text, just like the translation PDF.
- The trade-off: It covers an estimated background color. The removal is not perfect on colored or gradient backgrounds, and it's not noticeable on white backgrounds. The frontend will retain the option to use the background image if it's available. Whether to stop generating background images can be decided by the backend team.

### 2. Backend: Include Tables in the Layout

- The table translation is rendered as `rpr-table` and overlaid on the PDF after the main text is rendered, and it is not in `layout.json` (backend response on 2026-11-28).
- If it's not included, the table in the translation section will be the original table.
- Please also include the rendered result of the table in the layout: Cover the original table's frame, add the glyphs for each cell (just like the main text: `x / baseline / font`), and provide the table lines if they are newly drawn (e.g., `rules: [{ x0, y0, x1, y1, width, color }]`). The backend team will define the field names and document them in `docs/api/12-阅读`.

### 3. Frontend: Change the Translation Section to HTML

- In the Translation and "Comparison" modes, when the book has a complete layout:
- The translation PDF is no longer loaded for the right-hand section; instead, the original PDF page with the layout is used (bottom: original page + boxes to be removed, then draw `covers`, text, tables, and formulas).
- Only one original PDF is downloaded, and it's used for both sections.
- For books without a layout (Typst format, two-column comparison, font is not Source Han Serif, merged reading, backend is still working on it), the translation PDF is still loaded.
- The functionality for selecting text, searching, hovering, and modifying the translation is currently implemented using pdf.js's text layer, and these functions need to be implemented on the HTML page: Text selection is already implemented; searching and hovering need to be updated.
- Acceptance Criteria:
- For the same book, the right-hand section in HTML should be compared pixel-by-pixel with the translation PDF, and the only difference should be the edge of the characters.
- There should only be one PDF file in the network panel.
- The opening time and memory usage should be less than what they are now.

## Order

1. The backend team will implement items 1 and 2 (adding fields only). Once completed, they will notify the frontend team.
2. The frontend team will implement item 3. They should first perform a pixel-by-pixel comparison of the JACS book and the book with tables on the development environment, and then proceed to implement the default version.

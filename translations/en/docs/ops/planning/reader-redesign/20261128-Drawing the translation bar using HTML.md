> English translation of [docs/ops/planning/reader-redesign/20261128-译文栏用HTML画.md](../../../../../../docs/ops/planning/reader-redesign/20261128-译文栏用HTML画.md). The Chinese original is authoritative.

# Rendering the translation panel using HTML

2026-11-28. Following step 3 of the "[Reading page only loads the original PDF](../../../../../../docs/ops/planning/reader-redesign/20261128-阅读页只加载原文PDF.md)" feature: After merging backend changes #246 (erase, tables) and #248 (PDF original text at 300 DPI), the user said "start working on it". Branch: `feat/reader-translated-html`.

## How to determine when to use HTML rendering

- When a book is opened, the original PDF begins downloading immediately as usual. At the same time, the layout manifest (`GET /api/v1/jobs/:id/reader/layout`) is fetched, and the fonts listed in the manifest are loaded.
- The translation PDF is only displayed when the layout is "complete": when `available` is true, `features` includes `erase` (the original text to be erased is clearly indicated, without the background), and `tables` (tables are also part of the translation), and all the fonts listed in the manifest have been loaded.
- If the layout is incomplete (e.g., Typst rendering is in progress, a previously saved layout is being used, the backend is still processing, fonts have not loaded, the manifest has not returned within 3 seconds), the translation PDF is downloaded as usual, and it will be the same as before.
- The reading page URL includes `?translated=pdf`, or if the "Use translation PDF" option is checked in the HTML page menu (this setting is only effective when the page is opened), the translation PDF is displayed.
- The download button and the "Does translation exist?" check for modifying the translation still refer to the URL of the translation PDF and are not affected.

Code: `hooks/reader-session/translated-layout.ts` (fetches the manifest, performs checks, and loads fonts), `session-assets.ts` changes the translation download to wait for the result (the `translatedFinal` property of `downloadJobPdfs` can be a Promise, while the original does not need to wait).

## How it works

- The translation panel displays the original PDF (the byte data that has already been downloaded in the session). The layout places the appropriate page on top of the original PDF (`PdfPageSlot` → `LayoutPageHost`).
- The rendering process is the same as for the HTML page: original page → erase → covers → table cover → table lines → characters. Pages that do not have a layout (e.g., full-page images, references that are not displayed) are displayed as the original page, just like the translation PDF.
- While a page's layout is being fetched, a solid color overlay is displayed on the entire page (`.reader-layout-loading`) to prevent the original text from appearing prematurely.
- The portions of the page covered by the layout do not display the text layer from pdf.js: text selection, copying, and other interactive features use the layout's SVG text (this has been implemented in `page-selection.ts` for a long time).
- Search: When a character is found during a search, a background of the same color as the PDF text layer is drawn underneath it (`layoutFindSpans`, which searches within a line and does not cross lines, and does not include formulas).
- Hover boxes, modified vertical lines, and modified translation boxes are drawn based on the bounding box of the block, regardless of what is underneath.
- When zoomed in: The translation portion is cropped from the original page and then the entire page layout is scaled proportionally and placed on top of that cropped area (`ZoomLayoutBlock`); the characters are vector-based, so they remain clear when zoomed.
- The original PDF is not registered as a "translation PDF" (bookmarks, screenshot questions, and preview citations will not treat English text as the translation).

## Testing (on a local development stack, 828df8, 8 tables, backend layout already complete)

- Only the original PDF (`source.pdf`) was downloaded; with `?translated=pdf`, both files are downloaded.
- Pixel-by-pixel comparison of the first page of the translation panel and the translation PDF: 3.42% of pixels have a difference greater than 64, all of which are on the edges of the strokes of the characters (the downloaded PDF is currently at 300 DPI, while the HTML uses a regular font, which is why there is a difference).
- Searching for "cover" on the first page highlights 42 locations; dragging and selecting highlights the floating bar; hovering displays the box; zooming in shows Chinese characters, which are clear.

## Follow-up (2026-11-28, continued after merging)

- Citation marks in the book: On the page layout, find the characters in a single line (using the same `textMarks` as the text layer) and draw `<g>` elements with the same class and attributes (transparent boxes for event handling, and dotted lines below the characters).
Hover previews, clicking, and using Alt+← to go back all work through extensions connected to the main application. The translation indicator highlights 6 locations; the preview for "Table 1" shows the Chinese table.
- Translation preview: When a translation PDF is not available, the translation section displays the original text along with the page layout (using `ZoomLayoutBlock`, the same as when zooming in).
- Question screenshots (including the current page and a section with the question): When a translation PDF is not available, a new copy is generated (using `ReaderApi.translatedPane.loadPdf`, which only loads once from the same address).
It is still rendered using pdf.js, not by taking a screenshot of the screen (the screen's canvas is based on the underlying original text page). Tests show that the screenshot captures Chinese characters.
- When creating a new task after deleting #244, the code for the new task list is included.
- After modifying the translation, the layout is re-rendered: When the task returns to a "succeeded" state, the session is reloaded (`jobRefreshRevision`), and a new task list and layout source are obtained (each page's cache is updated).
Each page includes an ETag, and the entire document is replaced after re-rendering. The code was read, but the translation was not actually modified in the real book (which would affect the user's book).

## Not yet implemented

- Searching for terms across multiple lines does not work (the PDF text layer also only searches within a single `span`).

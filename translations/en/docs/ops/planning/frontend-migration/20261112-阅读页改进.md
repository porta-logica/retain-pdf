> English translation of [docs/ops/planning/frontend-migration/20261112-阅读页改进.md](../../../../../../docs/ops/planning/frontend-migration/20261112-阅读页改进.md). The Chinese original is authoritative.

# Reading Page Improvements

2026-11-12

## Rationale

User Feedback: "I think the front-end reading page needs significant improvement." Since 2026-11-06, Studio no longer embeds RetainPDF, and the reading page has reverted to "users reading within RetainPDF."  In the past month (October), 73 of the submissions were related to issues with Studio's embedded functionality and occasional freezes with large books. A three-pronged assessment (current state vs. user feedback, comparison with competing products, code and performance analysis) revealed the following key issues:

Code Review Findings:

- Cmd/Ctrl+F: The browser's built-in search function only searches the text within the currently displayed page, not the entire document ( `use-reader-keyboard.ts` ignores Ctrl/Cmd combinations).  Searching within the book always jumps to the first match ( `ReaderFinder.tsx` ), and matches are not highlighted on the page.
- Zoom: The maximum zoom level is limited to 100% (`reader-zoom.ts`, `READER_ZOOM_MAX = 1`), which is insufficient for viewing page details or the entire page at once.  Ctrl+scroll wheel and pinch-to-zoom are not supported.  #151: Text is too small.
- Table of Contents: The table of contents only relies on OCR-recognized headings, and the original PDF's bookmarks are not used (no `getOutline` function). #146, #133.
- Hover Tooltips:  Hover tooltips display internal translation IDs for each reader (`ReaderTextHoverLayer.tsx`).
- Side-by-Side Comparison: When opening the Markdown panel for comparison, the interface collapses to show only the original text (`ReaderAppReactPdf.tsx`, `pdfMode`).
- Reading Position and Bookmarks: Reading position and bookmarks are only stored locally (localStorage).  The dark theme does not apply to the reading page.
- Error Handling:  PDF download failures and paragraph data read errors only display a single line of text, and there is no option to retry.
- Competitive Analysis: Users of competing readers prioritize: distortion-free rendering of formulas and charts (our strength), the ability to switch between comparison views, paragraph-level alignment between original text and translations (Doc2X), hover previews for citations and charts with the ability to return to the original location (Zotero), cross-device highlighting and notes synchronization, and eye-friendly color schemes.

Features Not Included:  RetainPDF's own AI features (removed on 2026-11-03);  context menus when selecting text (rejected twice).

## Implementation Plan (Phased Approach)

**Phase 1 (Frontend Only, Quick Wins)**

1. Clean up legacy code: Remove the `selection-pop.css` menu, AI annotation styles, `keepMounted` (legacy terminal feature), `chart-spec.ts`, `entry.tsx`, the always-empty `assistantPdfPane`, and outdated documentation.  The multi-panel dock mechanism is currently used for the Markdown panel and will be refactored in Phase 3 along with the panel improvements.
2. Improve search functionality: Implement Cmd/Ctrl+F to open an in-book search (releasing the browser's search function with a second press).  Use Enter/Shift+Enter to jump to the next/previous match, highlight matches on the page, and implement input debouncing.
3. Disable internal ID display in hover tooltips by default.
4. Provide a "Retry" button when PDF or paragraph data fails to load.

**Phase 2 (Improved User Experience, Frontend Only)**

5. Zoom:  Implement zoom levels suitable for viewing page details and the entire page, with a maximum zoom of 300%.  Support Ctrl+scroll wheel and pinch-to-zoom.
6. Table of Contents:  Prioritize reading the original PDF's bookmarks, allowing for multi-level expansion.  Stop relying solely on OCR-recognized headings.
7. Eye-friendly and dark theme:  Apply the dark theme to the reading page (including night mode, parchment mode, and bean green mode), and prevent images and formulas from inverting colors.
8. Hover previews for citations and charts, with Alt+← to return to the original location.
9. Enable paragraph-level alignment when using side-by-side comparison.

**Phase 3 (Backend or Major Changes Required)**

10. Reading progress synchronization: Store reading progress on the server, display "Continue reading from page N," and automatically "resume reading" when opening a book.
11. Refactor the Markdown panel: Implement a proper reading mode that scrolls with the current page, does not interfere with the side-by-side comparison, and only renders the visible content.  Remove the multi-panel dock mechanism.
12. Large book performance: Optimize page rendering to avoid linear scaling with the number of pages.  Pre-fill page heights using metadata.  Fetch paragraph data by page (backend).
13. Extensive testing with large books to identify and resolve performance bottlenecks.  Record the time taken for these tests.
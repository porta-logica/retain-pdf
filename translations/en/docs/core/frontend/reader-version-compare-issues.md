> English translation of [docs/core/frontend/reader-version-compare-issues.md](../../../../../docs/core/frontend/reader-version-compare-issues.md). The Chinese original is authoritative.

# Reading Page: Version Comparison, To-Do (and Top Bar, Floating Ball Layout)

2026-11-20 Added. Both changes aim to "improve the translation and select the best version."

On the same day, the top bar was also modified (due to user feedback about too many buttons): The top bar now only contains "Table of Contents" on the left, "Original Text / Comparison / Translation" in the center, and "Download" and "Close" on the right, using icons whenever possible.
"Search" has been moved to the bottom bar, and the pop-up card appears from the bottom bar. The panel (Markdown, indicated by the Markdown symbol) and the "Version Comparison" feature are accessed through the floating ball in the bottom right corner (`ReaderToolBall.tsx`, `styles/toolball.css`). The floating ball is the primary launcher, and the panel remains visible when open. The draggable circular button that was removed in September 2026 was hidden by CSS when the panel was open, preventing access to its features.

## Version Comparison

For a book that has been translated and revised multiple times (using different models or re-translations), there can be several versions of the translation. The floating ball provides access to "Version Comparison" (which is only visible when there is more than one version available, and is not displayed on mobile devices):

- Lists the available translation versions for the book (hidden and incomplete versions are not listed), with the newest version at the top, labeled with the time of creation. The version currently being read is marked as "Reading" and cannot be selected.
- Selecting a version switches to the comparison view. The left pane displays the selected translation version, while the right pane continues to display the version being read. Since multiple translation versions often use the same OCR result, the block numbering and position are identical. Hovering over a section in one pane highlights the corresponding section in the other pane.
- A subtle watermark is displayed at the top of each pane: "RetainPDF" marker, model name in large font, and "Comparison / Reading · Method · Time" in small font (gold on the left, green on the right).
- Each pane is an `overflow: auto` container (which never scrolls), and `sticky` positioning is not supported. Therefore, the mid-point of each pane is fixed in place (`VersionWatermarks`).
- This replaces the text that previously appeared at the top of the page.
- "Use this version" and "Exit Comparison" are options within the version list in the floating ball. "Use this version" sets the selected book to use that version for reading (`PUT /documents/:id/translation-version`), which is the same as the version selected in the book details section under "Translation Versions". It also updates the `job_id` in the URL with the ID of the selected task, and the reading page reloads.
- Switching to view only the original text or only the translation disables the comparison view.

Implementation:

- Host port: `ReaderSessionDataPort.translationVersions` (includes `list`, `resolveJob`, and `select`). The web-side implementation is in `features/reader/domain/translation-versions-port.ts`.
- `resolveJob` uses `GET /documents/:id/reading?version=`, which may be a merged virtual task.
- `packages/reader/src/hooks/use-reader-version-compare.ts`: Loads the task data (including regions) using `loadReaderPayload`. The PDF URL for the translated version is obtained using `resolveReaderTranslatedPdfUrl`.
- The left pane uses the same logic as the original text pane, so the selected translation version is placed in the `source` of the regions (`asComparePaneRegions`). This ensures that hovering, copying, and searching all refer to the selected translation version.
- The reading context now includes a `compareVersion` property (URL + block number). The `ReaderCompareGrid` component uses this to update the URL and block number in the left pane.
- The UI is implemented in `components/react-pdf/ReaderVersionCompare.tsx` (version list and watermark), with styles in `styles/version-compare.css`.

## To-Do

> Since 2026-11-27 the list has moved into the left sidebar's "To-Do" tab (this button in the bottom bar was removed; the button on the left of the top bar carries a count in its corner); N / Shift+N work as before.
> See [page area, left sidebar](../../ops/planning/reader-redesign/20261127-Left%20Sidebar%20-%20Table%20of%20Contents,%20Search,%20Bookmarks,%20Pending%20Actions.md). What follows describes how it was at the time.

A "⚠ N" indicator appears in the bottom bar (only visible when there are issues to address):

- Clicking the indicator displays a list of paragraphs that need to be reviewed, categorized as follows:
    - **Not Translated:** `translation_items` has `final_status = failed`. The original text is displayed.
    - **Content Issues:** `qa_violations` contains critical or major issues (excluding formatting issues).
    - **Layout Issues:** `layout_fit` only lists critical issues; major issues often involve minor overflows (a few points), which are not always noticeable and are therefore not listed.
- Clicking on an item jumps to that paragraph, and hovering over it allows for editing.
- Pressing "N" jumps to the next issue, and Shift + N jumps to the previous issue. The navigation continues from where the last jump occurred; if no jump has been made, it starts from the current page and moves forward (or backward). The shortcut is not active when the cursor is in the input field.
- When the list is open, the bottom bar does not automatically collapse.

Implementation: Host port: `ReaderSessionDataPort.loadIssues`, on the web-side in `features/reader/domain/reader-issues-port.ts`. Both read data from the same generic data retrieval interface, with each item including a `reader_item_id`.
If the data is not available (e.g., for older tasks or merged virtual tasks), it is treated as if there are no issues. The reading package includes `hooks/use-reader-issues.ts` and `components/react-pdf/ReaderIssuesControl.tsx`, with styles in `styles/issues.css`.
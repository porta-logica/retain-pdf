> English translation of [docs/ops/planning/studio-workbench/20261105-书这一侧精简.md](../../../../../../docs/ops/planning/studio-workbench/20261105-书这一侧精简.md). The Chinese original is authoritative.

# Streamlining the Book View (2026-11-05)

## Author's Notes

The author shared a screenshot of the "notes next to the book" view and commented that the UI is "quite messy."

## Current Layout (Book view next to notes, 1440-width)

The book-related controls are scattered in four locations, stacked in three layers:

1.  Studio top bar: "Book," edit time, new window, favorites, ellipsis, right sidebar toggle.
2.  Book tab bar: Book title tab, "+," "Full page reader" button.
3.  Reading page toolbar: Table of contents, search, original text/parallel text/translation, download.
4.  Floating bar at the bottom of the reading page: Page number, bookmarks, zoom, keyboard shortcuts.
5.  There's also a vertical bar labeled "MD / AI" between the book and notes, with a "collapse" arrow (›) next to it.

Other issues:

-   The "AI" button on the reading page and the AI panel in the right sidebar are redundant.
-   The book page is rendered at 100%, so it doesn't fill the width of the sidebar, leaving a gray space on the right.

## Proposed Changes

Reduce the book-related elements to **a single row**: the left side contains the book tabs, and the right side contains the reading controls. The reading page toolbar, the floating bar at the bottom, and the vertical bar between the book and notes will be removed.

```
┌ Book ──────────────────────────────────────────────────────────┐┌ Notes ─────
│ ELECTRICITY AND… ×  ＋     目录  搜索 │ 原文 对照 译文 │ 30/863 ⋯ ⤢ ││ 电磁学基础
├──────────────────────────────────────────────────────────────┤│
│                 (Book page, width adjusts to the sidebar)      ││
```

-   **Tabs**: When only one book is open, the tab displays the book title. If multiple books are open, or the sidebar is too narrow, it changes to "Book Title ▾," which can be clicked to switch between books (this also solves the issue of the "+" and "Full page reader" buttons being squeezed out when there are too many tabs).
-   **Table of Contents / Search**: These are displayed in a panel that opens above the book page, without covering the entire page.
-   **Original Text / Parallel Text / Translation**: Icons are displayed when the sidebar is narrow.
-   **Page Number**: Displays "30/863." Clicking on it allows you to enter a page number to jump to that page.
-   **Ellipsis (...):** Contains less frequently used options: zoom (default is "fit width"), bookmarks, download, export to Markdown (the original MD format), and keyboard shortcut help.
-   **⤢ (Full page reader)**: Toggles full-page mode; ⤡ returns to normal view. The collapse arrow (›) in the space between the book and notes is used to collapse the book view.
-   **AI**: Only the AI panel in the right sidebar is used. The AI button is removed from the reading page. You can still "ask AI" by selecting a passage in the book.
-   **Book Page**: By default, the book page fits the width of the sidebar. Dragging the sidebar to make it narrower or wider will cause the page to resize (the page resizes only when you stop dragging after it has been moved; this can cause lag).

## Tasks and Responsibilities

-   **Contract with studio-bridge.v1:**
    -   The reading page should report its current state: page number, total pages, original text/parallel text/translation, zoom level, and whether the table of contents is available.
    -   The Studio should send commands to the reading page: switch between original text/parallel text/translation, jump to a specific page, zoom, toggle the table of contents and search, download, export to Markdown.
    -   When embedded in the Studio (`embed=studio&embed_pane=beside`), the reading page should not draw its own toolbar, bottom bar, or vertical bar, and should only respond to commands.
    -   This part will be implemented by the frontend session and managed by the backend session.
-   **Studio (Studio Session)**: Implement the logic for `book-tabs.ts` to create a dropdown for the tabs, controls, and a menu, displaying them based on the state reported by the reading page.
-   **Reading Page (Frontend Session)**: Remove the unnecessary UI elements when embedded and connect to the commands. The book page should fit the width of the sidebar, and resizing the sidebar should cause the page to resize.
-   The full-page book reader (RetainPDF's own page) should not be affected and should continue to use its own toolbar.

## Author's Confirmation

The author confirmed, "Implement this change and merge it into a single row."

-   **Studio (studio/book-one-row)**:
    -   `book-tabs.ts`: Combine the tabs and the "+," and the reading page controls (`wiring/BookControls.tsx`), and the "Full page reader" button.
    -   When the tabs are squeezed together, only the currently viewed book is displayed; the others are hidden in the ▾ dropdown.
    -   When the sidebar is narrow, only the icons for the controls are displayed; when it's even narrower, the original text/parallel text/translation options are moved to the ellipsis (...).
-   **Contract (retainpdf-view.ts)**:
    -   The book frame next to the notes is accessed in `hello` as `reader-state`, and the reading page in `ready` as `reader-command` (the contract defines that each feature should handle its own messages).
    -   The reading page sends `reader-state` (`page_idx`, `page_count`, `modes`, `mode`, `panels`, `panel`, `zoom`, `actions`, `ready`) and the Studio sends `reader-command` (`mode`, `page`, `panel`, `zoom`, `action`).
    -   If the reading page doesn't send `reader-command`, the Studio only displays the tabs as before.
-   **Reading Page (Frontend Session)**: The reading page should recognize `reader-state`, remove its own UI elements when embedded, connect to the commands, and default to fitting the width of the sidebar. The contract should be implemented by the backend session.
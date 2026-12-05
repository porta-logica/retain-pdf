> English translation of [docs/ops/planning/studio-workbench/20261105-学SiYuan的页面.md](../../../../../../docs/ops/planning/studio-workbench/20261105-学SiYuan的页面.md). The Chinese original is authoritative.

# SiYuan Page Design (2026-11-05)

## Author's Comments

> Our page layout should prioritize notes, with books as a separate section. The logic should reflect that notes are the primary focus, and books are presented in a distinct area.

The author provided a screenshot of SiYuan:

- The left side shows the notes section with tags.
- The middle section displays PDFs with their own tags and toolbar.
- The right side is dedicated to AI features.

The author posed three options, and selected one:

1. Notes on the left, books on the right.
2. Books in a separate column, with each book having its own tag. The book library is only for browsing; clicking a book in the library opens it in the notes section next to the corresponding note, rather than displaying the entire book within the library itself.
3. The notes section should also have tags.

## Task Assignments

- **Studio Implementation (studio/note-left-tabs, following studio/book-one-row):** Options 1 and 3.
- **Frontend Implementation:** Option 2.
  - Citations, sources in AI responses, and books accessed via ⌘K should always return to the notes section, with the book displayed in the adjacent column.
  - Even books that are only the original text and not yet translated should be able to open in the adjacent column. The contract should only require the document ID, and book tags should be able to open the corresponding book. Please modify the backend accordingly.
  - Once the full-page reading feature is removed from the book library, the "Citations" section related to the book library should also be removed.

## Implemented (Studio)

- **Notes on the left, books on the right (studio-page.css, notes-split.ts):**
  - The book section is on the right, with a vertical line on its left. Dragging the line adjusts the width of the book section ( `retainpdf-books-width`, default is half the screen).
  - The full-page reading feature remains unchanged.
- **Note Tags (`wiring/note-tabs.ts`, `#note-tabs`, located at the top of the notes section, with the same height as the book row):**
  - Opening a page creates a new tab in the current tab list. Duplicate tabs are not created.
  - Tabs can be closed with the "x" button or the middle mouse button. Only the last remaining tab cannot be closed.
  - Renaming a tab updates the tab name. Deleting a tab removes it from the list.
  - These settings are stored in the browser and support a maximum of 12 tabs.
- The books next to the notes are already linked to the corresponding notes, and switching tabs switches to the corresponding book.

## Verified

- `tests/e2e/note-tabs.spec.ts`: Tests that opening a page adds a tab (placed after the current tab), switching tabs works, renaming tabs works, closing tabs works, and reopening a closed tab restores it.
- `translate-view`:
  - Books are displayed on the right.
  - Dragging the vertical line adjusts the width of the book section, and the width is set in the column division.
  - When the book column is narrow, the tabs are hidden under a "▾" icon. The "showBookTab" option is used in the tests.
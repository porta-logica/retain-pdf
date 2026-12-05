> English translation of [docs/ops/planning/studio-workbench/20261104-书只放一个窗口.md](../../../../../../docs/ops/planning/studio-workbench/20261104-书只放一个窗口.md). The Chinese original is authoritative.

# Only One Window for Books

2026-11-04. Users reported that even with fast scrolling, notes still lagged, and content appeared late. After reviewing how Source handles long documents, the user suggested "doing the same." Source's approach is to display only one window at a time, loading content as it's needed.

## The Bottleneck

In WebKit, using a copy of the note for fast scrolling.

- **Medium-length notes (hundreds of formulas)**
  - Cause: Formulas are drawn only when they become visible, causing a large chunk (seven screens worth) to be rendered at once, taking 0.1–0.4 seconds per frame.
  - Solution: Pre-render the formulas in the background when the note is opened.
- **Books (over 1500 formulas or 400,000 characters, e.g., two OCR-scanned books)**
  - Cause: All 3000 blocks are present on the page. A slight height change near the beginning forces a re-layout of the entire book. CSS changes have not resolved this.
  - Solution: Display only one window for books.

## What Was Done

- The editor in Studio now displays only one window for a book (`frontend/studio/src/studio/editor/book-window.ts`). The original text surrounding the window remains in memory. The editor still reports the entire document, so saving, line selection, and reviewing functions remain unchanged.
- During scrolling, one segment is loaded per frame, and the distant segment is discarded when scrolling stops. Content above the visible area is only loaded when scrolling stops.
- The table of contents lists the titles of the entire book; "reading progress" remembers which window is currently open.
- Two scrolling issues were fixed:
  - The position was being calculated twice: ProseMirror scrolled the outer element, and `scroll-anchor` recalculated it.
  - Small fractional pixel offsets were accumulating.
- Formulas are now rendered in the background: a maximum of 8 formulas are rendered per frame, and rendering pauses during scrolling.

Detailed information, numbers, and unsuccessful approaches can be found in the Studio development log (`frontend/studio/docs/long-articles.md`) under "Fifth Iteration: Only One Window for Books."

## Results

Using WebKit to test a real book (1.9 MB, 6400 formulas):

- Blocks on the page: 3054 → 100-200
- Longest frame time: 1.6 seconds → approximately 0.17 seconds

Notes with over 600 formulas now take no more than 100 milliseconds per frame.

## Remaining Tasks

- The "Find" (⌘F) function only searches within the current window for books.
- After switching windows, the undo function only applies to changes made in the current window.
> English translation of [docs/ops/planning/reader-redesign/20261128-目录改成左缘短横线.md](../../../../../../docs/ops/planning/reader-redesign/20261128-目录改成左缘短横线.md). The Chinese original is authoritative.

# Index Modified to a Short Line on the Left Edge of the Page Area

2026-11-28. In the previous iteration ("Black and White Paper and Ink"), only the left column was adjusted, but the index remained in the left column. User: "The index is still not right... you didn't mean to reference that HTML, did you?" The reference was to the prototype `reader-prototype.html` (the left-side minimap index for large books with 100 pages, a design mock-up from the user's local machine, and not in the repository). This iteration follows that prototype.

## What the Prototype Did, and What We've Copied

- **Short Lines** (`ReaderTocMinimap`, `styles/toc-minimap.css`): 14px high, vertically centered on the left side of the page area; chapter lines are 16px long, section lines are 9px long, and the spacing between them is 9px. The current section is displayed in the current ink color, the current chapter is a dark gray (36%), and other chapters are a light gray (16%).
- **No Overflow for Large Books:** When there are more than 24 entries (chapters + sections), only all chapters and the sections of the current chapter are displayed. We've added a feature that was missing from the prototype: when there are many chapters, a line is drawn after every few chapters (the current chapter is always drawn), with a maximum of 28 lines.
- **Index Card:** When hovering (`:hover`), the short lines fade out, and a card appears with a width of 268px and a maximum height of `min(480px, 72vh)` (the height adjusts based on the number of entries, up to 15). The current chapter is expanded, and other chapters are collapsed (using "▸" and "▾" icons). Clicking on a line expands only that chapter (preventing the currently hovered line from disappearing), and each time a line is opened, the corresponding section is scrolled to the center. Page numbers are only displayed when hovering or on the currently selected line. If there are more than 15 entries, a filter box appears at the top (allowing filtering by chapter name to show only the entire chapter, or by section to show only that section and the sections within it). The card remains visible when the cursor is inside the filter box.
- **Left Column:** Only the "Search" and "To Do" (the name used in the prototype, previously called "Pending") functions are present. When the screen is wide enough, the left column occupies a full column (248px in the prototype) and has no pins. The top bar on the left displays "🔍 Search" with a gray number indicating the number of items in the "To Do" list.

## Differences from the Prototype

- In the prototype, the index lines turned blue on hover (`--rp-blue`). This has been changed to display the current ink color.
- The "Bookmarks" tab remains in the left column: in the prototype, bookmarks were integrated into the bottom bar's "Favorites" section. Since the "Favorites" feature hasn't been implemented yet, the bookmarks list is temporarily placed in the left column.
- Keyboard: Pressing the Tab key also displays the card (`:has(:focus-visible)`); this only applies if the focus is visibly on the short line; it doesn't apply if a line has been clicked.
- When there is an index, 48px is reserved on the left side of the page scroll container (`.reader-stage:has(> .reader-toc-minimap)`), allowing the short lines to be positioned in the blank space outside the page. In the prototype, the page was centered with margins, so we're aligning the page to the edge in this mode. Without this, the short lines would overlap the text.

## Data

`shared/content/reader-toc.ts`: If there are PDF bookmarks, they are used for the index (if there's only one root bookmark, it's split into chapters and sections; deeper levels are indented under the corresponding chapter, with the indentation reflected in the card). If there are no PDF bookmarks, the recognized headings are used (`readerOutline`, which are second-level headings under the previous first-level heading). The previous "PDF Index / By Heading" toggle and the `ReaderBookmarkTree` have been removed. Currently, the section and `currentBookmark` use the same logic (the first entry on the same page is considered the section).

Dummy paragraph data has been added with four section headings (matching the titles of the first four pages of the demo PDF) so that the index is visible during the demo.

## Measurements (Demo Mode 1440x900)

- On opening: 4 short lines are displayed at 14-46px, the card is transparent. The page scroll container starts at 48px, and the page starts at 60px.
- On hovering: the card is 268px wide and 124px high (for 4 entries, adjusting based on content), and shows "1 Multilingual Document Reading" with p.1.
- Clicking "3 Results": Jumps to 3/4, and when the mouse moves away, the third line becomes the current ink color.
- Clicking "Search": The left column occupies 0-248px, the tabs are "Search" and "Bookmarks" (the demo doesn't have a "To Do" list), the page area starts at 248px, and the short lines move to 262px.

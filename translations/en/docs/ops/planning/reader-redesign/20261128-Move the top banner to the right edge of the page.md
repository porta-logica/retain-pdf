> English translation of [docs/ops/planning/reader-redesign/20261128-顶栏右边挪到书页区右缘.md](../../../../../../docs/ops/planning/reader-redesign/20261128-顶栏右边挪到书页区右缘.md). The Chinese original is authoritative.

```
Top Bar (16px pure icons + title)
Left: [< Back] [Table of Contents] [Search] Title Center: [ Original | Comparison | Translation ] Right: Empty
Middle Reading Area
Left Edge: Floating Minimap line (hover to show Table of Contents card; click the "Table of Contents" button in the top bar to toggle expansion/collapse)
Center: PDF page
Right Side: AI response / Markdown panel docking area, download
Bottom Bar (16px pure icons + page number/zoom)
Left: [Bookmarks] [Favorites] Center: [Page Number] [Dark Mode] [- Zoom +] Right: [Pen▾] [Screenshot] [?]
```

It was explicitly stated to "remove the right side of the top bar: [AI Response | Markdown] [Download]". The question was asked, "Where do you open the panel when it's closed?" The user chose "a vertical icon bar on the right edge," and a sentence was added: "It is recommended to usage a floating one."

## What was done

- **The right side of the top bar is empty:** `end` no longer passes anything, the grid remains the same width on both sides, and the tab remains in the center.
- **The vertical bar on the right edge of the page area** (`ReaderSideRail.tsx`, `styles/side-rail.css`): It floats on the right side of `.reader-stage`, vertically centered (`right: 14px; top: 50%`), does not occupy a full column, and is symmetrical to the minimap line on the left edge. Above are the panel buttons (question, Markdown, contribution form `place` is not written or "side"), a thin line, and below is the download; the download menu pops up to the left. The buttons are 30px square, and the icons follow `BAR_ICON`. When the docking bar is open, the vertical bar is inside the page area and docks to the left of the docking bar.
- **The contribution form `place: "top"` was renamed to `"side"`:** It was never explicitly extended with the value `"top"` (default value), and the only difference externally is the literal value in the type.
- **"Table of Contents" button on the top bar** (`ReaderTocToggle`, icon `ListTree`): Between the back and search buttons. Clicking the pin icon on the Table of Contents card (`data-pinned`): Moving the mouse or clicking anywhere will not trigger it to close; pinning it will expand the current chapter and scroll to the current section; clicking the button again or pressing `Esc` within the card will close it. The button is grayed out if the book does not have a table of contents. Whether it is pinned or not is only remembered during the current opening session, and is not saved locally.

## What was not done

- A vertical bar on the right side, `.reader-assistant-rail`, was previously removed (each launcher manages half). This vertical bar is the only panel entry point (there are no longer any buttons on the top bar), and the test configuration still pins "only one panel button."
- The user's "AI Response": The button name remains "Ask" (consistent with the right-click "Ask here" and usage instructions), and has not been changed.

## Verification

Demo mode (1440x900): The top bar has the back, table of contents, and search buttons on the left, and 0 elements on the right; the vertical bar is located at 1386-1426, vertically centered; after pinning the table of contents, the card's opacity is 1, clicking "3 Check Results" jumps to the 3/4 page card and does not close, and clicking the button again closes it; the download menu is on the left side of the vertical bar; opening Markdown causes the vertical bar to dock to the left of the docking bar (666).

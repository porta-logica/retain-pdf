> English translation of [docs/ops/planning/reader-redesign/20261128-顶栏右边挪到书页区右缘.md](../../../../../../docs/ops/planning/reader-redesign/20261128-顶栏右边挪到书页区右缘.md). The Chinese original is authoritative.

# Moved the right side of the top bar to the right edge of the page area, and added a "Table of Contents" button to the top bar (2026-11-28)

User-provided layout:

```
Top Bar (16px icons + title)
Left: [< Back] [Table of Contents] [Search] Title Middle: [ Original | Comparison | Translation ] Right: Empty
Middle Reading Area
Left Edge: Floating Minimap bar (hover to display the table of contents; click the "Table of Contents" button in the top bar to toggle expansion/retraction)
Center: PDF page
Right Side: AI response / Markdown panel anchor, download
Bottom Bar (16px icons + page number/zoom)
Left: [Bookmarks] [Favorites] Middle: [Page Number] [Dark Mode] [- Zoom +] Right: [Pen▾] [Screenshot] [?]
```

The user explicitly requested "Remove the right side of the top bar: [AI Response | Markdown] [Download]". They asked "Where does the panel open when it's closed?" The user selected "A vertical icon bar on the right edge," and I added a note suggesting "Use a floating bar."

## What was done

- **The right side of the top bar is now empty:** The `end` prop no longer passes anything. The grid remains the same width on both sides, and the tabs remain in the center.
- **The vertical bar on the right edge of the page area** (`ReaderSideRail.tsx`, `styles/side-rail.css`): This floats on the right side of the `.reader-stage`, vertically centered (`right: 14px; top: 50%`), does not occupy a full column, and is symmetrical to the directory bar on the left edge. Above the bar are panel buttons (question, Markdown, contribution form - `place` is not written or set to "side"), a thin line, and a download button. The download menu slides out to the left. The buttons are 30px square, and the icons follow the `BAR_ICON` style. When the anchor bar is open, the vertical bar is inside the page area and stays docked to the left of the anchor bar.
- **The `place: "top"` for the contribution form was renamed to `"side"`:** This was never explicitly expanded, and the only difference externally is the literal value in the type.
- **"Table of Contents" button in the top bar** (`ReaderTocToggle`, icon `ListTree`): Located between the back and search buttons. Clicking the "pin" button toggles the table of contents card ( `data-pinned`): Hovering or clicking anywhere on the card will not collapse it. Once pinned, it expands to the current chapter and scrolls to the current section. If the book does not have a table of contents, the button is grayed out. Whether it's pinned or not is only remembered for that session, not persistently.

## What was not done

- A vertical bar on the right side, `.reader-assistant-rail`, was previously removed (each launcher manages half of it). This vertical bar is the only entry point for panels (there are no longer any buttons in the top bar), and the testing configuration still has "only one panel button."
- The "AI Response" button, as written by the user, still has the name "Ask" (consistent with the right-click "Ask here" and the usage instructions), and has not been changed.

## Verification

Demo mode (1440x900): Top bar: left side has "Back" / "Table of Contents" / "Search", the right side has 0 elements; the vertical bar is located at 1386-1426, vertically centered; after pinning the table of contents, the card's opacity is 1, clicking "3 Check Results" goes to the 3/4 page card, and clicking the button collapses it; the download menu is on the left side of the vertical bar; when Markdown is opened, the vertical bar docks to the left of the anchor bar (666).

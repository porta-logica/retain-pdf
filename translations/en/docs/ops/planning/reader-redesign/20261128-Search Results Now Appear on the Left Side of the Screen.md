> English translation of [docs/ops/planning/reader-redesign/20261128-搜索挪到底栏左边.md](../../../../../../docs/ops/planning/reader-redesign/20261128-搜索挪到底栏左边.md). The Chinese original is authoritative.

# Search bar moved to the left edge of the bottom bar; the "Table of Contents" option has been removed from the top bar. (2026-11-28)

User: "Please remove the "Contents" and "Search" options from the top left corner, and move the "Search" option to the bottom left corner."

## What was done?

- On the top bar, only the "Back" button (‹) and the title remain.
- **Search** (via `ReaderFinderToggles`: a magnifying glass icon + gray numbers indicating items needing revision, which opens the left-hand panel with "Search," "Bookmarks," and "To Do"). Move this to the far left of the bottom bar, placing it before "Bookmarks" and "Favorites." A slot named `startSlot` (located at the very front on the left) in `ReaderZoomHud` has been added to the bottom bar, and the reader page is placed within it. The appearance should match the other bottom bar buttons (26px high, gray icon, with hover/pressed states using ink colors, as defined in `hud.css`). `⌘F` functions as before.
- **Table of Contents:** The "Table of Contents" button in the top bar (`ReaderTocToggle`) has been removed. The fixed table of contents will now only be accessible through the pin icon on the table of contents card[The table of contents can be fixed in a designated section](20261128-The%20table%20of%20contents%20can%20be%20fixed%20in%20a%20column.md)). The `hasToc` property was only used for that button, so I removed it along with the button.

## Current Layout/Arrangement/Configuration

Top Bar: Left: Title | Center: Original Text | Compare ▾ | Translation | Right: Empty
Middle: Left Edge: Table of Contents (pinned to create a column) | Center: Page Content | Right Edge: Questions / Markdown / Download
Bottom Bar: Left: Search | Bookmarks | Favorites | Center: Page Number | Dark Mode - Zoom In + | Right: Brush ▾ | Screenshot ?

## Verification

Demonstration Mode (1440x900): In this mode, the button on the left side of the top bar only displays "Return to Homepage." The left side of the bottom bar features "Search / Bookmarks / Favorites," each with a height of 26px and icons of 16px. Clicking the "Search" button on the left opens a panel from 0 to 248 pixels, and the button is depressed when clicked. The `⌘F` key also opens the search panel. No page errors were encountered.

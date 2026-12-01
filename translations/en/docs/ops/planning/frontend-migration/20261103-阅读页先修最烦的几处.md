> English translation of [docs/ops/planning/frontend-migration/20261103-阅读页先修最烦的几处.md](../../../../../../docs/ops/planning/frontend-migration/20261103-阅读页先修最烦的几处.md). The Chinese original is authoritative.

# Improvements to the Reading Page: Addressing the Most Painful Issues

2026-11-03

## The Problem

User: "The reading page in RetainPDF needs a major overhaul. It's currently very difficult to use." The user described experiencing issues with a 89-page book, including: features hidden within the Markdown panel (table of contents, search, original/translated text switching), mode buttons only displaying icons, floating vertical bars and the bottom bar obscuring the text, zoom levels not matching the displayed content, poor formatting on the translated page, and synchronization issues between different views. The user suggested a new layout (a single top bar, a left-side table of contents, and "streaming translation" as the default reading mode) but requested that the core layout remain unchanged, focusing on addressing the most problematic aspects.

## What Was Done

- **Added text labels to mode tabs:** Original / Side-by-side / Translation (previously "Source File / Translation File," and only showing icons). For widths less than 640px, only the icons are displayed, with the text reserved for screen readers. Shortcut descriptions were also updated accordingly.
- **Prevented vertical bar and bottom bar from obscuring the text:** For widths of 600px or greater, space is reserved to the right of the reading area for the vertical bar and below for the zoom/page number controls (`--reader-rail-room`, `--reader-hud-room`). The content is placed outside of these reserved areas. Zoom calculations are based on the reading area, and the side-by-side view still displays two pages. This functionality is not supported on mobile devices, where the bars remain floating.
- **Moved the table of contents and search to the PDF side:** A "Table of Contents" and "Search" option are now located on the left side of the top bar. Clicking these opens a panel (900px wide), which occupies a portion of the reading area. If the width is insufficient, the panel will overlap the content. If it's too narrow, it will be hidden. These features are now implemented using blocks already available on the reading page (`shared/content/reader-find.ts`), rather than the Markdown panel. The table of contents uses title blocks (formulas within titles are read as text: H₂O, α), indicating the current section. Search results are displayed within both the translated and original text of each block, with matches highlighted. A maximum of 200 results are displayed, and pressing Enter jumps to the first result. Clicking a result navigates to that block.
- **First use of the `@retainpdf/ui` basic components:** This includes `Button` and `Input` elements (without predefined variants). The styling is defined within the reader's own `styles/finder.css` file.  New code is restricted from using raw `<button>` and `<input>` elements (basic components enforce this).

## What Was Tested

The changes were tested with a 89-page book:
- Table of contents with 46 entries; clicking "Open Layer State..." navigates to page 6.
- Searching for "hyperconjugation" returns 2 results, navigating to page 41.
- Screenshots were taken at widths of 1440, 667 (Studio book label), and 400.
- Frontend tests cover 2447 cases (4 new cases: table of contents, current section, search, formulas in titles), and desktop tests cover 60 cases.

## What Was Not Done

- **New layout (single top bar, persistent left-side table of contents, "streaming translation" as the default reading mode synchronized with the PDF):** This was not implemented in this iteration, as the user specifically requested to avoid major layout changes. It may be considered in the future.
- **Zoom level display and translation page formatting:** These are backend-related issues and were not addressed in this update.
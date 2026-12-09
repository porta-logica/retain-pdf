> English translation of [docs/ops/planning/reader-redesign/20261127-左栏收拢目录搜索书签待处理.md](../../../../../../docs/ops/planning/reader-redesign/20261127-左栏收拢目录搜索书签待处理.md). The Chinese original is authoritative.

# Left Sidebar: Table of Contents, Search, Bookmarks, To-Do

2026-11-27. The second step in redesigning the reading page interface, following [the book area and a docking panel on the right](20261127-Book%20page%20area%20and%20a%20docking%20station%20on%20the%20right.md). Users said, "Keep going, it needs to be done."

## Why

Elements for "jumping around within the book" are scattered: "Table of Contents" in the top-left corner (opens a floating card), "Search" in the bottom bar (opens the same card, popping up from the bottom), "Bookmarks" in the bottom bar (adds a bookmark, with a list popping up next to it), and "⚠ N To-Do" (another pop-up window). The bottom bar contains seven sets of controls.

## How it Relates to Previous Decisions

11-20 Users said that "clicking 'Table of Contents' should be a floating element." The Table of Contents and Search were moved from the left sidebar of the book area to floating cards (`feat/reader-toc-float`).
This time, we are **not overturning the previous decision: it defaults to being floating** (it closes when you click outside, press Esc, or click an item in the Table of Contents or Bookmarks). There is a new **pin icon** in the header to "pin" the entire left sidebar and make room for the book area.
The user chooses whether to pin it, and the setting is saved locally.

## What Was Done

- **A left sidebar with four tabs:** Table of Contents, Search, Bookments, To-Do (`ReaderFinder`, reusing existing components and class names). The To-Do tab only appears if there are items to be processed; if it's open, clicking it returns to the Table of Contents.
In the Table of Contents, the original "by Bookmark / by Title" is now "by PDF Table of Contents / by Title" to avoid confusion with the new "Bookmarks" tab.
- **Entry Points:** A button in the top-left corner opens/closes the left sidebar (opening it to the last-used tab). The To-Do area displays a number indicating the number of items. `⌘F` opens the Search tab. The Search button in the bottom bar has been removed.
- **Pinning** (`data-pinned`): The entire left sidebar, from below the header to the bottom of the window, has a width of `--reader-sidebar-width` (300px). The root node is `is-sidebar-pinned`.
The book area is reduced by `--reader-stage-left` (extending the previous `.reader-stage` class, adding only the left-side variable). When pinned, clicking on the book or pressing Esc will not close the sidebar; pressing Esc in the search box only returns the cursor to the book.
Pinning is also considered in the "comparison mode" (`compareFitsStage` checks if it fits on both sides). If the width is less than 900px, it cannot be pinned ( `SIDEBAR_PIN_MIN_VIEWPORT`), and it remains floating.
- **Local Storage:** `retainpdf.reader.sidebar.v1` stores whether the sidebar is pinned, whether it was open when pinned, and which tab was open. When opening the reading page, it opens with the pinned state and the last-used tab.
- **Bookmarks:** The bottom bar only contains the "Add Bookmark to this Page" button. The bookmark list opens in the left sidebar (`ReaderBookmarkList`, clicking an item goes to that page, and 'x' deletes it). Both use the same `useReaderBookmarks` hook, and the bookmark storage includes a subscription feature (`subscribeReaderBookmarks`), so changes in one affect the other.
- **To-Do:** The `ReaderIssuesControl` in the bottom bar has been removed. The data loading and N/Shift+N functionality have been moved to `useReaderIssueNav`, which is attached to the left sidebar's outer shell (allowing access even when the sidebar is closed). The list is `ReaderIssueList`.
- The bottom bar now only contains: Page number, "Add Bookmark to this Page", Dark Mode toggle, Zoom, and Keyboard Shortcuts.
- When the book area is narrow (the left sidebar is pinned, and the right panel is open, leaving only about 400px of width), the buttons in the bottom bar cannot be centered. The book area is set as a container (`container: reader-stage / inline-size`), and when the width is less than 560px, the buttons are moved to the top of the bottom bar.

## Measurements (Demo Mode, 1440x900)

| Step | Page Area | Top Bar | Left Panel |
|---|---|---|---|
| Compare, left panel retracts | 0-1440 | Compare | None |
| Tap the dot on the left side of the top bar | 0-1440 | Compare | Floating, 12-352 |
| Tap the page | 0-1440 | Compare | Retracted |
| Re-open, tap the pin icon | 300-1440 | Compare | Pinned, 0-300; Tapping the page or pressing Esc will not retract. |
| Refresh | 300-1440 | Compare | Still pinned, still open, stopped at the previous tab. |
| Re-open Markdown | 300-720 | Collapses to a single column original (420 width does not allow for two columns) | Pinned; the small ball is raised to the top of the bottom bar. |
| Window resizes to 820 | 0-410 | Single column | Returns to floating. |

Add bookmarks to the bottom bar; they will immediately appear in the "Bookmarks" section of the left panel. Use `⌘F` to switch to the search tab.

## Next Steps

- Can the left panel be resized wider or narrower? Users have indicated that it is too narrow, so we should consider adding this feature.
- After implementing the learning system, the "Book Card Points / Places I've Consulted" feature could be the fifth tab in the left panel. At that time, we can consider whether to allow the extension to register tabs in the left panel (adding a contribution form).

> English translation of [docs/ops/planning/reader-redesign/20261127-书页区和右边一个停靠位.md](../../../../../../docs/ops/planning/reader-redesign/20261127-书页区和右边一个停靠位.md). The Chinese original is authoritative.

# Book Page Area and Right-Side Docking

2026-11-27. The first step in redesigning the reading page layout.

## Why

Users have provided feedback on the redesign of the reading page (three-zone workspace: left navigation, central book page, right-side learning workspace). After reviewing the code, three of the issues raised are valid:

1. **The two docking panels on the right overlap each other.** The Markdown panel (`ReaderAssistantDock`, width `--reader-ai-split-width`) and the question window docked to the right (`AskWindow`, uses `react-rnd` and occupies space reserved for the book page) both start from `right: 0` and move to the left. The book page takes precedence based on its width, but the two panels end up overlapping.
2. **Opening a panel reduces the comparison view to a single column of original text.** In `pane-composition.ts`, `assistantOpen && mode === "compare" ? "source"` (left over from when AI features were removed on 11-03), and `ReaderCompareGrid` also has a similar configuration. When a Markdown panel is open on the right on a wide screen, the book page view is reduced to a single column.
3. **The positioning relies on `position: fixed` and viewport calculations, causing them to interfere with each other.** The scrollbar, bottom bar, ball, and two prompts each have a `calc((100dvw - panel width) / 2)` calculation. Adding the question window docked to the right adds another `max(panel width, question window width)` to each of these calculations. Adding another left-side panel or other panel would require a complete rewrite.

Several other suggestions in the feedback conflict with previously defined user preferences, and those aspects will not be changed at this stage: restoring the menu to the top bar, removing the ball (user-defined on 11-20: "only include the directory, mode, download, and close options in the top bar"); making the right side a docking learning workspace (user-defined on 11-25: whiteboard and notes are floating windows); and displaying "Ask" on the hover area (no pop-ups when selecting text or hovering during reading). The left-side panel will consolidate the directory, search, bookmarks, and pending items, and these changes will be considered after this initial step.

On 11-27, the user stated "Let's start," and the following three changes are being implemented without moving any of the menu entries.

## What was done

### Book Page Area (`.reader-stage`)

A new `<div className="reader-stage">` element has been added within `ReaderAppReactPdf` to contain the scrollbar ( `ReaderCompareGrid`), bottom bar (`ReaderZoomHud`), and ball (`ReaderToolBall`):

```
.reader-react-root { --reader-stage-right: 0px; }
.reader-react-root.is-assistant-open { --reader-stage-right: var(--reader-ai-split-width); } /* When a panel is docked */
.reader-react-root[data-right-inset] { --reader-stage-right: var(--reader-right-inset); } /* When extending to the right */
.reader-stage { position: absolute; inset: 60px var(--reader-stage-right) 0 0; }
```

The scrollable container `inset: 0` fills the area of the page content. The bottom bar and the icon are changed to `position: absolute`, and are centered and aligned to the bottom right of the page content, no longer having their widths reduced by the panel width.
The page content area does not have a `z-index` and is not clipped. The layers of the elements within the page content area still have the same hierarchy as other floating elements under the root node. Elements that pop out from the bottom bar and the icon are not clipped.
The two prompts (loading failed, optional artifact failed) are drawn on the overlay layer, outside the page content area, and remain `fixed`. They are centered horizontally using `--reader-stage-right` and have their width adjusted.
In the future, a column will be added to the left, and only the `inset` of `.reader-stage` and a `--reader-stage-left` variable will be modified.

On narrow screens (less than 900px), the panel still only hides the scrollable container and the bottom bar, while the icon remains visible (it is located within the page content area, and the right side of the page content area extends to the width of the panel, maintaining its original position).

### Only one panel is allowed on the right; subsequent panels are hidden.

- When an extension is placed on the right side ( `reserveRight` changes from 0 to a positive value), the reading page closes any panels that are currently open: `useRightDockSlot` ( `app/use-reader-extension-host.ts`).
- When a panel is opened ( `activePanel` changes from null to a value), the extension moves itself: The question window has an additional global property called `dockTaken` (`@retainpdf/ask`).
When `dockTaken` becomes true, the window on the right side reverts to a floating state, and its remembered position remains unchanged (it will still be on the right side the next time it is opened, and closing the panel with the "hide subsequent panels" option will close the panel).
- Both sides only reflect the state at the moment of change: When the extension is newly placed on the right side, or the host is about to close a panel, `dockTaken` is still true, and the extension cannot move itself.

The contribution table needs to know the value of `reserveRight` before the layout is generated, so `useReaderExtensionHost` is separated into `useReaderContributionTable` (which handles the table and `reserveRight` ).
First, `useReaderContributionTable` is called, then the layout is generated, and finally, an endpoint is created for the extension.

### Layout Adjustment Based on Width

The input to `resolveReaderPaneComposition` includes `compareFits`. The reading page calculates its layout using `compareFitsStage(width of the page content area, presence of elements on the right side)`: If there are elements on the right side and the width of the page content area is less than `COMPARE_MIN_STAGE_PX` (720, which is 360 per column), it will be rendered in a single column original. If there are no elements on the right side, it will not be rendered in a single column (narrow screens do not use this logic by default). If the width has not been determined yet, it will not be rendered in a single column to avoid a brief flickering effect.
`resolveReaderGridPresentation` no longer adjusts the layout based on `markdownSplit` itself; it follows the layout defined by `paneComposition`.

The base page width is also adjusted: When reading in a single column, if there are elements on the right side (a panel or a question window is placed on the right side), the effective width is calculated as twice the width of the page content area. 50% of this width fills the remaining column (this is how Markdown was originally implemented, and the question window was not placed on the right side previously). When rendering in a comparison view, the width is based on the width of the page content area, and 50% represents one column.

By the way: When the browser window is resized, the floating question window will move back into the screen (its remembered position will not be changed).

## Measurements (Demo Mode, 1440x900)

| Step | Page Area | Top Bar | Bottom Bar (Center) | Other |
|---|---|---|---|---|
| Comparison, right side empty | 0–1440 | Compare two columns | 720 | |
| Open Markdown | 0–720 | Compare two columns (previously single column) | 360 | Panel 720–1440, ball at 652–698 |
| Question window on the right | 0–1000 | Compare two columns | 500 | Markdown closed, question window 1000–1440 |
| Open Markdown again | 0–720 | Compare two columns | 360 | Question window returns to floating |
| Window reduced to 1200 width | 0–600 | Single column original, page width 576 fills the column | 300 | Floating question window moves back to 700–1200 |

## Next Steps

- Left column: Combine the table of contents, search, bookmarks, and to-do list into a collapsible left column (becomes a floating layer on narrow screens). Add a `--reader-stage-left` to the page area. Acknowledge user input.
- Whether the Markdown panel and question window can be displayed side-by-side (or vertically) will be evaluated later, after the whiteboard and notes floating windows are implemented.

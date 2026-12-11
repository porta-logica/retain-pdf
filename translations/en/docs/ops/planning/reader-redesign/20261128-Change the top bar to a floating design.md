> English translation of [docs/ops/planning/reader-redesign/20261128-顶栏改成悬浮.md](../../../../../../docs/ops/planning/reader-redesign/20261128-顶栏改成悬浮.md). The Chinese original is authoritative.

# Top bar changed to floating

2026-11-28 Afternoon. User: "My idea is to remove the top bar and use a floating design. What do you think? I feel it would be more immersive."
I agreed and suggested a solution, and the user replied, "Okay, let's do it according to what you said." During the implementation, the user said, "Don't put the book title on the return button on the left."
The button in the upper left only shows the return function, and the book title is no longer displayed (`.reader-workspace-title` is removed).

## Why it's possible to float now

In the morning, the [three-layer shell](20261128-Three-Layer%20Shell.md) changed the top bar to occupy a full line because there were too many floating elements (top bar, two groups of buttons on the left and right, a small ball in the lower right corner),
which obscured each other, and it was necessary to calculate which element should yield to which using `--reader-stage-*`. After several iterations of reduction, the top bar was reduced to only two groups: the left side with the return and book title, the middle with the original / comparison / translation, and the right side was empty.
It's not cost-effective for these two groups to occupy a full line of 54px.

## Implementation

- **Floating within the page area, not the entire window:** `ReaderWorkspaceTabs` is moved from the root node to `.reader-stage`, just like the vertical bar on the right edge.
The fixed navigation bar on the left, the search bar, and the docked bar on the right will not be covered; the tabs are centered relative to the page area, so no offset calculation is needed.
- **Two capsules:** `.reader-workspace-bar` is changed to absolute (top 8, left and right 12), this layer is transparent, `pointer-events: none`, so the page is still clickable and text can be selected;
only the upper-left capsule `.reader-workspace-start` (only the return button, 40x40, paper background, thin border, same as the vertical bar) and the upper center tabs `.reader-workspace-center` are clickable.
The tab capsules are changed to a paper background. Both capsules have a height of 40. The three sections are fixed in which column: when the upper-left capsule is not rendering, the tabs will not be pushed to the first column.
- **Always displayed, not automatically hidden:** Mode tabs are used frequently; in the morning, the automatic hiding of the bottom bar was also removed because it was not user-friendly.
- **Page yields the top space:** The root node `--reader-float-bar-room: 56px` (8 + 40 + 8). The blank space above the first page (`.reader-react-pdf-wrap`'s padding-top)
and the translation toggle switch in the upper right corner of the source bar (`.reader-react-pdf-pane-action`'s top) both use this value. When in comparison mode, this switch is exactly in the center of the page area, and it will be hidden under the tabs.
The reading line `READER_SCROLL_FOCUS_PX` is changed from 48 to 56, so when jumping to a page, the top of the page stops 8px below the capsule, just like the first page.
- **Layering:** z-index is 29, one level lower than the right-edge vertical bar (30); when the docked bar occupies the entire middle workspace (30) on a narrow screen (< 900), it covers them, but it will not be on top of the Markdown tabs.
- **The translation group:** It remains on the right side of the tabs; on a narrow screen (≤ 720), it is moved to below the tabs (previously fixed below the top bar).
- `shell-metrics.ts` removes `READER_TOPBAR_HEIGHT`, `READER_DOCK_INSETS.top` is changed to 0, so the question window doesn't need to yield space above it when placed to the right; the CSS removes `--reader-topbar-h`.
- The skin variable `--reader-chrome-bar-shadow` is changed from "the bottom shadow of the entire top bar" to "the shadow of the two capsules", with a light shadow as the default value.
- `ReaderWorkspaceTabs` removes the unused `end`, and the right section is just an empty element for spacing, so the tabs are centered.

## Measurements (demo mode)

| Scenario | Top-left Capsule | Tab | Top of First Page | Other |
|---|---|---|---|---|
| 1440x900 Resolution | 12–52, 8–48 | 661–779, offset from the center of the page area by 0 | 56 | Tapping in the blank area of the transparent layer will place the content on the page. |
| Open Left Column | 260–300 | 785 onwards, center of the page area 248–1440 | — | The left column is not covered. |
| Open Markdown | 12 onwards | 301 onwards, center of the page area 0–720 | — | The anchor column 720–1440 is not covered. |
| 760 Width | 12–52 | 321 onwards | 56 | When Markdown is open, the anchor column covers the capsule. |
| 390 Width | 12–52 | 136 onwards | 56 | — |

When scrolling down, the page slides from under the capsule.

## Future

Currently, the bottom bar is the only full-width bar. If desired, it could be modified to display three small capsules (left: search, bookmarks, collections; center: page number, zoom; right: pen, screenshot), but this has not been implemented.

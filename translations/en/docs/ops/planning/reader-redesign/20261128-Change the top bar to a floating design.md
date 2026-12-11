> English translation of [docs/ops/planning/reader-redesign/20261128-顶栏改成悬浮.md](../../../../../../docs/ops/planning/reader-redesign/20261128-顶栏改成悬浮.md). The Chinese original is authoritative.

# Top bar changed to floating

2026-11-28 Afternoon. User: "My idea is to remove the top bar and use a floating design. What do you think? I feel it would be more immersive."
I agreed and suggested a solution, and the user replied, "Okay, let's do it according to your suggestion." During the implementation, the user also said, "Don't put the book title on the return button on the left side."
The button in the upper left corner will only display the return button, and the book title will no longer be displayed (`.reader-workspace-title` is removed).

## Why it can now float

In the morning, the [three-layer shell](20261128-Three-Layer%20Shell.md) changed the top bar to occupy a full line because there were too many floating elements (top bar, two groups of buttons on the left and right, a small ball in the lower right corner),
which obscured each other, and it was necessary to calculate which element should yield to which using `--reader-stage-*`. After several iterations of reduction, the top bar was reduced to only two groups: the left side with the return and book title, the middle with the original / comparison / translation, and the right side was empty.
It's not cost-effective for these two groups to occupy a full line of 54px.

## Implementation

- **Floating within the page area, not the entire window:** `ReaderWorkspaceTabs` is moved from the root node to `.reader-stage`, just like the vertical bar on the right edge.
The fixed navigation bar on the left, the search bar, and the anchor bar on the right will not be covered. The tabs are centered relative to the page area, so no offset calculation is needed.
- **Two capsules:** `.reader-workspace-bar` is changed to `absolute` (top 8, left and right 12). This layer is transparent and has `pointer-events: none`, so the page can still be clicked and text can still be selected.
Only the upper-left capsule `.reader-workspace-start` (only the return button, 40x40, with a paper-like background and thin border, the same as the vertical bar) and the upper-center tabs `.reader-workspace-center` are clickable.
The tabs' background is changed to a paper-like color. Both capsules have a height of 40. The positions of the three segments are fixed in specific columns: when the upper-left capsule is not rendered, the tabs will not move to the first column.
- **Always displayed, not automatically hidden:** Mode tabs are used frequently; also, the automatic hiding of the bottom bar was removed in the morning because it was not user-friendly.
- **Giving space at the top for the page:** The root node `--reader-float-bar-room: 56px` (8 + 40 + 8). The blank space at the top of the first page (`.reader-react-pdf-wrap`'s padding-top)
and the translation toggle switch in the upper right corner of the source bar (`.reader-react-pdf-pane-action`'s top) both use this value. When in comparison mode, this switch is exactly in the center of the page area, and it will be placed under the tabs.
The reading line `READER_SCROLL_FOCUS_PX` is changed from 48 to 56, so when jumping to a page, the top edge stops 8px below the capsule, just like the first page.
- **Layering:** z-index is 29, which is one level lower than the vertical bar on the right (30). When the screen is narrow (less than 900), the anchor bar, which fills the middle workspace (30), will cover them, but it will not be placed on top of the tabs in the Markdown.
- **The translation group:** Remains on the right side of the tabs; when the screen is narrow (≤ 720), it is moved to below the tabs (previously fixed below the top bar).
- `shell-metrics.ts` removes `READER_TOPBAR_HEIGHT`, `READER_DOCK_INSETS.top` is changed to 0, so the question window doesn't need to leave space above it when it's placed on the right; the CSS removes `--reader-topbar-h`.
- The skin variable `--reader-chrome-bar-shadow` is changed from "the bottom shadow of the entire top bar" to "the shadow of the two capsules", with a light shadow as the default value.
- `ReaderWorkspaceTabs` removes the unused `end`, and the right segment is just a placeholder empty element to center the tabs.

## Measurements (demonstration mode)

| Scenario | Top-left Capsule | Tabs | Top of First Page | Other |
|---|---|---|---|---|
| 1440x900 Resolution | 12-52, 8-48 | 661-779, offset from the center of the page area by 0 | 56 | Clicking in the blank area of the transparent layer will place the cursor on the page. |
| Left Column Open | 260-300 | 785 and up, center of the page area from 248-1440 | - | The left column is not covered. |
| Markdown Mode Enabled | 12 and up | 301 and up, center of the page area from 0-720 | - | The fixed column from 720-1440 is not covered. |
| 760 Width | 12-52 | 321 and up | 56 | When Markdown mode is enabled, the fixed column covers the capsule. |
| 390 Width | 12-52 | 136 and up | 56 | - |

When scrolling down, the page area slides past the bottom of the capsule.

## Further Development

Currently, the bottom bar is the only full-width bar. Users could potentially configure it to display three smaller capsules (left: search, bookmarks, collections; center: page number, zoom; right: drawing, screenshot), but this feature has not been implemented.

> English translation of [docs/ops/planning/reader-redesign/20261128-底栏改成悬浮.md](../../../../../../docs/ops/planning/reader-redesign/20261128-底栏改成悬浮.md). The Chinese original is authoritative.

# Change the bottom bar to a floating design

November 28, 2026. After [changing the top bar to a floating design](../../../../../../docs/ops/planning/reader-redesign/20261128-顶栏改成悬浮.md) and [hiding it when not in use](../../../../../../docs/ops/planning/reader-redesign/20261128-顶栏读的时候藏起来.md), ...
On the page, only the bottom bar remained as a solid line. I suggested changing the method for the top bar to use three small capsules, and the user replied, "Okay, proceed with designing the bottom bar."

## Instructions/Method/Procedure:

(The specific translation of "做法" depends on the context. Here are a few options:)

- **Floating below the page area, without occupying a line:** The `ReaderZoomHud` is moved from the root node to the `.reader-stage`, similar to the top bar and the vertical bar on the right.
- It only covers the page area: The fixed table of contents, search bar on the left, and the docked bar on the right are not covered. The central area is aligned with the page area.
- Only a single line remains in the root node, removing `--reader-bottombar-h` and `READER_BOTTOMBAR_HEIGHT`.
- `READER_DOCK_INSETS` is set to 0 for both top and bottom, ensuring that the question window covers the entire height when docked to the right.
- **Three capsules:** The `.reader-bottombar` is changed to `absolute` (bottom 8, left and right 12), this layer is transparent, and `pointer-events: none` is applied.
- There is one capsule for each of the three sections: left (search, bookmarks, favorites, a prompt indicating changes), center (page number, dark mode, zoom), and right (pen ▾, screenshot, ?). Each capsule is 34 pixels high and clickable.
- The column numbers for each section are fixed and aligned to the edges.
- The border uses `--reader-hud-edge-*`, the shadow and the top bar share `--reader-chrome-bar-shadow`, and the descriptions for these two skin variables have been updated accordingly.
- **Always visible:** The page number needs to be visible, so it is not hidden like the top bar.
- **Collapses into a single capsule when the page area is narrow merge (``@container reader-stage (max-width: 600px)``):**
- The size is determined by the page area, not the window size, so it is considered even when both sidebars are open.
- The three sections are combined into a single horizontal capsule with a spacing of 6 pixels.
- When even narrower (≤ 420), the shortcut key explanation (?) is hidden, but it can still be opened by pressing the `?` key. On touch screens, shortcut keys are not typically used.
- **Making space:**
- The horizontal scrollbar within the bar and the error message (`.reader-react-error`) are moved upwards to create space of `--reader-float-bottom-room: 50px` (8 + 34 + 8).
- The optional failed artifact prompt (`.reader-error-notice`), which was previously positioned 12 pixels from the top, now appears below `--reader-float-bar-room` to avoid overlapping with the tabs.
- A space of 20vh is already reserved below the page area, allowing the user to swipe up to the capsule on the last page.
- **Stacking order:**
- The bottom bar has a z-index of 29, the same as the top bar. When the docked bar (30) on a narrow screen covers them.
- The vertical bar on the right is reduced from 30 to 28: When the shortcut key explanation pops up above the bottom bar, it covers the vertical bar (tested, at 30, the vertical bar covers the explanation).
- **Shortcut key explanation:** Previously, there was no maximum height, which caused the top to extend beyond the window when the window was short. It is now changed to `max-height: calc(100dvh - 72px)`, allowing it to scroll internally.
- The phrases "bottom bar" that appear on the interface have been modified: the prompt for when the bookmark is empty, the "click the page number" in the shortcut key explanation, and the "to-do" in the left sidebar.

## Over-the-Top (Demo Mode)

| Situation | Left | Center | Right | Other |
|---|---|---|---|---|
| 1440x900 | 12–108 | 628–812, centered with the page area | 1308–1428 | 8px from the bottom edge; all buttons are reachable |
| Opening Markdown | 12–108 | 268–452, centered within the page area (0–720) | 588–708 | The sidebar is not obscured |
| Width 760 | 12–108 | 288–472 | 628–748 | — |
| Width 1000, Left Sidebar and Table of Contents fixed | Merged into a single element: 508–988 | | | Page area: 496–1000 |
| Width 390 | Merged into a single element: 12–378 | | | ? Collapses, not overlapping |

- The "Brush" menu ▾ pops up, and the element on the right is reachable.
- The "Favorites" card pops up.
- Clicking the page number input and entering "3" jumps to page 3/4.
- The "Shortcut Keys" explanation is located at 22–850, covering the vertical bar.
- No errors are displayed on the page.

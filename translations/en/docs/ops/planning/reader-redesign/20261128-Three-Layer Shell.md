> English translation of [docs/ops/planning/reader-redesign/20261128-三行壳层.md](../../../../../../docs/ops/planning/reader-redesign/20261128-三行壳层.md). The Chinese original is authoritative.

# Three-Row Layout: Top Bar, Middle Work Area, Bottom Bar

2026-11-28. User-suggested solution: Change the reader from "full-screen stacking + floating capsule + --reader-stage-* offset calculation" to a standard "top-middle-bottom three-row full-width Flex layout."
This aims to solve issues such as obscuring the page, misaligned sections, and conflicts between toolbars. The functional logic will remain unchanged initially, with the overall layout being modified first. The visual design will retain the black, white, and gray paper-like aesthetic, without adding colored labels or emojis.

```
+------------------------------------------------------------------------------+
| Top Bar (54px): < Back · Left Panel · Title Original | Compare | Translation Ask · Markdown · Compare · Download |
+------------------------------------------------------------------------------+
| Middle Work Area (flex: 1; min-height: 0; overflow: hidden; horizontal layout) |
| [Left Panel (pinned)] | [Page Area (flex: 1)] | [Right-side Dock/Question Window space] |
+------------------------------------------------------------------------------+
| Bottom Bar (36px): Bookmarks · Edit Translation (to be re-rendered) Page Number · Dark Mode · Zoom Pen ▾ · Screenshot · ? |
+------------------------------------------------------------------------------+
```

## What was discarded from previous designs:

- 11-06: Users chose "page extends to the bottom of the window, page number zoom floats above the page" – Now the bottom bar occupies a full row and remains visible, it does not float or collapse when scrolling.
- 11-20: Panel buttons moved to a floating bubble in the bottom right corner, 11-27: The bubble also moved to the bottom bar – Now the "Ask," "Markdown," and "Compare" options are in the right section of the top bar, while the "Pen" and "Screenshot" options are in the right section of the bottom bar.
- The permanent tool bar in the bottom left corner in drawing mode has been removed: It is hidden by default and must be expanded by clicking the "▾" next to the "Pen" option.

## What was implemented:

- **Root element** (`.reader-react-root`): `display: flex; flex-direction: column; height: 100dvh`. The heights of the two bars are `--reader-topbar-h: 54px` and `--reader-bottombar-h: 36px`. The JavaScript code used for these is located in `src/app/shell-metrics.ts`, and tests are performed on both sides.
- **Top bar** (`ReaderWorkspaceTabs` includes `start` / `end`): `grid-template-columns: minmax(0,1fr) auto minmax(0,1fr)`, ensuring that the tabs are centered in the viewport. The left section includes a back button, a left-side toggle (with an indicator for pending items), and the book title. The right section includes `ReaderBarTools place="top"` (with "Ask" listed first, followed by Markdown and version comparison), and a download button. The `--reader-tray-width` variable and the fixed tray, as well as the button group in the upper-left corner, have been removed.
- **Main workspace** (`.reader-workspace`): When the left sidebar is docked, it occupies one column in the horizontal layout (when floating, it is positioned absolutely and overlaps the upper-left corner). The book page area has `flex: 1; min-width: 0`, containing only `ReaderCompareGrid` and its loading/error messages (which are displayed absolutely and centered within the book page area). The right-side docked bar (`.reader-dock`) also occupies one column (with a width of `--reader-ai-split-width`, and the column divider is still draggable). The `.reader-dock-body` below the tab bar is rendered using `createPortal` to display panels (using the new `ReaderApi.panelHost`). When a panel is closed, this area is simply hidden. The Markdown panel retains its scroll position. When the "Ask" window is docked, it occupies the same width as one column in the horizontal layout. The "Ask" window itself is still a floating element, and the new `dockInsets` (representing the heights of the top and bottom bars) are applied to this column. On narrow screens (less than 900 pixels), the docked bar fills the entire main workspace.
- **Bottom bar** (`ReaderZoomHud`, class name `.reader-bottombar`): Includes bookmarks, a line of small text indicating the translation that has not yet been included in the PDF, and a "re-layout" button (previously a floating capsule in the lower-right corner). Also includes page number, dark mode toggle, and zoom controls. The right side includes `ReaderBarTools place="bottom"` (with a drawing tool ▾ and a screenshot button), and keyboard shortcuts. The bottom bar no longer automatically hides (the `use-hud-autohide` functionality has been removed).
- **Contribution table:** `ReaderToolbarItem` includes `place` ("top" / "bottom") and `dropdown` (the ▾ next to it). The "Ask" extension registers a screenshot button for the bottom bar.
- All `--reader-stage-left / -right`, `--reader-right-inset`, and `--reader-hud-room` variables have been removed. The skin variables `--reader-hud-shadow` and `--reader-hud-radius` (representing the shadow and rounded corners of the floating elements) have also been removed from the registry. The top bar has been updated to use `--reader-chrome-bar-shadow`.

## Features that are not yet implemented (space has been reserved in the layout, but these features are not yet available)

- The "Favorites" button on the left side of the bottom bar, the "Whiteboard" button on the right side of the top bar, and the table of contents short lines (minimap) on the left edge of the book page area: These features are not yet implemented, and placeholder buttons are not currently displayed.
- The plan includes a left sidebar with "Search / To Edit" options: The current left sidebar includes a table of contents and bookmarks. The table of contents will be reconsidered after the Minimap feature is implemented.

## Measurements (Demo Mode)

| Scenario | Top Bar | Middle Workspace | Bottom Bar | Other Areas |
|---|---|---|---|---|
| 1440x900 Default | 0-54 | 54-864 | 864-900 | Page Area: 0-1440 |
| Opening Markdown | Same as above | Same as above | Same as above | Page Area: 0-720, Docked Bar: 720-1440 |
| Question Window on the Right | Same as above | Same as above | Same as above | Page Area: 0-1000, Empty Space & Question Window: 1000-1440, 54-864 |
| Left Bar Anchored | Same as above | Same as above | Same as above | Left Bar: 0-300, Page Area: 300-1440 |
| Width 760 | 0-54 | 54-864 | 864-900 | Left Bar floats, only icons remain in the top bar |

Right side of the bottom bar: Pen, Pen ▾, Screenshot, Keyboard Shortcuts; Clicking on Pen ▾ reveals options for brush type, color, and undo.

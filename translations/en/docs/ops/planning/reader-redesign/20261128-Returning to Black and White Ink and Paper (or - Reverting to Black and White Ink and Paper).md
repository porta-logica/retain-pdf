> English translation of [docs/ops/planning/reader-redesign/20261128-收口回黑白纸墨.md](../../../../../../docs/ops/planning/reader-redesign/20261128-收口回黑白纸墨.md). The Chinese original is authoritative.

# Streamlining and Simplifying the Interface

2026-11-28. After completing the three layers of the shell, the user requested "no further addition of new features." The existing interface will be streamlined and simplified to a minimalist style using black and white, aligning with `classic.css` and the `reader-prototype.html` prototype. Only existing features will be modified, no new ones will be added.

## 1. Left Sidebar Default State

- When the reader page is opened, the left sidebar is always collapsed (initialized to `null` in `use-reader-finder.ts`). This applies whether it was previously "pinned" or open. It only expands when the toggle in the top bar is clicked or `⌘F` is pressed.
- The "pinned" state and the last viewed tab are still saved locally and used when reopening. This overrides the "pinned" state, which will now always open in the collapsed state.
- The pending notification badge (on the left sidebar toggle and tabs) will be changed from yellow (`--warn`) to a black circle with white text.
- The table of contents will eventually be redesigned as a minimap floating on the left edge of the content area, but this will not be implemented in this iteration.

## 2. Moving the Question Window to the Right Dock

- The `AskWindow` will be integrated with a `dockHost`: when placed on the right side, it will be rendered using `createPortal` within the dock (using `HostedDock` in `dock-host.tsx`, which fills the entire area, with a 6px line on the left edge that can be dragged to adjust the width; the position is remembered when released). It will no longer be a fixed floating window using `react-rnd`. The reader page will provide the `.reader-dock-body` (which is the `api.panelHost`) to the dock, sharing a container with the Markdown content. When the dock is placed, the width is defined by `--reader-dock-width` (which fills the entire central workspace on narrow screens). The `.reader-dock-spacer` will be removed.
- Hosts that are not assigned to `dockHost` will still float on the right side (the `dockInsets` will be preserved).
- The following will be removed: the 32px shadow on the right side, the colored model watermark in the center of the chat area (`.ask-watermark`), and the colored manufacturer logo on the answer's bottom buttons (replaced with grayscale icons, with the model name in the title and a small tooltip on click). All manufacturer logos will be set to `grayscale(1)`.
- The intensity of visual effects will be reduced: previously, there were glowing window borders, colored backgrounds for input fields, prominent glows, and a highlighted send button. Now, only a thin border (`--ask-composer-edge`, 28%) will be applied to the input field, and the button labels will be gray with a small colored dot (6px) in front of them. The `--ask-composer-bg` / `-glow` and `--ask-send-*` variables will no longer be defined (the existing values from the components will be retained, and they will be read directly from the components).

## 3. Unified Top Bar Buttons

- Remove remnants of the floating capsule era from `chrome.css`: the 36px height, border, shadow, `backdrop-filter`, scaling/shadow on press, and the filled black color when the panel is open for the download, back, and panel buttons.
- The back button, left sidebar toggle, ask/markdown/compare, download, and real-time translation buttons will have a height of 32px, the same rounded corners (`--reader-chrome-radius`, 8px), and a transparent background. They will have a 6% gray hover effect and a 10% gray pressed/active effect. The text will be 12px and bold (600).
- The skin variables `--reader-chrome-press-transform` and `--reader-chrome-press-shadow` are no longer used and will be removed from the registry.
- The book title remains in the left section of the top bar (`.reader-workspace-title`).

## 4. A Single Density Bar at the Bottom

- The "Bookmark" button now includes a small indicator ("Added Bookmark") and is positioned directly next to the "Collect" button. The "Collect" button currently has no functionality and displays a small card explaining that it is still under development (users should retain the entry point, and the "do not draw buttons that have no effect" rule from the three-layer shell should be discarded).
- The bottom bar buttons have the following specifications: height of 26, icon size of 14px, font size of 12px (bold), with the icon and text aligned on the same baseline. The "−" and "+" buttons for zooming have been replaced with icons.
- The class name for the bookmark button in the bottom bar has been changed to `.reader-bookmark-mark`. Previously, it had the same name as the expand/collapse arrows in the left-hand bookmark tree (`.reader-bookmark-toggle`, 22px wide), which caused the text to be vertically stacked after the addition of the "Added Bookmark" indicator.

## Measurements (Demo Mode)

| Scenario | Result |
|---|---|
| 1440x900 resolution, with the application "pinned" and running in the foreground | The left sidebar does not appear when the application is opened; the reading area occupies 0-1440 pixels. |
| 5 buttons in the top bar | All buttons are 32px high with 8px rounded corners. |
| Question window positioned on the right | Located within the `.reader-dock` element, with the `data-hosted` attribute, `overflow: hidden`, and no watermark; the dock occupies 1000-1440 pixels, and the reading area occupies 0-1000 pixels. |
| Dragging the left edge 100px to the left | The dock occupies 897-1440 pixels, and the reading area occupies 0-897 pixels. |
| Opening a Markdown file | The dock occupies 720-1440 pixels and displays the Markdown content; the question window reverts to a floating state. |
| A 760px wide window positioned on the right | Both the dock and the question window occupy 0-760 pixels, filling the entire workspace. |
| Bottom bar | Contains "Bookmark" and "Collect" buttons, all icons are 14px. |

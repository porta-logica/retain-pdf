> English translation of [frontend/packages/reader/styles/README.md](../../../../../../frontend/packages/reader/styles/README.md). The Chinese original is authoritative.

# `@retainpdf/reader` Style Truths

The production styles for the Reader are unified and assembled in `frontend/packages/reader/styles/entry.css`. `frontend/web/src/styles/entries/reader.css` is merely a thin proxy for the Web MPA. New Reader styles should not be written back to `frontend/web/src/styles/reader`.

## Consumption Chain

Web MPA:

```text
frontend/web/src/styles/entries/reader.css
  → frontend/packages/reader/styles/entry.css
  → frontend/web/dist/css/reader.css
```

Reader Package:

```text
frontend/packages/reader/scripts/styles.css
  → frontend/packages/reader/styles/entry.css
  → frontend/packages/reader/dist/styles.css
```

(Previously, there was an AI-generated style file `dist/ai.css`, which was removed on November 3, 2026, along with the RetainPDF AI.)

## Structure

```text
frontend/packages/reader/styles/
├── entry.css               # Reader complete style entry point
├── tokens.css              # Reader theme tokens
├── themes/                 # classic/jiangnan/mojia/night/seacliff
├── core/                   # Tailwind theme, ambiance base, and download feedback
├── layout.css / chrome.css / content.css / react-pdf.css
├── assistant-dock.css / panel-shell.css / finder.css / live-translation.css
├── float-markdown.css / hud.css / markdown.css / markdown-blocks.css
├── doc-theme.css           # Dark document (black background with white text: canvas inversion filter + layered dark paper and ink)
├── ask.css                 # Reading page question (src/ask/): floating question window, the "?" mark on the page
├── zoom.css                # Zoom viewer: the large frame overlaid on the page, the area that is redrawn at high resolution
└── dialog-shell.css / reader.utilities.css
```

Orphaned fragments that were not included in `entry.css` (e.g., `annotations.css` / `favorites.css` / `selection.css` / `region-popover.css` / `side-drawer.css`, totaling 1349 lines) have been removed. They had no references and included desktop build configurations. The draggable button styles (`fab*.css`) were removed along with the buttons themselves. New fragments must be explicitly `@import`ed within `entry.css`; otherwise, they will not be built, and no one will notice.

`frontend/web/src/styles/reader/*` represents legacy mirror files that have diverged from this directory and should not be rewritten or used as a reference.

## Ownership Rules

- Reader components, tools, themes, and content presentation styles are written in this directory.
- Do not introduce styles from the `frontend/web` homepage domain, such as bookshelves, uploads, status cards, or credentials.
- New selectors should use the `reader-*` prefix or a namespace that clearly belongs to a Reader component.
- When host-level generic capabilities are required, prioritize providing stable styles within the package instead of importing page styles from `frontend/web`.
- `entry.css` is the complete Reader entry point.
- Currently, non-modal floating elements in the Reader (e.g., download toast, selection strip, keyboard shortcut panel) obtain `reader-floating-surface` and `reader-floating-close` from `dialog-shell.css`; business fragments are only responsible for positioning, sizing, and internal content.
- Dock panels are **not floating elements**: they are attached to the right sidebar (`.reader-notes-panel--workspace`) and are not draggable or overlaid on the PDF. The floating and `--docked` states have been removed along with the `ReaderPanelShell`.

## Verification

```bash
npm --prefix frontend/packages/reader run build
npm --prefix frontend/web run build:css
npm --prefix frontend/web test -- 'tests/reader/*.test.mjs'
npm --prefix frontend/web test -- 'tests/architecture/*.test.mjs'
npm --prefix frontend/web run build
npm --prefix frontend/web run visual:check -- --base main --states reader
```

Compare the Reader pages (one screenshot per skin, with both translated and real-time translations) to the main page; only changes that are intended to be different are allowed. See `frontend/web/tests/README.md` for usage.
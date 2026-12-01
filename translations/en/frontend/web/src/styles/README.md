> English translation of [frontend/web/src/styles/README.md](../../../../../../frontend/web/src/styles/README.md). The Chinese original is authoritative.

# `frontend/web` CSS Architecture

Each of the three pages now loads its own independent CSS, rather than sharing a single, global stylesheet:

| HTML        | Web Entry        | Styles Source       | Output            |
|-------------|-----------------|-----------------------|-------------------|
| `index.html` | `entries/home.css` | `frontend/web/src/styles/**` | `dist/css/home.css` |
| `detail.html`| `entries/detail.css`| `frontend/web/src/styles/**` | `dist/css/detail.css`|
| `reader.html`| `entries/reader.css`| `frontend/packages/reader/styles/entry.css` | `dist/css/reader.css` |

`styles.css` is a compatibility copy of `home.css`; HTML files now directly reference `dist/css/*`.

The build process no longer includes `reader-legacy.css`, and the Reader feature no longer supports the `?engine=legacy` parameter. If you still find the old `dist/css/reader-legacy.css` file in the repository, it's an artifact from the past and is not part of the `build:css` output or runtime dependencies.

## Directory Structure

```text
frontend/web/src/styles/
├── entries/
│   ├── home.css          # Entry point for the homepage
│   ├── detail.css        # Entry point for the detail page
│   └── reader.css        # Thin proxy pointing to frontend/packages/reader/styles/entry.css
├── core/                 # Web cross-page base styles
├── pages/home/           # Homepage-specific styles
├── pages/detail/         # Detail page-specific styles
├── tokens.css / base.css / shadcn-theme.css
├── components*.css / dialog-shell.css
```

Reader styles should only be modified within `frontend/packages/reader/styles/*`. The old `src/styles/reader/` mirror has been removed on 2026-09-10.
(No references, consistent build output; namespace boundaries have followed the true source, with `*-legacy.css` and shell normalization to `base.css` being the exceptions).

### Book Detail Styles Boundaries

The book detail page no longer relies on a single `book-detail.css` file to handle all responsibilities. The homepage entry point assembles the following stable order:

| File                                    | Scope                     |
|------------------------------------------|--------------------------|
| 5 shell files under `features/book-detail/ui/` | Popup dual-column, cover area, quick download, right-hand tabs, scrollbar & narrow screen adaptation (`BookDetailShell` → `ArtifactQuickDownloads` → `BookDetailLeftReading` → `BookDetailRightTabs` → `BookDetailShellResponsive`, all are standard rules, and the order cannot be changed) |
| `features/book-detail/ui/tabs/overview/` | Overview: layout → info → activity → danger → responsive (standard rules, order cannot be changed) |
| `book-detail-processing/`               | "Progress" section, one file per component (see table below) |
| `book-detail-artifacts.css`            | File grouping, artifact card, preview & download actions |

Structural rules for cross-tab elements should only be placed in the shell files. Business cards can only modify their own files to avoid creating large, overlapping stylesheets again.

The `book-detail-processing/` directory is also split into components, and `entries/home.css` introduces them in the order shown in the table below:

| File                                 | Scope                                     |
|---------------------------------------|-------------------------------------------|
| `layout.css`                        | Section root layout; **shared variables** (card background / rounded corners, ink color levels) & subsection titles. Must be introduced first |
| `processing-card.css`                | "Progress" card shell, "reprocess" list for each site after opening the pipeline |
| `processing-head.css`                | Status bar: title, buttons on the right (including real-time translation, details, cancel), page number row, notifications & errors |
| `processing-hud.css`                 | HUD bar: small progress ring, total duration, model, token count |
| `processing-details.css`             | Details section: switch between errors / editorial / activity |
| `pipeline-rail.css`                 | Bottom design of logos for each station in the pipeline (location on the screen is in `assembly-line-labels.css`) |
| `ocr-range.css`                     | OCR specified page number |
| `failure-card.css`                  | A failure block in the "error" page |
| `job-history.css`                   | Job history |

Values shared between cards should only be defined as variables in `layout.css`; other files should reference these variables instead of copying values or borrowing class names from other components. Responsive rules follow the component and are placed at the end of their respective files.

## Component Styles Alongside Components

New or migrated component styles should be placed next to the component files, with the same name: next to `JobHistoryPanel.tsx` is `JobHistoryPanel.css`. Class names should not be changed (they are still global class names with a component prefix), and `entries/*.css` should import these files individually and in a specified order. This approach allows Tailwind CLI to parse arbitrary relative paths without changing the build process.

Add a declaration at the beginning of each file:

```css
/* @owns translation-coverage
 * @uses status-stage-flow        ← Optional: you really need to reference the class names of other components */
```

Selectors in the file can only use the `@owns` prefix, `is-` / `has-` state classes, and classes registered with `@uses`. Shared values (background colors, rounded corners, color levels) should be defined as CSS variables in the shared layer, and components should reference these variables instead of copying values.

Boundaries ( `tests/architecture/css-module-boundaries.test.mjs`):

- A single CSS file should be ≤ 400 lines. The list of oversized files in `helpers/css-oversize-allowlist.json` has been cleared (migration will be completed by 2026-10), and it should only be used to remove files, not add them. If a file becomes too large, split it into components.
- `@owns` / `@uses` constraints for component styles.

When splitting or moving files, use `npm run css:equivalence -- snapshot <baseline.json>` (before the change) and `compare` (after the change) to verify the three compiled results: home / detail / reader. If the order of rules, declarations, or imports changes, a list will be displayed showing the "rules that have been reordered and have the same property set" – these will cause visual changes if they match the same element on the screen. When splitting, try to maintain the original order of the rules.

Pitfalls encountered during splitting:

- The output order of `@utility` is determined by Tailwind and is independent of which file it is in or what line it is on. It can be assigned to any file; regular rules, `@media`, and `@layer` blocks are output in the order of the source code and can only be split into consecutive blocks, and must be imported in the original order.
- Do not split the same `@utility` (e.g., `hidden`) into two different files – the output order will change.
- A multi-line selector list (e.g., `a,\nb {`) starts with the first line, so if the split falls in the middle, one rule will be missing.

## Ownership Rules

1. Page-specific styles should only be included in the corresponding entry point:
   - Homepage: bookshelf, upload, workflow, status, credentials, collections & settings;
   - Detail Page: detail shell, events, artifacts & modals;
   - Reader: unified assembly in `frontend/packages/reader/styles/entry.css`.
2. Web cross-page base capabilities should be placed in `core/`, tokens/base, generic components, or `dialog-shell.css`.
3. Do not re-add all global imports to `src/input.css` or compatibility `styles.css`.
4. When writing new styles, first determine the page/package ownership, and then ensure that it is correctly imported into the entry point.
5. Page selectors and import boundaries are checked by gatekeepers such as `tests/architecture/css-page-namespace.test.mjs`.
6. The outer styles of popups and non-modal overlays should only be written in the `app-dialog-*`, `app-confirm-*`, `app-floating-{surface,close}` contracts in `dialog-shell.css`; page files can only override the layout of business content and should not create new masks, borders, rounded corners, close buttons, or layers.

## Build

```bash
npm --prefix frontend/web run build:css
# → dist/css/home.css
# → dist/css/detail.css
# → dist/css/reader.css

npm --prefix frontend/web run watch:css
```

`scripts/stamp-cache-version.mjs` will add content hash query parameters to the three CSS files referenced in the HTML. The chain of proxies for the Reader is:

```text
frontend/web/src/styles/entries/reader.css
  → frontend/packages/reader/styles/entry.css
  → frontend/packages/reader/styles/*.css
```

## Shared Symbol Locations

| Symbol                         | True Source Location |
|--------------------------------|-----------------------|
| `app-dialog-{overlay,content,shell,header,body,footer,close}` | `dialog-shell.css`   |
| `app-confirm-*` / `app-floating-{surface,close}` | `dialog-shell.css`   |
| `button-link` / `label` / `mono` | `components.utilities.css` |
| `status-card` / `app-button` / `inline-error` | `pages/home/components.utilities.css` |
| Web download toast             | `core/download-toast.css` |
| Reader UI & theme             | `frontend/packages/reader/styles/*` |

## Related

- `scripts/build-css.mjs`
- `scripts/stamp-cache-version.mjs`
- `frontend/packages/reader/styles/README.md`
- `src/FEATURES.md`
- `frontend/web/README.md`
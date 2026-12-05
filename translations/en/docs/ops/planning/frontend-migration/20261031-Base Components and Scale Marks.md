> English translation of [docs/ops/planning/frontend-migration/20261031-基础组件与刻度.md](../../../../../../docs/ops/planning/frontend-migration/20261031-基础组件与刻度.md). The Chinese original is authoritative.

# Basic Components and Spacing (2026-10-31)

Users find the frontend components to be chaotic. Currently, there isn't a consistent set of basic components that everyone uses. Each feature has its own buttons, menus, modals, and styles, leading to multiple ways of doing the same thing. This document outlines a plan to address this: a set of no more than ten basic components, defined font sizes and corner radii, a phased migration approach, and a "ratchet" mechanism to prevent regressions.

This is also the foundation for integrating with Studio and allowing users to modify the interface with AI (see [studio-workbench](../studio-workbench/README.md): fewer components, consistent naming, defined spacing, and AI changes affecting the entire application, reducing the amount of code needed for theme plugins.

## Current State (as of main 783b05078)

Scope: `frontend/web/src` and `frontend/packages/reader/src`, totaling 221 TSX files and 155 CSS files (over 20,000 lines of code).

| Item | Count | Description |
|---|---|---|
| Button Implementations | 3 | `packages/ui/src/components/ui/button.tsx`, `web/src/ui/components/button.tsx` (identical to the former), `web/src/ui/Button.tsx` (wrapped another layer, with a comment "Phase C: Migrate one by one," but not yet implemented) |
| Other Duplicates | 4 | `tabs`, `tooltip`, `sonner` exist in both packages and applications with identical content; `dialog` exists twice and has already diverged (differing by 158 lines). `Tabs` is unused, `Tooltip` is used in 1 location. |
| Hand-written `<button>` | 265 | 24 use the shared `Button` component. |
| Hand-written `<select>` / `<input>` | 21 / 66 | No shared components used. |
| Class Names for Buttons, Badges, etc. | 125 | `backup-settings-button`, `sync-settings-button`, `notify-settings-button` - CSS is largely copied, with `is-primary` and `is-danger` added. |
| CSS Rules for Button Styles | 286 rules, in 71 files |  |
| Custom Modals | 5 | Reader: `ReaderPanelShell`, `ReaderBookmarkControl`, `ReaderShortcutsHelp`; Bookshelf: `LibraryFilterMenu`, `SoftReaderHost` |
| Custom Dropdown Menus | 2 | `HomeAskComposerPicker`, `LibraryBatchToolbar` |
| Handling of Esc Key | 13 locations | Different behavior for focusing, closing, etc. |
| Font Sizes | 50 variations | 12px (158 times), 11px (103 times), 13px (93 times), plus 12.5px (27 times), 10.5px (23 times), and 11.5px (12 times) |
| Corner Radii | 37 variations | 999px (115 times), with other values ranging from 6px to 18px, almost every even number, plus 9px. |
| Styling Approaches | 4 | Plain CSS, Tailwind `@utility` (terminology), Tailwind classes in TSX (118 locations), Shadcn's `cva`; also 43 inline `style={{}}` |
| Large Components |  | Reader package: `PdfDocumentPane.tsx` (585 lines), `ReaderAppReactPdf.tsx` (447 lines), `LiveTranslationOverlay.tsx` (445 lines) (this package is not under the 380-line component limit) |

Things that are currently good and should be maintained: Colors primarily use theme variables (`themes/_contract.css`, `css-color-literals`, `tsx-color-literals` component limits); the theme contract already includes component state variables like `--btn-radius`, `--btn-primary-bg`, `--btn-primary-fg`, and `--panel-radius`; there are 12 baseline screenshots in `tests/visual/baseline` (`npm run visual:check`).

## What Won't Be Done

*   **Changing the visual style:** This initiative focuses only on code organization, so the interface should look the same. Minor visual differences due to rounding to the nearest 0.5px are expected.
*   **Complete rewrite at once:** A phased migration approach, with each piece migrated independently, allowing for frequent merges.
*   **Introducing new component libraries:** Radix-UI is already in use. Only its behavioral aspects (focus, Esc key, accessibility) will be used, while the visual styling will be custom.

## I. Basic Components

Only one version will be kept, located in `packages/ui`. The duplicate copies in `web/src/ui/components/` and `web/src/ui/Button.tsx` will be removed. Callers will be updated to import from `@retainpdf/ui`.

| Component | What it Controls | Key Interfaces |
|---|---|---|
| `Button` | All text-based buttons | `variant`: `primary` / `secondary` / `ghost` / `danger`; `size`: `sm` / `md`; `pending` (loading/disabled state); default `type="button"` |
| `IconButton` | Buttons with only an icon | Must have a `label` (used for `aria-label` and hover tooltip); otherwise, a type error will occur. |
| `Select` | Native dropdown | Wraps a native `<select>`, providing consistent borders, arrows, and disabled states; does not implement a custom dropdown (native is best on mobile). |
| `Field` + `Input` / `Textarea` | Input fields with labels | `Field` manages the label, description, and error (with automatic `aria-describedby`); `Input` and `Textarea` manage the input field itself. |
| `Badge` | Status indicators | `tone`: `muted` / `active` / `done` / `warn` / `danger`, corresponding to semantic colors in the theme. |
| `Menu` | Dropdown lists | Based on Radix's `DropdownMenu`: keyboard navigation (up/down), Esc to close, focus returned to the button. |
| `Dialog` / `Sheet` | Modals and side panels | Merges the existing two `dialog` implementations; `Sheet` will be used for reader panels. |
| `Panel` | Settings pages, cards in book details | Three slots for the title, description, and actions; corner radius uses `--panel-radius`. |
| `EmptyState` | Empty states | Already exists in `web/src/ui/icons/EmptyState.tsx`; will be moved to the package. |
| `StatusLine` | Status line below forms | Already exists in `form-status-line.tsx`; will be moved to the package. |

### Consistent Styling

*   Each basic component will have its own CSS file (with `@owns`), and variations will use `data-variant` / `data-size` attributes for selection, with colors and sizes defined using variables.
*   Tailwind's default visual styles (`bg-primary`, `rounded-md`, etc.) will no longer be used: they conflict with the existing theme and have been mentioned in the comments of `web/src/ui/Button.tsx`.
*   In functional components, only Tailwind's **layout classes** (e.g., `flex`, `grid`, `gap-*`, `min-w-0`) are allowed; color, font size, and corner radius are not defined using Tailwind.
*   Functional components' CSS should only handle their specific layout, not define the appearance of buttons, badges, or input fields.

## II. Spacing

Define values in `src/styles/tokens.css`, allowing themes to override them.

| Variable | Value | Current Implementation |
|---|---|---|
| `--text-2xs` | 10px | 10px, 10.5px |
| `--text-xs` | 11px | 11px, 11.5px |
| `--text-sm` | 12px | 12px, 12.5px |
| `--text-md` | 13px | 13px |
| `--text-base` | 14px | 14px, 15px |
| `--text-lg` | 16px | 16px, 18px |
| `--text-xl` | 20px | 20px and above (headings are separate) |
| `--radius-sm` | 6px | 6px, 8px |
| `--radius-md` | 10px | 9px, 10px, 12px |
| `--radius-lg` | 14px | 14px, 16px, 18px |
| `--radius-pill` | 999px | 999px |

`--btn-radius` and `--panel-radius` will be preserved, with default values updated to reference the above values. The rounding to the nearest 0.5px is the only expected visual change; screenshots will be taken during each migration phase.

## III. Migration Order

Each step will be a separate branch, followed by standard testing (`typecheck`, `build`, `test`), and visual regression testing (`visual:check`), along with screenshots of the affected area (1440 and 390 widths, `classic` and `night` themes).

| Step | Task | Reasoning |
|---|---|---|
| 0 | Foundation: Merge `packages/ui` and application duplicates, remove unused `Tabs`; create the ten basic components and spacing variables; implement the ratchet mechanism (see below). | This is the prerequisite for all subsequent steps. |
| 1 | Settings Page: Migrate the settings panels (backup, sync, notifications) and the settings dialog itself. | Most similar to a copy-paste operation, yielding the most immediate and visible benefits, and making it easier to see if the basic components are sufficient. |
| 2 | Book Details (including the "progress" page station buttons) and Bookshelf (toolbar, filter menu, batch operations menu) | The most frequently used pages. |
| 3 | Q&A, Upload, Credentials, Glossary |  |
| 4 | Reader Package: Replace custom modals with `Dialog`/`Sheet`; break down the large files and include this package in the 380-line component limit. | Most complex, used in both the desktop and mobile shells, so it will be addressed after the basic components are stable. |
| 5 | Admin Panel | Optional: Defer to later or skip entirely. |

During the migration:

*   The `id` and `data-*` attributes of elements must remain unchanged (tests and the ratchet mechanism rely on them).
*   Old class names can be temporarily left in place as aliases, to be removed after the corresponding piece has been migrated, to avoid making too many changes at once.

## IV. Ratchet Mechanism

Similar to `module-size` and `strict-ratchet`, this counts files and enforces limits. The baseline is defined in `tests/architecture/helpers/ui-primitives-baseline.json`:

*   The number of hand-written `<button>`, `<select>`, `<input>`, and `<textarea>` elements in each file: files that are not on the list must have a count of 0; files on the list cannot have their count increase; if the count decreases, the list must be updated.
*   New instances of `font-size` and `border-radius` literals (not `var(--…)`) in CSS are also tracked per file and cannot increase.
*   New `*-btn` and `*-button` class names: a list of existing names will be provided, and new names will result in an error.
*   Only imports from `@retainpdf/ui` are allowed for basic components; no new component files are allowed in `web/src/ui/components/`.

The files for the basic components themselves are not included in these checks.

## V. Risks

*   **Unforeseen visual regressions:** The baseline screenshots only cover 12 specific components.  Supplement the baseline with screenshots of the components being migrated, as needed.
*   **Tests using class names:** Some tests rely on class names. If a class name is changed, these tests will fail. Before migrating, check if the class name is used in `tests/` and switch to using `id` or `data-*` if necessary.
*   **Desktop Shell:** The reader package is also used by the desktop shell. Step 4 needs to be reviewed in the context of the desktop shell.

## To Be Determined

*   Whether to implement the admin panel (Step 5).
*   Whether to implement a custom version of `<Select>` (currently only a native implementation).
*   Whether to integrate the reader package refactoring (Step 4) with the Studio migration. (The reader might become a module within Studio).
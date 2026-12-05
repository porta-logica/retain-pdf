> English translation of [frontend/packages/ui/README.md](../../../../../frontend/packages/ui/README.md). The Chinese original is authoritative.

# @retainpdf/ui

This package provides the foundational UI components for RetainPDF's frontend. It's a shared package used by both `frontend/web` and `frontend/packages/reader`. The reason for this structure and the migration plan are detailed in [Foundational Components and Scaling](../../../docs/ops/planning/frontend-migration/20261031-Base%20Components%20and%20Scale%20Marks.md).

## Usage

Import components from the root of the package, not from the `src` directory or any sub-paths within the package (the `ui-primitives-ratchet` gatekeeper controls this).

```tsx
import { Button, Field, Input, Menu, Panel } from "@retainpdf/ui";
```

Apply styles by importing the CSS file once in the page's CSS entry point (`frontend/web/src/styles/entries/*.css` already includes this).

```css
@import "@retainpdf/ui/primitives.css";
```

## Components

| Component | Use Case | Key Features |
|---|---|---|
| `Button` | Standard button | `variant`: `primary`, `secondary`, `ghost`, `danger`; `size`: `sm`, `md`, `lg`; `pending` adds a loading indicator and disables the button; defaults to `type="button"`; toggle buttons use `aria-pressed` and have a light-colored background when pressed. Renders as-is if `variant` is not provided, with the appearance determined by the calling component's class names (used during migration for components that haven't been updated yet). |
| `IconButton` | Button with only an icon | `label` is required and becomes the `aria-label` and hover tooltip; defaults to `ghost`. |
| `Field` | Labeled input | Wraps an input element and automatically sets `id`, `aria-describedby`, and `aria-invalid`. |
| `Input` / `Textarea` | Input fields | `size`: `sm` / `md` (28 / 36px); `sm` height is the same as the `sm` button; rounded corners use `--ui-radius-md`, consistent with existing input fields on the web platform. The web platform's `components.css` includes global styles for `input[type=…]`, `textarea`, and `select`. Selectors in `field.css` override these global styles using `[type]`. |
| `Select` | Native dropdown with arrow | `className` is applied to the outer element; other attributes are passed to the `<select>` element. |
| `Checkbox` | Checkbox | If a `label` is provided, it's wrapped in a `<label>` element; clicking the label toggles the checkbox. Other attributes are passed to the `<input>` element. |
| `SegmentedControl` | Radio button group | `radiogroup`: only the selected button is focusable via Tab; arrow keys cycle through options; `options[].props` allows adding `data-*` attributes and `aria-label` (only for icon-based options) to individual options; for multiple options, use the `columns` property to arrange them in a grid. |
| `Badge` | Status label | `tone`: `muted`, `active`, `done`, `warn`, `danger`; "done" status uses a dark color instead of green. |
| `Menu` | Dropdown list | Radix DropdownMenu: keyboard navigation (up/down arrows), Esc to close, focus returns to the button; `danger` items use red text. |
| `Panel` | Card-like container | Three slots: `title`, `description`, `actions`; `titleAs` controls the title level. |
| `Sheet` | Slide-out drawer | `side`: `left` / `right`; focus is trapped within the drawer; Esc and clicking outside close the drawer. |
| `Dialog`, `ConfirmDialog` | Centered dialog | Moved from `web/src/ui/components`; used as-is; the outer shell styling is in `web/dialog-shell.css`. |
| `FormStatusLine` | Status line below a form | |
| `Toaster`, `Tooltip` | Notifications | |
| `LegacyButton`, `legacyButtonVariants` | **Deprecated** | Old button styles with the default shadcn appearance; used only for components that haven't been migrated yet; the `ui-primitives-ratchet` gatekeeper limits its usage to prevent further adoption. |

## Styles and Scaling

- Each component has its own CSS file (`styles/`), with variants distinguished using `data-variant`, `data-size`, and `data-tone`; all selectors are prefixed with `.ui-*` (legacy buttons also use `data-variant` and should not use bare attribute selectors).
- Colors use theme variables (`--ink`, `--line`, `--accent`, `--danger`, etc.); button primary color and rounded corners use `--btn-primary-bg/fg` and `--btn-radius` respectively, allowing for easy customization of the button's appearance.
- Scaling is defined in `styles/scale.css`: font sizes (`--ui-text-2xs` … `--ui-text-xl` (10, 11, 12, 13, 14, 16, 20px)), and rounded corners (`--ui-radius-sm` / `-md` / `-lg` / `-pill` (6, 10, 14, 999px)). The names are prefixed with `ui-` because `--text-*` and `--radius-*` are Tailwind's theme variables.
- Component styles are placed in the Tailwind `components` layer, allowing them to override both Tailwind typography classes and component-specific CSS.
- `dist/styles.css` contains the Tailwind utility classes used by the shadcn components; it's used by hosts that don't use the web build process; the web platform scans the package's source code to generate this file.

## Development

```sh
npm --prefix frontend/packages/ui run typecheck
npm --prefix frontend/packages/ui run build
```

The web platform's `npm run build` command first builds this package (`dist/`), which is then committed to the repository. Tests are located in `frontend/web/tests/shared/ui-primitives.test.mjs`.
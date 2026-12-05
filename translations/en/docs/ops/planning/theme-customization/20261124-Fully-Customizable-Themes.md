> English translation of [docs/ops/planning/theme-customization/20261124-主题完全可自定义.md](../../../../../../docs/ops/planning/theme-customization/20261124-主题完全可自定义.md). The Chinese original is authoritative.

# Fully Customizable Themes

2026-11-24. User: Is it possible to fully customize every button, book card, and appearance element? This would be helpful for creating custom themes. Here's a target image (a "Zhu Sha" hand-painted style).

First, have 5 agents conduct a read-only investigation, and then follow the steps below.

## Current State (Research Findings)

- **Colors are mostly theme-dependent:** Only a few hardcoded colors remain in `src/styles`. There are "gates" that limit the ability to increase or decrease certain color values (css-color-literals, tsx-color-literals).
- **Shapes are almost entirely hardcoded:** There are approximately 350 hardcoded font sizes, 210 hardcoded border radii, and 150 hardcoded shadows (all shadows are blurred and lack variables) in the website and UI packages' CSS. There are also approximately 110 hardcoded values in the component code using Tailwind. There are "gates" that limit the ability to increase or decrease font sizes and border radii, but no such restrictions for shadows.
- **Book cards have no shape variables:** All styles are written in Tailwind classes within `BookCard.tsx`, with no outer borders or placeholder positions for decorations. The `reading_status` data is present in the card data but is not displayed on the card.
- **Four button styles exist:** `@retainpdf/ui`'s Button (a plain button when no variant is provided), `app-button`, `button-link`, and the older shadcn `LegacyButton`. There are separate implementations for the top navigation bar on the homepage and the bottom navigation bar.
- **The reader package has a duplicated theme:** The `packages/reader/styles/themes/*` and `src/shared/theme/*` directories are copies of the website's theme, with identical content but potentially diverging values (theme.ts is already different). New variables need to be defined in both locations.
- **Interface font is hardcoded:** The `--font-*` variables are defined in both `tokens.css` files, and the themes do not control them. The "Font" setting in the settings panel is the rendering font for translated PDFs and is unrelated to the interface.
- **Minor issues:** The `--panel-radius` variable is defined but unused. The corner radius of dialogs is hardcoded as `var(--app-dialog-radius, 28px) !important`. The paths in the theme documentation are still `shared/theme` and `shared/decor` (which have already been moved to `ui/`).
- **Decoration package (`ui/decor`):** This package can be used to add characters and corner images, but there is no mechanism for adding decorations to individual book cards. The decorations from "Mo Jia" are special cases written by referencing the theme ID (`mojia-ornaments.css`).
- **A Theme Studio for development already exists (`frontend/web/studio/`):** This tool allows for real-time adjustment of color variables within an iframe and exports the theme CSS as text. User-defined themes can be created using this tool.

## Six-Step Process

1. **Consolidate themes:** (This step) Move the theme CSS and registration, and `bootTheme` into `@retainpdf/ui` (`styles/themes/` and `src/theme/`), exporting `@retainpdf/ui/theme` and `@retainpdf/ui/themes.css`. Both the website and the reader should use this single source. Remove the reader's theme copy and update the old paths in the theme documentation. The resulting CSS should be identical to the previous version.
2. **Create shape variables:** Implement shape variables for each module (see the next section). The default values should be the same as the current values, so existing themes should appear unchanged.
3. **Book card decoration slots:** Add bookmarks, ribbons, and a bottom-right corner detail (using pure CSS, no images). Add the `data-reading-status` attribute to the root element of each book card.
4. **"Zhu Sha" theme:** Use the target image to verify that the variables are sufficient, and add any missing variables as needed. Users must provide images with proper copyright for characters, cloud patterns, and other assets.
5. **Custom theme editor:** Create a settings panel to modify variables, provide real-time previews, and allow users to import and export themes as JSON. The editor should only recognize whitelisted variable names, and the values should only be colors, lengths, percentages, or font names. It should block `url()`, `image-set()`, `@import`, semicolons, curly braces, and comments. It should also limit the length of values and file sizes. This functionality should be injected into both the website and the reader page (using the same `@retainpdf/ui/theme`).
6. **Continue removing hardcoded values:** Add "gates" to limit the ability to increase or decrease shadow values, and then gradually refactor the remaining hardcoded values.

## Implementing Shape Variables

Each style property uses a three-level value system, with the last level being the currently hardcoded value. Therefore, if a variable is not defined, the appearance will remain unchanged:

```css
box-shadow: var(--btn-shadow, var(--shape-shadow-sm, 0 1px 3px color-mix(in srgb, var(--shadow-color) 6%, transparent)));
```

- **Global knobs (`--shape-*`):** Define border thickness and color, hard and soft shadows (small, medium, large), button press offset, border radius multiplier, and font. The themes should only define these 10-12 variables, which will affect the entire website.
- **Control-specific variables (`--btn-*`, `--card-*`, etc.):** Use these to customize individual types of controls.
- **Default values:** Keep the default values in the locations where they are currently used as a fallback, and do not write them directly into the `:root` element. The existing themes do not define any of these variables, so the visual appearance remains pixel-perfect.

A list of variables will be maintained for each module in `packages/ui/styles/themes/_shape-contract.css` (only comments will be included, no values). This list will be used as a whitelist for custom themes.

## Module Breakdown (Step 2, multiple agents working in parallel)

| Module | Scope |
|---|---|
| Global Knobs | Define `--shape-*` and font variables and move them from `tokens.css` into the theme; this should be done first, and other modules will depend on it. |
| Buttons | UI package buttons, icon buttons; `app-button`, `button-link`; button press effects. |
| Forms and Modals | Input fields, dropdowns, segmented controls, menus, Sheets, Panels. |
| Homepage Layout | Top navigation ("Library / Collections" switch), bottom navigation, book library title row and quantity display, bulk action toolbar, virtual shelf. |
| Book Cards | Book cards, grids, list rows, collection cards (replace Tailwind classes with CSS classes). |
| Dialogs and Overlays | Dialog boxes (connecting to `--panel-radius`), overlays, Tooltips, Toasts; settings and book details panels. |
| Reader | Top navigation, tabs, HUD, action buttons, table of contents, search bar, and other surrounding controls. PDF pages, translated text overlays, and annotations/highlights should not change with the theme. |

For each module: Only modify the relevant files. A `visual:check` screenshot comparison must show no changes. All architecture tests must pass.
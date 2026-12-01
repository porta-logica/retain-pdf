> English translation of [docs/core/frontend/theme-system/ADDING_A_THEME.md](../../../../../../docs/core/frontend/theme-system/ADDING_A_THEME.md). The Chinese original is authoritative.

# How to Add a New Theme

Goal: When adding a large number of themes in the future, **modify only 3 places** and avoid changes to business components.

---

## Steps (approximately 10 minutes)

### 1. Create the CSS Theme File

Copy the template:

```bash
cp frontend/packages/ui/styles/themes/classic.css \
   frontend/packages/ui/styles/themes/<id>.css
```

The theme file is shared between the web interface and the reader, and it is located within the `@retainpdf/ui` package (as of November 24, 2026; previously, a copy was included in the reader package).

Edit the file to:

```css
/* Theme <id>: A brief description */
[data-theme="<id>"] {
  --bg: …;
  --paper: …;
  --surface: …;
  --ink: …;
  --muted: …;
  --line: …;

  --accent: …;
  --accent-weak: …;
  --selection: …;

  --danger: …;
  --danger-weak: …;
  --ok: …;
  --ok-weak: …;
  --warn: …;
  --warn-weak: …;

  --gold: …;
  --gold-weak: …;
  --chrome: …;
  --reader-page: …;
}
```

**Required variables** are listed in `frontend/packages/ui/styles/themes/_contract.css`.

Note:

- The text color of the main button is layered on top of `var(--accent)` using `var(--paper)`, so ensure sufficient contrast.
- For dark themes: `group: "dark"`, `--ink` should be a light color, and `--bg` should be a dark background.

### 2. Integrate into the Build Process

Add a line to `frontend/packages/ui/styles/themes/index.css`:

```css
@import "./<id>.css";
```

### 3. Register in the Registry

Append the following to the `THEME_REGISTRY` array in `frontend/packages/ui/src/theme/registry.ts`:

```ts
{
  id: "<id>",
  label: "Display Name",
  description: "A brief description",
  group: "light" | "dark" | "accent",
  order: 50, // Sort order
  preview: {
    bg: "#……",
    paper: "#……",
    accent: "#……",
    ink: "#……",
    danger: "#……",
  },
},
```

The `preview` is only used to set the color of the preview blocks and **must match the main colors defined in the CSS**.

### 4. Build

```bash
cd frontend/web && npm run build:css && npm run build:js
```

### 5. Verify

```js
localStorage.setItem("retainpdf.theme", "<id>");
location.reload();
// Or, select from Settings -> Appearance
```

---

## Things to Avoid

| Do Not | Reason |
|------|------|
| Write `if (theme === 'xxx')` for color changes within components | Use CSS variables instead |
| Hardcode colors like `#1d1d1f` in business CSS | Use `var(--ink)` |
| Change shadcn variable names | Only change the underlying `--accent`, etc. |
| Forget to import in `index.css` | The theme will not be included in the distribution |

---

## Optional Enhancements

- Design documentation: `docs/core/frontend/web/theme-system/skins/<id>.md`
- Listen for theme changes: `window.addEventListener('retainpdf:theme-change', …)`
- Dark mode specific styles: `html.theme-dark` or `[data-theme-group="dark"]`

---

## Checklist

- [ ] `themes/<id>.css` contains all required tokens
- [ ] `themes/index.css` has been imported
- [ ] `registry.ts` has been registered and the preview matches
- [ ] The main button and selected tab are readable with this theme
- [ ] `npm run build:css` completes successfully
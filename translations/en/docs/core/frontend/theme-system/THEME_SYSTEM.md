> English translation of [docs/core/frontend/theme-system/THEME_SYSTEM.md](../../../../../../docs/core/frontend/theme-system/THEME_SYSTEM.md). The Chinese original is authoritative.

# RetainPDF Theme System (Design Document)

**Status:** Design + Infrastructure Implemented; "Jiangnan Courtyard" theme is available for testing.
**Date:** 2026-07-21
**Goal:** First, establish a **flexible theming architecture**, then gradually replace hardcoded colors with semantic tokens.

---

## 1. Why a "System" Instead of Just Changing Colors

Current Issues:

1. Colors are defined in `tokens.css`, but many pages still use hardcoded values like `#1d1d1f` / `#f5f5f7`.
2. Only a single `:root` exists, preventing the coexistence of contrasting themes like "Classic" and "Jiangnan Courtyard".
3. Shadcn variables (e.g., `--primary`) are mapped to project tokens.  This means **only the underlying tokens need to be changed for theming**, leaving the component layer untouched.

Principle:

> **Components only recognize semantic names (`--bg`, `--accent`, `--danger`, etc.); themes are responsible for assigning values to these semantic names.**

---

## 2. Semantic Color Palette (Theme-Independent, Stable Names)

| Token        | Role           | Product Semantics        |
|--------------|----------------|---------------------------|
| `--bg`       | Background     | Courtyard / Gray Brick Floor |
| `--paper`    | Card / Paper   | Xuan Paper, Raised Surface |
| `--surface`  | Semi-Transparent Glass | Top Bar, Bottom Bar Frosted Glass |
| `--ink`      | Primary Text / High Contrast | Ink |
| `--muted`    | Secondary Text | Light Ink |
| `--line`     | Border / Separator | Brick Grout, Light Line |
| `--accent`   | Primary Button / Link / Focus | **Copper Green / Liangfang Blue-Green** |
| `--accent-weak` | Weak Selection Background | Light Blue-Green Tint |
| `--selection` | Current Page, Selected Document | Blue-Green Watercolor Base (New) |
| `--danger`   | Error / Destructive Action / Emphasis | Vermilion |
| `--danger-weak` | Weak Error Background | Vermilion Tint |
| `--ok`       | Success        | Can use standard green or a bluish-green hue |
| `--warn`     | Warning        | Amber |
| `--gold`     | Premium Model / Important Status | Gilding (New) |
| `--chrome`   | Dark Bar / Dark Mode Background | Dark Tile (New) |
| `--reader-page` | PDF Page Background | Xuan Paper Cream (New, for reader) |

Shadcn Layer Continues:

- `--background` ← `--bg`
- `--foreground` ← `--ink`
- `--primary` ← `--accent`
- `--destructive` ← `--danger`
- … (see `shadcn-theme.css`)

**It is forbidden** to directly modify Shadcn names in themes; only change project semantic tokens.

---

## 3. Theme List

Built-in Themes (Registered in `THEME_REGISTRY`, displayed in Settings → Appearance by group):

| id        | Group | Description                               |
|-----------|-------|-------------------------------------------|
| `classic` | light | Default Black and White/Gray             |
| `jiangnan` | accent | Blue Bricks, Xuan Paper, Copper Green, Vermilion |
| `mojia`   | accent | Ink House, Plain Silk, Bronze             |
| `seacliff` | accent | Seacliff Mist Blue, Sea Stone Blue        |
| `night`   | dark  | Tile Night (using `html.theme-dark`)    |
| `zhusha`  | accent | Vermilion Hand-drawn: Cream-colored paper background, thick ink outline, vermilion shadow; the first theme that changes shapes (anime style, decor package `decor/zhusha`) |

Adding a new theme requires only 3 steps, see **[ADDING_A_THEME.md](./ADDING_A_THEME.md)**.

Details for the "Jiangnan" theme: `skins/jiangnan.md`.

---

## 4. Runtime Mechanism

### 4.1 Mounting Points

```html
<html data-theme="jiangnan">  <!-- or classic -->
```

CSS:

```css
:root,
[data-theme="classic"] { /* classic values */ }

[data-theme="jiangnan"] { /* overrides semantic tokens */ }
```

### 4.2 Persistence

- Key: `localStorage["retainpdf.theme"]` = `"classic" | "jiangnan" | ...`
- Startup: Read the storage early and write it to `<html data-theme>` to prevent FOUC (Flash of Unstyled Content).
  - Homepage and Details Page:  Call `bootTheme()` in `frontend/web/src/app/shell-boot.ts` before mounting.
  - Reader Page: Call the same `bootTheme()` in `frontend/packages/reader/src/boot.tsx`.
  - Both pages are on the same origin, so they share the same `localStorage` key, ensuring theme consistency.

### 4.3 Theme Switching API (Code)

```ts
import { getTheme, setTheme, listThemes } from "@retainpdf/ui/theme";

setTheme("jiangnan"); // Writes to storage + updates document.documentElement.dataset.theme
```

The "Appearance" row can be added to the settings page to connect to this, without modifying business components.

---

## 5. File Layout

```
docs/core/frontend/theme-system/
  THEME_SYSTEM.md          ← This document
  skins/
    jiangnan.md            ← Jiangnan theme details (for designers)

frontend/packages/ui/                ← Shared by web and reader (only this version starting 2026-11-24)
  styles/themes/
    _contract.css          ← Required color variable list
    _component-defaults.css← Component default values
    index.css              ← All theme entry point (imported via @retainpdf/ui/themes.css)
    classic.css …          ← Individual themes
  src/theme/
    registry.ts            ← Theme registry, storage key
    theme.ts               ← get/set/show/list, bootTheme

frontend/web/src/styles/
  tokens.css               ← Semantic contract, @import "@retainpdf/ui/themes.css"
  shadcn-theme.css         ← Still maps to semantic tokens (theme-independent)

frontend/packages/reader/styles/
  tokens.css               ← Reader tokens (z-index, etc., proprietary), also imports shared themes
```

---

## 6. Phased Implementation (Recommended)

| Phase | Content                                       | Risk   |
|-------|-----------------------------------------------|--------|
| **S0** ✅ | Semantic token layering + classic / jiangnan CSS + setTheme API | Low    |
| **S1** ✅ | Add "Appearance" tab + theme cards; `bootTheme()` in entry points for all pages | Low    |
| **S2** ✅ | Batch clean up neutral hardcoded values → tokens; use `--accent` for selected states | Medium |
| **S3** ✅ | Multi-theme architecture with registry; `night`/`seacliff`; appearance grouping UI | Medium |
| **S4**   | Continue cleaning up remaining hex codes; unify business components' selected states with `--selection` | Medium |
| **S5**   | Theme icons/animations; community/import custom themes (optional) | High   |

**Do not** make major visual changes to components in S0; the default should remain "classic", and the "Jiangnan Courtyard" theme should be available for testing via `data-theme`.

---

## 7. Trying the Jiangnan Theme (Development)

Browser Console:

```js
localStorage.setItem("retainpdf.theme", "jiangnan");
document.documentElement.dataset.theme = "jiangnan";
```

Or:

```js
// Use this in code (after packaging) with @retainpdf/ui/theme
import { setTheme } from "/…"; // Use in settings page after packaging
```

To revert to the default:

```js
localStorage.setItem("retainpdf.theme", "classic");
document.documentElement.dataset.theme = "classic";
// Or removeItem + removeAttribute
```

---

## 8. Relationship with the Icon System

- Icons should use **monochromatic `currentColor`**, so changing the theme only updates the tokens and the icons automatically adapt to `--ink` / `--accent`.
- Vermilion annotations and gilding: use `--danger` / `--gold` to color badges, and avoid hardcoding colors in SVG.

---

## 9. Decision Log

| Decision                   | Choice        | Reason                                                                                                       |
|----------------------------|---------------|---------------------------------------------------------------------------------------------------------------|
| Switching method           | `data-theme` attribute | Avoids reliance on React; can be applied for initial screen rendering; uses CSS selectors.                    |
| Default theme             | `classic`      | Avoids breaking existing appearance and test screenshots.                                                       |
| Brand primary color        | `--accent`     | Allows the primary button/focus color to change with the theme.                                                |
| Danger color               | Theme-specific | Allows for fine-tuning in each theme, while maintaining semantic consistency.                                |
| Hardcoded cleanup          | Phased         | A single large change would result in a large diff.                                                            |

---

## 10. In a Nutshell

**Theme = changing the values of semantic CSS variables; Application = only writing semantic variables.**
The "Jiangnan Courtyard" theme is the first theme with "storytelling"; "Classic" is the fallback.
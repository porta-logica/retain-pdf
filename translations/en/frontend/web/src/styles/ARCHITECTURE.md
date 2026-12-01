> English translation of [frontend/web/src/styles/ARCHITECTURE.md](../../../../../../frontend/web/src/styles/ARCHITECTURE.md). The Chinese original is authoritative.

# Frontend CSS Architecture

## Goal

Maintain three independent page bundles with clear ownership and no cross-page domain leakage.

| HTML | Web Entry | Source of Truth | Output |
|------|-----------|-----------------|--------|
| `index.html` | `entries/home.css` | `frontend/web/src/styles` | `dist/css/home.css` |
| `detail.html` | `entries/detail.css` | `frontend/web/src/styles` | `dist/css/detail.css` |
| `reader.html` | `entries/reader.css` | `frontend/packages/reader/styles/entry.css` | `dist/css/reader.css` |

The Reader entry in `frontend/web` is a thin proxy. Reader components and styles are owned by `@retainpdf/reader`; edit `frontend/packages/reader/styles`, not the retained files under `frontend/web/src/styles/reader`.

The current build does not have a legacy Reader entry. `dist/css/reader-legacy.css`, if present in a checkout, is a historical artifact and is not generated or loaded by the current application.

## Rules

- Styles specific to the Home and Detail pages must remain within their respective page-owned entry points.
- Shared Web styles are limited to tokens, base styles, generic components, dialog shells, ambient surfaces, and download feedback, where consuming entries explicitly import them.
- App dialogs use the `Dialog` component from `@retainpdf/ui` (`frontend/packages/ui/src/components/ui/dialog.tsx`) along with the `app-dialog-*` contract in `dialog-shell.css`. Feature CSS may own inner layouts but not modal overlays, positioning, radii, close controls, or z-index levels.
- Base components (`Button`, `Field`, `Menu`, `Sheet`…) are styled by `frontend/packages/ui/styles/*.css` and imported by each page entry through `@retainpdf/ui/primitives.css` (Tailwind `components` layer; the `--ui-text-*` / `--ui-radius-*` scale in the `tokens` layer).
- Reader styles are assembled by `frontend/packages/reader/styles/entry.css` and consumed through `entries/reader.css`.
- Do not add new imports to the retained `frontend/web/src/styles/reader` mirror.
- JavaScript builds must preserve `dist/css`; CSS builds own the three CSS outputs.
- Run architecture tests after changing entry ownership or selector namespaces.

## Verification

```bash
npm --prefix frontend/web run build:css
npm --prefix frontend/web test -- 'tests/architecture/*.test.mjs'
npm --prefix frontend/web run build
npm --prefix frontend/web run visual:check -- --base main
```

`--base main` takes screenshots of every theme × 8 page states, both from the main branch's committed build and the current build, and then compares them pixel by pixel. Only the parts you intended to change should differ; see `frontend/web/tests/README.md`.
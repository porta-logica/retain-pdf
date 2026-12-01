> English translation of [frontend/web/README.md](../../../../../frontend/web/README.md). The Chinese original is authoritative.

# RetainPDF Web Main Site

`frontend/web` is the current production Web frontend. It's a multi-page application (MPA) composed of three static HTML entry points, which can be loaded directly by a static file server or a desktop host after building.

| Page | HTML | React Entry | Build Output |
|------|------|------------|-------------|
| Home | `index.html` | `src/app/home/entry.tsx` | `dist/app.bundle.js` |
| Detail | `detail.html` | `src/app/detail/entry.tsx` | `dist/detail.bundle.js` |
| PDF Reader | `reader.html` | `src/app/reader/entry.tsx` | `dist/reader.bundle.js` |
| Editorial Demo | `editorial.html` | `src/app/editorial/entry.tsx` | `dist/editorial.bundle.js` |

CSS is built separately for each page and located in `dist/css/{home,detail,reader}.css`. Query parameters referenced in the HTML are updated by the build script based on content hashing.

## Directory Structure

| Directory | Description |
|----------|-------------|
| `src/app` | Assembly Layer: Three page entry points, home composition, page shell, desktop startup |
| `src/features` | 15 product features, each containing `ui/` and `domain/` directories. `index.ts` is the only export. |
| `src/platform` | Cross-functional infrastructure: API gateway, configuration, contracts, store framework, mock data, navigation |
| `src/ui` | Shared UI components and React primitives (shadcn generated components, hooks, theming, decorators) |
| `src/styles` | Styles for the home/detail pages and a reader style proxy entry point |
| `scripts` | JS/CSS build, static server, smoke tests, and visual checks |
| `tests` | Node unit tests, architectural/contract tests, and visual baselines |

The four-layer structure, dependency direction, and gatekeeping checklist for `src/` are documented in [`src/FEATURES.md`](src/FEATURES.md).

The components, hooks, PDF logic, and styling for the reader are located in `frontend/packages/reader`. `frontend/web` uses them only through the public exports of `@retainpdf/reader` and injects RetainPDF's API, credentials, collections, download capabilities, and AI features. The boundary between the two is defined in [`src/app/reader/README.md`](src/app/reader/README.md).

## Modal UI Contract

Regular modals on the home and detail pages must use `src/ui/components/dialog.tsx`; confirmation dialogs for dangerous actions must use `src/ui/components/confirm-dialog.tsx`.  The browser's built-in `alert/confirm/prompt` should not be used.  The shared layer is responsible for the overlay, centering, backdrop, 28px rounded corners, title/body/footer, close button, animations, focus management, and nesting levels. Business components only need to select a size (`compact`, `standard`, `wide`, `workspace`) and implement the internal content.

Floating surfaces like filter menus, range selectors, and toasts use the `app-floating-surface` / `app-floating-close` 18px paper UI. The full-screen reader host is an independent surface and is not subject to the standard modal size constraints. Floating surfaces within the reader are maintained by the corresponding contract within the reader package.

Business features must not directly import Radix Dialog. `tests/architecture/architecture-boundaries.test.mjs` will prevent bypassing the shared boundaries or re-introducing browser-blocking confirmation dialogs.

For "Add PDF," use the `standard` size and a single upload entry point. After the file upload is complete, select "Add to Collection Only," "OCR Only," or "Translate" in the same action area. Page ranges and a glossary are expandable translation options within the main modal, and should not open a second-level modal.

## Relationship with `frontend/web-react`

`frontend/web-react` is a separate Vite workspace for migration/experimentation, with a development port of 40002. It is *not* the production entry point for `frontend/web`.  Daily development, testing, and releases for the main site should use this directory.

## Common Commands

Run from the repository root:

```bash
npm run build:web
npm run test:web
npm --prefix frontend/web run typecheck
```

You can also run these commands from this directory:

```bash
npm run build            # workspace packages + vendor + version + CSS + JS + cache stamp
npm run build:js
npm run build:css
npm run typecheck
npm test
python3 scripts/serve_static.py --host 127.0.0.1 --port 40001 --root .
```

Visual checks in a real browser are a separate gate (run when styling, theming, or page structure changes; see `tests/README.md` for usage):

```bash
npm run build
npm run visual:check -- --base main
```

Runtime configuration is provided by `runtime-config.js` with default values.  Local overrides are written to the Git-ignored `runtime-config.local.js`, which can be created from `runtime-config.local.example.js`. Do not commit API keys or vendor credentials.

AI Agent model keys / FX Gateway keys are submitted once to the local backend via "Settings → API Settings → AI Agent," and are not persisted or echoed back to the frontend; the backend only returns masked values and runtime modes. This entry point uses different credentials than the `xApiKey` used by the frontend to access the local Rust API, as defined in `runtime-config.js`. Runtime modes include Markdown retrieval and question answering, OpenAI-compatible agents, and FX Gateway agents. The first two use a model URL, model name, and model key, while the FX mode checks a Gateway key and allows configuration of a custom Gateway URL.  FX 0.0.5 custom URLs only support HTTP addresses with ports; use the official Gateway for remote domains, local IP addresses, or HTTPS addresses by using the OpenAI-compatible agent.

PDF translation supports filling in the API URL, model name, and API key for a third-party OpenAI-compatible interface in "Settings → API Settings → Translation API." Connectivity is checked using the service's `/models` endpoint; balance queries are only available for DeepSeek's official interface.

## Related Documentation

| File | Content |
|------|-----------------------------------|
| [`src/FEATURES.md`](src/FEATURES.md) | Page, domain, and assembly boundaries |
| [`src/app/home/composition/README.md`](src/app/home/composition/README.md) | Home page wiring rules |
| [`src/app/reader/README.md`](src/app/reader/README.md) | Reader package and Web host boundary |
| [`src/app/detail/README.md`](src/app/detail/README.md) | Detail page responsibilities |
| [`src/styles/README.md`](src/styles/README.md) | CSS build and ownership for the three pages |
| [`tests/README.md`](tests/README.md) | Test commands and test boundaries |
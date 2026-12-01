> English translation of [frontend/web/src/README.md](../../../../../frontend/web/src/README.md). The Chinese original is authoritative.

# `frontend/web/src` Directory Explanation

This directory is the root of the frontend source code for the web application. The three main pages (MPAs) share this directory. The build artifacts can be found in `../scripts/build-js-bundle.mjs` (JavaScript) and `../scripts/build-css.mjs` (CSS). A complete list of features and access controls can be found in [`FEATURES.md`](FEATURES.md); styling conventions are documented in [`styles/README.md`](styles/README.md); and testing guidelines are located in `../tests/README.md`.

## Layered Architecture and Dependency Direction

```text
app  ──►  features  ──►  platform
             │              ▲
             └──► ui ───────┘
```

- `app` can reference any of the layers; `features` cannot reference `app` (the homepage DI container is the only explicit exception);
  `ui` can only reference `ui`, `platform`; `platform` only references `platform`.
- Cross-feature dependencies should only be exposed through the `index.ts` or `domain.ts` exports of the respective layers, and should not go deeper into internal components.
- `tests/architecture/layer-boundaries.test.mjs` enforces these rules.

## `app/` - Assembly Layer: Entry Points, Dependency Injection, and Page Shells

| Directory | Description |
|---|---|
| `home/` | Homepage: `entry.tsx` (entry point for `dist/app.bundle.js`), `HomeApp.tsx` (assembly of four tabs + modal windows), `create-home-composition.ts` (factory pattern for wiring up components), `composition/` (assemblies for different domains), `shell/` (header/footer), `state/` (local state management), `home-services-context.ts` (DI container) |
| `detail/` | Detail Page: `entry.tsx` + full-page orchestration (`detail.html`, contains many imperative "islands"). |
| `reader/` | Reader Host: Entry point that injects APIs, credentials, download capabilities, and AI features into the `@retainpdf/reader` package. |
| `bootstrap/` | Injects runtime ports into `@retainpdf/domain`. |
| `desktop/` | Desktop application startup process. |
| `shell-boot.ts` | Shared startup shell for the three pages (adapters → theme → root mount, StrictMode is disabled). |

## `features/` - 15 Product Features

`library` (book shelf), `book-detail` (book details modal), `ingest` (add PDF), `jobs` (job status),
`job-detail` (job details: modal and full-page implementations, see directory comments), `reader` (reader navigation),
`credentials` (credentials), `glossaries` (glossary), `collections` (collections),
`artifacts` (artifact downloads), `task-center` (task center),
`settings` (settings: API, glossary, appearance, updates), `app-update` (application updates).

Each feature has a fixed structure: a single `index.ts` export + `ui/` (React components) + `domain/` (pure logic, **no React allowed**; for reuse in non-React hosts).  The `domain.ts` (if present) provides a narrow interface for non-React consumers.

## `platform/` - Cross-Feature Infrastructure

| Directory | Description |
|---|---|
| `api/` | `index.ts` is the single API gateway (`mockable()` for mock/real implementations); `legacy/` is the old hand-written client and is now used for mock implementations.  Business logic should not directly access `legacy/`. |
| `config/` | Runtime configuration, constants, and persistence. |
| `contracts/` | Application events, download actions, views, and other cross-feature contracts. |
| `store/` | Store framework, generic dialog store, and resource encapsulation. |
| `mock/` | Mock data and fixtures. |
| `desktop/` | Desktop IPC ports and desktop configuration state. |
| `navigation/` | Three-page URL contracts (`tab/job_id/page_idx/block_id`), soft navigation, and navigation state. |
| `utils/`, `runtime/`, `generated/` | Pure utility functions, vendor URL parsing, and build artifacts. |

## `ui/` - Shared UI Components and React Primitives

`components/` (shadcn generated components; `dialog.tsx` is a basic modal, `confirm-dialog.tsx` is a confirmation modal shell),
`Button.tsx`, `lib/utils.ts`, `hooks/`, `icons/`, `theme/` (theme registration), `decor/` (styling slots),
`download-toast/`. The outer styling for modals is defined in `styles/dialog-shell.css`; `Button.tsx` and
`components/button.tsx` must maintain a two-level directory structure (macOS is case-insensitive).

## Related Directories

| Directory | Description |
|---|---|
| `types/` | Global ambient declarations (e.g., `<library-search-island>` custom element). |
| `styles/` | CSS for the three pages: `entries/{home,detail,reader}.css` (reader only proxies package styles), `core/` (base styles), `pages/home|detail/` (domain-specific styles), `tokens/base/dialog-shell` (shared contract). |
| `assets/` | Images, animations, vendor icons, and logos. |
| `input.css` | Tailwind's old entry point (now deprecated, build process uses `entries/*.css`). |
| `FEATURES.md` | Directory map and access controls (official documentation). |
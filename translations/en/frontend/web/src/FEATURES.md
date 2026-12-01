> English translation of [frontend/web/src/FEATURES.md](../../../../../frontend/web/src/FEATURES.md). The Chinese original is authoritative.

# `frontend/web/src` Structure and Dependency Boundaries

This document outlines the four-layer structure of `src/`, the responsibilities of each layer, the allowed dependency directions between layers, and the gatekeepers that enforce these rules.

## Overview

```text
frontend/web/src/
├── app/          # Assembly layer: three-page entry points, dependency wiring, page shells
│   ├── home/     # HomeApp, composition (9 create-*.ts factories), shell, state
│   ├── detail/   # Entry point and page shell for detail.html
│   ├── reader/   # Entry point for reader.html + host injection surface for @retainpdf/reader
│   ├── bootstrap/#   Inject runtime ports to @retainpdf/domain
│   ├── desktop/  # Desktop startup process
│   └── shell-boot.ts  # Shared startup shell for three pages (adapters → bootTheme → mount)
├── features/     # 20 product features, each = something a user can point to on the interface and describe
├── platform/     # Cross-functional infrastructure, unaware of any specific product features
├── ui/           # Shared UI components and React primitives, also unaware of product features
├── types/        # Ambient global declarations
├── styles/       # Three-page CSS entry points and themes
└── assets/       # Images, animations
```

## Dependency Direction

```
app  ──►  features  ──►  platform
             │              ▲
             └──► ui ───────┘
```

- `app` can reference any layer.
- `features` can reference `features` (only through public APIs), `ui`, and `platform`; **cannot reference `app`**.
- `ui` can only reference `ui` and `platform`.
- `platform` can only reference `platform`.

Enforced by `tests/architecture/layer-boundaries.test.mjs`.

Services assembled by the `app` layer (`HomeServices`) are provided to features via a narrow Context (`ui/context/home-services-context.tsx`) (16 feature files use this); features no longer reference anything in `app/` (the list in `react-migration-boundaries.test.mjs` is empty, only decreasing, not increasing).

## `features/` - One Feature = One Directory

20 directories, corresponding to 20 things users can point to on the interface:

| Directory | User Sees |
|---|---|
| `library` | Bookshelf: book cards, covers, filtering, batch operations, search |
| `book-detail` | Book detail popup (overview, progress, file, quality, glossary, history tabs) |
| `ingest` | Add PDF: upload, translation/OCR options, page range, submit |
| `jobs` | Job status cards, stages, progress animation, cancel/retry |
| `job-detail` | Status detail popup + full `detail.html` page |
| `reader` | Reader host wiring (implemented in the `@retainpdf/reader` package, not here) |
| `credentials` | Credentials configuration and validation |
| `glossaries` | Glossaries |
| `collections` | Collections |
| `artifacts` | Protected asset downloads |
| `task-center` | Task center |
| `settings` | Settings shell, theme appearance, developer options |
| `app-update` | App update |
| `auth` | Multi-user: login check at startup, login/password reset interface, "Account" section in settings |
| `backup` | Book library database backup (in the "Backup" section of settings) |
| `sync` | Multi-device synchronization (in the "Sync" section of settings) |
| `usage` | Model token usage: usage in the "Progress" page of book details, "Total Usage" in settings |
| `admin` | Admin backend `admin.html` (multi-user mode, administrator): accounts, usage, pages, tasks |
| `notify` | Task completion notifications: page hints, system notifications, tab title markers, notification section in settings |
| `editorial-room` | Translation editorial room: division of roles for translation agents, animation showing how a manuscript flows (demo page `editorial.html`, see `docs/core/frontend/editorial-room.md`) |

Each feature has a fixed two-layer structure, with `index.ts` as the only export:

```text
features/<feature>/
├── index.ts      # Only export. Cross-functional can only take from here (or domain.ts)
├── domain.ts     # Optional: Pure logic narrow API for non-React consumers (e.g., reader package)
├── ui/           # React components and hooks
└── domain/       # Pure logic, **must not import React**
```

The `domain/` directory cannot contain React code: the reader package is a non-React host and needs to reuse the same domain logic.
Enforced by `layer-boundaries.test.mjs`.

Cross-functional references can only be to the `index.js` or `domain.js` of the other feature; they cannot go deeper.
This is also enforced by gatekeepers.

## Adding a New Feature

Follow this order (see plan in `docs/ops/planning/frontend-migration/20261112-feature-registry.md`):

1. **Create a directory** `features/<feature>/`: `index.ts` (only export), `ui/`, `domain/` (pure logic, no React imports).
2. **API**: Put backend function calls in `@retainpdf/api` (`frontend/packages/api/src`); in the web frontend, wrap them with `mockable(real implementation, mock implementation)` in `platform/api/domains/<domain>.ts` (example: `domains/sync.ts`). The mock implementation should be in `platform/api/mocks/`, and the final export should be from `platform/api/index.ts`. Features should only import from `platform/api/index.ts` to ensure the mock mode uses the real network.
3. **Styles**: Write `@owns <prefix>` at the top of the CSS file next to the component, and write `@uses` for any classes used from other components (`css-module-boundaries` gatekeeper, example: `features/sync/ui/SyncSettingsPanel.css`); add a `@import` line in `styles/entries/<page>.css`. (JS and CSS are separate build processes, so JS bundling doesn't include CSS; don't import CSS in components). Use basic components from `@retainpdf/ui` instead of hand-writing `<button>` or hardcoding font sizes and corner radii (`ui-primitives-ratchet`).
4. **Connect to the interface**: Just add a line to the registry (don't change the shell):
    - For a new section in settings: create `ui/settings-section.tsx` (format: `ui/settings/settings-section.ts`, example: `features/sync`), export it, and add a line to the table in `app/home/shell/settings-sections.tsx`. If it's for a service on the homepage, add it in that same file.
    - For a new tab on a book detail page: create a `BookDetailTab` component (format: `ui/book-detail/book-detail-tab.ts`, example: `features/book-detail/ui/tabs/standalone-tabs.tsx`), export it, and add a line in `app/home/shell/book-detail-tabs.ts`.
    - For a new popup, overlay, or unobtrusive component on the homepage: add a line to `app/home/shell/home-overlays.tsx` in the `HOME_OVERLAYS` array; if it's for a homepage service, create a `*Slot` in the same file to hook it up.
5. **Dependencies on other features**: By default, not allowed; only `ui` and `platform` are allowed. If absolutely necessary, register it in `tests/architecture/feature-dependencies.test.mjs` and provide a reason; no mutual references are allowed. Features should use `platform/contracts/app-contract.ts`'s `APP_EVENTS` for notifications between features (add new events to the list in `tests/contracts/app-contract.test.mjs`).
6. For desktop features that need access to host capabilities (opening directories, selecting folders, etc.), use the `getDesktopHost()` method from `platform/desktop/host.ts` on the web side, and add a command in `frontend/desktop/src/main/plugins/ipc.js` on the host side.
7. Add a line to the feature table at the top of this document.

## `platform/` - Cross-Functional Infrastructure

| Subdirectory | Contents |
|---|---|
| `api/` | `index.ts` is the only API gateway (58 places with `mockable()` for mock/real distribution); `legacy/` is the handwritten client before `@retainpdf/api` and now mainly serves as the mock implementation |
| `config/` | Runtime configuration, constants, persistence |
| `contracts/` | Cross-functional contracts for app events, download actions, homepage views, bookshelf payloads, etc. |
| `store/` | Store framework and generic dialog store |
| `mock/` | Mock fixtures |
| `desktop/` | Desktop IPC ports and desktop/developer configuration state |
| `navigation/` | Three-page URL contracts, soft navigation, back state |
| `utils/`, `runtime/`, `generated/` | Pure utilities, vendor URL parsing, build artifacts |

**`features/` must not directly access `platform/api/legacy/`**, it must go through `api/index.ts` – direct access will cause the mock mode to silently use the real network.

## `ui/` - Shared UI

Basic components (Button, IconButton, Field, Input, Textarea, Select, Badge, Menu, Panel, Sheet, Dialog, ConfirmDialog, FormStatusLine) **are not here**, they are in `frontend/packages/ui`, always imported from the root of `@retainpdf/ui`; styles are in the `styles/*.css` files of the package, and each page entry point imports `@retainpdf/ui/primitives.css`. See `docs/ops/planning/frontend-migration/20261031-basic-components-and-scales.md` for the approach and migration steps.

This directory contains application-specific UI: `lib/utils.ts` (exports the `cn` from the package), `hooks/`, `icons/` (including EmptyState), `theme/`, `decor/`, `download-toast/`, `context/`. `ui/components/` has been removed (gatekeeper `ui-primitives-ratchet` prevents it from reappearing); `components.json` might still point to it, so anything generated by `npx shadcn add` needs to be moved to the package and used there.

## Gatekeeper List

| File | What it enforces |
|---|---|
| `tests/architecture/layer-boundaries.test.mjs` | Layer directions, cross-functional only through public APIs, `domain` must not import React, existence of Tailwind `@source` directories |
| `tests/architecture/architecture-boundaries.test.mjs` | Preventing regressions (must not import old, deleted code), DI container consumer list, old directories must not be resurrected, shared dialog boundaries |
| `tests/architecture/page-dom-references.test.mjs` | Three-page DOM IDs/classes must have an owner to prevent silent failures at runtime |
| `tests/architecture/tsx-color-literals.test.mjs` | Theme colors can only decrease, not increase |
| `tests/architecture/ui-primitives-ratchet.test.mjs` | No hand-written components, no hardcoded font sizes or corner radii, new button class names can only decrease, not increase; only `@retainpdf/ui` has the basic components |
| `tests/architecture/shell-smoke.test.mjs` | Three-page mount order and entry point links |
| `tests/architecture/feature-dependencies.test.mjs` | Which features can reference which (list can only decrease, not increase), no mutual references |
| `tests/architecture/settings-sections-registry.test.mjs` | The settings shell should not contain specific sections, section IDs and order should not be duplicated |
| `tests/architecture/book-detail-tabs-registry.test.mjs` | The book detail page shell should not contain specific tabs, tab IDs and order should not be duplicated |

When modifying these gatekeepers, **you must inject a known violation to ensure it still triggers an error, then remove it**.
Passing "tests passed" is not enough to indicate a gatekeeper is working - batch 5 found four gatekeepers that were "green" but were actually scanning 0 files or entire exemptions.

## History

The `src/` directory was previously a dual-tree structure of `js/` (domain layer) and `pages/` (React view layer), plus three shared directories: `shared/`, `components/`, and `lib/`. Batches 1-5 in September 2026 reorganized it into the current four-layer structure. See `docs/ops/planning/frontend-migration/feature-layout-blueprint.md` for the migration record.
> English translation of [frontend/packages/reader/README.md](../../../../../frontend/packages/reader/README.md). The Chinese original is authoritative.

# `@retainpdf/reader`

A standalone React-PDF reader package from RetainPDF. This package provides components, hooks, PDF loading, reading tools, a Markdown panel, and Reader styles. (As of 2026-11-03, RetainPDF's own AI features and annotation/AI panels were removed; this package only provides the core functionality). `frontend/web` is just one of the possible hosts.

## Public Entry Points

| Package Export | Purpose |
|---|---|
| `@retainpdf/reader` | Exports the `ReaderApp` / `ReaderAppReactPdf` component (no side effects). |
| `@retainpdf/reader/boot` | Explicit mounting entry point for browser-based single-page applications (SPAs). |
| `@retainpdf/reader/adapters` | Defines host capabilities, registration, and reading functionalities. |
| `@retainpdf/reader/runtime/*` | Non-UI functionalities divided by `config/content/data/state`. |
| `@retainpdf/reader/styles.css` | Complete Reader styles. |

Importing the package root will not automatically mount the DOM.  A browser-based host needs to first call `setReaderAdapters(...)` and then explicitly call `bootReader()`, or render the exported React components directly.

## How the Reader Page Main Component Is Split

`src/ReaderAppReactPdf.tsx` only does assembly: who shares which state with whom, the reader context, and rendering order. Each part's state and effects live under `src/app/` (split out verbatim on 2026-11-27 from the former 685-line main component, behavior unchanged):

| File | Responsible for |
|---|---|
| `pane-composition.ts` | Pure functions for the visible layout (how many panes, whether the live translation is overlaid); the main component still exports them |
| `use-live-translation-overlay.tsx` | Live translation overlay: whether it is open, automatic open / close, the top-bar pill and the source pane's 「译文」 ("Translation") toggle, 「翻译完成 · 看对照」 ("Translation finished · view side by side") |
| `use-reader-mode-persistence.ts` | Restoring and saving original / side-by-side / translation per book |
| `use-reader-finder.ts`, `ReaderFinderArea.tsx` | Left pane: table of contents / in-book search (debounce, Cmd/Ctrl+F, click to jump) / bookmarks / pending items (N goes to the next one); floating or pinned (remembered on this machine) |
| `use-reader-pdf-assets.ts` | The PDF's own bookmarks, each pane's PDF object, which block the zoom view has open |
| `use-reader-block-editing.ts` | Editing translations and the "edited N times" badge |
| `use-reader-extension-host.ts` | The contribution-table side: the reader page API exposed to extensions, the table the reader page builds, and what is collected from the table |
| `ReaderOverlays.tsx` | Zoom view |

Write a new feature first as a hook / component under `app/`; in the main component add only the call and the render position.

## Extensions and the Contribution Table (`src/extensions/`)

A feature can also be written as an **extension** (since 2026-11-27, with Ask as the first one; the plan is in `docs/ops/planning/reader-redesign/20261127-阅读页贡献表.md`):
a component mounted at the overlay position inside the reader page's root node, whatever it draws is its overlay; it uses `useReaderApi()` to read the reader page (book, blocks, table of contents, page count, jumping to a page),
and `useReaderContribution()` to register in the contribution table: context-menu items (`menuItems`) and a section of the menu (`menuSection`), a layer per page (`pageLayer`),
text-layer marks (`textMarks`), buttons in the floating ball (`toolbarItems`), the document the side-by-side left pane is replaced with (`comparedDocument`), holding the pointer (`takesPointer`),
shortcut descriptions (`shortcuts`); panels docked on the right are declared on the extension definition (`panels`).
To add an extension: write the component and add one line to the list in `extensions/builtin.ts`. An extension that fails only drops itself.

Current built-in extensions (in order): Pen, Markdown, Compare Versions, Cross-References (`extensions/builtin/`), Ask (`ask/ReaderAskExtension.tsx`).


## Host Contract

This package does not directly depend on `frontend/web/src/js/*`. The host injects functionality through `ReaderAdapters`:

- Current Reader session and document source.
- Protected PDF/resource requests.
- Markdown resource parsing.
- Download filenames and execution.
- Model credential status.
- Translation capabilities (`sessionData.translationEdit` - see [Reading Page Translation](../../../docs/core/frontend/reader-block-edit.md): The "Translate" button will not be available if this is not provided.

The implementation of RetainPDF Web is located at:

```text
frontend/web/src/app/reader/entry.tsx
  → frontend/web/src/app/reader/adapters/retainpdf.ts
  → frontend/web/src/app/reader/external.ts
  → frontend/web/src/features/reader/domain/host/*
```

The host must not alias, relatively import, or publish dependencies from `frontend/packages/reader/src`. For non-React functionalities, use the publicly exported items from `runtime/config`, `runtime/content`, `runtime/data`, and `runtime/state`.

The only exception is the soft navigation shared implementation. There is no publicly exposed navigation subpath within the package. `frontend/web/src/platform/navigation/soft-reader.ts` re-exports `shared/navigation/soft-reader.ts` using a source path, and it shares the same origin with the package's `ReaderCloseHome`. After public navigation exports are added, this should be changed to consume the package exports.

## Building

```bash
npm --prefix frontend/packages/reader run build
npm --prefix frontend/packages/reader run typecheck
```

Building will generate ESM, type declarations, and `dist/styles.css`.  In a Web SPA, verify the complete host chain:

```bash
npm --prefix frontend/web run build:js
npm --prefix frontend/web run build:css
npm --prefix frontend/web test -- 'tests/reader/*.test.mjs'
```

## Markdown Rendering

- Formulas are rendered by MathJax (markdown-math).
- Raw HTML is processed based on an escaping strategy; Markdown images and links are handled by custom nodes.
- Protected images only allow the current task's Markdown image paths and are converted to blobs using the host's `fetchProtected` function.  Third-party images must not include the `X-API-Key`.
- Code blocks currently use lightweight `<pre><code`.> Mermaid, D2, Infographic, and other optional peers are not included in the base package.
- `shared/data/markdown-payload.ts` unifies the handling of current fields, old payload shapes, and API envelopes.
- The entire Markdown document is initially displayed with a readable fallback, and then gradually upgraded with MathJax SVG. Images are lazy-loaded based on the viewport and concurrency is limited.
- The table of contents, search, and formula rendering sections each maintain their own DOM boundaries to avoid overwriting each other.

Related regression tests are located in `frontend/web/tests/reader`.

## Style Definitions

`frontend/packages/reader/styles/entry.css` is the entry point for the complete Reader styles:

```text
frontend/packages/reader/scripts/styles.css
  → frontend/packages/reader/styles/entry.css
  → frontend/packages/reader/dist/styles.css

frontend/web/src/styles/entries/reader.css
  → frontend/packages/reader/styles/entry.css
  → frontend/web/dist/css/reader.css
```

`frontend/web/src/styles/reader/*` are old mirror images that are preserved after migration and should not be edited further.  See [`styles/README.md`](styles/README.md) for specific ownership and verification commands.

The Reader's keyboard shortcuts, tool menu, selection tools, download toast, and non-docking floating panels all use `reader-floating-surface`.  The close button on the title bar uses `reader-floating-close`.  These are non-modal surface elements and do not use the modal Dialog dimensions or mask from the Web homepage.

## Legacy State

Currently, both the package and `frontend/web` only support the react-pdf Reader and do not have a `?engine=legacy` branch.  Legacy filenames, old data fallbacks, or historical CSS artifacts remaining in the repository do not constitute a supported second engine. See [`src/LEGACY.md`](src/LEGACY.md) for more details.

## Related Documentation

- [Reader Styles](styles/README.md)
- [Legacy Current State](src/LEGACY.md)
- [Web Reader Host Boundary](../../web/src/app/reader/README.md)
- [Web Frontend Map](../../web/src/FEATURES.md)
- [Web Testing Guide](../../web/tests/README.md)
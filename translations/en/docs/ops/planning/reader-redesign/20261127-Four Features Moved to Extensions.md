> English translation of [docs/ops/planning/reader-redesign/20261127-四个功能挪成扩展.md](../../../../../../docs/ops/planning/reader-redesign/20261127-四个功能挪成扩展.md). The Chinese original is authoritative.

# Four Features Moved to Extensions

2026-11-27, following the [contributor list](20261127-Contribution%20List%20for%20the%20reader%20page.md).

User: "Continue moving more features into extensions: Markdown panel, drawing tool, cross-references, version comparison. Add the necessary UI elements (e.g., panels, toolbar buttons) only when needed, don't pre-define them."

## What was done

Each of the four features has been moved into a separate built-in extension (`packages/reader/src/extensions/builtin/`), with one feature per commit. These four features no longer appear directly in the main reader component (lines 341 to 301 of `ReaderAppReactPdf.tsx`), and the associated connections have been moved to `app/use-reader-extension-host.ts`.
The order of the built-in extensions is: drawing tool, Markdown, version comparison, cross-references, and question mark (the buttons in the toolbar, the right-click menu, and the shortcut key descriptions are all in this order, the same as before).

## UI elements missing for each feature

| Feature | Missing UI elements | Description |
|---|---|---|
| Markdown panel | `panels` in the extension definition | The panel name, icon, and whether it's active are defined in the extension definition and are not registered at runtime. The panel state (open/closed) should be persistent across sessions, and the `id` must still be registered in `shared/types/reader-assistant-panels` (to avoid type issues). The launcher and tab bar can still perform static checks. The content of the panel is defined by the extension (see `api.activePanel`). The files `reader-base-panels.ts` and `use-reader-panel-slot.ts` have been removed. |
| Version comparison | `toolbarItems` (buttons in the toolbar, can have popups), `comparedDocument` (the document displayed in the left pane when comparing) | "How many versions of this book are available?" and "Which version are you currently reading?" are now handled by the reader's own `useReaderTranslationVersions` function. The version being read needs to be tracked, and this cannot be placed in the version comparison extension. |
| Cross-references | `textMarks` (the sections of text that need to be wrapped in `<mark>`) | The text rendering layer now uses the generic `renderMarkedText` function. Markers from multiple extensions are merged, with the earliest one taking precedence. Only attributes starting with `data-` are recognized, and search terms are still highlighted within paragraphs. `renderXrefText` is a special case for cross-references. The preview and "go to page N" functionality are handled by separate extensions. |
| Drawing tool | `menuSection` (a section in the right-click menu), `takesPointer` (indicates that the drawing tool is occupying the pointer), `pageLayer` now includes `width`, `pane`, and `active` | The right-click menu has been extracted from the drawing tool and moved to a generic `ReaderPageMenu` (which includes a row of menu items and sections for each extension. If there are no extensions, the browser's default menu is displayed). When in drawing mode, the page does not display hover tooltips, and double-clicking does not zoom. The root element is marked with `data-pointer-taken` (previously `data-ink-mode`), and text selection is disabled. When comparing versions, the pen strokes in the left pane are stored separately with `pane: "compare"`, as before. |

The reader API (`useReaderApi`) has been updated with the following new endpoints: `sourceOnly`, `activePanel` / `closePanel`, `translationVersions`, `visibleMode` / `setWorkspace`, `jumpToBlock`, `shellEl`, `primaryPane`, `pdfDocuments`.

The shortcut key descriptions for "drawing tool" and "cross-references" have been moved from the fixed table to their respective extensions. The "Shift + right-click = browser's default menu" functionality is part of the page menu itself and remains in the fixed table in a separate "right-click" section.

## Things to Maintain

- Launcher and panel reconciliation (the `reader-single-launcher` group): The panel ID source should match the panels defined in the extension manifest, and the "open" and "lazy loading" mechanisms within the extension should be reconciled on a per-extension file basis.
- Everything passed to the table for each extension should be a stable object (the return value of `useReaderVersionCompare` is also memoized). Otherwise, the extension will be registered each time it's rendered, causing the entire reading page to be redrawn.
- Manually test each feature on a real device (development stack, without loading models):
- Markdown: enable/disable/refresh/restore.
- Version comparison: select a version and compare, check watermarks in two columns, enable/disable cutting.
- Citations: highlight, hover preview, click to jump.
- Alt+← to go back.
- Right-click menu: a row of question marks + a row of drawing tools.
- Enter the drawing tool, draw a line. The drawing mode should not display a hover box. Check the small ball and P/Esc keys.
- In the book page, clicking the "?" opens the main dialog for that book.

## Things That Haven't Been Moved Yet

- Search (catalog/search), editing the translation, real-time translation overlay, zoom view, download, and the document dark mode are still located in the reading page.
- When moving these features, consider what needs to be added or removed (likely: top/bottom bar buttons, buttons on the book page hover box, keyboard bindings).

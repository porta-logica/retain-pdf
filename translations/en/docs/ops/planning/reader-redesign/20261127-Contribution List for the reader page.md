> English translation of [docs/ops/planning/reader-redesign/20261127-阅读页贡献表.md](../../../../../../docs/ops/planning/reader-redesign/20261127-阅读页贡献表.md). The Chinese original is authoritative.

# Contribution Table for the Reader

2026-11-27.

## Why

User (2026-11-27): "The reader interface needs to be redesigned. The current design is too rigid; we need to think about a better approach."

After reviewing the code, I found four areas that are "hardcoded":

1. Several features (search, drawing, question answering, Markdown, zoom, cross-references, translation, version comparison, real-time translation, download, tool bar, dark mode) are directly implemented in `ReaderAppReactPdf.tsx` (currently 685 lines). They share a single reader context with approximately 30 fields. Adding a new feature requires modifying the main component, the context, and the root node class.
2. The positions of panels and overlays are fixed (search on the left, assistant docked on the right, tool bar, HUD, question window, each in a specific location). They cannot be moved, floated, or arranged side-by-side.
3. The entire reader is centered around "job tasks": The entry point is `job_id`, the columns are original / translation, and PDFs that haven't been translation use the `sourceOnly` exception. The library needs to be converted to an item model ( [Library Item Model](../database-redesign/20261121-Library%20Entry%20Model.md)), which will eventually include notes, highlights, and citation management.
4. There are no extension points: Right-click menu items, the "?" on the page margins, and page overlays are all designed for question answering and cannot be used for other features. However, the user has specified that functional plugins should be implemented ( [Functional Plugins](../plugin-architecture/20261121-Installable-Feature-Plugins.md)).

The proposed solution was presented to the user, consisting of three layers: a document core (without UI elements, translation is just a data layer), a page view (each page is registered as a layer), and a workbench shell (panel docking/floating). These three layers are connected by a **contribution table**. Existing features will be converted to built-in extensions using the same set of endpoint. The user wants to first refactor the main component (completed on the same day, `src/app/`) and then "design the reader section first, starting with the contribution table."

## What's Defined

Similar to the frontend [feature registry](../frontend-migration/20261112-Feature-Registry.md) from November 12th: features are documented in their own directories, and the reader only recognizes one table.

The difference is that the reader's contribution is linked to the React state (which pages have been viewed, what was right-clicked). Therefore, the **extension is a component**. After installation, a hook registers the contribution in the table. The extension itself remains in a static list (`extensions/builtin.ts`, one feature per line), making it easy to find and delete, and type checking and packaging remain the same. Future functional plugins will be "extensions that are added to the list and loaded from the manifest," without requiring changes to the extension points.

### Extensions and endpoint (`packages/reader/src/extensions/`)

- `ReaderExtension = { id, title, Component }`. The component is placed in the overlay position of the reader root node. **The component renders the overlay** (floating window...). If there's no component, it's `null`.
- `useReaderApi()`: Provides the reader features that the extension can see and use: the document ( `documentId`, `jobId`, `versionId`), blocks and table of contents (`regions`, `metadata`, `bookmarks`), `pageCount`, `resetKey` (changes when switching documents), `hoveredItemId()`, and `goToPage()`. More can be added as needed by the extension, rather than pre-defining everything.
- `useReaderContribution(contribution)`: Registers the extension's contribution, replacing the previous one when updated, and removing it when the extension is uninstalled.

### First-Stage Extension Points

| Interface | Shape | Where it's drawn |
|---|---|---|
| `menuItems(context)` | Calculates menu items based on the right-click on the page (`{target, clientX, clientY, page}` → `[{key, label, hint?, onSelect}]`) | Above the pen section of the right-click menu; the extension name is added before the `key`. |
| `pageLayer({page, height})` | A layer stacked on each page | For each page (`PdfPageSlot`), in the order of extension registration. |
| `shortcuts` | `[{keys, desc}]`, for description purposes; extensions listen for key presses themselves. | Listed separately in the shortcut descriptions, with the group name being the extension's `title`. |

The order is based on the order in which the extensions were initially registered (the order in the built-in list), and subsequent content changes do not affect the position. If an extension fails to render, only that extension is discarded (error boundary), and it is considered a right-click menu error. It is skipped, and the reader continues to function normally.

### First Extension: Questioning

`ask/ReaderAskExtension.tsx`: The extension is registered only when the host provides the ACP port. Right-clicking "Ask here / Ask about this" uses `menuItems` (previously, the anchor point was saved on right-click, and the menu items were calculated from the state; now, the right-click directly calculates the menu items). The "?" on the edge of the page uses `pageLayer`. "Select word + ?" is added to the shortcut descriptions. The question window is drawn by the component itself. The reader main component no longer contains any references to the questioning feature.

### A Pitfall: Overlays Cannot Be Put in the Table

Initially, overlays were also an interface (`overlay`, for placing React elements). On actual devices, this caused a React #185 infinite loop: the panel element for questioning was re-rendered each time → registered → table changed → reader re-rendered → the extension was re-rendered → a new element → registered again. Even without the infinite loop, every change in the questioning feature would trigger a re-render of the entire reader (each page). Therefore, the overlay is drawn by the extension itself; the extension's `ReaderExtensionOutlets` uses `memo` to prevent the extension from being re-rendered when the reader is re-rendered (the extension only re-renders when the reader's endpoint and its own state change). The unit tests pin down the behavior to ensure that "each render contributes a new object and does not cause a loop."

## Next Steps

Prioritized by value, each step ensures the reader remains functional:

1. Move other features into extensions: Markdown panel, pen (its own right-click menu, `P` shortcut, page layer), cross-references, version comparison, etc. When moving, add any missing interfaces (panels, toolbar buttons, commands) as needed, without pre-defining them.
2. Page Layer: The pen, hover box, search highlights, and real-time translation overlays should also be registered as layers, and the `PdfPageSlot` should no longer hardcode these.
3. Desktop Shell: Panels should be dockable, floatable, and able to be arranged side-by-side, with the layout remembered by the user.
4. Decouple from the job: Open documents by `document_id`, make translation a separate layer, and provide two views for comparison (requires the backend to provide a merged library item model).
5. Open up for feature plugins (sandbox, `reader.*` interfaces in the manifest, see the Q1–Q6 of the 11-21 proposal).

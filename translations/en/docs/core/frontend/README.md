> English translation of [docs/core/frontend/README.md](../../../../../docs/core/frontend/README.md). The Chinese original is authoritative.

# Frontend Documentation

This section contains documentation related to the architecture, integration, and status checks of the current production frontend.

- [Backend Changes Handover](./backend-changes-handoff.md) - New endpoints, fields, or error codes that require frontend cooperation.
- [Frontend Status Smoke](./status_smoke.md)
- [Library Data Layer API](./library-api.md)
- [Unified React SPA Target Architecture](./spa-architecture.md)
- [Theme System](./theme-system/THEME_SYSTEM.md)
- [Homepage and Reader Soft Navigation](./reader-home-navigation/soft-reader-no-refresh.md)
- [Reader Page Translation Editing](./reader-block-edit.md) - Edit a section directly within the translation box, view the revision history, and reformat after making several changes.
- [Reader Page Version Comparison and Issues](./reader-version-compare-issues.md) - Compare different translations side-by-side, switch versions with a single click; "待处理" (To do) in the left pane lists paragraphs that have not been translated or have issues identified during quality checks (before 2026-11-27 this was in the bottom bar), with navigation using "N" to skip to the next issue.
- [Upload Dialog (Add PDF)](./upload-dialog.md) - Description of the title, modes (normal/Agent translation), progress bar, drag-and-drop area, and other elements from top to bottom.
- [Reader Page: Ctrl + Scroll Zoom, Dark Mode](./reader-zoom-dark.md) - Gestures only provide a CSS preview; the image is redrawn when the gesture is stopped, centered on the mouse cursor.  Black background with white text on the page (toggle in the bottom bar, "D"), canvas inversion, and layer color changes.
- [Reader Page: Drawing Tools](./reader-ink.md) - Right-click on the page to access a drawing tool menu (Shift+right-click opens the browser menu).  Press "P" to toggle drawing mode; drawings are stored locally per page and per section.
- [Reader Page: Questioning (ACP)](./reader-ask.md) - Right-click to "Ask a question here/about this section"; press "?" while selecting text. The question window is a separate package `@retainpdf/ask` (assistant-ui, which can be handed over for modification), including features like thinking, tool invocation, permissions, planning, usage, and speed.  Only use ACP.
- [Reader Page: Cross-References](./reader-xrefs.md) - Hover over references like "Figure 2.1" or "Equation (3.21)" to preview them; click to jump to the reference; press Alt+← to return to the original location. References are identified from figure captions and `\tag`; if not recognized, they will not be displayed.
- [Reader Page: Zoom In on a Region](./reader-region-zoom.md) - Hover over a region to display a "Zoom" box; double-click on the image to zoom in. This region is redrawn at a higher resolution, with the original text and translation displayed side-by-side; use ← → to navigate between similar regions.
- [Reader Page: Placement of "Edit" and "Copy" Tools in Hover Box](./reader-hover-tools.md) - Describes the candidate positions and collision detection for the "Edit" and "Copy" tools in the hover box, ensuring they do not obscure text; narrow page margins may display icons instead.
- [Translation Editorial Room Visualization Components](./editorial-room.md) - An animation showing the roles and responsibilities of the translation agents, with a replay of the `editorial.v1` event.
- [Whiteboard](../../../frontend/packages/whiteboard/README.md) - An infinite whiteboard (where you can write Markdown directly and easily insert formulas) and a lecture script player (where lectures are written in JSON and displayed step-by-step). The demonstration page is `whiteboard.html`, which is not yet integrated into the reader page. See the design in [Learning System](../../ops/planning/learning-system/README.md).
- [Historical Frontend Optimization Records](../../ops/reports/frontend-optimization-notes.md)
- [React Migration Plan and Audit](../../ops/planning/frontend-migration/)
- [Latest Frontend Status Smoke Report](../../../../../docs/ops/reports/frontend-status-smoke-latest.json)

Main Code Entry Points:

- `frontend/web/src/app/` (Assembly layer)
- `frontend/web/src/features/` (15 product features)
- `frontend/web/src/platform/`, `frontend/web/src/ui/`
- `frontend/web/src/styles/`
- `frontend/packages/reader/`
- `frontend/packages/ui/`
- `frontend/packages/whiteboard/` (Whiteboard and lecture board)

Desktop Synchronization:

- `frontend/web/` is the input directory for the desktop frontend bundle.
- The desktop build entry point and validation scripts are located in `frontend/desktop/`; do not maintain a separate copy of the frontend source code.
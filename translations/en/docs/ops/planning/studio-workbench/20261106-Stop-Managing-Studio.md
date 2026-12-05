> English translation of [docs/ops/planning/studio-workbench/20261106-不再管Studio.md](../../../../../../docs/ops/planning/studio-workbench/20261106-不再管Studio.md). The Chinese original is authoritative.

# No Longer Maintaining Studio, Focusing on RetainPDF

2026-11-06. Following the decision to "[move Studio out and bring RetainPDF into Studio](20261106-Move-Studio-Out.md)", the notes-studio component has been removed from the local environment, and the Mac application has been renamed to Studio.app (as decided during a Studio discussion).

## User Decisions

"We will no longer maintain the Studio portion; we are focusing on RetainPDF."

- The `frontend/studio/` directory and the editor submodule (milkdown) have been removed from the root `.gitmodules` file in this repository. The Studio component will remain in the history, but will not be modified.
- The decision to "create a reader and library as components and integrate them into Studio" (steps 2-4 of the previous version) is no longer the responsibility of this repository. Whether or not to create a reader component will be determined by RetainPDF itself in the future.
- On the same day, the Studio team also decided to "remove the library," meaning all components related to RetainPDF within Studio will be removed (including opening books, the library, the translation page, AI integration based on reading progress, and RetainPDF settings). RetainPDF will no longer be embedded within Studio. The user also chose to **remove the embedded code**:
  - Frontend (branch chore/drop-studio-embed): The `app/bootstrap/studio-embed.ts` file, the `platform/studio-bridge/` directory, and the `?embed=` parameter in the URL have been removed. This includes `carryEmbed`, `embeddedIn`, `embeddedPane`, the library "given to Studio," and "reading next to notes." The seven interfaces for the reader that are exposed to the host (`notesQuote`, `notesPanel`, `readingPosition`, `hostAi`, `hostNavigation`, `quotedBlocks`, `hostChrome`) and the corresponding UI elements (e.g., the "quote to notes" and "excerpt" buttons, the highlighting, and the hiding of the user's own panel during host UI element drawing) have also been removed, along with the two `themes/studio-embed.css` files. The dividers, width adjustments that stay within the original page, and any text layers that are useful for the reading page itself have been retained.
  - Backend: The contract `contracts/studio-bridge.v1.schema.json` and its associated tests can be removed (as the frontend no longer uses them).
- This directory (studio-workbench) and its associated plans are now considered complete and will remain as historical records.
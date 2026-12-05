> English translation of [docs/ops/planning/studio-workbench/20261106-Studio拿出去.md](../../../../../../docs/ops/planning/studio-workbench/20261106-Studio拿出去.md). The Chinese original is authoritative.

# Moving Studio Out, Bringing RetainPDF Components In

2026-11-06.  Reversing "[Moving Studio into RetainPDF](20261102-Move-into-RetainPDF.md)": Instead of putting Studio inside RetainPDF, we're moving Studio to its own repository, and bringing the RetainPDF reader and library components into Studio. The direction of "making the reader a component and removing the iframe and handshake" remains the same, but the roles are reversed.

## User's Proposal

- "I suggest we move Studio out, and then integrate our RetainPDF functionality into Studio."
- Studio will move to **its own repository**, preserving its history, while RetainPDF will focus solely on RetainPDF-related functionality.
- The **reader and library components** will be integrated into Studio. Studio will act as the shell, directly integrating these components instead of using an iframe. Uploading, translation, and backend services will remain part of RetainPDF, which Studio will call.

## Steps

1. **Moving Studio Out:** The `frontend/studio/` directory, along with its history, will be moved to Studio's own repository (extracting only the commits within this directory and restoring the path to the repository root). Studio will then run and be testable in its new location. The author's RetainPDF.app (`tools/studio-app`) and the server at 4321 will be updated to point to the new location. After this, RetainPDF will remove the `frontend/studio/` directory and the milkdown submodule from the `.gitmodules` file in the root directory, and update the links in the documentation to point to the Studio repository. Although RetainPDF's historical commits will still contain references to Studio, they don't need to be removed.
2. **Creating the Reader Component:** (Frontend Session) Currently, the `@retainpdf/reader` reads tasks from the URL and writes the page number to the URL, and handles styling, themes, and keyboard shortcuts globally. This will be refactored into a component that only handles its own functionality, accepting tasks and positions as input. The RetainPDF-specific reading page will use this new component, maintaining the same behavior. The features added recently for embedding (`hostChrome`, `quoted`, and the `reader-state / reader-command` states and commands) will become part of the component's interface.
3. **Creating the Library Component:** (Frontend Session) The current library is a full-page application in `frontend/web`. The bookshelf, details, and upload sections will be extracted into separate components for Studio.
4. **Integrating Components into Studio:** (Studio Session) This involves removing the iframe and handshake, and directly calling the reader and library components. The browser-based components will query the RetainPDF server (without exposing the API key to the browser). The `studio-bridge.v1` will be updated on both sides, and the old version will be kept for reference.

## Author's Response

- The repository will continue to use the author's local **notes-studio** (frozen at c9c3f37, no remote repository). The commits from `frontend/studio/` within RetainPDF will be extracted and placed as the new main branch of notes-studio, while the old main branch will be preserved as a tag.
- **Initially, this will be done locally only:** No GitHub repository will be created, and nothing will be pushed.
- **Using side-by-side checkout + path:** Studio's `package.json` will use a `file:` path like `file:../retain-pdf/frontend/packages/reader`. Since the author already has both repositories side-by-side locally, this will take effect immediately without needing to publish to npm or use git dependencies. The downside is that Studio will not be installable as a standalone package. Once the component interfaces are stable, this can be changed to use git dependencies or npm.
- **Timing:** The performance branches for the reading pages in the frontend session will be merged before the extraction process begins. No new code will be merged into `frontend/studio/` after the extraction starts. The author will then create a new app after the redirection is complete.

## To Be Decided

- **Desktop Version:** As mentioned in step 4 of "[Moving Studio into RetainPDF](20261102-Move-into-RetainPDF.md)", a RetainPDF Electron desktop version might be created. Whether the desktop version will be part of Studio or a separate project will be decided later.
- After moving Studio out, the Studio-specific rules (pushing, `CLAUDE.md`) in the new repository will apply. The Studio-related sections in the current repository's `CLAUDE.md` file will be removed.

## Responsibilities

- **Studio Session:** Steps 1 (moving the repository) and 4 (integrating components into Studio) will be handled by the Studio team. The author's app will be updated to point to the new location.
- **Frontend Session:** The RetainPDF team will handle step 1 (removing the directory and submodule, and updating the documentation links) after Studio is running in its new location. They will also handle steps 2 and 3 (creating the reader and library components).
- **Backend Session:** The `studio-bridge.v1` will be updated before any changes are made. If the Studio server needs new interfaces, this will be addressed in a separate task.
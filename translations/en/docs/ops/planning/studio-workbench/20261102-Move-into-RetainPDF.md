> English translation of [docs/ops/planning/studio-workbench/20261102-搬进RetainPDF.md](../../../../../../docs/ops/planning/studio-workbench/20261102-搬进RetainPDF.md). The Chinese original is authoritative.

# Moving the Studio to RetainPDF

2026-11-02. Following up on [Linking Books and Notes](20261101-Connect-Books-and-Notes.md): Instead of "don't move, keep both sides running and sync with messages," we're moving it.

## Why

Even with the syncing, users still found it clunky: Every click on an external PDF link reloaded the entire page (we had already implemented [local page navigation for the same book](../frontend-migration/20261102-Turn%20Pages%20In%20Place%20in%20the%20Same%20Book.md)), and excerpts, reading progress, and AI features all required handshakes and messages.  The user said, "We have to do this; it's the core!"  We're integrating the reader directly into the Studio as a component, eliminating the nested page structure.  This means no more handshakes, no more reloads, and a single data source for books and notes.

## User Requirements

*   Studio will be placed in `frontend/studio/`, with its complete history. (360 commits, with each commit's paths moved to `frontend/studio/`. History can be checked by file.)
*   It should be publicly accessible, following the RetainPDF (MIT) license.  The Studio's previous rule of "commit but don't push" is now over; it will follow the `CLAUDE.md` file in the repository's root.
*   Move the Studio first, then refactor the reader.

## Four Steps

1.  **Move the Studio:** (This is the part we're doing now). The Studio will run and pass tests as is; `Studio.app` will be updated to point to the new location. The notes folder will remain in place and will not be added to the repository.
2.  **Refactor the Reader into a Component:**  The `@retainpdf/reader` will read tasks from the address bar and write page numbers back to it.  This makes it a global component.  The theme will be defined in the `<html>` tag, hotkeys will be attached to the window, and styles will be scoped to avoid conflicts. Each page will only have one reader. This will be refactored into a task and location component, each responsible for its own part.  The existing RetainPDF reader will be replaced with its own implementation, maintaining the same behavior.
3.  **Integrate Studio's "Translations" Directly into the Reader:** Excerpts, reading progress, AI features, and jumps will be called directly, eliminating iframes and handshakes. The browser-based reader will query the RetainPDF server (which will hold the key, not in the browser).
4.  **Move Other Pages into Studio, Unify the Desktop App:** The library, upload, and task progress sections will be converted into Studio views, and `studio-bridge` will be removed.  This will create a unified RetainPDF desktop application. The desktop app will use RetainPDF's existing Electron framework, which already includes the backend engine and Node.js. The Studio.app (Tauri) will require Node.js to be installed locally and cannot be distributed.

## What the Move Involves

*   **History:** Using `git filter-branch --index-filter` in a separate clone, we moved each commit to `frontend/studio/`, then used `git merge --allow-unrelated-histories` to merge them.  The commit numbers have changed, so the old commit numbers in the Studio documentation and commit messages no longer match the new ones. The original repository remains unchanged on the local machine.
*   **History Review:** We reviewed the entire history before the move and found no secrets (common secret formats like `api_key = "…"`), no local paths or email addresses, and all commits were made by the same person.
*   **Submodules:** The editor `third_party/milkdown` (a public fork of `wxyhgk/milkdown`) is registered in the `.gitmodules` file in the repository's root, with the path `frontend/studio/third_party/milkdown`. The `.gitmodules` file in Studio is removed. After merging, we discovered that a commit (f4925260) used was only on the local machine. The `studio` branch of the fork was 23 commits behind on GitHub (we were looking at an outdated remote branch record). After the user agreed, we pushed the fork (`fc3a1378..f4925260`) and then pushed it to RetainPDF.  In the future, use `git ls-remote` to verify public commits; refactor the editor, push the fork, then push to RetainPDF.
*   **npm:** Studio has its own set of dependencies (`frontend/studio/package-lock.json`) and does not use npm workspaces in the repository root.  `npm ci` is run in `frontend/studio` to ensure it's treated as an independent project.  How to integrate with `@retainpdf/reader` will be determined in step 3.
*   **Cargo:** Studio's two Rust tools (`tools/studio-app` and `tools/studio-terminal`) each have a `[workspace]` entry, but they are not included in the root Cargo workspace (which is for the backend).
*   **Ignore Rules:** The `.gitignore` file in the root directory (`*.log`) would have removed test output files, so the `.gitignore` file in Studio allows `packages/compute/test/fixtures/**/*.log`.
*   **Studio.app:** The `build.sh` script defaults to packaging the Studio in the same directory (two levels up) and no longer uses the top-level git repository.  "Open with the last version that started correctly" will no longer create a git worktree for the entire repository (RetainPDF checkout is 255MB), instead, `git archive` will be used to extract only the Studio folder from that commit, along with tests.
*   **Rules:** The `frontend/studio/AGENTS.md` file removes the "do not push" rule and states that it has been moved and should follow the `CLAUDE.md` file in the root directory. A reference to it is added in `frontend/studio/CLAUDE.md`.

## Verified

*   **Studio:** Type checking; 494 unit tests, 274 server tests; 3 Rust tests for `Studio.app` (1 new test: only this folder is included when Studio is in a subdirectory of the repository), 1 terminal test. Browser tests are run on a separate test server.
*   **RetainPDF:** 2 architecture checks, root directory `cargo metadata`, 216 documentation and CI checks, 2442 frontend tests, 60 desktop tests.

## Not Yet Done

*   The CI system does not yet run Studio's tests (requires submodules, pnpm, and Playwright for the browser). This will be added before step 2.
*   The user's version of `Studio.app` is still pointing to the old `notes-studio`: After the merge, the necessary dependencies will be installed in the new location, the `notes-folder` will be configured in `.studio-local.json`, and `build.sh` will be run again. The user will restart. The original `notes-studio` repository will not be modified further.
*   Whether the web and Docker versions include notes and the RetainPDF address for accessing from other devices: These details are still being determined and will be finalized before step 4 (see the section on [Linking Books and Notes](20261101-Connect-Books-and-Notes.md)).
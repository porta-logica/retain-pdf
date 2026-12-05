> English translation of [docs/ops/planning/user-guide/20261123-说明书放进软件里.md](../../../../../../docs/ops/planning/user-guide/20261123-说明书放进软件里.md). The Chinese original is authoritative.

# Manuals Included in the Software

2026-11-23 User: "It would be more convenient to have it as a button directly on the web frontend, not just for the desktop version. This would also make it easier for me to check." Previously, the "question mark" link in the settings led to GitHub, which required an internet connection and couldn't be accessed before the push.

## Decisions Made

- **Manuals distributed with the web application:** Move the manuals from `docs/guide/` to `frontend/web/guide/` (both Markdown files and screenshots will be in this location, ensuring only one copy). The web version, desktop version, local network sharing, and Docker web version will all retrieve `guide/*.md` from the same root directory, allowing access even without an internet connection. The files are also directly readable on GitHub.
  - Add `guide` to the whitelist of files included in the desktop application package (`frontend/desktop/scripts/prepare-app.mjs`). The desktop application's local gateway and local network sharing gateway will recognize `.md` files.
  - The Docker web image already includes the entire `frontend/web/` directory.
  - Do not include in `dist/`: The `dist/` directory is committed to the repository, and adding screenshots would double the size of the repository.
- **Entry Point:** Add a "User Manual" button at the bottom of the homepage (between the task center and settings). Change the "question mark" icons next to each title in the settings to open the corresponding page of the user manual within the software.
  Both locations will trigger the same event `retainpdf:open-user-guide`. The `UserGuideHost` component on the homepage will handle this event (similar to the task center).
- **New Module `features/user-guide`:** This module will display a table of contents on the left and the current page on the right in a pop-up window.
  - The table of contents will not be written separately; it will read the "Browse by Feature" table from `guide/README.md`.
  - Internal links (e.g., `page.md#heading`) will navigate to the corresponding page within the user manual, using the same anchor rules as GitHub. External links will open in a new window. Images will be displayed with the user manual table of contents.
  - The pop-up window and the `marked` library will only be downloaded the first time they are opened, and they will not appear on the main page initially.
  - The content is included in the files distributed with the software and is not user-generated. It will not be sanitized during rendering.
- **Testing:** The `tests/home/user-guide.test.mjs` file will reproduce the entire user manual page by page, verifying that each internal link points to the correct page and anchor, and that all images are present. It will also use a mock `fetch` to simulate page navigation within the pop-up window.
  The `user-guide-coverage` coverage test will be updated to read from `frontend/web/guide/`, and the `user-guide` module will be registered as being located on the homepage.
- The section "For the manual writers" will be moved to an HTML comment at the end of the README file, and it will not be displayed within the software or on GitHub.

The previous files (`20261123-使用说明书.md`, `20261123-按模块分页.md`) contain the path `docs/guide/`, which refers to its previous location. This path will not be changed.
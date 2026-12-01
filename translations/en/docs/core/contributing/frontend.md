> English translation of [docs/core/contributing/frontend.md](../../../../../docs/core/contributing/frontend.md). The Chinese original is authoritative.

# Frontend and Desktop Contribution Guidelines

## Directory Structure

- `frontend/web/`: The static frontend source code currently used in production, and also the input for the desktop bundle.
- `frontend/web-react/`: The new React frontend migration area, which does not directly replace `frontend/web/` at this time.
- `frontend/desktop/`: Electron desktop application bundling.
- `frontend/desktop/app/frontend/**`: The actual frontend bundle read by the desktop application. This should not be the primary entry point for editing.

## Local Setup

First, install the unified workspace dependencies in the root directory of the repository:

```bash
npm ci
```

The `package-lock.json` file in the root directory is the only official npm lock file for `frontend/*` and `packages/*`. Do not submit independent `package-lock.json` files within the workspace.

To start the web frontend locally:

```bash
cd frontend/web
python3 -m http.server 40001 --bind 0.0.0.0
```

To start the React migration area separately:

```bash
npm run dev --workspace=frontend-react
```

The default port is `40002`. This entry point is still in the migration area and does not directly replace the production `frontend/web/`.

Default ports:

- Web Frontend: `40001`
- Rust API: `41000`
- Second Port (only for `/health` and `/ready`): `42000`

See [Local Setup and Configuration](../api/local-dev.md) for the frontend API base rules.

## Desktop Synchronization

After modifying files in `frontend/web/src/**`, `frontend/web/*.html`, `frontend/web/src/styles/**`, or other frontend resources that will be included in the desktop bundle, you must synchronize the desktop application:

```bash
npm run verify-frontend-sync --workspace=retain-pdf-desktop
```

This command will rebuild the static frontend, synchronize it with the desktop bundle, and run the desktop frontend smoke tests.

### Troubleshooting Desktop Errors

The main process log for the desktop application is located in the Electron user data directory under `logs/desktop-main.log` (`frontend/desktop/src/main/desktop-logging.js`).
The directory name follows the application name. On Windows, it's under `%APPDATA%`, and on macOS, it's under `~/Library/Application Support/`, looking for `RetainPDF` or `retain-pdf-desktop`. The exact path is indicated in the line `[desktop] app ready … userData=`. Errors on the page should be logged as lines starting with `[desktop][renderer-issue]`:

- `type=error` / `unhandledrejection`: Uncaught errors on the window (from `frontend/desktop/preload.js`).
- `type=react-caught` / `react-uncaught`: React component errors (caught and handled, or the entire tree is unmounted), followed by `component-stack:` and `stack:`.
  The React root for the page is typically in `web/src/platform/desktop/renderer-issue.ts` (for the homepage and detail pages, it's in `app/shell-boot.ts`; for reading pages, it's in `bootReader({ rootOptions })`). These errors are reported to the main process via the desktop bridge `reportRendererIssue`.
- The production bundle is compressed, but function and class names are preserved (in `web/scripts/build-js-bundle.mjs` via the `keepNames` option), so you can see the component names in the component stack.
  For React errors that only provide a number (e.g., #185 "Maximum Depth Exceeded"), the component stack will indicate which component is involved.

## Modification Rules

- Do not directly modify files in `frontend/desktop/app/frontend/**`. Instead, modify the source files in `frontend/web/**` and then synchronize.
- Prioritize placing new UI logic into existing feature/controller/view modules, rather than adding new workflows to a large entry file.
- When adding new download, reader, status card, or glossary features, ensure that the desktop bundle can also pass the `npm run verify-frontend-sync --workspace=retain-pdf-desktop` test.
- Before adding new API fields in the frontend, confirm that the backend has stable views/projections, rather than relying on the frontend to guess based on internal payloads, raw artifacts, or database fields.
- Changes in `frontend/web-react/` should be explicitly marked as part of the migration effort, unless the PR's goal is to switch the production entry point.

## Common Checks

```bash
npm run build:web
npm run verify-frontend-sync --workspace=retain-pdf-desktop
```

When you change styles, themes, or page structure (CSS, theme variables, component DOM), run the visual regression test. This compares each skin across 8 page states and the main build output pixel by pixel. Only allow differences in the areas you intend to change (see [frontend/web/tests/README.md](../../../frontend/web/tests/README.md]):

```bash
npm --prefix frontend/web run build
npm --prefix frontend/web run visual:check -- --base main
```

The frontend end-to-end status smoke test performs actual task submissions. It typically requires a local Rust API, OCR token, model key, and sample PDF. Run this test only when you have these requirements:

```bash
cd frontend/web
npm run smoke:status -- --file ../../data/temPDF/test1.pdf
```
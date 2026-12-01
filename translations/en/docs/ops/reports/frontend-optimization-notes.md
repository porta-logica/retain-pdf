> English translation of [docs/ops/reports/frontend-optimization-notes.md](../../../../../docs/ops/reports/frontend-optimization-notes.md). The Chinese original is authoritative.

# Frontend Optimization Notes

> Historical Context: This document describes the implementation of the `frontend/` directory before the migration. The old filenames mentioned here are for understanding the original decomposition process and do not reflect the current structure of the `frontend/web/` directory.

This document focuses on the current technical debt within the `frontend/` directory, with the goal of helping frontend developers quickly identify:

- Which issues must be addressed first.
- Which issues will directly slow down subsequent development.
- Which issues are merely UI/UX improvements.

## Current Structure Overview

The frontend currently consists of a very lightweight native JavaScript + Tailwind CSS implementation, without any frameworks or bundlers/runtime state management.

Quantifiable metrics:

- Core interaction entry point: `frontend/src/js/main.js` (approximately 1291 lines)
- UI rendering layer: `frontend/src/js/ui.js` (approximately 624 lines)
- Job data processing layer: `frontend/src/js/job.js` (approximately 424 lines)
- Main stylesheet: `frontend/src/styles/components.css` (approximately 1747 lines)
- Total frontend source code: approximately 224KB
- `frontend/node_modules` is included in the repository (approximately 16MB)

Conclusion: The problem is not "too many features," but rather a "lack of stable layering," which results in complexity concentrated in a few large files.

## P0: Issues that must be addressed first

### 1. The main entry point is too large, with business logic, event binding, polling, and form assembly all tightly coupled.

File:

- `frontend/src/js/main.js`

Problem:

- `main.js` is responsible for:
  - Token validation
  - Form collection
  - Task submission
  - Task polling
  - Recent tasks list
  - Developer settings
  - Browser credential popups
  - Global page event handling
- This makes even small changes likely to affect other processes.

Recommendation:

- At a minimum, split into 4 modules:
  - `job-submit.js`
  - `job-polling.js`
  - `recent-jobs.js`
  - `settings-dialog.js`
- `main.js` should only contain:
  - Page initialization
  - Module assembly
  - Top-level error handling

### 2. Global mutable state is too primitive and lacks clear boundaries.

Files:

- `frontend/src/js/state.js`
- `frontend/src/js/main.js`
- `frontend/src/js/ui.js`

Problem:

- `state` is a raw object, and multiple files directly modify it:
  - `state.currentJobId = ...`
  - `state.recentJobsItems = ...`
  - `state.timer = ...`
- There are no mutation boundaries or subscription mechanisms.
- It's currently working because the page is simple, but as the frontend gains more features, it will become increasingly difficult to track the source of the state.

Recommendation:

- It's not necessarily mandatory to use React/Vue.
- Implement a lightweight store:
  - `getState()`
  - `patchState(partial)`
  - `subscribe(key, fn)` or a simple `subscribe(fn)`
- At least separate these areas:
  - `jobState`
  - `uploadState`
  - `recentJobsState`
  - `developerState`

### 3. Excessive use of `innerHTML` concatenation, making rendering and event binding fragile.

Files:

- `frontend/src/js/ui.js`
- `frontend/src/js/templates.js`
- `frontend/src/js/main.js`

Problem:

- Large sections are directly rewritten:
  - `document.body.innerHTML = ...`
  - `list.innerHTML = ...`
- The recent tasks list uses:
  - `list.innerHTML = reset ? markup : \`\${list.innerHTML}\${markup}\``
- Issues with this approach:
  - Event binding is easily lost.
  - Local updates are difficult to control.
  - Performance and state consistency are generally poor.

Recommendation:

- No need to refactor into a component framework.
- First, convert frequently updated lists to DOM node rendering:
  - `document.createElement`
  - `replaceChildren`
  - `append`
- Prioritize:
  - Event stream list
  - Stage history
  - Recent tasks list

### 4. The frontend contains hardcoded developer passwords, which is a clear security issue.

File:

- `frontend/src/js/main.js`

Problem:

- Contains:
  - `const DEVELOPER_PASSWORD = "<deleted>";`
- This effectively exposes the password on the frontend, compromising security.

Recommendation:

- If it's just "hiding advanced configurations," change it to:
  - Local toggle
  - `runtime-config`
  - Desktop-side settings page entry point
- If authentication is truly required, it must be moved to the backend or the desktop host layer.

## P1: Issues that significantly impact maintenance efficiency

### 5. The job data processing layer is too thick, and the frontend handles excessive backend compatibility logic.

File:

- `frontend/src/js/job.js`

Problem:

- `normalizeJobPayload()` performs extensive "fallback compatibility":
  - Field fallbacks
  - Absolute URL completion
  - Compatibility for actions/artifacts from multiple sources
  - Merging of runtime/failure/legacy field styles
- This indicates that while the backend response contract is relatively stable, the frontend is still written with a "lenient compatibility" approach.

Recommendation:

- Frontend developers can request a more stable view contract from the backend.
- The goal of `normalizeJobPayload()` should be narrowed down to two types of operations:
  - Envelope unwrapping
  - Lightweight formatting
- Avoid letting it handle "interface compatibility."

### 6. Polling logic and details requests are too tightly coupled.

File:

- `frontend/src/js/main.js`

Problem:

- `fetchJob(jobId)` serially requests:
  - Job details
  - Job events
  - Artifacts manifest
- The polling frequency is fixed at `3000ms`.
- It doesn't adapt based on the status.

Recommendation:

- Split into:
  - `pollJobSnapshot`
  - `refreshEvents`
  - `refreshArtifactsManifest`
- Strategy:
  - High-frequency polling for details when the job is `queued/running`.
  - Low-frequency refresh for events/manifest.
  - Immediately stop polling when the job `succeeds/fails/is canceled`.

### 7. Configuration sources are scattered, with browser and desktop logic mixed together.

Files:

- `frontend/src/js/config.js`
- `frontend/src/js/desktop.js`
- `frontend/src/js/main.js`

Problem:

- There are currently three sources mixed together:
  - Runtime configuration
  - Browser configuration from `localStorage`
  - Desktop bridge configuration
- The code includes checks for `desktopMode` everywhere.

Current progress:

- A new file, `frontend/src/js/desktop-host.js`, has been added to unify the recognition of `retainPdfDesktop` and only keeps the `__TAURI_INTERNALS__` compatibility shim.
- `frontend/src/js/config.js` no longer directly detects old bridge names; desktop calls are unified through the host abstraction.

Future recommendations:

- You can continue to move desktop-specific processes like "initial startup/save configuration" from `desktop.js` to the host layer.
- The UI layer should only have read-only capabilities and not directly read host-specific differences.

### 8. Styles are concentrated in a single file, making component boundaries unclear.

File:

- `frontend/src/styles/components.css`

Problem:

- The file is approximately 1747 lines long.
- It mixes together styles for the dialog, topbar, hero, developer panel, status area, and event list.

Recommendation:

- At a minimum, split by area:
  - `layout.css`
  - `dialogs.css`
  - `job-status.css`
  - `developer-panel.css`
  - `recent-jobs.css`

## P2: UI/UX and engineering standards recommendations

### 9. `node_modules` should not be included in the repository.

File:

- `frontend/node_modules`

Problem:

- The entire dependency directory (approximately 16MB) is currently included in the repository.

Recommendation:

- Frontend developers should remove the directory and ensure that the `.gitignore` file is working correctly.
- Only keep:
  - `package.json`
  - `package-lock.json`

### 10. There is currently no frontend testing or linting.

File:

- `frontend/package.json`

Problem:

- Only includes:
  - `build:css`
  - `watch:css`
- Missing:
  - `lint`
  - `test`
  - `format`

Recommendation:

- Add the minimum set of tools:
  - ESLint
  - Prettier
  - 1-2 basic unit tests for pure functions, starting with the `normalize/summarize` series in `frontend/src/js/job.js`.

## Recommended Optimization Order

### Phase 1: Low-risk cleanup

- Remove the hardcoded developer password from the frontend.
- Remove the `node_modules` directory.
- Convert the recent tasks list, event stream, and stage history from `innerHTML` concatenation to DOM rendering.
- Split `main.js` into at least three modules: submission, polling, and recent tasks.

### Phase 2: Structural improvement

- Implement a lightweight store to manage the `state`.
- Separate configuration sources and isolate browser/desktop host differences.
- Reduce the "compatibility layer" responsibilities of `frontend/src/js/job.js`.

### Phase 3: Engineering enhancements

- Split the stylesheet files.
- Add linting, formatting, and basic testing.
- Then, decide whether to adopt a framework.

## Conclusion for Frontend Developers

The current frontend is not "slow" but has "poor structure."

The most important first steps are not to switch frameworks, but to:

1. Split `frontend/src/js/main.js`.
2. Manage the raw `state`.
3. Convert frequently updated areas from `innerHTML` to stable DOM rendering.
4. Remove pseudo-authentication and host-specific differences from the frontend.

By completing these steps, the cost of either continuing with native JavaScript or migrating to a framework like React/Vue will be significantly reduced.
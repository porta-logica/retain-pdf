> English translation of [docs/ops/planning/desktop-cordis-pilot/20261022-桌面壳主进程用Cordis试点.md](../../../../../../docs/ops/planning/desktop-cordis-pilot/20261022-桌面壳主进程用Cordis试点.md). The Chinese original is authoritative.

# Cordis Pilot Project for the Desktop Shell Main Process

**Status:** Pilot implemented (branch `refactor/desktop-cordis-pilot`), awaiting evaluation for promotion.

**Date:** 2026-10-22

**Scope:** Electron main process of `frontend/desktop`; excludes `frontend/web` and the backend.

## 1. Why Pilot This Approach

After users experience DeepSeek Harness, they want to know if the plugin framework [Cordis](https://github.com/cordiverse/cordis) can be used in our own code. Cordis only runs in JS/TS and cannot be used with the backend (Rust, Python). The assembly layer in the `frontend/web` is not the main problem. The desktop shell main process is the most suitable place to test this:

- `main.js` is 724 lines long, mostly a 260-line `startBundledBackend()` function.
- There are 9 module-level mutable states: `backendChild`, `aiServiceChild`, `backendStopping`, `frontendGatewayBaseUrl`, `suppressBackendCrashDialog`, `splashWindow`, `usingExternalBackend`, `isQuitting`, and `childShutdownState`.
- The startup sequence (splash screen -> backend -> gateway -> window) is managed by a chain of Promises and the order of function calls. Shutdown is handled in the `before-quit` section with custom code: determining which child processes to stop, in what order, and how to stop them on Windows and POSIX systems.

This is exactly what Cordis is designed to manage: declaring plugin dependencies (`inject`), ensuring that dependencies are available before starting, and registering side effects (`ctx.effect`) that are reversed when the plugin is unloaded.

## 2. Versions and Implementation

**Version:** `cordis@4.0.0-rc.12` (npm `latest`), along with its single runtime dependency `cosmokit@1.8.1`.

- The `cordis` package in version 3.x includes a complete set of tools (CLI, loader, logger) with a dependency chain of `@cordisjs/*`. The core is in `@cordisjs/core@3.18.1`. Both the upstream and dsh are on version 4.x, and version 3.x will not be updated further. Testing on 3.x is like testing a deprecated interface.
- The core package in version 4.x is self-contained: a 52 KB ESM file that only depends on `cosmokit` at runtime (with `@standard-schema/spec` only providing type definitions).
- Risk: The upstream README states, "API is not yet stable and may change without notice," and dsh itself uses a vendor copy.

**Implementation:** Place the files in `src/main/vendor/cordis/` without adding any npm dependencies.

- `scripts/check-packaging-dependencies.mjs` explicitly prohibits runtime dependencies for the desktop shell (`npmRebuild: false`). However, electron-builder needs to be able to pull dependencies from the workspace's `node_modules` folder during packaging and verification. Since vendor code placed in `src/main/**` is treated like other main process code and bundled into the asar archive without changes to the packaging rules, this approach is not feasible for local testing and verification.
- Only one change was made: the `from "cosmokit"` statement in `cordis.mjs` now points to the local `./cosmokit.mjs` file. The `vendor-cordis.test.mjs` file reverts this change and verifies the upstream SHA256 hash. Changes to other files will cause the tests to fail. The source, checksum, and upgrade steps are documented in `vendor/cordis/README.md`.
- Size: The two files together are 64 KB (installing with npm would result in approximately 200 KB for `node_modules/cordis` + `cosmokit`).
- The main process uses CommonJS, and Electron 44 includes Node 24 support for `require()`ing an ESM module, which has been tested and works. Only a single entry point is used in `src/main/cordis.js`.

## 3. Plugins

| Plugin | File | Dependencies (inject) | Provides | Removed on Exit |
|---|---|---|---|---|
| ipc | `plugins/ipc.js` | — | — | `desktop:invoke`, `desktop:renderer-issue` (two IPC events) |
| splash | `plugins/splash.js` | — | `splash` { `update`, `close`, `getWindow` } | Closes the splash screen |
| backend | `plugins/backend.js` | `splash` | `backend` { `apiPort`, `external` } | Stops `rust_api` and `retainpdf-ai` (as defined in the original `before-quit` logic) |
| gateway | `plugins/gateway.js` | `backend`, `splash` | `gateway` { `baseUrl` } | Stops the gateway (without waiting, to avoid long-lived connections blocking the exit) |
| windows | `plugins/windows.js` | `gateway` | — | Hides all windows; removes the `activate` listener |

- The startup sequence is entirely defined by the dependencies: the gateway waits for the backend to be ready, and the windows component waits for the gateway to be ready (either the gateway is successfully started or the process returns an error with an empty `baseUrl`).
- On exit: only "abort the exit signal -> `root.fiber.dispose()` -> `app.quit()`" remains in `before-quit`. Cordis unregisters plugins in reverse dependency order: windows -> gateway -> backend -> splash screen, which matches the original custom shutdown sequence (hiding windows first, then stopping child processes).
- The original `src/main/*.js` modules (port allocation, cleanup, Python runtime, gateway, window factory, etc.) remain unchanged; the plugins simply connect them.
- `main.js` is reduced from 724 lines to 255 lines. The number of module-level mutable states is reduced from 9 to 4 (`isQuitting`, `shutdownState`, `appContext`, `startupFailureReported`), and child processes, gateway addresses, and the splash screen window become local states or services for the plugins.

## 4. Observed Cordis Behavior (to be included in future usage documentation)

1. **`dispose` waits for running `apply` functions.** When a plugin's `apply` function is asynchronous, its unloading waits for the function to complete before the effect cleanup is executed. The backend plugin waits up to 90 seconds for readiness. If the exit occurs during startup, it must wait for this period. Therefore, each backend plugin's wait is raced against an independent exit signal (`AbortController`, the first action in `before-quit`). Testing "exiting during startup" will hang indefinitely without this signal.
2. **Errors thrown in `apply` are not displayed by default.** The plugin state becomes FAILED, but there is no output (the 4.x logger does not connect to the console by default). Therefore, each plugin catches errors and reports them to `reportStartupFailure` (as before, displaying "RetainPDF startup failed" and exiting).
3. **Services must be `ctx.provided` before they can be read.** The dependent plugin must wait for the provider's `apply` function to complete (state ACTIVE) before starting. When the provider disappears and reappears, the dependent plugin is recreated. Currently, the backend starts only once and does not trigger this recreation. When implementing "automatic backend restart after a crash," it's crucial to ensure that the windows component is not recreated along with the backend.

## 5. Behavior Comparison

The following behavior is preserved: the progress and text on the splash screen, port recycling and reallocation, the retry limit of 3 for connection attempts, the crash dialog (not displayed during restart attempts), using an external backend for development, AI supervision by the shell (not automatically pulling dependencies), the gateway failing to start causing a return to `file://`, and the Windows `taskkill` command or the POSIX `SIGTERM` signal.

Minor differences:

- Exiting during startup: Previously, child processes were immediately killed, but the startup Promise would fail due to not being able to allocate a port, potentially displaying an additional "startup failed" message. Now, the startup is simply abandoned without displaying a message.
- A crash dialog is displayed if the backend crashes before the gateway is ready (previously, the crash dialog was only displayed after the gateway was ready).
- Without any child processes, `before-quit` will briefly pause before exiting (an additional microtask).

## 6. Verification

- `frontend/desktop`: `npm test` passes all 54 tests (47 original tests + 5 new plugin tests + 2 vendor tests), including linting.
- On a real device: Electron 44.4.3 in development mode, using a shell that doesn't include production code (in the `tmp/` directory) to isolate the `userData` directory. Only the "recycle unused ports" setting is changed, and a fake `rust_api` that only responds to `/health` is used. The main code and the pilot are run once each, and the log sequence is consistent: port reallocation -> start backend -> ready -> gateway 40002 -> main window load -> automatic exit -> SIGTERM -> backend exit.

## 7. Promotion and Rollback

**Decision Criteria:** When adding new features to the desktop shell (e.g., automatic updates, backend crash restart), can they be added by "adding a plugin and declaring a dependency," or is it necessary to return to the approach of ordering tasks in `main.js` and adding global variables?

**Recommendation:** Initially, keep the change limited to the desktop shell main process and do not promote it to `frontend/web`. The problem in the web frontend is code duplication in shared components and manually written request functions, which Cordis cannot solve. There is also an extra layer of abstraction required between React and Cordis. After Cordis 4 is officially released and the changes to the desktop shell have been observed for a while, a decision can be made.

**Rollback:** This change only affects `main.js`, `src/main/plugins/`, `src/main/cordis.js`, `src/main/vendor/`, and two test files. The original modules have not been modified. Rolling back involves reverting the commits in this branch without affecting data or packaging configuration.
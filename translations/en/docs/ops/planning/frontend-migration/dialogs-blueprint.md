> English translation of [docs/ops/planning/frontend-migration/dialogs-blueprint.md](../../../../../../docs/ops/planning/frontend-migration/dialogs-blueprint.md). The Chinese original is authoritative.

# Phase 3 Blueprint for Dialog Components (StatusDetail / Credentials / Glossaries / ReaderDialog / AppUpdate / developer / artifact-downloads)

> This blueprint should be used in conjunction with the overall plan located at `~/.claude/plans/wondrous-baking-donut.md`, `docs/ops/planning/frontend-migration/recent-jobs-blueprint.md`, and `docs/ops/planning/frontend-migration/legacy-audit.md`. It does not duplicate the scope of the "recent-jobs" blueprint.

## 0. Global Considerations (Shared Across Domains, Mandatory Reading Before Implementation)

1.  The `dom-contract` constants (STATUS_DETAIL_DIALOG/CREDENTIAL_DOM_IDS/GLOSSARY_DOM_IDS/READER_DIALOG_IDS/APP_UPDATE_IDS) must be preserved as-is and used directly as JSX IDs. This serves as the visual baseline for precise click targeting and for assertions in access control. **Do not rename or modify the CSS Modules.**
2.  The native `<dialog>` semantic (showModal()/close()) **must be retained**. `app-shell/view.js:bindDialogBackdropClose` currently uses `getElementById` for fixed IDs. If the dialog is only mounted when "opened," this will permanently fail. **Solution:** Mount all five dialog components permanently (present from the entry point). Use `useEffect` to trigger `showModal`/`close` based on the `open` state, include a built-in `backdrop-close` onClick handler, and avoid relying on the existing `bindDialogBackdropClose`.
3.  State management across subtrees: Introduce a new `src/pages/home/state/dialog-store.js` with a generic factory `createDialogStore()` (open(payload)/close()/subscribe/getState). Each dialog should have its own instance, following the pattern of `reader-store.js`.
4.  `AppSettingsDialog` is a shell for three tabs (API settings / glossaries / updates). It contains buttons that open the `CredentialsDialog`, `GlossariesDialog`, and `AppUpdateDialog`. Recommendation: Integrate this into the `CredentialsDialog` and rename it `SettingsHubDialog.jsx`.
5.  **Risk with `artifact-downloads`:** The document-level delegated click event + `setLinkBusy` directly modifies the DOM. The buttons are distributed between `ResultActions.jsx` in the "recent-jobs" blueprint and the `StatusDetailDialog` in this blueprint. If the parent component re-renders due to store changes, the "downloading..." text will be overwritten. **Recommended Solution 2:** Create a new `artifact-download-busy-store.js`, and have each button subscribe to its own action ID (see §7.5).
6.  `APP_EVENTS`: `openBrowserCredentials` (for Credentials), `refreshGlossaries` (for Glossaries), and `openReaderRequested` (for ReaderDialog, dispatched from the existing library-search React component). All are consumed by `useAppEvent(name, handler)`, and the event names must not be changed.

## 1. StatusDetailDialog (1,511 lines / 18 files)

-   **Data Source Independence:** The data source is independent of the `statusCardStore` in the "recent-jobs" blueprint and should not be merged. `status-detail` fetches its own data (`events/diagnostics/resumePlan`), and `StatusCard` does not require these fields. Both components share the same `renderJob` callback injection point.
-   Opening Trigger: The `#status-detail-btn` onClick in `ResultActions.jsx` directly calls `openStatusDetailDialog("overview")` (not an event, but a direct function call).
-   **Key Decisions:** The following files should be **preserved**: `controller.js/overview-coordinator/translation-tab-coordinator/translation-data-port/resume-actions/formatters` (pure formatting), and `status-detail/{snapshot,utils,history,events}` (pure functions). The following files are **obsolete**: `translation-renderer.js/navigation-view-port.js/dialog-view-port.js/translation-view-port.js/resume-view-port.js/view.js`. The `components/dialogs/status-detail-dialog*.js` files (6 files) are also obsolete (only the `STATUS_DETAIL_DIALOG` constant is preserved).
-   **Significant Changes in Markup → JSX:** The HTML string concatenation in `history.js/events.js/translation-renderer.js` will be refactored into structured JSX. Each section should undergo visual baseline testing to ensure accuracy. Avoid a wholesale replacement.
-   New Store: `status-detail-store.js` (for the overview section + translation section) + `status-detail-dialog-store.js` (for `open`/`activeTab`).
-   Components: `StatusDetailDialog.jsx` (renders all 4 tabs persistently using the `hidden` attribute, not unmounted), `StageHistoryList/EventsList` (newly written structured JSX), the `TranslationDebugTab` family, and `useRerunAction`.
-   Acceptance Criteria: `status-dialog-failed` and `status-dialog-translation` visual baselines (cutover threshold).

## 2. CredentialsDialog (1,673 lines / 22 files, Largest Single Feature)

-   The singleton `default-state-port.js` **must be reused as-is** (do not recreate it). Its `mirrorToDom` side effect synchronizes four hidden inputs (ocr\_provider/mineru\_token/paddle\_token/api\_key), which are read by the 3a upload form. **Highest Risk:** If each domain creates its own hidden input, this will result in a silent failure: "the token entered in settings cannot be read during upload."
-   Decisions: The following files should be **preserved**: `state.js/default-state-port.js/hidden-input-dom-port.js/selectors-port.js/validation.js/deepseek-flow.js/ocr-readiness-flow.js/persistence.js/dialog-values.js`. The following files are **obsolete**: `browser-view-port.js/deepseek-view-port.js/view.js/dialog-sync.js/dialog-elements-port.js/setup-mode-port.js`.
-   The `updateCredentialGate` function (locks the upload button) should be **transferred entirely to 3a**. This domain should only expose a read-only subscription.
-   `developer-auth-dialog.js` is **identified as dead code (orphaned component)**: It has no opening/validation logic connections to any other part of the codebase, except for its own registration and the `APP_DIALOG_BACKDROP_IDS` list reference. **Recommendation: Before deleting in Phase 4, confirm with the user/product team.** This may be a reserved feature.
-   Recommendation: Implement `SettingsHubDialog.jsx` (from §0.4) and the `dialog-store` factory (from §0.3) as part of this task, for reuse by other domains.

## 3. GlossariesDialog (533 lines)

-   The business functions in `controller.js` (reload/select/save/delete/export/applyImport) should be preserved, and the state should be migrated from mutable objects to the `glossaries-store.js`.
-   The entries table should be refactored from imperative DOM row operations to a structured array + `map`. The original semantics of `target` being left blank when `level==="preserve"` and `source` being populated must be preserved.
-   `refreshWorkflowGlossaries({force, selectedId})` is a callback dependency on the 3a workflow domain (inverse call). The composition assembly must wait for the workflow domain to be ready; the default parameters should remain optional for no-op fallback.

## 4. ReaderDialog: iFrame Host (919 lines, High Risk)

-   The `postMessage` contract **must be meticulously verified byte by byte**: `type` should be `"retainpdf-reader-progress"`, fields should be `{type,percent,text,stage}`, and when `stage==="ready"` and `percent>=100`, the host should hide the iFrame after 180ms. The source validation `isTrustedWindowMessage(event, frameWindow)` should not be modified. This has already been verified against the sender in `src/pages/reader/entry.jsx` in Phase 2b.
-   The `reader-embedded` body class is already handled by the reader side in Phase 2b. The host side does not need to take any action, except to continue using a real `<iframe>`.
-   **The assessment of dead code for the download button must be confirmed at runtime**: The host-side download buttons corresponding to `READER_DIALOG_BUTTON_IDS` do not exist in the current template (they have been completely replaced by `ReaderDownloadMenu.jsx` in Phase 2b). The `handleSourceDownload` functions (and three others) in `controller.js` are likely dead code. **Recommendation: Implement an agent to run a mock scenario that actually opens the `reader-dialog` and verify the existence of the download buttons before deciding whether to prune the code.**
-   **iFrame `src` switching must be handled using ref-based imperative commands** (setAttribute/removeAttribute) and not through JSX declarative `src` attributes (due to React diff boundary risks).
-   Recommendation: Create a separate agent that closely follows the `CredentialsDialog` and `StatusDetailDialog` implementations, and do not parallelize it with other domains (to avoid conflicts in the test window).

## 5. AppUpdateBanner (491 lines)

-   Completely self-contained, with 24-hour TTL caching in `localStorage` and automatic background checks.
-   The DOM elements are located in two different hosts (the button is in the "update" tab of the `SettingsHubDialog`, and the details dialog is in `app-shell-header.js`). **Recommendation: Refactor to a single `AppUpdateBanner.jsx` and place it in the "update" tab of the `SettingsHubDialog`, ensuring that the 3a team confirms that the `update-dialog` template is no longer present in `AppShellHeader` (otherwise, there will be duplicate IDs, violating the access control policy).**

## 6. Developer Panel (133 lines, Almost Impossible to Implement Independently)

-   **Strong dependency on the 3a workflow domain**: Form fields (model/workflow/concurrency parameters) are read from and written to `workflowPorts`. The developer domain only provides a hidden feature (keyboard sequence "bbpp") + tab switching + opening a dialog.
-   The hidden feature logic (excluding form element targets + 4-character sliding window match) must be migrated as a `useDeveloperEasterEgg()` hook. Pay attention to idempotency/cleanup of effects in StrictMode (a single global document `keydown` listener).
-   **Recommendation: Do not implement this as a standalone feature. Integrate it into the workflow component or as a post-completion task for the workflow.**

## 7. artifact-downloads (264 lines)

-   No independent visual components. This is a behavioral hook that is mounted at the root of the composition: `useArtifactDownloadsBinding()`.
-   Seven fixed IDs (`#download-btn/#markdown-bundle-btn/#status-markdown-bundle-btn/#source-pdf-btn/#pdf-btn/#markdown-btn/#markdown-raw-btn`) are distributed between `ResultActions.jsx` in the "recent-jobs" blueprint and the `StatusDetailDialog` in this blueprint.
-   **Solution 2 (Recommended):** Refactor `setLinkBusy` to use `artifact-download-busy-store.js`, and have each button subscribe to its own action ID. This requires coordination with the team responsible for the "recent-jobs" blueprint. If they are unwilling to make changes, revert to Solution 1 (the buttons in `ResultActions` are wrapped in `React.memo`, and the props only contain `enabled` and `url`, not frequently changing fields).

## 8. Dependency Matrix and Agent Splitting Recommendations

| Domain                 | Dependencies (Read)              | Dependencies (Write/Coupling)                                  |
| ---------------------- | --------------------------------- | ---------------------------------------------------------------- |
| StatusDetailDialog     | `job-runtime` (engine state)     | `ResultActions` (calls `openStatusDetailDialog`)                 |
| CredentialsDialog      | None                              | 3a HeroUpload (reads hidden inputs) + Settings (button triggers) |
| GlossariesDialog       | None                              | 3a workflow (callback `refreshWorkflowGlossaries`); developer (dropdown) |
| ReaderDialog           | Phase 2b (`postMessage` contract) | "recent-jobs" (card "compare reading" button); library-search (event) |
| AppUpdateBanner        | None                              | 3a (`AppShellHeader` needs to remove old template)             |
| developer              | Strongly dependent on 3a workflow | None                                                             |
| artifact-downloads     | None                              | "recent-jobs" and StatusDetailDialog (download buttons need correct IDs + Solution 2 subscriptions) |

**Recommended 4 Implementation Agents:**

1.  `CredentialsDialog` (+ `SettingsHubDialog` shell + `dialog-store` base). This is the largest and most self-contained feature, and should be prioritized.
2.  `GlossariesDialog` + `AppUpdateBanner` (combined due to small size and shared `SettingsHubDialog` host).
3.  `StatusDetailDialog` (+ fallback to Solution 1 for `artifact-downloads`, depending on whether the "recent-jobs" team accepts Solution 2).
4.  `ReaderDialog` (separate agent due to small size but high risk, immediately following agents 1/3, not parallelized with other domains).
The developer panel should be integrated into the workflow component and not implemented as a standalone feature.

**Key Prerequisites:** All four domains in this blueprint have strong dependencies on 3a (app-shell/upload/workflow) (shared hidden inputs, trigger points for settings, position of the `AppShellHeader` template, `refreshWorkflowGlossaries` callback). **Implementation cannot begin until 3a is fully implemented.** Otherwise, interface mismatches will require rework.

## Key Files
- `src/js/components/dialogs/status-detail-dialog-dom-contract.js`
- `src/js/features/status-detail/controller.js`
- `src/js/features/credentials/default-state-port.js`
- `src/js/features/reader-dialog/controller.js`
- `src/pages/reader/entry.jsx` (baseline for `postMessage` sender verification)
- `src/pages/reader/state/drawer-store.js` (reference for `dialog-store` pattern)
- `src/shared/react/use-store.js`
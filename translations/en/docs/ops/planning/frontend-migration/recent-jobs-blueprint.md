> English translation of [docs/ops/planning/frontend-migration/recent-jobs-blueprint.md](../../../../../../docs/ops/planning/frontend-migration/recent-jobs-blueprint.md). The Chinese original is authoritative.

```text
# recent-jobs + job-runtime Subdomain: React Migration Blueprint (Phase 3 Core)

> Phase 3 implements direct input for the agent. This document outlines source-level findings and is intended to be used in conjunction with the overall plan.
> Use `~/.claude/plans/wondrous-baking-donut.md`.

## 0. Current Data Flow (Required Reading Before Implementation)

Three chains, two timers, three stores:

- **Chain A (Current task polling 1s):** `jobRuntimeFeature.startPolling` → `setInterval(1000ms)` → `fetchJob/fetchJobPayload` → writes `currentJobStore` in `render-context` → `ui/presentation.js` renders `job` → `job-status-card.renderSnapshot`; also triggers `notifyLibraryJobUpdated(document CustomEvent)` + `requestLibraryRefresh(throttled every 4s)` + `secondaryResourceScheduler(events/manifest/stageActions - throttles three resources)`.  The `secondaryResourceScheduler` writes to `secondaryResourceStore` and then triggers `renderJobSecondaryPatch`.
- **Chain B (Library List):** `refreshScheduler.initialize` → `loader.load` → `pagination` aggregation → `commit` → `recentJobsStatePort.batch` → `store-renderer` → `viewPort.renderList` → `view.js` → `<recent-job-card>` grid.
- **Chain C (Active card patch 2.5s):** Fetches up to 6 non-current active jobs using `active-refresh` → `runtimePatches.update` → `statePort.replaceItem(card-level patch)` → subsequently performs a full, silent re-fetch.
- **Event Bridge (bindings.js):** Three `document CustomEvent` events from `library*` → command bus → `command-handlers` (cache invalidation + patches + graded refresh every 300/600/1200ms); `openTranslationWorkflow` suspends refresh / `close` resumes it.

**Key Facts:**

- `recentJobsStatePort`, `currentJobStore`, and `secondaryResourceStore` are the only true sources of truth (store-driven rendering: `true`)—**the polling/patching/throttling engine remains unchanged**. React only replaces the `viewPort` and custom elements.
- The entire `status card VM` resides in `src/js/job-status/` (pure logic, restricted access).
- `card-presenter.js` and `image-loader.js` are facade components within `features/recent-jobs/` (re-exported from `components/recent-jobs/`). **Import these facades directly.**
- Each time `store.getSnapshot()` is called, it creates a new, deep clone. This means that after a notification, all item references change. **Card subscriptions cannot rely on reference equality** (see §3).
- The DOM contracts for the "smoke" test must be mirrored: `.recent-job-item[data-job-id]`, `#job-status-card`, `#status-ring-label/-value`, `#status-progress-ring`, `#job-progress-text`, `.status-stage-step[data-stage-key][aria-selected]`, `#status-section.hidden`, `#recent-jobs-list`, `#recent-jobs-empty`.
- `recoverActiveJob(actions.js:84)` has no production callers and should remain disconnected.

## 1. File-by-File Decision Matrix

### `features/recent-jobs/` (45 files)
- **Keep as is (Engine):** `state`, `pagination`, `runtime-item`, `runtime-patches`, `runtime-value-helpers`, `loader`, `commit`, `runtime`, `controller`, `actions`, `active-refresh`, `refresh-scheduler`, `refresh-environment`, `commands`, `command-handlers`, `bindings`, `library-books-resource`, `library-refresh-port`, `navigation-port`, `job-runtime-port`, `reader-port`, `active-job-recovery`, `created-job-hydration`, `summary-view-model`, `loading-state-contract`, `image-refresh`, `event-target`—`composition.js` directly imports and mounts these.
- **Keep (Facade):** `card-presenter.js`, `image-loader.js`.
- **Keep but disable:** `store-renderer.js` (harmless within the React `viewPort` and will be removed in Phase 4).
- **Keep:** `workflow-open-port.js` (composition injects `isWorkflowOpen` to read the workflow store).
- **Remove (cutover):** `view.js`, `view-port.js`, `host.js`, `host-actions.js`, `render-target.js`, `view-state-target.js`, `view-state.js`, `list-rendering.js`, `list-events.js`, `image-hydration.js`, `card-markup.js`, `card-template.js`, `formatting.js`, `dom-contract.js`. ⚠️  The default parameters `viewPort = createRecentJobsViewPort()` in `controller/runtime/loader/commit/bindings` (5 locations) must be changed to be required (these are already injected in tests and have zero impact).

### `features/job-runtime/` (17 files)
**Keep all.** The only thing that changes is the callback implementation for the `mountJobRuntimeFeature` payload (the `renderJob/renderJobSecondaryPatch/setText/setWorkflowSections...` are provided by composition and implemented in React). `runtime-reset` consumes the injected callback that was migrated in the app-shell subdomain.

### `components/status/` (17 files) + `job-status/` (VM)
The entire `job-status/` directory is a pure VM and should be kept. React directly imports it. Decisions for `components/status/`:
- `job-status-card.js`, `-template.js`, `-connected-.js`, `-rendering.js`, `-progress-renderer.js`, `-selection.js`, `-stage-flow.js`, `-substages.js`, `-retry.js`, `-snapshot.js`, `-presets.js`, `-visuals.js`, `-dom-contract.js`, `task-toolbar.js` → **remove**. These will be replaced by the `StatusCard.jsx` family. Among these:
  - The `buildProgressRenderModel` function (lines 45-164) from `rendering.js` will be **copied** to `src/pages/home/features/status/progress-model.js` (cannot be imported from the restricted area).
  - `-progress-animation.js` → copy the `useStagedProgressAnimation` hook (the core is imported from `job-status/status-card-progress-view-model.js`; `timers/displayedProgressByStage` uses `useRef`).
  - `-animation.js` (line 194 of lottie) → copy the imperative "island" hook `useLottieStageAnimation` (the `desiredKey` race condition protection + the overall `speedForProgressDelta` curve are copied; `resolveLottieVendorUrl` is a valid import).
  - The `STAGE_ANIMATIONS` table from `-presets.js` will be copied into the hook.
  - The `resolveVisualStageKeyForSnapshot` function (line 8) from `-visuals.js` will be copied.
  - The hidden areas `#job-id/#job-status/#job-stage-detail/#query-job-duration/#job-finished-at` and legacy links will **continue to render** (the `job-summary` text and the parallel "smoke" test depend on them).

### `components/recent-jobs/` (3 files)
`recent-job-card.js` is removed and replaced with `RecentJobCard.jsx`. The `presenter` and `image-loader` are **kept** (via facade). The module-level object URL cache must be shared and cannot be rebuilt within React.

### `ui/` Status Presentation Chain
`presentation.js`, `status-surfaces-presenter.js`, `job-status-card-renderer.js`, `status-card-view-port.js`, `job-status-summary-presenter.js`, `elapsed-presenter.js`, `presentation-view.js`, `status-ring-fallback-presenter.js` → These are removed during the cutover. The pure logic already resides in `job-status/` and `job/`. ⚠️ Do not import `ui/status-surfaces-presenter.js` from `pages` (do not drag it into the old DOM write chain).

## 2. React Component Table (src/pages/home/)

### `features/library/`
- **`RecentJobsLibrary.jsx`:** Uses `useStoreSnapshot(recentJobsStore)` for a full snapshot + `useStoreSnapshot(libraryViewStore)`; `loadMore` calls `runtime.loadRecentJobs({reset: false})`; `summary` uses `buildRecentJobsSummaryViewModel`.
- **`RecentJobCard.jsx`:** `memo(Card, areCardPropsEqual)`, `props = item + onSelect/onDelete/onReader` (stable references); the confirmation popover for deletion is elevated to a Library-level `confirmingDeleteJobId` `useState`.
- **`useRecentJobCover.js`:** Loads the first recent job image and provides `recentJobRawImageUrls` (facade); copies `imageCacheVersionOf` (from `recent-job-card.js:12-29); uses a token for race condition protection; **do not revoke on unmount**.
- **`useLibraryAutoLoad.js`:** Uses a scroll passive listener and rAF; rewrites the 260px/0.35 threshold geometry (~10 lines).
- **`library-view-store.js` (new):** `{mode: loading|list|empty|error, message, hasMore, loadMoreLoading}`; copies the text from `RECENT_JOBS_VIEW_TEXT` for the main view variants.
- **`react-view-port.js` (new):** Implements the 10 methods from the old `viewPort`; writes to `libraryViewStore`; `renderList` ignores items (React directly reads `recentJobsStore`); `replaceCard` is always `true`; `bindEvents` captures handlers to `handlersRef`; `hasView` is always `true`.
- The `recent-jobs-dialog` element form is disabled in the main view and will be removed.

### `features/status/`
- **`StatusCard.jsx` (id="job-status-card", renders into `#status-section`):** Uses `useStoreSnapshot(statusCardStore)` for a full snapshot; clicking cancels the current job using `services.jobRuntime.cancelCurrentJob()`.
- **`StageFlow.jsx`, `SubstageFlow.jsx`, `ProgressBlock.jsx`, `ResultActions.jsx`, `StageRetry.jsx`:** All driven by the pure VM in `job-status/`; `StageRetry` dispatches `APP_EVENTS.retryStage`.
- **`useElapsedTicker.js`:** 1s tick + `buildElapsedViewModel(job/elapsed-view-model.js)`; the final state is stopped; `elapsed` is not written to the store (to avoid constant snapshots).
- **`useStageSelection.js`:** `selectedStageKey/manual useState`; resets the job and clears the selected stages when switching (semantics from `selection.js:45-64`).
- **`status-card-store.js` (new) + `statusCardPresenter` (~80 lines):** `renderMain = buildRuntimeStatusCardViewModel + buildJobStatusSummaryViewModel` → `setSnapshot`; `renderPatch` unifies the three sources as "re-calculate VM and write to store" (semantic convergence point; S9 will verify); `finishedAtFallback` uses `currentJobStore`.

## 3. Subscription Design (1s polling avoids re-rendering the entire grid)

1. Grid: Single-point subscription for the Library component using a full snapshot (re-rendering the grid function itself is cheap).
2. **Card memo + signature comparison:** Generates a primitive string `cardSignatureOf(item)` (the `imageCacheVersionOf` field set ∪ `title/display_name/page_count/cover_url/thumbnail_url/stage_detail/runtime_status.detail`); only re-renders if the active card's signature changes. **Do not use per-card store subscriptions** (zero benefit).
3. Stable callbacks: `onSelect` and other callbacks directly reference the singletons from `composition` and do not use inline arrow functions.
4. Selectors must be defined at the module top level (the `use-store`'s `getSnapshot` and `useCallback` dependencies on it).
5. `StatusCard` uses a full snapshot; `elapsed` is driven locally by the ticker.

Store frequencies: `recentJobsStore` ~1-3 times/s, `currentJobStore` 1 time/s, `secondaryResourceStore` 3-5s, `statusCardStore` 1 time/s, `libraryViewStore` infrequent.

## 4. Lifecycle (bootstrap → composition)

**All timers remain outside of React** (already living in the preserved engine); the `composition` module is a singleton, `entry.jsx` creates it before rendering, and it is decoupled from `StrictMode`.

The `createHomeComposition()` function should:
- Instantiate `statusCardStore` and `statusCardPresenter`.
- Mount `mountJobRuntimeFeature` with the existing `state`, API ports, `renderJob → presenter.renderMain`, `renderJobSecondaryPatch → presenter.renderPatch`, `setText/setWorkflowSections/…` provided by the pre-migrated app-shell/upload/workflow/status-detail React features, `shellViewPort`, `libraryEventPort`, and `resetStatePort`.
- Create `createRecentJobsReactViewPort` and mount `mountRecentJobsFeature` (pass the existing `fetch*` functions, connect `startPolling/currentJobId` to `jobRuntimeFeature`, and map `readerPort/stageAdapterPort` to the corresponding files for bootstrap implementation), and pass `statePort`.
- Listen for DOM events: `openReaderRequested` (maps to `payloads.js:55-68)` and `retryStage` triggers `jobRuntimeFeature.retryStage`.
- Startup route: `URL ?job_id=` starts polling (maps to `startup-route.js:49-59`).

About 20 "bootstrap" files will be removed (e.g., `startup-route*`, `job-*-port`, half of `mount-job-features`, `main-shell-event-bindings` (two lines), etc.).

Order of operations: `composition` is mounted first (initial load is synchronous) → React renders; `useSyncExternalStore` fetches the current value on its first read.

## 5. Event Contracts

- The three `document CustomEvent` events from `library*`, the command bus, `open/close-translation-workflow`, and `status-area-visibility-changed`: **all remain unchanged**. React components do not directly consume these (they all go through the store); `bindings.js` in `composition` continues to run.
- **Pre-requisite contract:** The workflow React features must continue to dispatch `open/close` events; otherwise, the library refresh will permanently hang (risk 5).
- `StageRetry` continues to dispatch `retryStage`; the event name contracts have been scanned in `.jsx` files.
- This phase will be finalized with `src/shared/react/use-app-event.js` (for consumption by `status-detail/workflow`) and unit tests.

## 6. Test Mapping

- **Kept as is (Baseline):** The `state/pagination/commit/loader/refresh-scheduler/active-refresh/actions/runtime-patches/commands/command-handlers` sections of `recent-jobs.test.mjs`; the `controller/polling/secondary/render-context` sections of `job-runtime.test.mjs`; the VM sections imported from `job-status/` in `status-card.test.mjs` (approximately 70%); and the `library-*` and `use-store-hook` tests.
- **Removed with the view:** The `view/list-rendering/list-events/host/render-target/view-state/store-renderer` sections of `recent-jobs.test.mjs`; the shell sections of `status-card.test.mjs` (the `buildProgressRenderModel` use case will be **migrated** to the new `pages` files, assertions remain unchanged); and the sections of `job-runtime.test.mjs` that depend on `ui/`.
- **New tests (Top 10):** ① Grid rendering + smoke test; ② Card interactions (select/delete popover/reader/keyboard); ③ **Card rendering isolation** (replaceItem for a single card, ensure that the other 23 cards render with no change in count - regression anchor for memo); ④ `viewPort` × store state machine; ⑤ `StatusCard` contracts (stage flow/substage/retry/result actions/data-status/ring ids); ⑥ stage selection semantics; ⑦ staged animation (fake timer 120ms); ⑧ `statusCardPresenter` three sources; ⑨ composition integration (initial page load, job-updated patch, workflow suspension); ⑩ `useRecentJobCover` (cache/race condition/no revocation).

## 7. Implementation Order (Every step must pass `npm test` with all tests passing; the first 12 baselines must remain unchanged before the cutover)

S1: Create a basic `store`, `viewPort`, and `composition` framework.
S2: Implement `RecentJobCard` and the `cover` hook.
S3: Implement the `Library` and `autoload` functionality, including search.
S4: Implement `statusCardStore` and the `presenter`, connecting it to `jobRuntime`.
S5: Implement the static structure of the `StatusCard`.
S6: Implement the animation components (lottie + staged).
S7: Implement the interaction flow (selection/elapsed/cancel/retry).
S8: Implement the entire event bridge.
S9: Perform dual-track testing (watch:js + real backend + mock in parallel).
S10: Cutover (change the entry point, remove dead files + the 5 default parameters, remove test sections, 4 baselines + full smoke test).

## 8. Risks and Mitigations
```

1. **Animation Sequencing (Highest Priority):** `displayedProgressByStage` must use `useRef`.  New snapshots are determined by `shouldAnimateRenderPageProgress`, triggering either a continuation or a jump.  A job reset is required.  Misusing `useState` will cause re-renders on every tick and retain old values in closures.
2. **Lottie Race Conditions:** The `desiredKey` undergoes triple checks and is preserved as is. The `status-section` uses CSS `hidden` instead of unmounting (to maintain the animation instance's lifecycle).
3. **ObjectURL:** Module-level caching should never be revoked. React should **not** revoke `ObjectURL`s.  `invalidate` only triggers `invalidateRecentJobImages`.
4. **Refresh Throttling:** The `lastRefreshAt` timestamp is intentionally written at a specific time to prevent reflows.  The test section persists to act as an anchor.
5. **Workflow Suspension Deadlock:** `isWorkflowOpen` is injected by the composition and reads from the workflow store.  Integration tests should cover the open -> close -> 300ms refresh sequence.
6. **First Frame Placeholder:** The `presenter` must write to the store within the `startPolling` synchronization chain (otherwise, there will be a blank screen and a baseline capture of the `status-dialog`).
7. **DOM Contract:** Includes CSS variables like `--status-ring-percent` and `--status-substage-count`, as well as `aria-selected` and `data-stage-key`.  `dom-ids` are constants, and contract tests assert each ID individually.
8. **Deep Clone of the Floor:** The current solution incurs equivalent costs.  `items.find` should not be used within per-card selectors.
9. **Default Parameter Breakage:** `cutover` and `commit` changes require five mandatory parameters.
10. **Render Patch Convergence:** React's full-card diff is theoretically equivalent.  S9 uses mock data with `parallel` and a failing task path for comparison.

## Key Files
- `features/recent-jobs/controller.js` (Viewport injection point)
- `features/job-runtime/controller.js` (Polling engine payload contract)
- `job-status/status-card-runtime-source.js` (Unique VM source for status cards)
- `components/status/job-status-card.js` (`StatusCard.jsx` behavioral mirror baseline)
- `src/shared/react/use-store.js` (Subscription base)
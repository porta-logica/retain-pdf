> English translation of [docs/ops/planning/frontend-migration/risk-report.md](../../../../../../docs/ops/planning/frontend-migration/risk-report.md). The Chinese original is authoritative.

**React Big Rewrite: Risk Estimate & Migration Strategy**

> Workspace: `retain-pdf-monorepo` | Date: 2026-08-20 | Scope: `frontend/web` (MPA) → `frontend/web-react` (SPA)
> Baseline: `frontend/web` 721 tests green (see §1), `frontend/web-react` isolated prototype, `packages/{ui,api,reader}` shared.

---

## 0. Executive Summary — Recommendation

**Do NOT do a "Big Bang" release. Instead, use an Incremental Strangler-Fig approach, introducing changes gradually behind a feature flag.**

| Question | Answer |
|---|---|
| **Safest path to fully React** | **Incremental + Strangler Fig**: Maintain `frontend/web` as the production MPA (Multi-Page Application) while building `frontend/web-react` as a single Vite SPA (Single-Page Application) using `vite.config.ts`. Progressively "strangle" routes from `/` to `/jobs/$jobId` to `/reader/$jobId` using the TanStack Router. Each new feature is deployed behind a flag (`USE_SPA=1`) and an nginx fallback (`try_files $uri /index.html`), ensuring dual CI builds with both versions passing tests. |
| **Timeline** | **7–10 weeks** (with 1 developer) / **5–7 weeks** (with 2 developers working in parallel on independent features). See §5. |
| **Big Bang risk** | **P1 — unacceptable**: 8–12 weeks of development on an unmergeable branch, 721 tests failing for weeks, and no easy way to roll back without reverting the entire change. |
| **Keep tests green** | Dual-build CI, contract tests as gatekeepers, and extracting pure logic from `frontend/packages/domain` (without rewriting existing tests). See §2. |

**Why not pure incremental development without the Strangler pattern?** Incremental rewrites within `frontend/web/src/pages/*` would keep the application as an MPA (requiring 3 HTML files and 3 JavaScript bundles `frontend/web/scripts/build-js-bundle.mjs:46`), and still rely on the existing router. This would also maintain the "god-object" dependency (`composition/types.ts:483`) and duplicate code. The Strangler pattern provides SPA routing, query caching, and allows for the removal of the `composition/*` directory (containing 13 factories and 1996 lines of code), offering higher value with the same incremental risk.

---

## 1. Current State — What You Are Leaving (Quantified)

### 1.1 Architecture

| Layer | Location | Fact | Risk if rewritten naively |
|---|---|---|---|
| **Build** | `frontend/web/scripts/build-js-bundle.mjs:1` | Uses esbuild, a custom `jsToTsResolvePlugin:15`, and generates 3 MPA bundles (`PAGE_BUNDLES=[home→app.bundle.js, detail→detail.bundle.js, reader→reader.bundle.js]`). CSS is handled by `scripts/build-css.mjs`, lacks Hot Module Replacement (HMR), and uses imperative `define.PACKAGE_VERSION`. | Inconsistent build tools (`frontend/web` uses esbuild, while `frontend/packages/reader` and `frontend/web-react` use Vite). Unifying to Vite is a prerequisite (Phase 0), otherwise, aliases will become problematic. |
| **Entry Point** | `frontend/web/src/pages/home/entry.tsx:1`, `detail/entry.tsx:1`, `reader/entry.tsx:4` | Uses `createHomeComposition → services.initialize() → createRoot(HomeApp)`. This results in 3 HTML files (`frontend/web/index.html:17`, `detail.html`, `reader.html`) and lacks a SPA router, leading to full page reloads between pages. | The MPA approach loses polling state during navigation. `SoftReaderHost` (`HomeApp.tsx:133`) remains as an isolated component, not a route. |
| **Composition** | `frontend/web/src/pages/home/create-home-composition.ts:60` + 13 factories | Utilizes a mutable `features: HomeFeatures` object (`composition/types.ts:136`, 595 LOC), a "god object" called `HomeServices` (`types.ts:483`), and uses `build-home-services.ts:17` with `as any` type casts. The `workflowDialog.bindEvents` function is order-sensitive and must be called before `mountRecentJobsFeature` (`composition/README.md:25`). | The "god object" is a major source of merge conflicts. Order-dependent bugs can cause silent failures (e.g., recent jobs refresh hanging). |
| **State Management** | `frontend/web/src/js/app-framework/store.ts:126` | Uses a custom `createStore<State,Actions>` (clone+freeze) and manages 20+ stores with a bridge (`src/shared/react/use-store.ts:1`) using `useStoreSnapshot` and a `cachedSnapshot` WeakMap. | Every `getSnapshot()` call creates a new frozen clone, potentially breaking per-card subscriptions if `shallowEqual` is misused (see `react-migration-recent-jobs-blueprint.md` §3). |
| **Pure Domain Logic** | `frontend/web/src/js/job/` (14 files, ~1.5k LOC), `frontend/web/src/js/job-status/` (46 files, ~6.5k LOC) | Includes `normalize.ts:29` (`normalizeJobPayload`), `types.ts:14`, stage adapters, and progress view models. This section contains **no DOM manipulation** and is heavily tested. | **Should be preserved and not rewritten**. Move to `frontend/packages/domain` verbatim (see `docs/ops/planning/frontend-migration/legacy-audit.md`: 64 live VMs, 0 view). |
| **Imperative Logic** | `frontend/web/src/js/features/*` (15 domains, e.g., `recent-jobs` has 45 files, `job-runtime` has 17) | Includes `refresh-scheduler.ts`, `active-refresh.ts`, `store-renderer.ts`, and `runtime.ts` – which handle polling and DOM interactions. | Should be refactored into React Hooks using the TanStack Query's `refetchInterval`. |
| **Shared Code** | `frontend/packages/ui`, `frontend/packages/api/src/{jobs,library-books}.ts`, `frontend/packages/reader` | Aliased in `build-js-bundle.mjs:94` to `../../packages/*`. A pilot project already utilizes `@retainpdf/api` (`composition/external/api.ts:14`, `create-library-domain.ts:13`). | `@retainpdf/api` is incomplete. Code in `src/js/api/*` (12 files) still resides in `frontend/web`. |
| **Prototype SPA** | `frontend/web-react/` | Uses Vite and React 19 (`frontend/web-react/package.json:6`), has a single route `LibraryRoute` (`src/App.tsx:6`), but is not yet in production. | Isolated and can be "strangled" without affecting `frontend/web`. |

### 1.2 Test Coverage — 721 Tests Today (not 714)

```bash
# frontend/web — verified 2026-08-20
npm test  →  721 pass / 0 fail / ~11.8s (node:test + jsdom)
```

| Category | Files | Example suites | What they lock |
|---|---|---|---|
| **Pure domain logic** | `job-normalize.test.mjs`, `job-status-contract.test.mjs`, `job-stage-contract.test.mjs`, `job-progress-*.test.mjs` | `normalizeJobPayload`, `adaptJobStageSnapshot`, stage progress | Rust `contracts/job-status.v1.schema.json` ↔ TS `src/js/job/types.ts` ↔ `src/js/job-status/types.ts` — contract tests fail on schema drift |
| **Architecture / linting** | `architecture-boundaries.test.mjs` (Phase 0 gate), `css-page-namespace.test.mjs`, `tsx-color-literals.test.mjs`, `studio-token-registry.test.mjs` | 13+ boundary rules (e.g., `pages/home/features/**` forbids direct imports from `src/js/**` — must go through `composition/external.ts:1`) | **Prerequisite for strangling**: proves that `external.ts` is the sole entry point; deleting it signals the cutover. |
| **Feature / wiring** | `job-runtime.test.mjs`, `recent-jobs.test.mjs`, `upload.test.mjs`, `workflow-payload.test.mjs`, `conversation-store.test.mjs` | Polling, refresh-scheduler, upload controller, workflow budget | Imperative wiring that will be *deleted* during the migration. Tests for engines (state/pagination/loader) **must be retained**, while view/DOM tests will be removed. |
| **Component / isolated component** | `home-app-component.test.mjs`, `detail-app-component.test.mjs`, `reader-react-pdf.test.mjs`, `library-search-island.test.mjs` | React shell rendering, `useStoreSnapshot`, `useRecentJobCover` | Convert to Hooks and view-ports. Keep but port to Vitest. |
| **Contract / schema** | `library-books-contract.test.mjs`, `ai-ask-contract.test.mjs`, `event-name-contracts.test.mjs` | API prefixes, `APP_EVENTS` names | The SPA needs the same contracts, which should be generated from `contracts/*.json` to `frontend/packages/api/src/types.ts`. |
| **Visual regression testing** | `tests/visual/baseline/{home,detail,reader-*.png}` (12 baselines), `scripts/visual-check.mjs:1` (Playwright+pixelmatch, 0.1% threshold) | `home.png`, `detail.png`, `reader-compare.png` | **The only real rendering gate**.  JSdom tests miss the failure of `<library-search-island>` due to lazy loading (`HomeApp.tsx:53` comment). |

**Missing Test Coverage:**
- `backend/api` Rust workspace (`cargo test --workspace --manifest-path backend/api/Cargo.toml` — separate CI job, not included in 721)
- Python pipeline (`backend/scripts/`, `pyproject.toml`) — covered by `translation-replay.yml` sampling, not unit CI
- `frontend/desktop` Electron (`frontend/desktop/scripts/prepare-app.mjs`) — smoke test using `scripts/check-frontend-bundle.mjs`
- `frontend/web-react` prototype — no tests

**Interpretation:** The 721 tests provide strong coverage for unit, contract, and boundary tests, but lack comprehensive integration and visual testing. A "Big Bang" release would risk losing the valuable visual rendering gate for weeks.

---

## 2. Maintaining Green Tests During Migration

### 2.1 Principle: Never Let Tests Turn Red — Extend, Don't Replace

| Rule | Implementation |
|---|---|
| **Dual-build CI** | Keep both the `frontend/web` esbuild and `frontend/web-react` Vite builds running. Currently, `.github/workflows/tests.yml:frontend` only runs `npm --prefix frontend/web test`; add a parallel job `frontend-react: vitest run` (or allow zero tests). Gate PRs on *both* green results. |
| **Contract tests as a safeguard** | `job-status-contract.test.mjs`, `library-books-contract.test.mjs`, and `architecture-boundaries.test.mjs` are **merge-blocking**. Any schema or alias change that breaks these tests will block the merge. During Phase 0, copy `src/js/job/*` to `frontend/packages/domain/src/` and run the *same* tests with the alias `import from "@retainpdf/domain"`; both imports must pass before deleting the old code. |
| **Core logic remains untouched** | According to `docs/ops/planning/frontend-migration/legacy-audit.md`, 64 live virtual machines in the `job/`, `job-status/`, and `status-detail/` directories should be **copied, not rewritten**, into `frontend/packages/domain`. Their tests (`job-normalize.test.mjs`, etc.) should be copied verbatim. The risk is minimal. |
| **Imperative tests are removed, not migrated** | As stated in `react-migration-recent-jobs-blueprint.md §6`, the `recent-jobs.test.mjs` file, specifically the *view/list-rendering/list-events/host* section, will cease to function during the cutover; the engine section (`state/pagination/loader/refresh-scheduler`) will remain. Delete the tests by section, not by file, and mark the deleted sections with `// TODO(strangler): delete view segment after cutover`. |
| **Visual baselines are frozen** | Before Phase 2, run `npm run visual:update` on `main` to establish 12 visual baselines. During each slice, run `visual:check` in the CI system (or nightly builds) to compare against these baselines. A diff greater than 0.1% will cause the PR to fail. These baselines are the only safeguard for regressions in `DecorStage`, `AppTopBar`, and `RecentJobCard` grids, which jsdom may not detect. |
| **Zustand adapter for `useStoreSnapshot`** | Maintain `src/shared/react/use-store.ts:1` as a thin adapter for Zustand, aliased as `useStoreSnapshot`, during the transition. Legacy stores that still use `createStore` should expose `useLegacyStore(store)`, which wraps `useSyncExternalStore`. Tests should import the adapter, not the real store, to avoid test rewrites. |
| **Mock branching is removed completely** | Currently, `composition/external/api.ts:14` and `create-library-domain.ts:13` branch based on `isMockMode()` (from `src/js/config/runtime.ts`). Move this branching logic to the `frontend/packages/api/src/mock.ts` adapter and inject it via the `fetch` parameter. Tests that assert mock behavior (`mock-live-jobs.test.mjs`) should continue to pass because the adapter is pure. |

### 2.2 CI Gates per Phase

```
Phase 0:  cargo test --workspace           ✅
          npm --prefix frontend/web test       ✅ 721
          npm --prefix frontend/web-react build✅ (no tests yet)
          tsc --noEmit (both)              ✅
Phase 1:  + frontend/packages/domain tests          ✅ (same 64 VMs)
Phase 2:  per-slice: old slice tests frozen, new slice vitest added
Phase 3:  visual:check                     ✅ (12 baselines)
Phase 4:  delete frontend/web                  ✅ (single Vite build)
```

### 2.3 Anti-Patterns to Avoid

- ❌  Avoid creating long-lived branches like `feat/react-big-bang` that turn red for more than 2 days. This forces `git merge main` hell.
- ❌  Do not rewrite `normalizeJobPayload` (`src/js/job/normalize.ts:29`). This is pure and already correct; any rewrite risks breaking the terminal logic for `progressTotal` and `progressPercent` (which `detail/DetailApp.tsx:341` relies on).
- ❌  Do not move the `frontend/packages/reader` PDF engine into the SPA bundle without `resolve.dedupe: ["pdfjs-dist"]`. This would duplicate 2MB of wasm.

---

## 3. Risk Matrix

### 3.1 Severity Scale: Likelihood (1 rare → 5 almost certain) × Impact (1 cosmetic → 5 data loss / prod down)

| # | Risk | Big Bang (L×I) | Strangler Incremental (L×I) | Mitigation (incremental) |
|---|---|---:|---:|---|
| **R1** | **Regression in PDF rendering / OCR layout** — `frontend/packages/reader` + `job-status` stage logic (`status-card-stage-presentation.ts`) mis-ported, leading to silent, incorrect PDF rendering. | 4×5=**20** | 2×3=**6** | Copy, do not rewrite, the pure `frontend/packages/domain` code; keep `reader` as a separate `@retainpdf/reader` library (Vite `resolve.dedupe`); use visual baselines to gate changes. |
| **R2** | **721 tests failing for weeks** — No green `main` branch, no deployments, contract tests ignored. | 5×5=**25** | 1×2=**2** | Use dual CI, phase gates (see §2.2); contract tests are merge-blocking. |
| **R3** | **Merge hell / blocked parallel development** — A large branch diverges from `main` (already 47 commits ahead, `git log origin/main..HEAD`). | 5×5=**25** | 2×3=**6** | Use a trunk-based development approach: each slice should be less than 1 week and less than 300 lines of code, and should be merged into `main` behind a feature flag. Delete `composition/*` code slice by slice. |
| **R4** | **Rollback impossible** — A production bug after the cutover requires a week to revert. | 5×5=**25** | 1×2=**2** | Use the Nginx flag `USE_SPA=1`; keep the `frontend/web/dist/*.html` files for one release; maintain the `frontend/web-legacy` branch. |
| **R5** | **Polling / refresh dead-lock** — `job-runtime` (1 second) + `recent-jobs` (2.5 seconds) + `refreshScheduler` (4 seconds) throttling misconfigured; the library never refreshes after upload. | 4×4=**16** | 2×3=**6** | Keep the engines (`features/recent-jobs/*` engines, `job-runtime/*` - all 17 files) intact (as per `react-migration-recent-jobs-blueprint.md §1`); React only swaps the view port; use TanStack Query `refetchInterval: q=>isJobTerminal?false:2000` instead of manual `startPolling/stopPolling` 1:1. |
| **R6** | **Mock mode divergence** — The `isMockMode()` branching logic is left in two places (`external/api.ts` + `create-library-domain.ts`), causing issues like "settings has token, upload reads empty" (`evaluation:architect` Credentials P1). | 3×4=**12** | 2×2=**4** | Create a single `frontend/packages/api/src/mock.ts` adapter and inject it via the `fetch` parameter. Keep the `HiddenCredentialInputs` (`HomeApp.tsx:53`) mounted (the dialog is opened via Zustand, not unmounted, preserving the `showModal` contract). |
| **R7** | **Visual / CSS regression** — Tailwind `@apply` vs. `@retainpdf/ui` build-css divergence, missing `--status-ring-percent` variables, and missing `data-stage-key` attributes. | 4×3=**12** | 2×2=**4** | Use a unified Vite PostCSS pipeline (`vite.config.ts` single Tailwind), use `css-page-namespace.test.mjs` + `tsx-color-literals.test.mjs` as ratchets, and use the 12 visual baselines for `visual:check`. |
| **R8** | **Bundle bloat / double React** — esbuild creates 3 bundles vs. Vite's SPA chunks, duplicate `react@19`, and `pdfjs-dist` (5.7 vs 4.8). | 3×3=**9** | 1×2=**2** | Use `vite.config.resolve.dedupe: ["react","react-dom","pdfjs-dist"]`; use route-level code-splitting to replace the 3 bundles with asynchronous chunks (approximately 30% smaller). |
| **R9** | **Team velocity zero during rewrite** — No new features are shipped for 2 months; product pressure forces a premature cutover. | 5×4=**20** | 1×3=**3** | Use an incremental approach: each slice should be shippable behind a flag; the product team can prioritize slices (e.g., library first, credentials later); keep `frontend/web` functional with new features. |
| **R10** | **Composition order bug** — `workflowDialog.bindEvents` is executed before `mountRecentJobsFeature`, and `closeTranslationWorkflow` does not `scheduleRefresh`. | 4×4=**16** | 1×3=**3** | Replace imperative sequences with declarative providers (`AppProviders`); add an integration test to verify that opening and closing a workflow triggers a library refresh. |

**Aggregate risk score:** Big Bang (180) vs. Incremental (44) (4x lower). The top 3 big-bang risks (R2, R3, R4) are **P0 - almost certain to occur** with any branch longer than 4 weeks.

### 3.2 Strategy Comparison Table

| Dimension | **Big Bang** (all at once) | **Strangler Fig** (SPA strangling MPA routes) | **Incremental without Strangler** (in-place React) |
|---|---|---|---|
| **Branch** | 1 long-lived branch, 8–12 weeks | Trunk-based, slices merge to `main` daily | Trunk-based, but still MPA |
| **Test signal** | Red for weeks; 721 → 0 trusted | Always green; contracts block merge | Green, but no routing payoff |
| **Rollback** | `git revert` of a large commit — high risk | Flip Nginx flag / `?spa=1` + keep `frontend/web` for one release | No rollback needed (no cutover), but no SPA benefits |
| **Parallel development** | Blocks all `frontend/web` features | Slices are feature-isolated (library ≠ credentials); others can ship to `frontend/web` while SPA builds | Same isolation, but shared `composition/types.ts` still conflicts |
| **Payoff** | All or nothing at the end | Each slice delivers value: router, Query cache, delete factories | Payoff only at the end (still delete factories) |
| **Recommended?** | **No** — only use if `frontend/web` is frozen (which it's not: 47 commits ahead) | **Yes** — best risk/value | Viable fallback if Vite unification is blocked |

*Strangler Fig vs Incremental:* In this repository, the strangler approach **is** incremental — the "fig" **is** the increment. A pure incremental approach without a strangler keeps `build-js-bundle.mjs` and 3 HTML files, losing the architectural benefits (`docs/core/frontend/spa-architecture.md §2.5` Vite unification). Therefore, use the strangler approach.

---

## 4. Parallel Development During Migration — Governance

### 4.1 Branch & Flag Model

```
main ──●──●──●──●──●──●──●──●──►  always green (dual CI)
        │  │  │  │  │  │  │  │
        ├──┴──┴──┴──┴──┴──┴──  slice branches (1 week, rebase daily)
        │
nginx:  /            → frontend/web/dist/index.html  (default, MPA)
        /?spa=1      → frontend/web-react/dist/index.html (flag, SPA)
        X-SPA: 1     → same (desktop/Electron sets header)
```

- **Flag:** `USE_SPA` environment variable / `?spa=1` query parameter / `localStorage["spa"]` — checked in both `frontend/web` entry point *and* Nginx configuration. No code fork: `frontend/web-react` builds to `dist-spa/`, and Nginx serves either. One-release overlap.
- **Trunk-based:** Each slice branch rebases onto `main` daily (a pre-commit hook using `rg` checks `architecture-boundaries.test.mjs`). Merge via squash, with a maximum of 300 lines of code, and both `frontend/web` and `frontend/web-react` builds must pass.

```text
| Area | Owner | Rule |
|---|---|---|
| `frontend/web/src/js/job*` + `job-status/*` | **Frozen** — no new logic, only bugfixes cherry-picked to `frontend/packages/domain` | Prevents drift between copy and source |
| `frontend/web/src/pages/home/composition/*` | **Append-only** — new features go to `frontend/web-react/src/features/*`; `composition/external.ts:1` gets no new exports | Forces strangler |
| `frontend/packages/api`, `frontend/packages/ui`, `frontend/packages/reader` | Shared — both apps consume via workspace alias | Single source of truth |
| `frontend/web-react/src/features/*` | Slice owner — owns `api.ts`+`queries.ts`+`store.ts`+`components/` slice | Delete corresponding `create-*` factory when slice lands |

### 4.3 Review Gates

1. **Architecture boundary test** (`architecture-boundaries.test.mjs`) runs on every PR — blocks `pages/home/features/** → src/js/**` direct imports.
2. **Contract test** (`job-status-contract.test.mjs` etc.) blocks schema drift.
3. **Visual diff** — PR with `*.tsx` in `pages/home` or `frontend/web-react` must attach `visual:check` output (or `visual:update` with before/after PNGs).
4. **Bundle size** — `vite build --report` comment (e.g. `dist/assets/*.js` < 250kb gz).

---

## 5. Recommended Strategy & Timeline (Incremental Strangler Fig)

### 5.1 Timeline — 7–10 weeks (solo), 5–7 weeks (2 devs)

```
Phase 0  Foundations          ████░░░░░░░░  Weeks 1–2   (no UI change)
Phase 1  API surface          ░░░██░░░░░░░  Week  3     (frontend/packages/api)
Phase 2  Slices (parallelizable) ░░░░██████░░  Weeks 4–8   (feature slices)
Phase 3  Shell cutover        ░░░░░░░░██░░  Week  9     (router flip)
Phase 4  Deletion & polish    ░░░░░░░░░░██  Week 10     (delete frontend/web)
```

**Parallelization:** Phase 2 slices 2.2 and 2.3 can be built by second dev in parallel (no deps), saving ~1.5 weeks.

### 5.2 Phases — Concrete Checklists (from `docs/core/frontend/spa-architecture.md §3` — refined with risk mitigations)

#### Phase 0 — Foundations (Weeks 1–2, low risk, no UI change)

- [ ] **0.1 `frontend/packages/domain`** — copy `src/js/job/**` (14), `src/js/job-status/**` (46), `src/js/job/types.ts` → `frontend/packages/domain/src/` verbatim; wire `package.json` workspace alias `@retainpdf/domain`; run `job-normalize.test.mjs` + `job-status-contract.test.mjs` via alias — both green.
- [ ] **0.2 Unified Vite** — `frontend/web-react/vite.config.ts`: port `alias` from `build-js-bundle.mjs:94` + `define.PACKAGE_VERSION` (`build-js-bundle.mjs:72` `resolveMathJaxPackageVersion()`); verify `vite build` produces SPA `dist/` with async route chunks; keep `frontend/web` esbuild untouched.
- [ ] **0.3 Router + Query scaffold** — `npm i @tanstack/react-router @tanstack/react-query @tanstack/react-router-vite-plugin zustand zod` to `frontend/web-react`; scaffold `routes/__root.tsx`, `lib/queryClient.ts`, `lib/router.ts` (no pages yet); CI adds `vite build` check.
- [ ] **Gate:** `cargo test --workspace` ✅, `npm test` (frontend/web) 721 ✅, `vite build` (frontend/web-react) ✅, `tsc --noEmit` ✅.

#### Phase 1 — API Surface (Week 3)

- [ ] **1.1** Move `src/js/api/*` (12 files: `http.ts`, `collections.ts`, `favorites.ts`, `glossaries.ts`, `jobs-*.ts`, …) → `frontend/packages/api/src/*` one file at a time, each with thin `composition/external/api.ts`-compatible re-export so `frontend/web` still builds. Extract `buildApiHeaders()` from `api/internal/runtime.ts:1` unchanged.
- [ ] **1.2** Create `frontend/web-react/src/lib/api/queryOptions.ts` — `libraryKeys`, `jobKeys`, `collectionKeys` with `queryOptions` factories (replaces `refresh-scheduler.ts`/`active-refresh.ts` imperative refresh).
- [ ] **1.3** Generate types from `contracts/*.json` (`job-status.v1`, `library-books.v1`, `ai-ask.v1`, …) via `json-schema-to-typescript` → `frontend/packages/api/src/generated/`, re-export in `frontend/packages/api/src/types.ts`.
- [ ] **Gate:** `frontend/packages/api` tests (if any) ✅, contracts still green, `frontend/web` build still passes via re-exports.

#### Phase 2 — Slice-by-Slice (Weeks 4–8, parallelizable, each ≤1 week)

Order is dependency-aware; numbers match `frontend-spa-architecture.md §3`:

| Slice | What it replaces | Files deleted after | Risk & mitigation |
|---|---|---|---|
| **2.1 Status / Job polling** (leaf, no deps) | `create-status-domain.ts` + `job-status` imperative wiring | `create-status-domain.ts` | Low — `useJobPolling(jobId)` with `refetchInterval: isTerminal?false:2000` replaces `startPolling/stopPolling`; verify via `job-runtime.test.mjs` engine half |
| **2.2 Library / Collections** | `create-library-domain.ts:78`, `features/recent-jobs/*` view half, `features/documents-library/*` | `view.js`, `view-port.js`, `host.js`, `store-renderer.js` (Phase 4) | **Highest visual risk** — card grid, `useRecentJobCover` token race, objectURL revoke (`artifacts: never revoke on unmount`); add slice-specific visual baseline + card memo regression test (`areCardPropsEqual` via signature) |
| **2.3 Workflow + Upload** | `create-workflow-upload.ts`, `create-app-actions.ts`, `features/upload/*`, `features/workflow/*` | `controller.ts`, `form-data.ts` | Medium — `useMutation(submitJobRequest)` with `onSuccess: qc.invalidateQueries(libraryKeys.all)`; keep `PageRangeDialog` structure; test `open→closeTranslationWorkflow` refresh |
| **2.4 Credentials + Settings + Glossaries + AppUpdate** | `create-credentials.ts`, `create-glossaries-app-update.ts` | `browser-view-port.js`, `dialog-view-port.js` | **Highest correctness risk** — `default-state-port.js` singleton `mirrorToDom` must stay (upload reads hidden inputs); dialogs stay mounted (`showModal` contract, `app-shell/view.js:bindDialogBackdropClose`); test hidden input sync every PR |
| **2.5 Reader** | `frontend/web/src/pages/reader/entry.tsx:4` proxy | `reader.bundle.js` entry | Low — `routes/reader.$jobId.tsx` wraps `import { Reader } from "@retainpdf/reader"`; dedupe `pdfjs-dist`; verify `postMessage` contract `retainpdf-reader-progress` |
| **2.6 Detail** | `DetailApp.tsx:57` (341 LOC) | `job-detail/*` imperative renderers | Medium — `DetailApp` already React but uses `useState` text maps; replace with `useSuspenseQuery(jobQuery)` + `ArtifactsSection` as Query; wrap `loadAndRenderMarkdownFlow` in `useEffect` + `useQuery` |

Per-slice ritual: (a) create `src/features/<slice>/{api.ts,queries.ts,store.ts,hooks.ts,components/}` (b) route it (c) delete its `create-*` factory + `external/*` import (d) run full CI + visual:check (e) merge to `main` behind flag.

#### Phase 3 — Shell Cutover (Week 9)

- [ ] Replace `HomeApp.tsx:51` `HomeShell` + `HomeServicesProvider` with `RootLayout` + `AppProviders` (`QueryClientProvider` → `BrowserCredentialsProvider` → `WorkflowProvider` → `LibraryProvider`); home tabs become `validateSearch: z.object({tab: enum, q: string})` not `useState(readInitialLibraryTabFromReturn)` + `useHomeReturnRestore`.
- [ ] Router cutover: `frontend/web-react/index.html` becomes canonical; nginx `try_files $uri /index.html`; `frontend/web/dist/*.html` kept one release behind flag `USE_SPA=1` for rollback.
- [ ] Delete `frontend/web/scripts/build-js-bundle.mjs`, `prepare-runtime-deps.mjs`, `stamp-cache-version.mjs`; root `package.json:11` scripts become `"dev": "vite --config frontend/web-react/vite.config.ts"`.
- [ ] **Gate:** Full `visual:check` 12 baselines pass, `architecture-boundaries.test.mjs` passes with `composition/*` deleted, smoke `scripts/frontend-*` pass.

#### Phase 4 — Deletion & Polish (Week 10+, ongoing)

- [ ] Delete `frontend/web/src/pages/home/composition/*` (13 files), `frontend/web/src/js/*` imperative leftovers, `js/app-framework/store.ts:126` after last `useStoreSnapshot` removed (codemod `createStore → create` Zustand).
- [ ] `frontend/packages/domain` is sole owner of pure logic; port remaining `*.test.mjs` to Vitest (or keep dual runner).
- [ ] Remove `frontend/web` entirely or keep as `frontend/web-legacy` for one quarter; remove flag.

### 5.3 Resourcing

- **Solo:** 7–10 weeks (Phase 2 is bottleneck — 6 slices × ~1 week, no parallel).
- **2 devs:** Dev A: slices 2.1→2.2→2.6 (critical path), Dev B: slices 2.3→2.4→2.5 (parallel) — **5–7 weeks**.
- **Do NOT add 3rd dev** — `composition/types.ts:483` god object creates merge conflicts if >2 writers touch `external/*` simultaneously.

---

## 6. Rollback Plan

| Trigger | Action | Time to restore |
|---|---|---|
| Visual diff >0.1% after slice merge | Revert slice commit (squash, single commit) | <5 min |
| Library not refreshing after upload | Flip `USE_SPA=0` in nginx, keep `frontend/web` serving | <1 min (no deploy) |
| Polling dead-lock in prod | Same flag flip + `frontend/web` hotfix | <10 min |
| Full SPA regression | `git tag spa-cutover` → `git revert` or redeploy `frontend/web` artifact from previous Docker image (`wxyhgk/retainpdf-web:<prev>` via `docker/delivery/docker-compose.yml:129`) | <15 min |

---

## 7. Appendix — Evidence & References

- `frontend/web` test run: `node --import ./tests/helpers/register-jsx.mjs --test --test-force-exit tests/*.test.mjs` → **721 pass** (11.8s) — `frontend/web/package.json:20`.
- `frontend/web/src/FEATURES.md:1` + `pages/home/composition/README.md:1` — composition rules, `external.ts` gate.
- `docs/core/frontend/spa-architecture.md` — target architecture, decision matrix (TanStack Router vs React Router, Zustand vs Jotai, Vite vs esbuild).
- `docs/ops/planning/frontend-migration/legacy-audit.md` — 64 live VMs, 9 deletable files (6 isolated + 3 test-only).
- `docs/ops/planning/frontend-migration/recent-jobs-blueprint.md` — engine vs view split, store subscription design, 10 new tests.
- `docs/ops/planning/frontend-migration/dialogs-blueprint.md` — 7 dialog domains, hidden-input singleton risk, `showModal` mounting contract.
- Rust workspace gate: `.github/workflows/tests.yml:frontend` — `cargo test --workspace --manifest-path backend/api/Cargo.toml`.
```

Report generated for `retain-pdf-monorepo` — file references are pinned to `frontend/web/src/pages/home/create-home-composition.ts:60`, `composition/types.ts:483`, `js/app-framework/store.ts:126`, `scripts/build-js-bundle.mjs:1`, and `frontend/packages/api/src/index.ts:1`.
> English translation of [docs/ops/planning/frontend-migration/feature-layout-blueprint.md](../../../../../../docs/ops/planning/frontend-migration/feature-layout-blueprint.md). The Chinese original is authoritative.

# frontend/web: Blueprint for Restructuring the Directory Based on Product Features

**Status:** Design finalized, not yet started.
**Date Written:** 2026-09-08.
**Location:** `frontend/web/`

## 1. Goal

Transform the `frontend/web/src` directory from a layered structure "emerged from migration stages" to one organized by "product features."

**Principle:**

> **One feature = one directory = a single action a user can point to on the interface and describe.**

After completion, the `src/js/` directory will cease to exist—not through renaming, but because its contents will be moved to their appropriate locations and naturally disappear.

**Exclusions:** This includes no changes to HTTP contracts, backend interfaces, translation algorithms, build product formats, or desktop packaging processes. It also excludes internal restructuring within the four workspace packages under `frontend/packages/*` (the reader package remains unchanged). This only focuses on restructuring the host application within `frontend/web`.

## 2. Why Change: Three Empirical Evidences of the Current Situation

### 2.1 Most Content in the "Shared Layer" is Used by Only One Page

Perform esbuild metafile reachability analysis on the three entry points (`src/pages/{home,detail,reader}/entry.tsx`) to determine which pages reference each subdirectory under `src/js/*`.

| Reach | Number of Directories | Directories |
|---|---|---|
| Only `home` | 16 | `features/{app-actions,app-shell,app-update,artifact-downloads,documents-library,glossaries,home,recent-jobs,status-detail,translation-workflow-dialog,workflow}`, `components`, `generated`, `islands`, `state`, `status-detail` |
| Shared by all three pages | 8 | `api`, `app-framework`, `bootstrap`, `config`, `dom`, `mock`, `utils`, `features/upload` |
| `home` + `reader` | 6 | `contracts`, `desktop`, `runtime`, `features/{credentials,job-runtime,reader-dialog}` |
| Only `detail` | 1 | `job-detail` |

Under `src/js/features`, 15 directories are **only reachable by the home page**. They reside in a layer justified by "cross-page sharing," a rationale that doesn't apply to most of the content.

### 2.2 The Same Functionality is Split into Two Parts and Has Six Duplicate Names

The names `app-shell`, `app-update`, `credentials`, `glossaries`, `status-detail`, and `workflow` appear in both `src/pages/home/features/` and `src/js/features/`. Five of these (excluding `credentials`) **only serve the home page on both sides**, making the division unjustified and resulting in a real cost: it's unclear which directory is being referred to when someone says "change `features/credentials`."

`credentials` is an extreme example, with 30 files scattered across three locations:

```
src/shared/credentials/                1 file    12 lines
src/js/features/credentials/          19 files  2487 lines
src/pages/home/features/credentials/  10 files  1326 lines
```

`src/shared/` itself forms a second cross-page sharing layer, overlapping with the responsibilities of `src/js/*`.

### 2.3 Directory Names are in the Language, and Migration Has Already Proven the Correct Direction

There are 206 source files in `src/js/`, with **zero `.js` files** (the migration to TypeScript is already complete, and using `.js` extensions in `import` statements is a convention of the TypeScript bundler and not related to the directory name).

Furthermore, six features have already been moved into `src/pages/home/features/` and are working well:

```
library 68 files 9096 lines   home-ask 18 files 2925 lines   status 19 files 2612 lines
collections 3 files        settings 3 files            task-center 4 files
```

`library` is the largest feature, with all its code in one place. **"Feature self-containment" is not a new invention but a proven path** demonstrated in this project, but it has stalled for the other 7 features.

## 3. Target Structure

```text
frontend/web/src/
├── app/                    # Entry points and dependency assembly, does not contain business rules
│   ├── home/               # entry.tsx, HomeApp, page shell (top/bottom bars/navigation), assembly
│   ├── detail/
│   └── reader/
├── features/               # Organized by product features (see Section 4)
│   └── <feature>/
│       ├── ui/             # React components, hooks, view store
│       ├── domain/         # State, rules, HTTP calls, pure logic
│       └── index.ts        # Single public export
├── platform/               # Cross-functional infrastructure, does not contain any product features
│   ├── api/                # HTTP primitives and endpoint construction
│   ├── config/             # Runtime configuration parsing
│   ├── contracts/
│   ├── mock/               # Demonstration mode fixtures
│   ├── store/              # Original app-framework (store/command/resource)
│   ├── desktop/
│   └── utils/
├── ui/                     # Shared UI component library (original components/ + lib/)
└── styles/
```

### 3.1 `ui / domain` Layer Within Each Feature

Within each feature, maintain two layers, unified by a single export in `index.ts`:

- `ui/` contains only React: components, hooks, and view stores.
- `domain/` contains state, rules, HTTP calls, and pure logic, and **does not import React**.
- All cross-functional calls must go through the `index.ts` of the other feature and should not directly access the `ui/` or `domain/` of another feature.

The actual benefits of this separation are: consumers of non-React code (reader host, detail page data port, tests) only depend on `domain/` and do not bring in the React component tree. This boundary can be enforced by architecture tests.

For small features (favorites, settings) that only have UI and no independent logic, the `domain/` directory can be omitted to avoid unnecessary symmetry.

## 4. Feature List and Mapping Table

16 features. The "current location" column lists all sources that need to be merged; the number in parentheses indicates the number of files.

### 4.1 Library Domain (4 Peer Features)

| Feature | Current Location | Description |
|---|---|---|
| `library` | `pages/home/features/library/{page,shell,display,actions,domain}` (22), `js/features/recent-jobs` (31), `js/features/documents-library` (5), `js/components/recent-jobs` (2), `js/islands/library-search` (3), `js/state/recent-jobs-state.ts` | Book grid, card, cover, filtering, batch operations, search |
| `book-detail` | `pages/home/features/library/detail` (41) | Book details popup: translation/OCR/product/collection/metadata tabs |
| `collections` | `pages/home/features/collections` (3), `pages/home/features/library/categories` (2) | Collections |
| `favorites` | `pages/home/features/library/favorites` (1) | Favorites (implemented in the reader package on the reader side, not migrated) |

### 4.2 Jobs Domain (4 Peer Features)

| Feature | Current Location | Description |
|---|---|---|
| `jobs` | `pages/home/features/status` (19), `js/features/job-runtime` (14), `js/state/{job-state,timer-state}.ts` | Polling, current job status machine, status card, stage flow, progress animation, cancel/retry |
| `job-detail` | `pages/home/features/status-detail` (26), `js/features/status-detail` (8), `js/status-detail` (4), `js/job-detail` (13) | Status details popup + product/event/diagnosis for `detail.html` page |
| `artifacts` | `js/features/artifact-downloads` (3) | Protected product downloads |
| `task-center` | `pages/home/features/task-center` (4) | Task center |

`jobs` and `job-detail` share a display model, with cross-directory references going through their respective `index.ts` files. The true values should be moved to `@retainpdf/domain` (which already has `job` and `job-status` entry points).

### 4.3 Other Features

| Feature | Current Location | Description |
|---|---|---|
| `ingest` | `pages/home/features/workflow` (11), `js/features/{workflow(8),upload(5),app-actions(6),translation-workflow-dialog(3)}`, `js/state/upload-state.ts` | Add PDF: upload, translation/OCR/save only options, page range, submit |
| `ask` | `pages/home/features/home-ask` (18) | Home page AI question answering |
| `reader` | `pages/home/features/reader` (3), `shared/reader` (5), `js/features/reader-dialog` (4), `js/bootstrap/reader-dialog-runtime-port.ts` | Reader host connector; reader implementation is in the `packages/reader` package and will not be migrated |
| `credentials` | `pages/home/features/credentials` (10), `js/features/credentials` (19), `shared/credentials` (1), `js/state/credential-state.ts` | Credentials |
| `glossaries` | `pages/home/features/glossaries` (8), `js/features/glossaries` (1) | Glossaries |
| `app-update` | `pages/home/features/app-update` (4), `js/features/app-update` (4) | Application update |
| `settings` | `pages/home/features/settings` (3), `js/state/developer-state.ts`, `shared/theme` (2) | Settings shell, theme appearance, developer options |

### 4.4 Parts to be Moved to `app / platform / ui`

| Current Location | Destination | Reason |
|---|---|---|
| `pages/{home,detail,reader}/{entry.tsx,external.ts,adapters}` | `app/<page>/` | Entry points and assembly |
| `pages/home/{HomeApp.tsx,composition,home-services-context.ts,state}` | `app/home/` | Assembly layer |
| `pages/home/features/{app-shell,shared}`, `js/features/{app-shell,home}`, `js/state/home-state.ts`, `shared/navigation` | `app/home/` | Page shell and navigation are chrome for the page itself, not independent features |
| `js/bootstrap/job-domain-adapters.ts` | `app/` | Injecting runtime ports into `@retainpdf/domain`, part of assembly |
| `js/{config,contracts,mock,utils,desktop,runtime,generated}` | `platform/` | Cross-functional infrastructure |
| `js/app-framework` | `platform/store/` | Original app-framework (store/command/resource) framework |
| `js/api` | See 5.3 | Needs to be split into mock and real implementations, not moved as a whole |
| `pages/detail/components`, `pages/home/components` | Corresponding `ui/` or `app/<page>/` | Determine the actual ownership |
| `src/components`, `src/lib` | `ui/` | Shared UI component library |
| `shared/{decor,icons,react,render-font}` | `ui/` or `platform/` | Determine individually |
| `js/dom/query.ts` | Delete | A single line `$ = id => getElementById(id)`, with 11 references, can be inlined directly |

## 5. Dependency Rules

### 5.1 Direction

```
app  ──►  features  ──►  platform
              │              ▲
              └──► ui ───────┘
```

- `app` can reference any `features` and `platform`; `features` can only reference each other through their `index.ts` files.
- `features` cannot reference `app`.
- `platform` and `ui` cannot reference `features` or `app`.
- Within a feature, the `ui/` can reference the same feature's `domain/`; the `domain/` cannot reference `ui/` and should not import React.

### 5.2 Gateway Migration

The existing `pages/home/composition/external/` (8 files, approximately 100 import statements) is the only legal entry point for `src/js/*` on the home page. After the features are moved, the dependencies of the page for a particular feature will become direct references to that feature's `index.ts` file, so this central gateway will disappear. The dependency wiring responsibilities of `composition/create-*.ts` will be retained in `app/home/`.

**It is not allowed to replace it with a new global barrel** – that would only move the same problem to a different location.

### 5.3 Special Handling of `js/api`

`js/api` (14 files, 2401 lines) is a mock-aware client and overlaps with the responsibilities of the workspace package `@retainpdf/api` (pure implementation). The following distribution has been identified:

- **No Consumers:** None (`jobs-query.ts` and `library-books.ts` were deleted on 2026-09-07).
- **Real Path is Dead, Only Mock Remains:** `collections`, `glossaries`, `jobs-submit`, `providers`, `search`, `translation-debug` (6 files, 611 lines).
- **Real Path Still Exists:** `ai`, `conversations`, `documents`, `favorites`, `http`, `jobs-actions`, `jobs-artifacts`, `jobs-events` (8 files, 1790 lines), directly referenced by `shared/reader/host/*`, `pages/reader/external.ts`, and `js/job-detail/data-port.ts`.

The order of operations is: first, move the 6 pure mock files to `platform/mock/` and delete them; then, when the other 8 files are moved with their respective features, the real path should be changed to use `@retainpdf/api`, and the mock fixtures should be moved to `platform/mock/`. **The path through `js/api` that bypasses the main page gateway via `job-detail/data-port.ts` on the `/detail` page must also be closed**, otherwise it will continue to use hand-written fetch calls instead of the canonical implementation.

### 5.4 Decomposition of the Global Store (`js/state`)

`js/state` (11 files, 439 lines) is a globally accessible store divided into slices. The ownership of each slice is known:

| Slice | Destination |
|---|---|
| `recent-jobs-state.ts` | `features/library/domain/` |
| `job-state.ts`, `timer-state.ts` | `features/jobs/domain/` |
| `upload-state.ts` | `features/ingest/domain/` |
| `credential-state.ts` | `features/credentials/domain/` |
| `developer-state.ts` | `features/settings/domain/` |
| `home-state.ts` | `app/home/` |
| `desktop-state.ts` | `platform/desktop/` |
| `store.ts`, `slices.ts`, `actions.ts` | `platform/store/` (retain the skeleton) |

During decomposition, maintain a single store instance and the existing action semantics. Only move the slice definitions to their respective features without rewriting the state model during this migration.

## 6. Batch Execution

Each batch will be an independent commit, with self-contained and potentially revertible changes within each batch.

### Batch 0: Establish a Baseline

- [ ] Record the migration starting commit, test commands, and results.
- [ ] Create architecture tests with both positive and negative examples to ensure that existing access controls can prevent violations (ensure it's not always a "green light").
- [ ] Create empty skeletons for `features/`, `platform/`, `ui/`, and `app/` with index file conventions.

### Batch 1: Pilot a Complete Feature

Select `app-update` (4+4 files, 640 lines, a feature specific to the home page, with duplicate names, and no external consumers) to demonstrate a complete path: merge layers → create `ui/` + `domain/` + `index.ts` → update consumers → narrow the gateway → update architecture tests → full verification.

The outcome: a proven migration pattern that can be replicated for subsequent features.

### Batch 2: Small Features Specific to the Home Page

`glossaries`, `settings`, `collections`, `favorites`, `task-center`, `artifacts`. These are small, have shallow dependencies, and are used to familiarize the team with the process.

### Batch 3: Cross-Page Features

`credentials`, `reader`. These are consumed by the reader host, so it is necessary to ensure that the `domain/` export can support non-React consumers before modifying the UI.

### Batch 4: Large Features

`library`, `book-detail`, `jobs`, `job-detail`, `ingest`, `ask`. The split of `library` and `book-detail`, and the sharing of the display model between `jobs` and `job-detail`, represent the main risks in this batch. Clarify the true shared values before moving the files.

### Batch 5: Finalization

Clean up `platform/`, `ui/`, and `app/`; remove the `composition/external` gateway; decompose `js/state`; delete remaining files in `src/js/` and `src/shared/`; update all documentation.

## 7. List of Items Requiring Mandatory Synchronization

Renaming and moving will break the following items, which are based on **string path references**. This is the biggest risk of this migration: changes that are not reported will not cause errors, but will silently degrade the architecture tests from "preventing violations" to "always green."

- `tests/architecture/architecture-boundaries.test.mjs`: Contains 42 hardcoded paths to `src/js`, `src/components`, `src/pages`, and `src/shared`, along with regular expressions. It includes `JS_ROOT`, `SOURCE_ROOTS`, `FORBIDDEN_IMPORT_PATTERNS`, `HOME_FEATURES_ROOT`, and `pageHasDirectJsImport()`. **It must be reviewed in its entirety, line by line; running only `sed` is insufficient.**
- `tests/architecture/page-dom-references.test.mjs`: The key name `KNOWN_ORPHANS` and the `jsDir`/`extraJsDirs` properties within the `PAGES` object. (Note: This file was previously broken for a long time due to a path error, which was fixed on 2026-09-07. Be careful not to revert the changes.)
- `tests/architecture/test-layout.test.mjs`: The constant `webMirrorRoot`.
- Approximately 189 direct relative paths in the `tests/` directory that import internal modules (explicitly allowed by `tests/README.md`).
- `components.json`: The `aliases.components`, `ui`, `lib`, and `utils` sections of shadcn currently point to `@/components` and `@/lib`. Moving these to `src/ui/` requires a synchronized update; otherwise, components generated by `npx shadcn add` in subsequent runs will be placed in the wrong location.
- `scripts/generate-app-version.mjs`: Outputs to the path `src/js/generated/app-version.ts`.
- `scripts/desktop-first-run-smoke.mjs`: Imports `../src/js/desktop/index.ts` and `../src/js/state/store.ts`.
- Documentation: `src/FEATURES.md` (requires a complete rewrite, rendering the existing descriptions of the two feature sets obsolete), `README.md`, `src/pages/*/README.md`, `src/pages/home/composition/README.md`, `tests/README.md`, `docs/core/frontend/README.md`.

**Do not modify:** The `tsconfig.json` and esbuild aliases only map `@` to `src` and do not include the `js` layer. The 1146 `.js` extension imports are conventions of the TS bundler and are mapped by the `jsToTsResolvePlugin` extension mapping; they are unrelated to directory names, so do not conflate them and unnecessarily expand the scope of changes.

## 8. Acceptance

For each batch, perform the following:

```sh
cd frontend/web
npm run typecheck
npm test
cd ../desktop && npm test && npm run smoke:frontend-bundle
cd ../.. && git diff --check
```

In addition, perform browser validation once per batch: Ensure that the three pages load without console errors in a real browser, the module graph is complete, and the mock mode (`?mock=demo`) renders and migrates consistently.

For the architecture gate acceptance, there is an additional requirement: **After making changes, you must prove that it can still detect violations.** Inject a known violation example, confirm that it triggers an error, and then remove it. Simply seeing "tests passed" is not sufficient to demonstrate the effectiveness of the gate.

## 9. Risks and Rollbacks

| Risk | Mitigation |
|---|---|
| Architecture gate silently fails | Verify using the injection of violation examples in each batch (see section 8). |
| Global store refactoring leads to regression in state management | Perform this in a dedicated batch (batch 5), maintaining a single instance and unchanged action semantics. |
| `jobs` / `job-detail` shared display model is broken | First, sink the shared truth to `@retainpdf/domain`, then move the files. |
| Reader host dependency is polluted by React | Validate the `domain/` exports in batch 3; architecture tests must prevent `domain/` from importing React. |
| Large diffs are difficult to review | Submit each feature as a separate commit; separate moves from behavioral changes. |

Rollbacks are performed on a per-batch basis. Use reverse commits for published batches to avoid rewriting the shared history.

## 10. Items Overturned During Implementation (Added on 2026-09-09)

Batches 1–5 have been completed. The following items were overturned after testing and do not match the original text:

| Original Text | Actual Implementation | Reason |
|---|---|---|
| §5.4 Divide 8 slices into their respective features | **Deleted 6 slices, remaining two collapsed into `platform/desktop/state.ts`** | The 6 slices were dead code; the functionality had already been independently rebuilt in `features/*` using `platform/store`. Dividing them would create two parallel sources of truth. Static/semantic analysis and a Proxy probe confirmed this (see commit 3780b6cc). |
| §4.4 `js/features/{app-shell,home}` → `app/home/` | **Moved to `features/job-detail`, `platform/contracts`, and `app/home` based on ownership.** | They are referenced by features, so moving them entirely into `app/` would cause `features → app`. |
| §4.3 `shared/theme` → `features/settings` | **Moved to `ui/theme`** | Theme is tightly coupled with decor, and `shell-boot.ts` calls `bootTheme()` before any composition—booting the shell cannot depend on product features. |
| §4.4 `js/desktop` as a whole → `platform/` | **`host.ts` moved to `platform`, `index.ts` moved to `app/desktop/bootstrap.ts`** | The latter imports features, directly manipulates the DOM, and dispatches events, making it an app-level assembly. |
| §4.4 `shared/navigation` → `app/home/` | **Moved to `platform/navigation/`** | Referenced by 8 features. Also moved `pages/navigation.ts` (referenced by 3 features) into the same batch, which was not mentioned in this document. |
| §7 "Approximately 189 relative imports in the `tests/` directory" | Approximately 40 targets for refactoring in the web side. | The original number included test paths from `packages/reader`. |
| §7 "Do not modify `tsconfig`" | The conclusion is correct, but Tailwind `@source` and the two ESLint configurations were omitted. | — |

The original text in §5.1, "domain must not import React," was written but **never implemented**. A corresponding gate (`tests/architecture/layer-boundaries.test.mjs`) was added in batch 5C to enforce this, and testing showed zero violations.

### Four Architecture Gates That Were Constantly Failing

These four gates were marked as "tests that always pass" but were actually not checking anything, and were in the same category of failure modes as the warning in blueprint §9, and **were already failing before batch 5**:

1. `isExternalGate()` exempts `features/*/domain/` entirely—178/331 files (54%) were exempt from the back-jump gate from the day of migration.
2. None of the 13 rules in `FORBIDDEN_IMPORT_PATTERNS` match bare side-effect imports (e.g., `import "path"`).
3. The `presentationRoot` in the upload display layer gate pointed to a directory that was deleted in batch 4, resulting in a permanent green light.
4. `job-stage-contract.test.mjs` only collected `.js` files—the codebase was already entirely TS, so it has always reported 0 files.

In addition, 16 of the 30 `@source` entries for Tailwind pointed to directories that had been deleted (including `src/features/`, which was never included), but the v4 automatic source detection prevented any issues.

## 11. Related Documentation

- [Frontend Migration Plan and Audit](./README.md)
- [Legacy Tree Reachability Audit](./legacy-audit.md)
- [Rust API Business Directory and Boundary Unification Migration Plan](../api-boundary-migration.md) (a reference for similar work)
- [Frontend Main Documentation](../../../core/frontend/README.md)
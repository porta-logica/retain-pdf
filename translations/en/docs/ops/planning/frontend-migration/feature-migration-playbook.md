> English translation of [docs/ops/planning/frontend-migration/feature-migration-playbook.md](../../../../../../docs/ops/planning/frontend-migration/feature-migration-playbook.md). The Chinese original is authoritative.

# Manual for Migrating Individual Features to `src/features`

This document complements the [feature layout blueprint for restructuring the directory by product functionality](./feature-layout-blueprint.md).
This is a **repeatable operational manual**, derived from the app-update pilot (commit `04e29ccf`).
For each feature you migrate, follow this manual completely, without skipping any steps.

Execution location: `frontend/web/`.

## 0. Prerequisites (Completed, do not redo)

- The `src/features/` directory and the `src/features/app-update/` reference implementation already exist.
- The "anti-escape" scan root in `tests/architecture/architecture-boundaries.test.mjs` already includes
  `src/features`, and `features/*/domain/` has been recognized as a legitimate infrastructure export.
- `tests/contracts/event-name-contracts.test.mjs` already includes `src/features` in its `SCAN_ROOTS`.

**Do not change the scan ranges of these two access control points** unless the feature you are migrating exposes new boundary issues.

## 1. Target Structure

```text
src/features/<feature>/
├── ui/         Only React-related: components (.tsx), hooks, DOM id/class contracts
├── domain/     Everything else: store, state enums, rules, HTTP calls, pure logic
└── index.ts    Single external export
```

The criteria for classification are very strict:

> **If a file contains JSX or imports `react`, it belongs in `domain/`, regardless of its name.**

The pilot team made a mistake here: `app-update-store.ts` had a name that suggested it belonged in the view layer, but it contained no React code and was incorrectly placed in `domain/`. **Follow this rule first, and then move the files.**

The `ui/` directory can import from the `domain/` directory of the same feature; the `domain/` directory **must not** import from the `ui/` directory and **must not** import `react`. If a constant file is needed in both the UI and domain layers (e.g., both DOM IDs and state enums), split it into two files, one in `ui/` and one in `domain/`.

## 2. Steps

### 2.1 Inventory

```sh
# Find the locations of the feature's code
ls src/pages/home/features/<feature>/ src/js/features/<feature>/ 2>/dev/null
# Identify what references it (this list determines which files to modify in step 2.4)
grep -rn "<feature>" src tests scripts --include="*.ts" --include="*.tsx" --include="*.mjs" \
  | grep -v "^src/pages/home/features/<feature>/\|^src/js/features/<feature>/"
```

### 2.2 Move

Use `git mv` to preserve the commit history; do not use `cp` + `rm`.
Assign files to `ui/` and `domain/` according to the criteria in section 1.
After moving, delete the empty original directory.

### 2.3 Adjust Internal Imports

Relative paths will become invalid after the move. Replace all cross-directory paths with the `@/` alias (where `@` points to `src/`), instead of deep relative paths like `../../../`.

Within the feature: the `ui/` directory can import from the `domain/` directory using `../domain/x.js`, and files in the same directory should use `./x.js`.

**Maintain the `.js`/`.jsx` file extensions** (TS bundler convention + `jsToTsResolvePlugin` mapping); do not change them to `.ts`/`.tsx`.

### 2.4 Remove Reverse Dependencies from Pages

The feature **must not** import anything from `src/pages/**`. Here are three common scenarios and solutions:

1. **The component uses `useHomeServices()` to fetch dependencies.**
   → Change to prop injection; add a small `<Feature>Slot` component in `src/pages/home/HomeApp.tsx` to bind the dependency (see `AppUpdateBannerSlot` for an example).

2. **Types are imported from `composition/types.js` or `composition/external.js`.**
   → If the type is generic (e.g., an indexed signature like `HandlersBag`), define it within the feature. If the value is located at a lower level (e.g., `Store` comes from `js/app-framework/store.js`), import it directly from the lower level.

3. **The type in the assembly layer is weaker than the feature's own type** (e.g., `ReadOnlyStore<unknown>`).
   → Modify `src/pages/home/composition/types-split/*.ts` to import the type exported by the feature. The dependency direction must be from the app to the features, not the other way around.

### 2.5 Create `index.ts`

Export all symbols needed by external consumers (verify using the list from 2.1) and specify the division of labor between `ui/` and `domain/`.
**Do not** use `export *` to indiscriminately export internal symbols.

### 2.6 Remove Gateway Forwarding

In `src/pages/home/composition/external/features.ts` (or another `external/*.ts` file), remove the forwarding for this feature. The original caller should directly `from "@/features/<feature>/index.js"`. Leave a comment in the deleted code explaining that the feature has been migrated.

**Do not create a new global barrel to replace the gateway**—that just moves the problem.

### 2.7 Update Test Paths

Tests can directly import internal modules (see the exception in `tests/README.md`). Just change the old path to the new path; do not change the assertion logic in the tests.

Also, be aware of tests that reference source code using path strings (not imports), such as `tests/contracts/event-name-contracts.test.mjs`, which uses `join(ROOT, "...")` to locate files. Find these using `grep -rn "<feature>" tests/`.

## 3. Acceptance (Each step must be performed)

```sh
cd frontend/web
npx tsc --noEmit -p tsconfig.json      # Must pass with zero errors
npm test                                # Must pass with 0 failures
```

Then, from the root of the repository:

```sh
cd frontend/desktop && npm test && npm run smoke:frontend-bundle
cd .. && git diff --check
```

### 3.1 Gateway Verification (Cannot be omitted)

Even if all tests pass, the gateway may not be effective. After migrating the feature, temporarily insert the following line into the `ui/` directory of the new feature:

```ts
import { $ } from "@/js/dom/query.js"; void $;
```

Re-run `tests/architecture/architecture-boundaries.test.mjs`. It **must** report an error and indicate this file; then remove this line to restore the green light.

If the test still passes after inserting the line, it means the gateway does not cover the new path, which is a more serious problem than a test failure. You **must** fix the gateway before continuing.

## 4. Hard Constraints

- **Do not `git commit`** or `git push`. Changes remain in the working directory and are reviewed manually before being committed.
- Do not modify files in `frontend/packages/**` (reader, etc., workspace packages).
- Do not modify `tsconfig.json`, `components.json`, or esbuild configuration files—they are not needed in this phase.
- Do not modify any files in `src/js/` that do not belong to this feature.
- Do not refactor business logic. This migration only involves moving files and decoupling; **the behavior must remain byte-for-byte the same**.
  The only deletion allowed is of dead exports that are confirmed to have no references (verified by using `grep` across the entire repository).
- Do not rebuild the build artifacts (`dist/`); this is done by a manual build process.

## 5. Submission

After completion, provide a report:

1. How the files were allocated to `ui/` and `domain/`, and whether any constant files needed to be split.
2. Which reverse dependencies from pages were removed, and which of the methods in 2.4 were used.
3. How many forwarding entries were removed from the gateway, and which callers were modified.
4. Which test paths were changed.
5. Acceptance results: typecheck status, number of tests that passed, and whether the gateway verification reported an error as expected.
6. Any situations encountered that were not covered by this manual (this is the most important part and will be used to revise this manual).
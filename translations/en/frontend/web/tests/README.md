> English translation of [frontend/web/tests/README.md](../../../../../frontend/web/tests/README.md). The Chinese original is authoritative.

# `frontend/web` Testing Guide

The tests here use the built-in `node:test` from Node.js. The default test command first loads `helpers/register-jsx.mjs`, so tests can directly import TypeScript, TSX, and JSX. Explicit `.js`/.jsx paths will also be prioritized to resolve to the corresponding `.ts`/.tsx files.

## Directory Structure

| Directory | Contents |
|---|---|
| `architecture/` | Source code layering, dependency direction, CSS/DOM constraints, and test layout access control. |
| `book-detail/` | Book details pop-up: progress tab, failure card, product center, page translation. |
| `contracts/` | JSON Schema, API DTO, event names, and data contracts across packages. |
| `credentials/` | Credentials domain logic: validation flow, state port, translation configuration, desktop startup access control. |
| `editorial-room/` | Translation editing room: `editorial.v1` event parsing, stacked state, playback, and screen. |
| `home/` | Home page shell, settings center and credentials dialog, glossary, task center, update prompt. |
| `ingest/` | Upload and translation workflow: upload dialog, workflow payload, submission readiness, and submission process. |
| `jobs/` | Job standardization, runtime, download, error handling, and product processing. |
| `layout/` | Layout and iframe sandbox access control tests run with a real browser (Playwright). |
| `library/` | Library, search, recent task cards, and refresh. |
| `platform/` | Platform layer mocks and transmission contracts. |
| `reader/` | Reader, Markdown, annotations, Q&A, conversation, and Reader package boundaries. |
| `shared/` | Client-side components, hooks, and capabilities shared by multiple pages. |
| `status/` | Status cards, stage progress, and status details. |
| `helpers/` | Test loaders, shared baselines, and test utilities for cross-directory reuse (do not include test cases). |
| `visual/baseline/` | Visual regression baseline images, maintained by the visual testing command. |

Test files must be placed in the directory closest to the responsibility they serve. The `tests/` root directory should not contain `*.test.mjs` files. `architecture/test-layout.test.mjs` will continuously check this rule.

## Running Tests

Run all tests from the repository root:

```sh
npm --prefix frontend/web test
```

Run only the tests related to the current change (use this before local merging; full tests are run by CI on main):

```sh
npm --prefix frontend/web run test:changed            # Builds workspace packages first, then runs the selected tests
node frontend/web/scripts/pick-tests.mjs --list     # Only shows which tests were selected and why
node frontend/web/scripts/pick-tests.mjs --base main  # Changes the comparison baseline (default is origin/main)
```

How to pick tests (using `scripts/pick-tests.mjs`): Compares modified files with the baseline (including uncommitted files in the workspace), and traces back to find tests that use them (using `@/`, relative paths, `.js`→`.ts`, and `@retainpdf/<package>` counts as the entire package). Tests that directly specify the modified file path are also included. Changes to source code or styles will include `tests/architecture`. Changes to the test loader, `package.json`, lockfile, tsconfig, build scripts, or more than 70% of the codebase will run all tests. Documentation changes will not run tests.

Run a single file or directory:

```sh
npm --prefix frontend/web test -- tests/reader/markdown-math.test.mjs
npm --prefix frontend/web test -- 'tests/contracts/*.test.mjs'
```

After modifying TypeScript, TSX, or package boundaries, run these commands:

```sh
npm --prefix frontend/web run typecheck
npm --prefix frontend/web test -- 'tests/architecture/*.test.mjs'
```

Visual regression checks (run these when styles, skins, or page structure are changed): Take screenshots of each skin in 8 different page states (home grid, list, collection, book details, details progress, settings, settings appearance, and reading page during translation), and compare them pixel by pixel against the baseline. This runs in mock mode and does not connect to the backend.

```sh
npm --prefix frontend/web run build                              # Takes the built packages from the 'dist' directory
npm --prefix frontend/web run visual:check -- --base main        # Recommended: Use the built artifacts from the 'main' branch as the baseline
npm --prefix frontend/web run visual:check -- --base main --mobile   # Add mobile width
npm --prefix frontend/web run visual:check -- --themes zhusha --states home,reader   # Take screenshots of only a subset
```

Differences will be listed, and the comparison images will be in `tests/visual/output/` (`<skin>-<state>.base / .current / .diff.png`). Only differences in areas that are intended to be changed are allowed; other differences must be investigated and merged, and any expected differences must be documented in the PR. When not using `--base`, it compares against the local baseline (use `visual:update` to save to `tests/visual/baseline/` and commit).

Do not bypass the package script and run a regular `node --test` command, as this will prevent the TS/TSX, `@/`, and `@retainpdf/*` test parsing rules from being fully effective.

## Naming and Placement Rules

- File names must be in the format `<capability or scenario>.test.mjs`. The name should describe the behavior being tested, for example, `reader-markdown-panel.test.mjs`.
- Place files based on the functionality being tested, not the file extension. Cross-layer invariants should be placed in `architecture/`, and cross-package data shapes should be placed in `contracts/`.
- New tests should use `node:test` and `node:assert/strict` to ensure test independence.
- Only establish jsdom or minimal stubs for the browser APIs required by the current test, and clean up the DOM, timers, subscriptions, and global state at the end of the test.
- Reusable loaders or baselines should be placed in `helpers/`; do not place business assertions in helper files. Common examples include:
  - `helpers/async.mjs`: `wait` / `waitFor` (returns the value of the predicate, timeout description can be a lazy function) / `deferred`
  - `helpers/dom.mjs`: `makeDom` (installs jsdom globally, list of keys can be overridden), `installReaderDom` (with `restore()`), `byId` / `click` / `clickWithMouseDown` / `typeInput` / `selectOption`
  - `helpers/home-app.mjs`: `bootHomeApp` mounts the entire HomeApp into jsdom
  - `helpers/source-text.mjs`: Used to assert source code text by stripping comments (`code` / `body`), slicing with two anchors (`region`), and importing specifiers (`importSpecifiers`).
- Place reusable fixtures in the `helpers/` directory of the directory they are used in (e.g., `home/helpers/`, `reader/helpers/`).
- Individual files should generally not exceed ~800 lines; if they do, split them into themes and move entire blocks of test cases.

## Import Boundaries

- Web source code can use `@/…`; the test loader resolves this to `frontend/web/src/`.
- Job and Job Status can only be imported from the public entry points of `@retainpdf/domain/job` and `@retainpdf/domain/job-status`. Deep package imports are prohibited, as are relative imports to `frontend/packages/domain/src/{job,job-status}`. It is also prohibited to re-depend on the removed `frontend/web/src/js/{job,job-status}` mirror (this directory has been completely removed in batch 5B).
- When verifying public behavior, import from the package's `exports` entry point, such as `@retainpdf/reader`.
- Whitebox unit tests for Reader's internal implementation can remain in `reader/` and directly point to `frontend/packages/reader/src`; this does not allow production code to cross the Reader's public boundary.
- Reading source files from the Domain package is a limited exception for contracts. New exceptions must be explicitly registered in `architecture/test-layout.test.mjs` in the `sourceWhiteboxAllowlist` with a reason, and cannot bypass the boundary by changing the path.
- Do not treat the workspace source code paths as stable public APIs just because the test loader can resolve them.

## Checklist for Adding Tests

- [ ] The test is placed in the correct domain directory, and the file name ends with `.test.mjs`.
- [ ] Verify behavior using public APIs whenever possible; clearly document the reason for whitebox testing when necessary.
- [ ] No new deep imports from the Domain package, old Web package dependencies, or direct connections to Reader source code on the production side.
- [ ] The test does not depend on execution order and cleans up any global state and resources it creates.
- [ ] The individual test file passes.
- [ ] `tests/architecture` passes; `typecheck` passes if types are involved.
- [ ] `npm --prefix frontend/web run test:changed` passes before merging (running all tests automatically if the test loader or dependencies are changed).
- [ ] If there are visible UI changes, run `visual:check` and only update the baseline after confirming the change.
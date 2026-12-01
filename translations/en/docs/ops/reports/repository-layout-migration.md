> English translation of [docs/ops/reports/repository-layout-migration.md](../../../../../docs/ops/reports/repository-layout-migration.md). The Chinese original is authoritative.

# Responsibility Layout Migration Acceptance (2026-09-06)

Branch: `refactor/responsibility-layout`.  Baseline before migration: `19495d02`.
Clean move commit: `8dbe7d3e`; Workspace and path adaptation: `0063bc31`.
Directory responsibility details can be found in [repository-layout](../../core/repository-layout.md).

## Completed Verification

| Verification | Result |
|---|---|
| Root npm initial lock file installation | `npm ci --ignore-scripts --offline` successful |
| New Python workspace installation | `uv sync --project backend --extra test --locked` successful |
| Web full suite | 1026 passed, 1 skipped |
| Desktop linting and unit tests | 34 passed |
| Desktop frontend-sync | Build, initial run resource smoke, bundle check passed |
| Reader type checking, domain/API package verification | Passed |
| Rust full workspace and doc-tests | 647 passed, 1 ignored, 0 failed |
| Database crate | 53 passed (included in Rust full suite) |
| Translation offline forward and reverse order | 1266 passed each |
| Translation architecture check | Passed |
| AI | 174 passed |
| Performance tools offline testing | 173 passed |
| Agent E2E tools offline testing | 23 passed |
| Operations tools | 20 passed |
| CI scripts and directory contracts | 74 passed; 11 workflow/action YAML files are parsable |
| Upstream protocol | 8 passed, type checking passed |
| Fixed schema/font content | 20 files have the same baseline blob hash |

The Rust acceptance explicitly adds the `retainpdf-pipeline` environment to the PATH. Locally reused the old `services/api/target` compilation cache; the old cache was not treated as a new source code location.

## Out-of-Tree and Startup Evidence

A complete source code archive was generated from `0063bc31`. After decompression, a locked Python installation, AI/pipeline import and font path assertion, pipeline CLI, Cargo metadata, and a full Rust test compilation were executed independently and passed. The archive includes the root workspace, backend, database, protocol, and the necessary fonts and deployment tools.

Out-of-tree source code and an independent Python environment used temporary data and random ports. API `/ready` and AI `/readyz` both returned 200. The entire process group was then shut down. No models were invoked. No remote Windows, GUI manual acceptance, Docker image builds, or deployments were performed.

## Remaining Known Failures

- The upstream and backend image for `job-status.v1.schema.json` are inconsistent with the baseline: the image contains additional `ModelConnection`, `execution_connection`, and recovery states. The content of both files has not changed; the parity still fails, so the complete standalone entry cannot be claimed to be fully green.
- The Rust architecture check still reports that `routes/model_requests.rs` has an out-of-bounds dependency on the model executor in the baseline. The rules have not been relaxed, nor has the migration been used to modify this functionality.
- Full suite comparison of pipeline devtools with the same interpreter, same order, and empty `OUTPUT_ROOT`: Baseline: 13 failed / 1734 passed / 1 skipped; After migration: 13 failed / 1736 passed / 1 skipped. The failure IDs and layout assertion values are the same, with two new passes being path regressions. The failures involve macOS path normalization, Linux font assumptions, layout assertions, and hotfix version comparisons.

## Data and Rollback Boundaries

### Subsequent Protocol Fix (2026-09-06)

`16f27449` completes the upstream `ModelConnection`, optional `execution_connection`, and `blocked/running/paused` recovery states based on the existing Rust output, and regenerates the DTO. Backend behavior and image content have not changed. 9 image parity checks have passed, 11 protocol tests have passed, and API/domain/Reader type checks have passed. The complete `ops/release/check_standalone.py --compile-rust` for this commit exited with 0: includes independent installation, entry point checks, and Rust full workspace compilation (not executing all Rust tests). The protocol blocking mentioned above has been resolved; Rust architecture violations and the 13 devtools baseline failures are not within the scope of this fix.

No existing data, `tmp`, credentials, or user tasks have been moved. The old `services/` can continue to contain local virtual environments, caches, and credentials, but the source code is no longer tracked. The old local authorization files have compatible read paths. The internal layout and environment variable names of the desktop installation package remain unchanged.

All changes are local commits and have not been pushed, dispatched to CI, or invoked paid models.
To roll back, switch to the baseline in a clean working directory and reinstall the corresponding workspace dependencies. Do not roll back or delete actual data, nor should you use a forced reset to overwrite user modifications made after the migration.
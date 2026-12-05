> English translation of [docs/ops/planning/api-reorg/20261017-任务拆包实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261017-任务拆包实现记录.md). The Chinese original is authoritative.

# Task Domain Decomposition Implementation Log

> Date: 2026-10-17
> Branch: `refactor/crate-jobs` (following `main` ba4c2b7d)
> Approach: The "template for decomposing a domain package" in the [Glossary Decomposition Implementation Log](20261016-glossary-package-splitting-implementation-notes.md);
> Preparation for architecture checks is documented in the [Task Decomposition Preparation Implementation Log](20261016-task-package-splitting-preparation-implementation-notes.md); The decision on which package each task belongs to is documented in the [Decision on Assigning Tasks to Task Packages](20261016-decision-to-put-task-creation-in-task-package.md).

## What was done

The task domain was decomposed into an eighth domain package, `retain-pdf-jobs`, located at `backend/packages/retain-pdf-jobs`. This package encompasses the entirety of task management:
- Business logic divided into 9 categories: tasks, operations, progress, files, reports, reading, translation, data, and AI.
- Task creation (`submit_job`, `relaunch_in_place`), validation, and execution.
- Task file export (`files/downloads`).
- Runtime integration (`runtime_gateway`), quality reports, and model usage.

Following the template:
- The entire directory was moved, and `mod.rs` was renamed to `lib.rs` to serve as the facade.
- Paths were changed to directly reference the package name:
  - `retain_pdf_api_base::{error, job_loading}`;
  - `retain_pdf_core::{models, config, storage_paths, job_failure}`;
  - `retain_pdf_data::{db, job_events, ocr_provider, worker_command}`;
  - `retain_pdf_runner::job_runner`, `retain_pdf_proc`;
  - Other domains were named `retain_pdf_files`, `retain_pdf_providers`, `retain_pdf_accounts`, `retain_pdf_ingest`, and `retain_pdf_glossaries`.
  - The original `crate::services::jobs::…` within the package was changed to `crate::…`, and `pub(in crate::services::jobs)` was changed to `pub(crate)`.
- Items exported by the facade were changed to `pub`, and methods and fields used by `rust_api` were also changed to `pub` (constructor, `JobDownloads::open`, fields of `JobStageViewProjection`, etc.).
- `pub(crate) use retain_pdf_jobs as jobs;` was added in `rust_api` to import the package. The original `crate::services::jobs::…` lines in routes, assembly, and the library remained unchanged.
- `EXTRACTED_DOMAINS`, workspace members, two stages of `Dockerfile.app`, and `cargo test` before merging were added.

Dependencies and `ALLOWED_DOMAIN_DEPENDENCIES` remain the same: tasks depend on accounts, files, glossary, ingress, and providers. No changes were made.
Additionally, the base package, `retain-pdf-core`, `retain-pdf-data`, `retain-pdf-proc`, and `retain-pdf-runner` (behind `runtime_gateway`) are used.

## Test Breakdown

The task domain originally had 197 test functions (`#[test]`, `#[tokio::test]`), 161 of which were moved into the package. 7 files containing 36 tests could not be moved:

| Test | Reason for not being moved | Moved to |
|---|---|---|
| Task creation (`creation/tests.rs`), page quota (`page_quota_tests.rs`), platform settings (`platform_tests.rs`) | Requires the entire `AppState`; one also uses `build_jobs_facade_with_launcher` from `rust_api` assembly | `api_tests/jobs_creation/` |
| Query (`query/tests.rs`), list filtering (`list_selection_tests.rs`) | Requires the entire `AppState` (using `api_tests::jobs_common::test_state`) | `api_tests/jobs_query_service/` |
| 2 events, 1 download: "Library view and task view parity" | Requires functions from the library, which depends on the task. The task package cannot reference it. | `services/library/jobs_view_parity_tests.rs` |

The test content remains the same, only the references were changed:
- Original internal paths like `super::submit::submit_job` were changed to `crate::services::jobs::submit_job` from the facade.
- These items are only available for testing and are placed under the `test-fixtures` feature, which is enabled for `[dev-dependencies]` in the `rust_api`:
  - Task creation: `submit_job`, `NewJob`, `relaunch_in_place`, two snapshot construction functions.
  - Query: `list_jobs_filtered`.
  - List view: `build_job_list_view`, `build_document_job_list_view`.
- Temporary libraries and mock renderers used for event stream and download tests (originally in individual test files as `Fixture`) were moved to package-level files: `progress/event_feed/fixture.rs` and `files/downloads/fixture.rs`, also under `test-fixtures`:
  - The task package's own tests use these.
  - The 3 library tests also use them, without needing a separate copy.
- When the library was decomposed, these 3 tests followed the library. The library package's dev-dependencies enable the task package's `test-fixtures`.
- Test hooks that were only available under `#[cfg(test)]` were not visible across packages. They were changed to `#[cfg(any(test, feature = "test-fixtures"))]`:
  - Development default value coverage (`DevDefaultsGuard`).
  - Summary cache read count (`SummaryCache::read_attempts`).
  - Event history read byte count.
- The official build shows `cargo tree -e normal,features` that `rust_api` only enables the `default` feature of the task package, not `test-fixtures`.

Two more paths were changed to reflect the directory depth:
- In `data/mod.rs`, `include_str!` reads the data schema `backend/contracts/job-data.v1.schema.json` at compile time. After moving to the package, one level was reduced. The original `../` would point to the same file under `contracts/` in the repository root. Both versions have the same content. The local build passes, but the Docker build's builder stage only copies the `backend/contracts/` version, which was reported by the `.github/scripts/tests` delivery check. It has been changed to point back to `backend/contracts/`.
- Usage tests find the contract `token-usage.v1.schema.json` using `CARGO_MANIFEST_DIR`, and the package directory depth increased by one level. It was changed to `../../contracts/`.

## Architecture Checks

The preparation phase already converted task rules to logical paths. This time, only three items were changed as planned:
- `DOMAIN_MOUNTS["jobs"]` points to the package.
- `EXTRACTED_DOMAINS` includes `jobs`.
- `services/mod.rs` was added.

In addition, the following issues were identified and fixed.

**1. The rule self-check reported paths to files that were moved for testing.**
- `creation/tests.rs` and `page_quota_tests.rs` in the AppState whitelist: These tests were moved to `api_tests/` and are no longer in the managed directory. These two lines were removed.
- `creation/tests.rs` in the `ProcessRuntimeDeps::new` whitelist: This file did not have this call. It was an outdated entry and was removed.
- The unit test was changed to "reports an error when `creation/tests.rs` is written in the directory, but not in `app/jobs.rs`".

**2. Three rules only recognize paths starting with `crate::`. The package name was changed when moving the package, so nothing was checked.** This was not discovered during the preparation rehearsal because only the directory was moved, not the paths. It now recognizes both writing styles:

| Rule | Previously recognized | Now |
|---|---|---|
| Model must be imported from the facade (`check_service_model_facade_boundaries`) | `use crate::models::…` | Also recognizes `use retain_pdf_core::models::…`, but modules in the task and library are only allowed to use `models::{api,domain,request}` |
| Download facade must be thin (`check_downloads_do_not_generate_artifacts`) | `crate::storage_paths::` | `storage_paths::` |
| Worker command cannot be concatenated (`check_worker_command_boundary`) | `crate::worker_command` | `worker_command::` |

A unit test was added for each rule to demonstrate that it reports an error when using the package name within the package (also runs with the moved layout). The total number of unit tests remains 124: assertions were added to existing examples, and one example was renamed.

**3. Intentionally write violations into the real task package using the current package name.** 11 files were changed in the temporary copy, and 13 errors were reported, all of which were reported:
- `AppState`;
- Touching `retain_pdf_runner::job_runner`;
- Concatenating the output path (`retain_pdf_core::storage_paths::resolve_output_pdf`);
- `ProcessRuntimeDeps::new`;
- Model bypassing the facade (`retain_pdf_core::models::job`);
- Directly reading `job.request_payload`;
- Download layer spawning a subprocess;
- Snapshot factory referencing `retain_pdf_data::worker_command`;
- Download facade referencing `storage_paths`;
- Task package depending on `retain_pdf_ai` (not allowed domain direction);
- Creating tasks by directly writing to the database.

## Frontend

- There are no tests or code references to files under `services/jobs` in the frontend (searched in `frontend/` before moving).
- The frontend team has been notified.

## How to Ensure No Behavioral Changes

- The three snapshots have not changed.
- The function bodies have not been modified. Only the paths, visibility, test hooks, and the two file paths that changed due to directory depth were changed.
- The total number of tests remains the same:
  - Before decomposition, `rust_api` had 642 passing and 1 ignored tests.
  - Now, `rust_api` has 482 passing tests, and the task package has 160 passing and 1 ignored tests, for a total of the same number.
  - The 7 files that were moved are still in `rust_api`, just in a different location.

## Next Steps

Decompose the library (the last domain). The library depends on the task and files, both of which are now packages. The 3 library tests mentioned above will follow the library.
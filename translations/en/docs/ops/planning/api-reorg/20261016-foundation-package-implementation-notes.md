> English translation of [docs/ops/planning/api-reorg/20261016-底座包实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-底座包实现记录.md). The Chinese original is authoritative.

# Implementation Record for the Base Package

> Date: 2026-10-16
> Branch: `refactor/api-base`
> Plan: Section 5, Item 2 ("Moving the 'job loading' functionality to a lower layer") and preparation before Section 6, Step 7 of the [Modular Monolith Decomposition Plan](20261015-modular-monolith-package-splitting-plan.md)

## Why

To decompose the domain into independent packages, each domain package requires two components:
- The `AppError` error type: Almost every service function returns it.
- The `job_loading` function for reading tasks by ID: This is used by tasks, file processing, document libraries, and merged reading features.

These two components were originally located in `retain-pdf-api`.  Moving them to a lower layer prevents the decomposed packages from depending on `retain-pdf-api`, which would create a circular dependency.  On 2026-10-16, the user agreed to create a new package to house these components.

## What was done

**A new package, `retain-pdf-api-base`, was created:**  It is located in `backend/packages/retain-pdf-api-base`.
- `error`: This includes the `AppError` and its HTTP error contract, previously located in `backend/api/src/error.rs`.
- `job_loading`: This was previously located in `backend/api/src/job_loading/`.
  - The `pub(crate)` visibility was changed to `pub`.
  - Paths like `crate::db` and `crate::models` were changed to `retain_pdf_data` and `retain_pdf_core`, respectively.
- This package only depends on `retain-pdf-core` and `retain-pdf-data`.

**Exposed through re-exports in `retain-pdf-api`:** The `lib.rs` file now includes `pub use retain_pdf_api_base::error;` and `pub(crate) use retain_pdf_api_base::job_loading;`. This means that the approximately 211 instances of `crate::error::AppError` and `crate::job_loading::...` no longer need to be modified.

**Conversion of upload errors to HTTP errors:** The `impl From<UploadError> for AppError` implementation, previously in `error.rs`, has been moved.
- It was not placed in the `uploads/` directory because the existing checks (`check_upload_boundaries`) specify that the upload module should only return its own errors and should not interact with HTTP.
- It is now located in the facade of the entry point domain, `services/ingest/mod.rs`.
- Rust allows this conversion implementation to reside within the package containing `UploadError`.

**Log filtering:**  The log message generated when an `AppError` represents an internal error (including the `error_id`) now originates from `retain_pdf_api_base::error`.
The default log filter has been updated to include `retain_pdf_api_base=info`, resulting in the following: `retain_pdf_api=info,retain_pdf_api_base=info,rust_api=info,tower_http=info`.
- Without this, the filter `retain_pdf_api=info` would also match the log message because of the string prefix. This was intentional, but is now explicitly stated.

**Architectural checks were updated:**
- The `check_job_loading_is_below_services` check and its two unit tests were removed.  `job_loading` is now in a separate package, and the `services`, `routes`, and `AppState` components cannot access it, preventing compilation.  This leaves 60 unit tests.
- The check scripts now use logical paths to find files.  `src/error.rs` and `src/job_loading/` now correspond to the directories in the new package.
- The check for request payload access (`check_request_payload_access`) also scans the new package, and `job_loading/merged.rs` remains on the allowlist.

**Deployment:**
- The `Dockerfile.app` now uses `COPY` to copy the contents of the workspace directory, and the new package has been added to both stages.
- The CI and development environments compile the entire workspace, so no changes were required.
- The `cargo test` command (CLAUDE.md) now includes `-p retain-pdf-api-base` before merging. This ensures that the tests for `AppError` are run locally. The CI process compiles the entire workspace, so it is not affected.

## How the behavior was ensured not to change

- Only files were moved, paths were updated, and visibility was adjusted.  The function bodies remained unchanged.
- Three snapshots were taken to verify that the behavior remained the same.

## Next steps

Use the glossary as a pilot project to create the first domain package, `retain-pdf-glossaries`, and establish a template for future domain packages:
- How to write the `Cargo.toml` file.
- How to depend on the base package.
- How to use `lib.rs` as the facade.
- Where to place the tests.
- How to integrate with `retain-pdf-api`.
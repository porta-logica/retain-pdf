> English translation of [docs/ops/planning/api-reorg/20261016-入口拆包实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-入口拆包实现记录.md). The Chinese original is authoritative.

# Unpackaging Implementation Log

> Date: 2026-10-16
> Branch: `refactor/crate-ingest` (following `refactor/crate-accounts`)
> Approach:  Using the "template for unpacking a domain package" from the document [Unpacking Implementation Log for Terminology](20261016-glossary-package-splitting-implementation-notes.md);
> Order: See [Unpacking Implementation Log for the Platform](20261016-platform-package-splitting-implementation-notes.md), this one is number three in the sequence.

## What was done

The entry domain was split into a fifth domain package, `retain-pdf-ingest`, placed in `backend/packages/retain-pdf-ingest`, and is responsible for uploading PDFs: validation, page count, repair, and storage.

Following the template:
- The entire directory was moved, and `mod.rs` was renamed to `lib.rs` to act as the facade.
- Paths were changed to directly specify the package name, and the account-related parts were changed to `retain_pdf_accounts::Principal`.
- Items exported from the facade were changed to `pub`.
- `pub(crate) use retain_pdf_ingest as ingest;` was added in `rust_api` to connect the packages.
- Added to `EXTRACTED_DOMAINS`, workspace members, two stages of `Dockerfile.app`, and performed `cargo test` before merging.

The conversion of upload errors to HTTP errors (`impl From<UploadError> for AppError`), which was originally in the facade of the entry domain, was moved to the `lib.rs` file of the package.
`UploadError` is a type specific to this package and can be defined here.

## Differences from the plan: The job creation functionality was not moved in this iteration.

The entry package, as described in section 3 of the plan, includes job creation, in addition to uploading:
- `jobs/creation`
- `jobs/validation`
- `jobs/launcher`
- `jobs/snapshot_factory`
- `jobs/runtime_gateway`
- `jobs/ocr_artifact_reuse`

Only the uploading functionality was extracted this time, and job creation remains within `rust_api/services/jobs/lifecycle/`. The reason:
- The code in `lifecycle/` still depends on other parts of the job domain:
  - Depends on `jobs::deps` (6 places)
  - Schedules the entry point `jobs::runtime_gateway` (2 places)
  - `jobs::query`, `jobs::presentation`, and `jobs::facade` are used once each.
- If we move job creation into the entry package, the entry package would then depend on the job domain. However, the job domain already depends on the entry package (job creation requires uploading), creating a circular dependency.

This will be addressed when the job domain is extracted. Two possible approaches:
- Move the listed components down, and then move job creation into the entry package.
- Change the plan and assign job creation to the job package.

`submit_job` remains the only entry point for job creation, and the rule `check_job_entry_ownership` remains in place.

## Only one test PDF is kept.

- The one-page test PDF (`build_test_pdf_bytes`) is used in two places:
  - In the tests for the entry package itself.
  - In the job creation, upload, and `AppState` tests in `rust_api` (6 files in total).
- It was moved to `test_fixtures.rs` in the entry package, exported through the facade, and placed under the `test-fixtures` feature:
  - The entry package's own tests use it.
  - The `[dev-dependencies]` section of `rust_api` enables this feature, so the tests in `rust_api` also use it.
  - It is not included in production builds. The workspace uses resolver 2, which prevents features enabled in `dev-dependencies` from being included in the final build.
- The `test_support/pdf.rs` file in `rust_api` now only contains a single export line. The original `test_support::pdf::build_test_pdf_bytes` line does not need to be changed.

In the account package, the situation was different:  the test utilities themselves were part of the domain rules (access policies), and exporting them as is was acceptable. This approach is used for pure test utilities in this case.

## Architecture Check

- `EXTRACTED_DOMAINS` has been updated to include `ingest`. The dependency from entry to account was identified using the "calculate domain dependencies based on package name" rule from the previous iteration.
- **The upload boundary rule `check_upload_boundaries` has been changed to scan the entry package.** This leaves two rules that the compiler cannot enforce:
  - The use of `AppError` is not allowed in the `uploads/` directory except for `api.rs`: uploads should only return their own `UploadError`.
  - Reading environment variables is not allowed: configuration parameters must be passed in.
- The following changes are now enforced by the compiler:
  - Dependencies on the job domain, routing, `AppState`, and job runtime are not allowed: the `Cargo.toml` file for the entry package does not include these dependencies, so they cannot be referenced.
  - Access to private submodules such as `uploads::service` is not allowed from outside: these submodules are private because they are in other packages.
  - The `ingest/uploads` entry in the "models must be imported from the facade" rule: the extracted package now directly depends on `retain-pdf-core`.
- The corresponding unit tests have been rewritten to set up the entry package in a temporary directory.
- A line of code that intentionally reads an environment variable was added to the real code to check that the new scanning path detected it.
- The number of unit tests has decreased from 64 to 61: 3 tests related to dependencies on the job and routing domains, private submodules, and model facades were removed, and 4 were rewritten.

## Minor fixes: Test failures for the service provider execution were more frequent in the new package.

- After the service provider was extracted, the 19 tests for the execution engine were running simultaneously in a small test program, which put more strain on the system than the original 700+ tests in `rust_api`.
- Running the tests in parallel 5 times resulted in 2 failures, with different tests failing each time, all due to requests being marked as `ambiguous` (timeouts).
- This was due to the test connection configuration having a timeout that was too short: a connection timeout of 100 milliseconds, a read idle timeout of 200 milliseconds, for a total of 700 milliseconds. Even a local loopback connection would time out during a debugging build.
- Without fixing this, CI would occasionally fail.
- The timeout has now been increased to 1 second for the connection, 1 second for the read idle, for a total of 3 seconds, with a 2-second queue time. The same change was applied to the 5 execution engine tests in `rust_api`.
  - Only the "no retry on timeout" test needs to time out: its fake service sleeps for 2 seconds, which is longer than the read idle time, so it still times out in approximately 1 second.
  - After making this change, all 12 parallel runs passed. The test time for the service provider package increased from approximately 5 seconds to approximately 6 seconds.
- This is a test configuration change, not a code change for the execution engine, so it was made in a separate commit on this branch, without changing the commit history of the service provider branch (which would have required updating the commit hashes in subsequent branches).

## How we ensured no behavioral changes

- The three snapshots did not change.
- The function bodies were not modified; only the paths and visibility were changed.
- The total number of tests remains the same (see development log).

## Next Steps

Continue extracting files according to the order. This package does not depend on any other domain.
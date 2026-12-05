> English translation of [docs/ops/planning/api-reorg/20261016-服务商拆包实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-服务商拆包实现记录.md). The Chinese original is authoritative.

# Service Provider Domain Extraction Record

> Date: 2026-10-16
> Branch: `refactor/crate-providers` (following `refactor/crate-platform`)
> Approach: Following the "domain package extraction template" outlined in the [Glossary Domain Extraction Record](20261016-glossary-package-splitting-implementation-notes.md);
> Order: See [Platform Domain Extraction Record](20261016-platform-package-splitting-implementation-notes.md); the service provider domain should be extracted first.

## What was done

The service provider domain was extracted into a new domain package named `retain-pdf-providers` and placed in `backend/packages/retain-pdf-providers`. This package encompasses:
- The `credentials` module;
- The `model_executor` and `model_requests_api` modules;
- The `provider_probe` and `provider_api` modules for service provider connectivity and quota management.

Following the template:
- The entire directory was moved, and `mod.rs` was renamed to `lib.rs` to serve as a façade.
- Paths were updated to directly reference the package name.
- Items exported by the façade were made `pub`, while those used only within the package retained `pub(crate)`.
- In `rust_api`, `pub(crate) use retain_pdf_providers as providers;` was added.  The lines `crate::services::providers::…` in the routing and task domains were left unchanged.
- The package was added to `EXTRACTED_DOMAINS`, included in the workspace members, added two stages to `Dockerfile.app`, and the `cargo test` command was run before merging.

Dependencies were checked before extraction:
- The plan indicated that the service provider used `crate::app` in 2 places. Upon investigation, these usages were found only in tests, not in production code.
- The production code only used the base package, `retain-pdf-core`, and `retain-pdf-data`. The `ocr_provider` was already located in `retain-pdf-data` and was simply re-exported in `rust_api`.

## Test Distribution

The `model_executor` originally had 24 tests, but 5 of them could not be placed within the new package:

| Test                                          | Reason for Exclusion                                    |
|-----------------------------------------------|---------------------------------------------------------|
| Verifies execution connection setup and two-way communication without a key | Calls `validate_translation_credentials` from the task domain |
| Verifies that the execution connection only accepts `/chat/completions` | Same as above                                           |
| Verifies recovery of view retention receipts and prevents legacy recovery   | Calls `load_translation_request_recovery` from the task domain |
| Spawns a Python worker process using only local credentials                | Requires setting up the entire `AppState` and application |
| Verifies separate permissions for the internal model interface and the worker process | Same as above                                           |

These 5 tests were moved to `api_tests/model_executor.rs` in `rust_api` without changing their content:
- The original tests directly read the private `db` field of the executor. The tests now maintain their own handle to the same database.
- The test names still contain `model_executor`, but the `--test-threads=1` filter in `CLAUDE.md` still selects them.

The remaining 19 tests were kept within the package. The 40 tests for the `credentials` module and `provider_probe` originally only used the database and mock local services, so they were also moved into the package without any changes.

## Architecture Checks

- Added `providers` to `EXTRACTED_DOMAINS`.
- Removed the following rules that are now guaranteed by the compiler:
  - "External code is not allowed to access `credentials::service`": The sub-modules of the `credentials` module are private in other packages.
  - The `providers/credentials` and `providers/provider_probe.rs` entries in the "models must be imported from facades like `models::api`" rule:  The extracted package directly depends on `retain-pdf-core`.
- **Added two rules that were missed during the platform domain extraction:** Entries for fonts (`platform/fonts`) in the rules mentioned above.  After the platform domain was extracted, the directories scanned by these rules no longer existed, so the rules were effectively doing nothing and always passed. The corresponding unit tests were also removed.

## Ensuring No Change in Behavior

- No snapshots were changed.
- Function bodies were not modified; only paths and visibility were changed.
- The total number of tests remained the same: 777. The `rust_api` went from 777 tests to 718, and the service provider package contained the 59 tests that were removed (19 from the executor, and 40 from the credentials and probe modules). The 5 executor tests that were moved are now located in `api_tests`.

## Next Steps

Extract the `accounts` domain. This domain depends on the service provider, which has already been extracted, so it can directly depend on `retain-pdf-providers`.
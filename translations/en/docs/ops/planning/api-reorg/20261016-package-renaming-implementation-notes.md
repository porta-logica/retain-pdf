> English translation of [docs/ops/planning/api-reorg/20261016-包改名实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-包改名实现记录.md). The Chinese original is authoritative.

# Package Renaming Implementation Log

> Date: 2026-10-16
> Branch: `refactor/package-rename` (following `refactor/job-questions`)
> Plan: Section 3 "Naming" and Section 6, step 6.5 of the document [Modular Monolith Decomposition Plan](20261015-modular-monolith-package-splitting-plan.md)

## What was done

All 9 Rust packages have been renamed to `retain-pdf-*` according to the plan. Only the package names were changed; the directory names and executable file names remain the same:

| Directory | Original Package Name | New Package Name | New Crate Name | Executable (Unchanged) |
|---|---|---|---|---|
| `backend/api` | `rust_api` | `retain-pdf-api` | `retain_pdf_api` | `rust_api`, `retainpdf-agent` |
| `backend/packages/retain-core` | `retain-core` | `retain-pdf-core` | `retain_pdf_core` |  |
| `backend/packages/retain-data` | `retain-data` | `retain-pdf-data` | `retain_pdf_data` |  |
| `database/retain-db` | `retain-db` | `retain-pdf-db` | `retain_pdf_db` |  |
| `backend/packages/retain-config` | `retain-config` | `retain-pdf-config` | `retain_pdf_config` |  |
| `backend/packages/retain-proc` | `retain-proc` | `retain-pdf-proc` | `retain_pdf_proc` |  |
| `backend/packages/retain-jobs` | `retain-jobs` | `retain-pdf-runner` | `retain_pdf_runner` |  |
| `backend/jobs` | `retain-jobsd` | `retain-pdf-runnerd` |  | `retain-jobsd` |
| `backend/cli` | `retainpdf-cli` | `retain-pdf-cli` |  | `retainpdf` |

Specific changes:
- **`Cargo.toml`**: Package names and dependencies have been changed to the new names.
- **Rust code**: Approximately 80 files have had `use retain_core::…`, `rust_api::…`, etc., paths changed to reflect the new crate names.
- **Executable file for `backend/api`**: The `[[bin]] name = "rust_api"` section has been added, and the executable file name remains the same. This name is used in:
  - The `entrypoint-app.sh` script in Docker.
  - The desktop build script.
  - `ops/development/dev_stack.py`.
  - The desktop build process in CI.
- **Other two executable files**: `retain-jobsd` and `retainpdf` already have the `[[bin]]` section defined, so no changes were needed.
- **`cargo -p` commands**: Changed the package names in the following commands:
  - Pre-merge checks in `CLAUDE.md`.
  - The commands written at the beginning of the three snapshot files, along with the test code that generates them.
  - `backend/api/scripts/check_test_filters.py` (which runs in the Rust API Architecture CI process).
  - Commands in the README and documentation.
- **New and old package name mapping**: This is documented in `docs/core/contributing/backend.md`.

## Important Note: Log Filtering

The default log filtering for `rust_api` was originally `rust_api=info,tower_http=info`.

After changing the crate name of the library to `retain_pdf_api`, the logs emitted by the library now use the target name `retain_pdf_api::…`.
If the filtering rules are not updated, these logs will be silently filtered out. The current default is:
`retain_pdf_api=info,rust_api=info,tower_http=info`:
- `rust_api` is the target name of the executable file itself (`main.rs`).
- If the `RUST_LOG` environment variable is set, it still takes precedence.

**If you have hardcoded `RUST_LOG=rust_api=debug` anywhere, you must change it to `RUST_LOG=retain_pdf_api=debug`.**
A search of the repository did not reveal any instances of this.

## What was not changed

- **Directory names**: Not changed. Dockerfile `COPY` commands, documentation links, and paths in tests all refer to the directory names, and changing them would have significant consequences without providing any benefit.
  The documentation refers to `retain-core` and `retain-jobs` as directories.
- **Data directories**: The `rust_api/` subdirectory ( `data_root.join("rust_api")`) in the data directory is part of the data layout, not the package name, and has not been modified.
- **CI**: CI processes like `cargo test --workspace` and `cargo build --workspace --bins` do not specify packages by name and are therefore unaffected.
- **Frontend**: There is a comment in the frontend that reads `cargo test -p retain-core` ( `frontend/web/tests/platform/mock-job-payload-contract.test.mjs` line 17).
  This should now be `cargo test -p retain-pdf-core`, but it is only a comment and does not affect the execution.

## Next Steps

1. Move `AppError` ( `backend/api/src/error.rs`) and `job_loading` down and make them available to all packages that need them.
2. Pilot the glossary (terminology) refactoring and extract the first package: `retain-pdf-glossaries`.
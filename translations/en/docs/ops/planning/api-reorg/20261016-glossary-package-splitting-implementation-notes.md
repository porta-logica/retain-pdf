> English translation of [docs/ops/planning/api-reorg/20261016-术语表拆包实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-术语表拆包实现记录.md). The Chinese original is authoritative.

# Glossary Extraction Implementation Record

> Date: 2026-10-16
> Branch: `refactor/crate-glossaries` (following `refactor/api-base`)
> Plan: Step 7 of Section 6 in the [Modular Monolith Decomposition Plan](20261015-modular-monolith-package-splitting-plan.md); The order decided on 2026-10-16 was to start with the glossary as a pilot project.

## Why Start with the Glossary?

| Reason | Explanation |
|---|---|
| Small Size | 946 lines of code, with 346 lines being tests. |
| Minimal Dependencies | Once the base package is ready, it only relies on error types, the database, and shared models. |
| Low Usage | Only used when creating tasks to parse the terminology. |

By starting with the glossary, we can establish a template for "extracting a domain package" that can then be followed for other domains.

## What Was Done

**New Package: `retain-pdf-glossaries`**, located in `backend/packages/retain-pdf-glossaries`:
- **Code:** The entire `services/glossaries/` directory was moved.
  - `mod.rs` was renamed to `lib.rs`, which serves as the package's public interface.
  - The sub-modules `api`, `csv`, `entries`, and `records` remain private.
  - Items exported from the interface were changed from `pub(crate)` to `pub`.
- **Dependencies:** Only the base package `retain-pdf-api-base`, `retain-pdf-core`, `retain-pdf-data`, and `csv` are dependencies.
  It does not use anything from `rust_api` (e.g., `AppState`, `services`, `routes`), which is guaranteed by the compiler.
- **Paths:** `crate::error`, `crate::db`, and `crate::models` were changed to directly reference the corresponding package names.

**Tests Were Also Moved Into the Package:**
- The original 11 tests used the `rust_api` testing framework to set up a complete `AppState`, but only the database portion was actually used.
- Now, a `Db` is created directly in a temporary directory for the tests. The test content itself has not been changed.

**Integration with `rust_api`:**
- In `services/mod.rs`, the line `pub(crate) use retain_pdf_glossaries as glossaries;` was added.
- No changes were needed in the routing, task creation, or `api_tests` files, specifically the lines referencing `crate::services::glossaries::…`.
- The routing import whitelist remained unchanged.

**Architecture Checks:**
- A new list called `EXTRACTED_DOMAINS` was added to track domains that have been extracted into separate packages. For domains in this list, the `check_domain_facades` function performs three checks:
  1. There should not be a directory for the domain under `services/`, to prevent code from being inadvertently written back into the extracted package.
  2. `services/mod.rs` must contain the line that imports the extracted package (e.g., `pub(crate) use retain_pdf_glossaries as glossaries;`).
  3. The package's `lib.rs` file should not contain `pub mod <module_name>;`.
- Two unit tests were added; a deliberate `pub mod api;` was added to the actual code to trigger an error, which was caught by the tests. A total of 62 unit tests were executed.
- Two rules that previously enforced internal aspects of the glossary package were removed, as these are now guaranteed by the compiler:
  - "Accessing `glossaries::csv`, `entries`, or `records` from outside the package is not allowed": These sub-modules are inherently private in other packages.
  - "Models must be imported from `models::api` and similar interfaces": The extracted package directly depends on `retain-pdf-core`.
- The domain dependency direction remains the same, with `jobs → glossaries` still listed in the registry.

**Deployment:**
- The new package was added to the workspace members.
- The `Dockerfile.app` includes `COPY` commands for the new package in both stages.
- The `cargo test` command (as defined in `CLAUDE.md`) was updated to include `-p retain-pdf-glossaries` before merging.

## Template for Extracting a Domain Package

The following steps should be followed for other domains:

1. **Confirm Dependencies:** Besides tests, the domain should only depend on the base package, `retain-pdf-core`, `retain-pdf-data`, and any already extracted packages.
   If it depends on anything else, move that dependency down a level first.
2. **Move Code:** Use `git mv backend/api/src/services/<domain> backend/packages/retain-pdf-<domain>/src` and rename `mod.rs` to `lib.rs`.
3. **Change Paths and Visibility:**
   - `crate::error` → `retain_pdf_api_base::error`
   - `crate::job_loading` → `retain_pdf_api_base::job_loading`
   - `crate::db` → `retain_pdf_data::db`
   - `crate::models` / `config` / `storage_paths` → `retain_pdf_core::…`
   - Change the visibility of items exported from the interface to `pub`.
4. **Modify Tests:** For tests that only use the database, create a `Db` directly. For tests that require the entire `AppState`, keep them in the `api_tests` directory within `rust_api`.
5. **Integrate:** Add a dependency to the extracted package in `rust_api` and add the line `pub(crate) use retain_pdf_<domain> as <domain>;` in `services/mod.rs`.
6. **Register:**
   - Add the domain to the `EXTRACTED_DOMAINS` list.
   - Remove any checks that previously enforced internal aspects of the domain package.
   - Add the package to the workspace members, the `Dockerfile.app` copy commands, and the `cargo test` list in `CLAUDE.md`.
7. **Run All Checks:** Ensure that none of the snapshots have changed.

## Next Steps

According to the plan, the following domains will be extracted next:
1. Platform (platform)
2. Ingest (ingest)
3. Files (files)
4. Providers (providers)
5. Accounts (accounts)
6. Library (library)
7. AI
8. Jobs (jobs) - to be extracted last.

Before extracting each domain, it's necessary to identify any remaining dependencies on `rust_api`:
- **Platform:** Uses `crate::runtime` (12 locations).
- **Providers:** Uses `crate::app` (2 locations).

These dependencies need to be moved down a level first.
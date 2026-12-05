> English translation of [docs/ops/planning/api-reorg/20261017-书库拆包实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261017-书库拆包实现记录.md). The Chinese original is authoritative.

# Record of Library Domain Extraction

> Date: 2026-10-17
> Branch: `refactor/crate-library` (following `main` at 87c8320a)
> Approach: "Template for extracting a domain package," as described in the [record of term table extraction implementation](20261016-glossary-package-splitting-implementation-notes.md);
> Previous step: See [record of task domain extraction implementation](20261017-task-package-splitting-implementation-notes.md)

## What was done

The library domain was split into a ninth package, `retain-pdf-library`, located in `backend/packages/retain-pdf-library`. It handles the following:

- Books, bookshelves, and collections;
- Documents (cover, thumbnail, metadata suggestions);
- Full-text search;
- Conversations;
- Merged reading.

With this, all 9 domains have been split into packages. The `services/` directory in `rust_api` is now empty, except for the `services/mod.rs` file that aggregates them.

Following the template:

- The entire directory was moved, and `mod.rs` was renamed to `lib.rs` to serve as the facade.
- Paths were changed to directly reference the package names:
  - Base package: `retain_pdf_api_base`;
  - `retain_pdf_core`, `retain_pdf_data`;
  - Other domains: `retain_pdf_jobs`, `retain_pdf_files`;
- Items exported by the facade were changed to `pub`.
- In `rust_api`, `pub(crate) use retain_pdf_library as library;` was added to import the package, and the original `crate::services::library::…` lines in the routes were unchanged.
- `EXTRACTED_DOMAINS`, workspace members, two stages of `Dockerfile.app`, and the `cargo test` results before merging were added.

Dependencies and `ALLOWED_DOMAIN_DEPENDENCIES` are registered as before (library → file, task), so no changes were needed. Since both are now packages, no formal code from the library needs to be moved outside the package.

## How testing was handled

The library originally had 72 tests, all of which were moved into the package. None were left in `rust_api`.

Three tests were moved along with the package. These were the "library view and task view parity" tests (from `jobs_view_parity_tests.rs`), which were moved from the task domain during the task extraction. They now use the temporary library and mock renderer from the `test-fixtures` feature of the task package: enable this feature in the `[dev-dependencies]` section of the library package.

Two other tests used utilities that were originally in `rust_api` but could not be referenced by the library package. These utilities were moved to the `test_fixtures` feature of the base package (`retain-pdf_api-base`):

| Utility | Originally located in | Used by |
|---|---|---|
| `project_venv_bin`: Finds executable files in the project's Python environment | `test_support/python.rs` | Build tests for merged reading (uses real Python); rust_api's executor, translation debugging, and merged reading tests |
| `minimal_pdf_bytes`: A one-page PDF with a specified size | `api_tests/jobs_common.rs` | Source for merged reading, reading tests; used in 34 places in `rust_api` |

- The original location in `rust_api` was changed to a re-export ( `pub(crate) use retain_pdf_api_base::test_fixtures::…`), and the original calls were unchanged.
- `project_venv_bin` finds the warehouse root directory using `CARGO_MANIFEST_DIR`. The base package directory is one level deeper than `rust_api`, so `../..` was changed to `../../..` to find the same location.
- A formal build was checked: `cargo tree -e normal,features` shows that `rust_api` only has the `default` feature enabled for each package, not `test-fixtures`.

Additionally, the `crate::job_loading` re-export, which was no longer used in `rust_api`, was removed. All code that used it was in the `services` directory, which is now in the domain package. You can now directly write `retain_pdf_api_base::job_loading`.

## Architecture Check

Before this, the library's rules were converted to logical paths. This time, only three changes were made:

- `DOMAIN_MOUNTS["library"]` now points to the package.
- `EXTRACTED_DOMAINS` was updated to include `library`.
- `services/mod.rs` was updated to include the package.

The rules passed the self-check without any issues. The rule that only allowed `crate::` references was changed to also allow package names during the task extraction, so there are no new changes this time.

**We intentionally wrote violations of the rules in the actual library package, using the current writing style of the package.** When temporarily copying the code, 10 files were modified, and each violation was reported:

- `AppState`;
- Path generation for products ( `retain_pdf_core::storage_paths::resolve_*`, in two files);
- Models exposed through the facade (`retain_pdf_core::models::job`);
- Direct reading of `job.request_payload`;
- Task launching (`deps.launcher.runtime.launch`);
- Library dependency on `retain_pdf_providers` (not allowed in the domain direction);
- Usage of `retain_pdf_runner::job_runner`;
- Progress not using the shared view (`book_projection/live.rs` writes `progress_total`);
- Readiness determination in the presentation layer (`book_projection/metadata.rs`).

## Frontend

- The frontend does not have any tests or code that references files in `services/library` (searched the `frontend/` directory before the move).
- The frontend team has been notified of the change.

## Ensuring No Behavioral Changes

- The three snapshots have not changed.
- Function bodies have not been modified; only the paths and visibility have changed.
- The total number of tests remains the same:
  - Before extraction, `rust_api` had 482 unit tests.
  - Now, `rust_api` has 410 unit tests, and the library package has 72 unit tests.

## Next Steps

The 7th step of the package extraction plan is complete. Next:

- The frontend team has said "we can switch to using the new link," so the links returned by the backend will be changed to the new address. We will first review with the frontend team which fields need to be changed.
- Step 8: Interface registry + automatic generation of the interface directory.
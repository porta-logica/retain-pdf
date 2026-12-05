> English translation of [docs/ops/planning/api-reorg/20261016-文件拆包实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-文件拆包实现记录.md). The Chinese original is authoritative.

# Implementation Log for File Domain Extraction

> Date: 2026-10-16
> Branch: `refactor/crate-files` (following `main` at 96fd7f2d, with the previous 6 extraction branches merged and pushed)
> Approach: Based on the "template for extracting a domain package" in the [Glossary Extraction Implementation Log](20261016-glossary-package-splitting-implementation-notes.md);
> Order: See the [Platform Extraction Implementation Log](20261016-platform-package-splitting-implementation-notes.md), this is the fourth file.

## What was done

The file domain was extracted into the sixth domain package, `retain-pdf-files`, and placed in `backend/packages/retain-pdf-files`. It handles the following:
- Product listings and packaging (`artifacts`): registration, packaging, naming rules, display;
- On-demand generated derived products (`derived_artifacts`): linearized PDFs, previews, bilingual PDFs, Word documents;
- Ensuring that each product is generated only once (`download_generation`);
- Download file names (`download_names`).

Following the template:
- The entire directory was moved, and `mod.rs` was renamed to `lib.rs` as the facade.
- Paths were changed to directly reference the package name:
  - `retain_pdf_api_base::error`, `retain_pdf_api_base::job_loading`;
  - `retain_pdf_core::models`, `retain_pdf_core::storage_paths`;
  - `retain_pdf_data::db`;
- Items exported from the facade were changed to `pub`. Fields and methods used by `rust_api` were also changed to `pub`:
  - `LayoutDocxOptions::dpi`, `cache_suffix`;
  - `BookImageKind::file_name`, `width_px`;
  - The two fields and two constructors of `DerivedArtifactDeps`;
  - The `Diagnostics` returned by `run_supervised` and its `error`;
- In `rust_api`, `pub(crate) use retain_pdf_files as files;` was added. The original `crate::services::files::…` line was not changed in `Task`, `Book`, and `AppState`.
- Added to `EXTRACTED_DOMAINS`, workspace members, two stages of `Dockerfile.app`, and ran `cargo test` before the merge.

Dependencies were checked before extraction:
- Only depends on the base package, `retain-pdf-core`, and `retain-pdf-data`. Does not depend on other domains, so `ALLOWED_DOMAIN_DEPENDENCIES` does not need to be changed.
- External packages used: `fastrand`, `libc`, `serde_json`, `tokio`, `walkdir`, `zip`, with versions matching those in `rust_api`.

## Architecture Check

The file domain is the primary object for product path rules. Previously, several rules directly referenced paths like `services/files/...`. After extraction, these paths no longer exist, and if not updated, the rules would silently pass without checking (as happened in the platform extraction). This time, each rule was updated to reference the package:

| Rule | Original Check | Current |
|---|---|---|
| Check artifact path ownership (`check_artifact_path_ownership`) | `services/files/artifacts` and `services/files/derived_artifacts` are exported and can be referenced. | Instead, check the file package: only `src/artifacts` and `src/derived_artifacts` within the package can be referenced. Download file names, duplicate generation prevention, and the facade are not allowed. The `KNOWN_ARTIFACT_PATH_READERS` list has not changed. |
| Check artifact boundary layer (`check_artifact_boundary_layer`) | `services/files/artifacts/` should not use `crate::ocr_provider` or contain original service provider field names. | Changed to check the `src/artifacts/` directory within the file package. The same 5 files are checked. Both `retain_pdf_data::ocr_provider` and original service provider field names are considered valid. |
| Check shared artifact presentation (`check_shared_artifact_presentation`) | `services/files/artifacts/presentation` should not access tasks, books, databases, file systems, or subprocesses. | Changed to check `src/artifacts/presentation` within the file package. The prohibited terms remain the same. |
| Check service model facade boundaries (`check_service_model_facade_boundaries`) | `services/files/artifacts` and `derived_artifacts` can only use `use crate::models::{api,domain,request}`. | Removed these lines. The package uses `retain_pdf_core::models`, and this rule only recognizes `crate::models`. Other packages are treated similarly. |
| Check downloads do not generate artifacts (`check_downloads_do_not_generate_artifacts`) | `downloads.rs` should not use `crate::services::files::derived_artifacts`. | Removed this term. The submodule is private in another package, and the compiler already prevents this. |

After the changes:
- Intentionally introduced violations into the real code:
  - The file package's `download_names.rs` file referenced a product path, which triggered an error.
  - Writing in `derived_artifacts/word.rs` did not trigger an error because it is exported.
  - `presentation.rs` referencing the database triggered an error.
  - `registry.rs` using `ocr_provider` and original service provider field names triggered an error.
- This confirms that the new paths are referencing the actual files.
- The number of unit tests increased from 61 to 62:
  - Added a new test: "Modules outside the exported modules in the file package should not be referenced in paths."
  - Updated the paths in the existing tests to reference files in the package located in a temporary directory.
  - The unit test tool `check_sources` now supports keys starting with `packages/` and writes domain packages to the temporary directory.

Note: Violations written after the `#[cfg(test)]` attribute are not considered. The checker removes test code, which has always been the behavior.

## Frontend

- The frontend did not test reading source files from this domain. Only 3 comments reference the old path in `download_names.rs`.
- Its new location is `backend/packages/retain-pdf-files/src/download_names.rs`, and the frontend has been informed of this change.
- In the last push, one frontend test failed because it directly read a backend file that had been moved. From now on, before moving a file, search for the path in `frontend/`.

## Ensuring Consistent Behavior

- The three snapshots have not changed.
- Function bodies have not been modified, only paths and visibility have changed.
- The total number of tests has not changed (see development log).

## Next Steps

Following the order, the next domain to be extracted is AI (ai). After extracting AI, the next domain is Tasks (jobs). Before extracting Tasks, pause and evaluate the costs and benefits of extraction versus not extracting. Also, determine which package the Task domain should belong to (see [Entrance Domain Extraction Implementation Log](20261016-entry-point-package-splitting-implementation-notes.md)).
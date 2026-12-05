> English translation of [docs/ops/planning/translation-package/20261017-翻译包搬家实现记录.md](../../../../../../docs/ops/planning/translation-package/20261017-翻译包搬家实现记录.md). The Chinese original is authoritative.

# Translation Package Refactoring: Implementation Log (Step 2)

Branch: `refactor/translation-pkg`. According to step 2 of the [Translation Package Refactoring Plan](20261017-Translation%20Package%20Modularization%20Plan.md), this step involves moving the entire translation library into a separate package.

Following step 1 ([Decoupling the Base Package and Dependencies](20261017-Base%20Package%20and%20Dependency-Decoupling%20Implementation%20Notes.md)), the translation library no longer imports the pipeline. This step is purely a code refactoring and package relocation.

User determined on 2026-10-17: **The translation tests will remain in their original location** (`backend/pipeline/devtools/tests/translation`), as they are dependent on the `devtools` environment, including the fix scripts, `promptfoo`, single-block replay, and `conftest.py`. A desktop package build will be run before the merge (can only be triggered by pushing to `main`, see below).

## What Was Moved

The following files and directories were moved using `git mv` to `backend/translation/retainpdf_translation/`: `artifacts/`, `core/`, `llm/`, `prompts/`, `public/`, `services/`, `workflow/`, `prompt_loader.py`. The `translate/README.md` file was moved to `backend/translation/README.md`.

The following files remain in `backend/pipeline/retainpdf_pipeline/translate/`: the worker shell (`__init__.py`, `__main__.py`, `entrypoints/`, `translation_stage.py`), along with a `README.md` file explaining the purpose of the shell. The `python -m retainpdf_pipeline.translate` command, which is used to start the Rust application, remains unchanged.

A new package, `backend/translation` (`retainpdf-translation`), has been created:

- Dependencies: `retainpdf-base`, `retainpdf-math`, `requests`, `urllib3`, `PyMuPDF` (for domain inference and reading the first few pages of the PDF source). The versions are consistent with the pipeline.
- `package-data`: `retainpdf_translation.prompts` includes `*.txt` files (originally listed in the pipeline's `pyproject.toml`), and the schema for QA reports.
- `tests/test_package.py`: This test file does not import the pipeline, ensures that the `public` module can be imported even when it's not accessible from the pipeline, and verifies that all prompts can be read.

## Reference Changes

Approximately 430 files had their references to `retainpdf_pipeline.translate.<library_directory>` replaced with `retainpdf_translation.<...>`.  References with the `backend/` prefix were also replaced. Relative paths without prefixes were reviewed individually. Historical planning documents and development logs were not modified.

In Rust:
- Two `include_str!` directives in `retainpdf-core/models/input/translation.rs` (only within `#[cfg(test)]`, so it doesn't affect Docker builds) were replaced.
- An embedded Python import in `api_tests/model_executor.rs` was replaced.
- Three files had their Python path references in comments modified: `retainpdf-core/storage_paths/job_paths.rs`, `retainpdf-jobs/reports/usage/mod.rs`, and `retainpdf-providers/provider_probe/deepseek.rs`.
- All other instances of `retainpdf_pipeline.translate` in Rust refer to worker modules and were not modified.

## Architectural Enforcement

The translation rules in `check_pipeline_architecture.py` originally used `retainpdf_pipeline/translate/` as the root and `retainpdf_pipeline.translate.` as the module prefix. Simply replacing strings was insufficient: the hierarchical rules only checked imports that started with `"retainpdf_pipeline.translate."`. After the replacement, all internal imports were changed to `retainpdf_translation.`, which would have silently passed the checks. The following modifications were made:

- `common.py`: Added `TRANSLATION_PACKAGE_ROOT`.  `rel()` calls for files outside the pipeline were modified to be relative to `backend/`.  Therefore, the list of files registered by path (payload fields, original reading points, duplicate pairings) for the translation package now includes `translation/retainpdf_translation/...`.
- `translation_rules.py`: `TRANSLATION_ROOT` now points to the translation package, and a new `TRANSLATION_SHELL_ROOT` was added for the worker shell. The package root only allows `__init__.py` and `prompt_loader.py`. The shell root only allows `__main__.py`, `README.md`, `entrypoints/`, and `translation_stage.py`. The layer rules for `entrypoints` now apply to the `entrypoints/` directory within the shell.
- The hierarchical rules and workflow sub-package rules now recognize the `retainpdf_translation.` prefix. The lazy loading check for `public/` now checks for eager imports of `retainpdf_translation.`.
- `check_translation_library_self_contained`: The translation package is not allowed to import anything from `retainpdf_pipeline.*` (including the shell).
- The list of prohibited OCR providers now includes `retainpdf_translation`. The scanning range for rendering/OCR separation checks and decision-diff checks now includes the translation package.
- The stage contract duplication check (`stage_contract_duplicates.py`) scans both packages and recognizes two module names (the rendering module copies the payload contract from the translation package, and the translation package copies the document schema's vocabulary).
- The `TRANSLATION_RENDERING_IMPORT_EXCEPTIONS` list, which contained exceptions for rendering preloading, has been cleared as those exceptions are no longer applicable.

**Intentional Violations for Testing:** Eight intentional violations (resulting in 10 errors) were introduced into the real code to test the validation process: the translation package imports rendering, the payload layer imports workflow, the memory layer imports provider_runtime, a file is added to the shell, rendering directly imports the translation core, the OCR provider imports the translation package, the translation package directly contains `should_translate`, and a copy of the `BLOCK_CLASSES` from the translation package is modified. Each violation was detected, and the gate passed after the violations were removed.

## Packaging

The translation package was added to the following locations, following the list in step 1: `uv workspace` and `lock` (only added `retainpdf-translation`), Docker (copied `pyproject.toml` to the `uv export` location and installed the source code using `pip install --no-deps` before the pipeline), desktop packages for three platforms (installed before the pipeline; added self-checking imports for Windows; added an assertion to `test_desktop_release_build_contracts.py` to ensure the translation package is installed), CI (added import checks and a "Translation package tests" step), `PYTHONPATH` in `dev.sh`, required files for source archiving, independent run checks (import and read a prompt to confirm the prompt is included in the wheel), and `resolve_backend_source.py`. The dependency report was regenerated (the pipeline now has a dependency on `retainpdf-translation`).

## Desktop Packaging

The desktop packaging workflow (Build Desktop Packages) is a reusable workflow that is only invoked by Prebuild Release Candidates (triggered by pushing to `main`, and only recognizes `main` for manual triggers) and release deployments. It cannot be run independently on branches. To verify, push to `main` and then monitor the three platforms in the Prebuild Release Candidates.

## Verification

See the development log `docs/ops/devlog/2026-10.csv` for the `refactor/translation-pkg` entry.
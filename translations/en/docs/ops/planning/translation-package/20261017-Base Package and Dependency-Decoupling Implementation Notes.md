> English translation of [docs/ops/planning/translation-package/20261017-底座包与断依赖实现记录.md](../../../../../../docs/ops/planning/translation-package/20261017-底座包与断依赖实现记录.md). The Chinese original is authoritative.

# Decoupling the Translation Package and Implementing Dependency Management (Step 1)

Branch: `refactor/translation-pkg-prep`.  Following Step 1 of the [Translation Package Decoupling Plan](20261017-Translation%20Package%20Modularization%20Plan.md):  The file locations remain the same.  The goal is to first ensure that the core translation library no longer imports other parts of the pipeline.

## What was moved

| Original Location (`backend/pipeline/retainpdf_pipeline/…`) | New Location |
|---|---|
| `services/pipeline_shared/contracts.py` | `backend/base/retainpdf_base/contracts.py` |
| `services/pipeline_shared/events.py` | `backend/base/retainpdf_base/events.py` |
| `services/pipeline_shared/io.py` | `backend/base/retainpdf_base/io.py` |
| `foundation/config/paths.py` | `backend/base/retainpdf_base/paths.py` |
| `foundation/config/output_layout.py` | `backend/base/retainpdf_base/output_layout.py` |
| `foundation/shared/local_env.py` | `backend/base/retainpdf_base/local_env.py` |
| `foundation/shared/stage_specs.py`'s `resolve_credential_ref` | `backend/base/retainpdf_base/credentials.py` |
| `services/pipeline_shared/direct_typst_math.py` | `backend/math/retainpdf_math/direct_typst.py` |

All files were moved using `git mv`, preserving the history.  Only `summary.py` remains in `services/pipeline_shared/`: it needs to read the OCR normalization report and stays within the pipeline.

All references to the moved files were updated to the new locations (approximately 90 files: pipeline, devtools, `tests/performance`, documentation).  No redirects were created.
The `foundation/config/__init__.py` file originally passed out constants from `paths` by value.  This layer remains, but the source is now `retainpdf_base.paths`.

## Important Considerations

- **The local key directory cannot move with the files.** The `local_env` originally used `Path(__file__).parents[3] / ".env"`, which resolves to `backend/pipeline/.env`.  When moved to `backend/base/retainpdf_base/`, the same path would resolve to `backend/.env`.  It has been changed to `parents[2] / "pipeline" / ".env"`, which still resolves to `backend/pipeline/.env` (this is where `.gitignore`, documentation, and frontend build scripts are located), and is now fixed in `backend/base/tests/test_base.py`.
- **The method of finding the repository root from the file location is not affected:**  It searches for `backend/pipeline` and `contracts` from the file location, and it will still find them under `backend/base`.

## Base Package

`backend/base` (`retainpdf-base`), a UV workspace member, only depends on the standard library.
The `test_base_only_depends_on_the_standard_library` check ensures that it does not import any `retainpdf_*` packages.  The pipeline depends on it.

In addition to the list from the `retainpdf-math` packaging, the following were included:
- `backend/pyproject.toml`, `backend/pipeline/pyproject.toml`, `backend/uv.lock` (re-locked, with only `retainpdf-base` added)
- Docker image:  The `pyproject.toml` file is copied to `uv export`, and the source code is installed before the pipeline using `pip install --no-deps`.
- Desktop packages for three platforms: installed from source before the pipeline (`--no-deps`); the Windows import check includes `retainpdf_base`;
  `test_desktop_release_build_contracts.py` includes an assertion that the base package is installed first.
- CI: The import check includes `retainpdf_base`, and a "Base package tests" step is added.
- `ops/development/dev.sh`'s `PYTHONPATH`, required files in `ops/release/build_source_archive.py`,
  import checks in `ops/release/check_standalone.py`, `.github/scripts/resolve_backend_source.py`
- The requirements generation script automatically excludes workspace packages, so no changes are needed; the dependency report is regenerated.

## Gatekeeper

The `check_pipeline_architecture.py` script now includes `check_translation_library_self_contained`:  All files under `translate/` (except for the worker shell: `__main__.py`, `entrypoints/`, `translation_stage.py`) are not allowed to import anything from `retainpdf_pipeline.translate` or any other `retainpdf_pipeline.*` package, nor are they allowed to import the shell itself.  The rules are defined in `translation_rules.py` as `TRANSLATION_WORKER_SHELL` and `TRANSLATION_SHELL_MODULES`.
The `test_translation_layer_gate.py` script includes 8 test cases (allowing the base package, the math package, and the translation itself; rejecting `stage_specs`, `render`, and the shell; the shell itself can depend on the pipeline).

In `translation_boundaries.py`, the workflow sub-package rules originally recognized the prefix `retainpdf_pipeline.services.pipeline_shared.`, which has been changed to recognize `retainpdf_base.`.

## Verification

See the development log in `docs/ops/devlog/2026-10.csv` for the `refactor/translation-pkg-prep` entry.

## Next Steps

Step 2: Move everything to the new location, as outlined in the plan.
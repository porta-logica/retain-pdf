> English translation of [docs/ops/planning/translation-package/20261017-翻译拆包规划.md](../../../../../../docs/ops/planning/translation-package/20261017-翻译拆包规划.md). The Chinese original is authoritative.

# Translation Refactoring: Creating a Separate Package - `retainpdf-translation`

2026-10-17 User suggestion: Create a separate package for the translation functionality.  All future translation-related maintenance should be focused on this single package. The package name should be `retainpdf-translation`.
( `import retainpdf_translation` , directory `backend/translation` ), following the same naming convention as existing Python packages like `retainpdf-math`, `retainpdf-pipeline`, and `retainpdf-ai-service`.

## Current Structure (Before Refactoring)

The translation code resides in `backend/pipeline/retainpdf_pipeline/translate/`, consisting of approximately 300 files and 45,000 lines of code. It is a subdirectory within the pipeline package.
The boundaries are already reasonably well-defined:

- Other parts of the pipeline use the translation functionality. 21 files use the `translate.public` interface, and there are two direct imports.
  The lines marked "Duplicated from translate..." in the `render` code are comments; the code has already been copied, and it's not a dependency.
- The translation library has very few external dependencies. After removing the entry points, the core translation library only relies on 7 components from the pipeline: stage events (`emit_stage_progress`, `emit_stage_transition`), JSON serialization, three functions from `direct_typst_math`, the cache directory (`paths`), the `artifacts` directory name (`output_layout`), reading local secrets (`local_env.get_secret`), and parsing `credential_ref`.

## How to Split

**The command to start the translation process using Rust will remain unchanged.** Rust uses `python -m retainpdf_pipeline.translate --spec …` to launch the translation worker. This module name is defined in the process contract in `retainpdf-runner` (`job_runner/process_contract.rs`, `worker_process.rs`, and `retainpdf-data`'s `worker_command/entrypoints.rs`). Therefore, `retainpdf_pipeline/translate/` will remain as the worker shell:

| Stays in the Pipeline (Worker Shell) | Moves to `retainpdf-translation` (Translation Library Core) |
|---|---|
| `__main__.py`, `entrypoints/` (the translate-only worker reads `translate.spec.json`, creates task directories; `from_ocr_pipeline` is for the entire OCR → translation → rendering process), `translation_stage.py` | `core/`, `services/`, `llm/`, `workflow/`, `artifacts/`, `public/`, `prompts/`, `prompt_loader.py`, and the tests for the translation functionality |

The worker shell can depend on any part of the pipeline. The core translation library only depends on itself, the base package, and the math package.

**Code that is used by both will be moved to a new location and will not be duplicated within the translation package.** The OCR and rendering components also use the same 7 components (`events` - 34 files, `io` - 15 files, `paths` - 11 files), so duplication would create conflicting rules.  Following the principle of "moving code used by both to a common location":

- `direct_typst_math.py` is related to math formulas, so it will move to the math package `retainpdf_math.direct_typst`.
- Everything else will move to a new base package `retainpdf-base` (`backend/base`, `import retainpdf_base`): `contracts`, `events`, `io` (originally in `services/pipeline_shared/`), `paths`, `output_layout` (originally in `foundation/config/`), `local_env` (originally in `foundation/shared/`), `credentials` (originally in `stage_specs.resolve_credential_ref`). This new base package will only depend on the standard library.

The dependencies after the split will be:

```text
retainpdf-pipeline ──> retainpdf-translation ──> retainpdf-base
        │                       └──────────────> retainpdf-math
        ├──> retainpdf-base
        └──> retainpdf-math
```

## Two-Step Process

1. **Break Dependencies in Place** (branch `refactor/translation-pkg-prep`): Create the base package, move shared modules to the base package and the math package, and update all references accordingly.
   The file locations will remain the same, and a new gatekeeper (`check_translation_library_self_contained`) will be added:  The core of the translation library must not import anything from other parts of the pipeline or from the worker shell.  After this step, the second step will be a simple move.
2. **Move Everything** (branch `refactor/translation-pkg`): Use `git mv` to move the code to `backend/translation/retainpdf_translation/`, and replace `retainpdf_pipeline.translate.<library core>` with `retainpdf_translation.<…>` (approximately 500 files, including tests and `tests/performance`).  No compatibility layers will be left behind for the old path, as that's the standard practice when removing shim code. The following also need to be updated:
   - Rust: `retainpdf-core`'s `models/input/translation.rs` uses `include_str!` to read `control_context.py` and `model_wire.py` to verify values; the embedded Python snippets in `api_tests/model_executor.rs` import the `llm` module from the translation library.
   - Architecture Checks: Update module prefixes and the `TRANSLATION_ROOT` in files like `translation_rules.py`.
   - Packaging: Follow the checklist from the `retainpdf-math` packaging (b9c2cdd0): uv workspace, Docker, desktop packages for three platforms, source archives, independent running checks, `dev.sh`, CI import checks and test steps, the path for `run_translation_tests.py`, and package data for the prompts.
   - CLAUDE.md: Update the path mentioned in "What to run after changing `translate/`".

Note: The Rust base package is called `retainpdf-api-base` (`AppError`, `job_loading`), and it is different from the Python base package `retainpdf-base` in this context.

## Things That Will Not Change

- The command to start the translation worker, the stage specifications, the stdout protocol, the event protocol, and the translation output protocol will remain unchanged.
- The frontend will not be affected: There are no places in the `frontend/` directory that read these source code paths (a full `git grep` of the entire repository will be performed before moving the code).

## The Cost of Clarity

- The statement "only maintain the translation package" is not entirely accurate: OCR, rendering, and the Rust task orchestration remain, and the translation package's input (`document.v1`) and output manifest protocols still need to be aligned with them.  The result of the refactoring is: boundaries are enforced by the packages, translation tests can be run independently, and changes to the translation functionality only require modifications to a single directory.
- Step 2 will conflict with any ongoing translation branches. As of 2026-10-17, only `fix/translation-label-and-musing` has modified 2 files in the `translate/` directory. It is best to perform step 2 after this branch is merged or abandoned.
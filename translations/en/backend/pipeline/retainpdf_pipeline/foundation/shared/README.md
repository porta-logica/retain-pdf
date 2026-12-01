> English translation of [backend/pipeline/retainpdf_pipeline/foundation/shared/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/foundation/shared/README.md). The Chinese original is authoritative.

# Shared Module Explanation

The `retainpdf_pipeline/foundation/shared` module contains foundational capabilities that are used by various stages of the pipeline.

This module does not implement OCR, translation, or rendering logic. Instead, it focuses on centralizing common functionalities to avoid redundant definitions of paths, environment variables, and default parameters across multiple scripts.

## Main Files

- `job_dirs.py`:
  Responsible for parsing and validating the standard job directory structure: `source/ocr/translated/rendered/artifacts/logs`.
- Key reading (formerly in `local_env.py`) has been moved to the base package `retainpdf_base.local_env`, with the default directory being `backend/pipeline/.env/`.
- Prompt templates and loading (`prompt_loader.py`, `prompts/`) are located in the `retainpdf_translation` package.
- `stage_specs.py`:
  Defines schema constants and a JSON loader for stage specifications; `credential_ref` parsing is handled in `retainpdf_base.credentials`.
- `structured_errors.py`:
  Converts worker failures into structured errors (`run_with_structured_failure`), allowing Rust to display the failure reason in a structured format.
- `tee_output.py`:
  Writes the worker's standard output and standard error to log files simultaneously.

## Position in the Overall Flow

The `foundation/shared` module serves as a foundational layer for all other layers:

- Stage workers and orchestration layers use it to parse specifications, credential references, and the standard task directory.
- OCR provider implementations use it to read tokens, environment configurations, and output paths.
- The rendering layer uses it to read font, compression, and layout parameters.
- The Rust/Python orchestration layer uses it to parse `job_root/specs/*.spec.json`.

## Important Convention

The `foundation/config/layout.py` file contains a section for "process-level configurable parameters," such as:

- `BODY_FONT_SIZE_FACTOR`
- `BODY_LEADING_FACTOR`
- `INNER_BBOX_SHRINK_X/Y`

These parameters can be modified at runtime using `apply_layout_tuning(...)`.

This is convenient for the CLI, but it also means:

- When running multiple tasks within the same process, be mindful of potential parameter interactions.
- If further decoupling is desired, this layer is a key area for further refinement.

## Stage Spec and Credential Conventions

Currently, all stage workers are unified under (Rust command construction, see `backend/packages/retainpdf-data/src/worker_command/entrypoints.rs`):

`<python> -m retainpdf_pipeline.<stage_module> [subcommand] --spec <job_root>/specs/<stage>.spec.json`

The `stage_specs.py` file currently maintains the following schema versions:

- `normalize.stage.v1`
- `translate.stage.v1`
- `render.stage.v1`
- `provider.stage.v1`
- `book.stage.v1`

Additional conventions:

- The spec is a stable data contract between Rust and Python, avoiding reliance on long CLI flag concatenations.
- Credentials are not directly written into the spec JSON.
- The spec only includes `credential_ref`.
  - `env:RETAIN_TRANSLATION_API_KEY`
  - `env:RETAIN_MINERU_API_TOKEN`
- Python workers consistently retrieve the actual values at runtime using `resolve_credential_ref(...)`.
- The Rust main workflow now requires the `--spec` argument when calling workers.
- Local development entry points are also driven by stage specifications.

## Usage Recommendations

- For new code, use the configurations split by responsibility within the `foundation/config/` directory.
- Avoid manually constructing `output/<job-id>/...` paths in higher-level scripts; prioritize using `job_dirs.py` instead.
- Python workers should only consume stage specifications and should not expose business-specific long parameter entry points.
- If you are developing a stage worker, prioritize adding/consuming schemas from `stage_specs.py` rather than expanding CLI parameters.
- Avoid scattering key reading logic within business code; prioritize using `retainpdf_base.local_env` instead.
- Avoid hardcoding prompts within business modules; place them in the `prompts/` directory of the translation package and use its `prompt_loader.py`.
> English translation of [backend/pipeline/README.md](../../../../backend/pipeline/README.md). The Chinese original is authoritative.

```
# Pipeline Overview

The `pipeline/` directory contains the scripts for the entire "PDF -> OCR -> Translation -> Layout Preservation and Rendering" process.

**Each stage in the production environment is started using Rust with `python -m retainpdf_pipeline.<stage>`, while the `retainpdf-pipeline` command after installation is for auxiliary tasks and local manual use.**
The previous script-mode (`entrypoints/run_*.py` scripts) has been deprecated, and the scripts have been removed. See [PIPELINE_DIRECTORY_MAP.md](./PIPELINE_DIRECTORY_MAP.md) for information on which modules Rust calls.

The only Python namespace available after installation is `retainpdf_pipeline`. The source tree is divided into two main parts:

- `retainpdf_pipeline/`
  This contains the core packages: `ocr/`, `translate/`, `render/`, and `runtime/`, `services/`, `foundation/`, and `entrypoints/`.
- `devtools/`
  This contains testing, architecture checks, experiments, migrations, examples, and diagnostic scripts.

The `services/` directory only contains `pipeline_shared/`, which provides pipeline summaries that are shared across stages (events, stdout tags, JSON IO are in the `backend/base` package as `retainpdf_base`).

## Main Pipeline

The core process can be summarized as:

`PDF -> OCR provider -> document_schema -> translate -> render -> PDF`

More specifically:

1. `normalize.stage.v1`
   The raw output from the OCR provider is ingested into the `document_schema`, producing `ocr/normalized/document.v1.json` and `document.v1.report.json`.
2. `translate.stage.v1`
   The translation stage only reads `document.v1.json`, extracts the main text block whitelist, adds continuation/orchestration metadata, and outputs to the `translated/` directory.
3. `render.stage.v1`
   The rendering stage only reads the translation output and the original PDF, and outputs `rendered/*.pdf`.
4. `book.stage.v1`
   This is used for the entire book specification locally with the command `retainpdf-pipeline book`. It串起 (串 connects) the translation and rendering processes in a single process. In the production environment, the order of stages is orchestrated by Rust, so this is not used.

The current official block-level contract is:

- `geometry`
- `content`
- `layout_role`
- `semantic_role`
- `structure_role`
- `policy`
- `provenance`

Notes:

- `type/sub_type/bbox/text/lines/segments` are still present but have been downgraded to compatibility fields.
- The translation/rendering pipeline should no longer base its text detection on raw OCR fields or `derived/sub_type`.
- The `policy.translate` flag is the only official entry point for determining whether a document should be translated.
- The official consumption endpoint for the translation payload is now a strict top-level contract, and no longer depends on the `metadata` schema.

## Local Entry Points

To run the pipeline locally, use the `retainpdf-pipeline` command (the production environment uses `python -m` directly with Rust, so this is not used there):

- `retainpdf-pipeline book --spec <job_root>/specs/book.spec.json`
  This command串起 (串 connects) translation and rendering in a single process using `book.stage.v1`, which is suitable for manually running the entire main pipeline locally.
- `retainpdf-pipeline provider-case --spec <job_root>/specs/provider.spec.json`
  This is a general entry point for running "provider -> normalize -> translate -> render" locally. The underlying provider distribution layer determines the specific OCR implementation, and the entry point does not expose the provider.
- `retainpdf-pipeline normalize-ocr --spec <job_root>/specs/normalize.spec.json`
  This is the top-level normalize worker. It consumes raw OCR JSON and converts it to `document.v1.json`.
- `retainpdf-pipeline provider-ocr --spec <job_root>/specs/provider.spec.json`
  This is a general entry point for OCR-only locally. It runs "provider -> unpack -> normalize".
- `retainpdf-pipeline translate-only --spec <job_root>/specs/translate.spec.json`
  This is the top-level translation worker. It only accepts the standardized `document.v1.json`.
- `retainpdf-pipeline render-only --spec <job_root>/specs/render.spec.json`
  This is the top-level rendering worker. It only accepts the translation output and the PDF.
- `retainpdf-pipeline translate-from-ocr --spec <job_root>/specs/book.spec.json`
  This is one of the entry points for continuing translation and rendering after the provider/normalize steps (the top-level shim has been removed, and only package-internal entry points and console subcommands are available).
- `retainpdf-pipeline diagnose-failure ...`
  This is the failure diagnosis entry point (Rust also calls this after a task fails).
- `backend/pipeline/devtools/tests/document_schema/regression_check.py`
  This is a long-term regression testing tool, not a main pipeline entry point.

`retainpdf-pipeline --help` lists all subcommands; these are distributed in `retainpdf_pipeline/entrypoints/console.py`.

Do not use the testing scripts as the main entry point. To properly verify the entire pipeline, run:

1. `retainpdf-pipeline book --spec <job_root>/specs/book.spec.json`
2. Or submit a job through the Rust API, allowing Rust to drive the three workers through the spec.

If you need to modify the translation pipeline, the recommended reading order is:

The translation component is in the separate package `backend/translation` (`retainpdf_translation`), and the pipeline only contains the worker shell in `retainpdf_pipeline/translate/`:

1. `../translation/README.md`
2. `../translation/retainpdf_translation/llm/README.md`
3. Then, as needed, go to `retainpdf_translation/llm/providers/` or `retainpdf_translation/llm/shared/orchestration/`.

## Page Operation Independent Installation and Acceptance (Deprecated)

`retainpdf-pipeline document-operation` (page deletion, rearrangement, copying, and rotation) and its tests were removed along with the RetainPDF AI service on 2026-11-03, and only the AI for Studio is kept in the product.

## New Provider Integration Order

If you need to integrate a new OCR provider, follow this order and avoid directly modifying the translation/rendering pipeline:

1. First, read `retainpdf_pipeline/ocr/ocr_provider/README.md`.
   Define the API boundary, state, and responsibilities of the raw output for the provider.
2. Next, read `retainpdf_pipeline/ocr/document_schema/README.md`.
   Clarify which fields should be placed in the `geometry/content/layout_role/semantic_role/structure_role/policy/provenance` layers.
3. Prepare a minimal raw fixture and place it in `devtools/tests/document_schema/fixtures/`.
4. Implement the new provider and adapter, and integrate them into the unified schema through `retainpdf_pipeline/ocr/document_schema/adapters.py`.
5. Register the fixture in `devtools/tests/document_schema/fixtures/registry.py`. Do not modify the main pipeline to accommodate the provider's raw JSON.
6. Run `devtools/tests/document_schema/regression_check.py` to ensure that the detector, adapter, validation, and extractor smoke tests all pass.

## Top-Level Directory Explanation

The top-level directories are `retainpdf_pipeline/` (the core package) and `devtools/`.
The `ocr/`, `translate/`, and `render/` directories are all under `retainpdf_pipeline/`, and each is an independent process entry point (`python -m retainpdf_pipeline.{ocr,translate,render}`).
In the production environment, the order of stages is orchestrated by Rust, and the `runtime/pipeline/book_pipeline.py` file is only for the local `book` command.

- `retainpdf_pipeline/ocr/ocr_provider`
  This contains the `provider-ocr` entry point and provider distribution (e.g., GLM-OCR, Paddle CLI, local command OCR, which run on the Python side).
- `retainpdf_pipeline/ocr/document_schema`
  This contains the unified contract for raw OCR to `document.v1.json` and the adapters for each provider.
- `retainpdf_pipeline/ocr/mineru_provider`
  This contains the MinerU product path and filename conventions. In the production environment, MinerU submission and download are handled by Rust.
- `retainpdf_pipeline/services/pipeline_shared`
  This provides shared pipeline summaries for the provider, translation, and rendering stages (events, stdout tags, JSON IO are in the `backend/base` package as `retainpdf_base`). The `services/` directory only contains this subdirectory.
- `retainpdf_pipeline/translate`
  This contains the translation worker shell (`python -m retainpdf_pipeline.translate`, `translation_stage.py` stage facade). The logic for converting OCR payload to translation JSON is in the separate package `retainpdf_translation` (`backend/translation`).
- `retainpdf_pipeline/render`
  This contains the translation JSON to PDF (including `render_stage.py`, `translation_loader.py`, and `render_inputs.py` stage facades).
- `retainpdf_pipeline/runtime/pipeline`
  This contains `render_only_pipeline.py`, the entry point for the production rendering process (refine before rendering, quality check after rendering), and `book_pipeline.py` for the local `book` command. The orchestration for production is handled by Rust.
- `retainpdf_pipeline/entrypoints`
  This contains the distribution for the `retainpdf-pipeline` command and the entry points that are only for the command line.
- `retainpdf_pipeline/services/README.md`
  This provides a general overview of the specific capabilities implemented.
- `retainpdf_pipeline/foundation/config`
  This contains the default font, layout, and runtime configurations (paths are in the `retainpdf_base.paths` package).
- `retainpdf_pipeline/foundation/shared`
  This contains shared capabilities such as job directory, stage spec, structured errors, and log capture.
- The prompt templates are in the translation package `retainpdf_translation/prompts/`.
- `devtools/experiments`
  This contains experimental processes that are not part of the stable main pipeline.
- `devtools/tests`
  This contains test probes and layout experiments.
- `devtools/tools`
  This contains example scripts, migration tools, and diagnostic scripts.

## Structured Output

Task output is consistently placed in the standard job root directory. The Rust API defaults to:

- `DATA_ROOT/jobs/<job-id>/source`
- `DATA_ROOT/jobs/<job-id>/ocr`
- `DATA_ROOT/jobs/<job-id>/translated`
- `DATA_ROOT/jobs/<job-id>/rendered`
- `DATA_ROOT/jobs/<job-id>/artifacts`
- `DATA_ROOT/jobs/<job-id>/logs`

Where:

- `ocr/unpacked/` or the provider raw directory preserves the original output from the OCR provider (MinerU typically has `layout.json`, Paddle HTTP typically has `paddle_result.json` / `paddle_raw`, and the optional CLI transport is stored in `ocr/paddle_cli/run-*/`).
- `ocr/normalized/document.v1.json` is the unified OCR input used by the main translation/rendering pipeline.
- `ocr/normalized/document.v1.report.json` records summaries of adapter/provider detection, default filling, and schema validation.
- `translated/translation-manifest.json` and its referenced page-level payloads are the official translation stage output.
- `rendered/*.pdf` is the final output PDF.
- `rendered/typst/` preserves Typst intermediate files for debugging and tracing.
- `artifacts/` contains summary files, bundle indexes, and other downloadable artifacts.
- `logs/` contains stage logs and structured event output.

The current convention is:

- The main pipeline primarily consumes `document.v1.json`.
- The official consumption endpoint for `document.v1.json` is `geometry/content/layout_role/semantic_role/structure_role/policy/provenance`.
- If the input is raw `layout.json`, it will first be explicitly normalized before entering the translation pipeline.
- The raw MinerU structure is retained for adapters, debugging, and tracing but is not part of the implicit data contract for the main pipeline.
- If you are only doing error reporting, status display, or API output summaries, primarily consume `document.v1.report.json`.
- On the Python side, `ocr/document_schema/reporting.py` is used to read the report and generate normalization summaries.
- The stage specs are stored in JSON files in the `specs/` directory. The following specs are currently covered:
  - `normalize.spec.json` -> `normalize.stage.v1`
  - `translate.spec.json` -> `translate.stage.v1`
  - `render.spec.json` -> `render.stage.v1`
  - `provider.spec.json` -> `provider.stage.v1`
  - `book.spec.json` -> `book.stage.v1`

## Stage Spec Conventions

The stable protocol between the Rust API and the Python worker is:

`<python> -m retainpdf_pipeline.<stage_module> [subcommand] --spec DATA_ROOT/jobs/<job-id>/specs/<stage>.spec.json`

The commands are assembled in `backend/packages/retainpdf-data/src/worker_command/entrypoints.rs`, and the modules corresponding to each stage can be found in [PIPELINE_DIRECTORY_MAP.md](./PIPELINE_DIRECTORY_MAP.md).

The following conventions apply:

- The spec only contains the stage input, parameters, and job references, and does not expose Python internal implementation details to Rust.
- `job.job_root` is the path derivation anchor; each stage internally derives `source/ocr/translated/rendered/artifacts/logs` through `job_dirs.py`.
- Credentials are not written in plain text in the spec:
  - The translation key is passed through `credential_ref=env:RETAIN_TRANSLATION_API_KEY`.
  - If the provider is `mineru`, the corresponding token is passed through `credential_ref=env:RETAIN_MINERU_API_TOKEN`.
  - Rust injects the environment variables, and Python reads them through `retainpdf_base.credentials.resolve_credential_ref(...)`.
- Both the Rust main workflow and the local entry points only recognize the spec.
- The following specifies which spec is read by each stage:
  - `normalize.stage.v1` -> `retainpdf_pipeline/ocr/document_schema/normalize_pipeline.py`
  - `provider.stage.v1` -> `retainpdf_pipeline/ocr/ocr_provider/provider_pipeline.py`
  - `translate.stage.v1` -> `retainpdf_pipeline/translate/entrypoints/translate_only_pipeline.py`
  - `render.stage.v1` -> `retainpdf_pipeline/runtime/pipeline/render_only_pipeline.py` -> `render/workflow/render_only.py`
  - `book.stage.v1` -> `retainpdf_pipeline/translate/entrypoints/from_ocr_pipeline.py` (only for local `book` / `translate-from-ocr`)

When tasks need to be rebuilt with the current conversion rules, use the following tool to rebuild `document.v1.json`:

```bash
# Perform a dry run to check which tasks will be changed. The output is a JSON file containing the changes.
python backend/pipeline/devtools/backfill_normalized_documents.py \
  --jobs-root data/jobs \
  --require-complete \
  --report /tmp/normalized-backfill-dry-run.json

# Write the changes to the specified task, backing up and rolling back document/report in pairs.
# Markdown is only generated if it is missing, and FTS uses its own SQLite transaction.
python backend/pipeline/devtools/backfill_normalized_documents.py \
  --jobs-root data/jobs \
  --job-id <job-id> \
  --require-complete \
  --write \
  --report /tmp/normalized-backfill-write.json
```

Security Conventions:

- It never modifies `data/jobs` or `jobs.db` unless `--write` is specified.
- The tool only uses downloaded provider payloads and local artifacts, and it does not call Paddle, other OCR services, or LLMs.
- By default, it only processes tasks marked as `succeeded` in the database. `failed`, `running`, or `orphan` tasks must be explicitly included using `--include-non-succeeded`. A dry run is only allowed when the database is missing.
- It only writes data if the verification passes and (when `--require-complete` is enabled) there are no integrity warnings.
- `document.v1.json` and the report are backed up in pairs before writing; if any write fails, the previous version is restored.
- Existing `md/full.md` files are treated as the authoritative provider output and are never overwritten; they are only used when they are missing, in which case `materialize_document_markdown_fallback` is called.
- `translation-manifest.json` is validated using a formal loader to check the schema, relative paths, referenced files, and JSON array. If it is missing or corrupted but contains page-by-page translation payloads, it is marked as `incomplete`, and the tool never attempts to guess or complete the manifest.
- Reader regions and PDF metadata are derived views generated at the time of a Rust API request and are not stored in separate files that can be backfilled. The CLI only verifies whether the document bounding boxes, the manifest page payload, and the source PDF are sufficient to derive these.
- It only refreshes the FTS (Full-Text Search) for tasks corresponding to `documents.active_job_id`. Historical tasks that are not active do not overwrite the current index.
- The FTS uses a separate SQLite transaction and is not claimed to have cross-media atomicity with document/Markdown file writes. Failures are reported individually within the task result, and a summary of failed tasks is provided at the end of the batch.
- `--skip-fts` can be used to explicitly skip the database refresh. A dry run is allowed even when the database does not exist, but writing requires explicitly including non-succeeded tasks using `--include-non-succeeded`, which acknowledges the risk of unregistered tasks.
- The integrity inference of Paddle's old JSONL `dataInfo` is written to the report, but the tool does not modify the provider's raw data. The `complete=false` status for page-only geometry in the official CLI's `doc_parsing` remains unchanged.
- `--report` must be placed outside the `jobs` root to prevent the operation report from overwriting the provider's raw data or task artifacts.

In other words, the actual execution scope of the "overall process" is as follows:

- Local: `retainpdf-pipeline book --spec <job_root>/specs/book.spec.json`
- Rust API: Create a job, and the Rust API generates `specs/*.spec.json` and sequentially starts workers.
- Test scripts: Only perform regression tests and do not represent the main execution path.

## Truth Source for Python Packages and Dependencies

The `retainpdf-pipeline` package is a standalone installable package. The truth source for dependencies is located in this directory: [`pyproject.toml`](../../../../backend/pipeline/pyproject.toml). The backend workspace root is [`backend/pyproject.toml`](../../../../backend/pyproject.toml), which combines the members `base`, `math`, `pipeline`, `translation`, `translation-agent`, and `translation-classic`. The monorepo root no longer holds the truth source for Python workspaces.

Only the `retainpdf_pipeline.*` wheel is published. The generic top-level package names `services`, `foundation`, `runtime`, or `entrypoints` are no longer installed.

After modifying dependencies, update and check the lock file from the backend workspace root:

```bash
uv lock
uv lock --check
```

Independent backend repositories only maintain the workspace `pyproject.toml`, member package `pyproject.toml`, and `uv.lock`. Docker directly exports dependencies from the lock file. Desktop and other product-level consumers generate snapshots using integration scripts in their respective repositories. The backend tools do not write back to consumer directories.

After installation, you can run it using the stable entry points, for example:

```bash
retainpdf-pipeline translate-only --spec /path/to/translation.spec.json
retainpdf-pipeline render-only --spec /path/to/render.spec.json
```

The Rust API uses `<python> -m retainpdf_pipeline.<stage_module>` to launch workers for each stage. Auxiliary tasks (e.g., merging libraries, generating derivative products, re-translating, diagnosing failures) use `retainpdf-pipeline <subcommand>`, where the command name defaults to `retainpdf-pipeline` and can be overridden using the `RUST_API_PIPELINE_COMMAND` environment variable. The `RUST_API_PYTHON_ENTRYPOINT_MODE` has been deprecated and only issues a warning without switching the entry point.

Compatibility Notes:

- If existing task directories are still named `originPDF/jsonPDF/transPDF/typstPDF`, the backend will directly reject detail/download requests. Please re-run the task to generate a standard schema.
- The old page-by-page translation JSON direct mode has been removed from the main branch. `render-only` must provide a `translation-manifest.json` file.

## Subdirectory Documentation

- [PIPELINE_DIRECTORY_MAP.md](./PIPELINE_DIRECTORY_MAP.md)
- [foundation/config/README.md](./retainpdf_pipeline/foundation/config/README.md)
- [foundation/shared/README.md](./retainpdf_pipeline/foundation/shared/README.md)
- [runtime/pipeline/README.md](./retainpdf_pipeline/runtime/pipeline/README.md)
- [services/README.md](./retainpdf_pipeline/services/README.md)
- [ocr/ocr_provider/README.md](./retainpdf_pipeline/ocr/ocr_provider/README.md)
- [ocr/document_schema/README.md](./retainpdf_pipeline/ocr/document_schema/README.md)
- [translate/README.md](./retainpdf_pipeline/translate/README.md) (worker shell), [Translation Package README](../translation/README.md)
- [render/README.md](./retainpdf_pipeline/render/README.md)
- [ocr/mineru_provider/README.md](./retainpdf_pipeline/ocr/mineru_provider/README.md)

## Design Boundaries

- `translate` does not directly operate on PDF files.
- `render` does not directly determine the translation strategy.
- `runtime/pipeline` only performs pre- and post-processing for the rendering process and local linking, and it does not delve into implementation details.
- `foundation/` does not contain specific business processes.
- `entrypoints/` only serves as an entry point and does not contain core implementations.
- `devtools/` cannot be a direct dependency in the main chain.

## Architecture Checks

At least run these two checks after making changes:

- `python3 backend/api/scripts/check_architecture.py`
- `PYTHONPATH=backend/pipeline python3 backend/pipeline/devtools/check_pipeline_architecture.py`

The second command prevents the most common regressions in the Python main chain:

- `runtime/pipeline` re-imports `ocr.ocr_provider` / `ocr.mineru_provider` directly.
- `runtime/pipeline` re-interprets provider raw tokens, such as `layoutParsingResults`.
- `translate` / `render` re-interacts with the provider raw adapter.
- `entrypoints/*` bypasses the stable entry point and directly connects to the deep implementation.
- `ocr/ocr_provider/__init__.py` removes explicit public exports.
- `ocr/ocr_provider/provider_pipeline.py` removes the stable compatibility symbol or no longer handles the main chain handover.
- `ocr/ocr_provider/paddle_*` indirectly depends on `runtime/pipeline` / `translate` / `render`.
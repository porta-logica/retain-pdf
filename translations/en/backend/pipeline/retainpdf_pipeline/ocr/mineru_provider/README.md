> English translation of [backend/pipeline/retainpdf_pipeline/ocr/mineru_provider/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/ocr/mineru_provider/README.md). The Chinese original is authoritative.

# MinerU Integration Guide

This layer is responsible only for integrating with MinerU. It does not handle translation policies or PDF rendering.

If you are currently concerned with "how to abstract the external OCR API independently, rather than coupling it to the current workflow," please read:

- `backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/README.md`

`ocr/mineru_provider/` is simply the specific implementation of the MinerU provider.

## Scope of Responsibilities

- Submitting tasks to MinerU
- Querying task status
- Downloading and unpacking MinerU results
- Organizing MinerU provider outputs in a standard job root directory, primarily writing to `source/`, `ocr/unpacked/`, and `ocr/normalized/`
- Preserving the raw `layout.json` for adapter use, debugging, and tracing
- Generating a unified intermediate file: `document.v1.json`

The following are *not* responsibilities of this layer:

- Performing OCR post-processing
- Performing translation
- Performing PDF rendering
- Determining the translation policies for `fast/sci/precise`

## Entry Points

This layer does not have its own command-line entry point. MinerU uses the general OCR entry point:

- `retainpdf-pipeline provider-ocr --spec <job_root>/specs/provider.spec.json`
  `ocr_provider/drivers.py` distributes the tasks based on the service provider specified in the spec. MinerU calls the `job_flow.run_mineru_to_job_dir` function in this directory.

In production, MinerU task submission, polling, and download are handled directly by Rust (`retainpdf-runner`'s `ocr_flow/mineru*.rs`) and do not pass through this layer.
Rust only invokes the Python `provider-ocr` when performing local command-line OCR, using the official Paddle CLI, or performing parallel OCR and translation (currently only with GLM-OCR).
Therefore, the submission and download sections in this directory (`job_flow.py`, `submission.py`, `mineru_api.py`) are currently only used when manually running `provider-ocr`.
The `artifacts.py` and `contracts.py` files still define path and filename conventions used in the normalization stage.
- `mineru_api.py`
  Provides the lowest-level API calls for interacting with MinerU and is used only when directly calling MinerU's API.
- `backend/pipeline/devtools/tools/mineru_api_example.py`
  A minimal example for testing API connectivity and viewing the return structure.

## Directory Structure

- `<job-root>/source`
- `<job-root>/ocr`
- `<job-root>/translated`
- `<job-root>/rendered`
- `<job-root>/artifacts`
- `<job-root>/logs`

## Default Conventions

- The MinerU stage produces the following files:
  - `ocr/unpacked/layout.json`
  - `ocr/normalized/document.v1.json`
  - `ocr/normalized/document.v1.report.json`
- The main translation/rendering pipeline currently requires and prioritizes the use of `ocr/normalized/document.v1.json`
- `ocr/unpacked/layout.json` is reserved for adapters, debugging, and tracing and is no longer an implicit fallback for the main pipeline.
- `content_list_v2.json` is currently used only for experiments and adaptation and is not part of the main path.
- If you only want to display a summary of the provider, defaults, or validation, prioritize reading `document.v1.report.json`.

Responsibilities Breakdown:

- `layout.json -> document.v1.json`: This transformation is not performed here; it is handled in `document_schema/provider_adapters/mineru/`.
- `artifacts.py`:
  Responsible only for the path of MinerU outputs and the organization of files within the provider.
- `contracts.py`:
  Responsible only for the filename and directory name conventions for MinerU provider-specific outputs.
- `job_flow.py`:
  Responsible only for task orchestration, downloading, unpacking, and persistence.
- `submission.py`:
  Responsible only for submitting tasks (to a remote address or via local upload) and polling for completion.
- `mineru_api.py`:
  Responsible only for the MinerU HTTP API.

Note:

- The main `pipeline_summary.json`, stdout labels, and source-json selection rules have been moved to the base package `retainpdf_base`.
- `ocr/mineru_provider/` no longer carries any shared specification shell.

This layer is now exposed as a unified adapter through `ocr/document_schema/adapters.py`,
meaning that MinerU no longer directly exposes its raw structure to the translation pipeline.

## Relationship to the Main Process

A typical workflow is as follows:

1. `job_flow.py` submits the PDF to MinerU via `submission.py`.
2. The process polls until the task is complete.
3. The results are downloaded and unpacked.
4. The original PDF is copied to `source`.
5. The parsed results are placed in `ocr/unpacked`.
6. Simultaneously, `ocr/normalized/document.v1.json` is generated.
7. Subsequently, Rust initiates the normalization, translation, and rendering stages.

The current `pipeline_summary.json` also includes a `schema_validation` entry, used to quickly verify that the normalized document meets the current `document.v1` schema. It also includes `normalization_report` and `normalization_summary` to avoid the outer layers having to re-parse the raw OCR data.

In other words, the responsibility of this layer is to "transform the PDF into OCR input that can be consumed by the main pipeline," rather than taking on subsequent business logic.

## Provider Stage Spec

`provider.stage.v1` is the spec read by `provider-ocr`:

`retainpdf-pipeline provider-ocr --spec <job_root>/specs/provider.spec.json`

If you don't have the `retainpdf-pipeline` command installed, use `python -m retainpdf_pipeline.ocr provider-ocr --spec ...`, which has the same effect.

Security Conventions:

- MinerU tokens are not directly stored in the spec or job artifacts.
- Supports using `credential_ref=env:RETAIN_MINERU_API_TOKEN` in the provider spec.
- Translation keys also use `credential_ref=env:RETAIN_TRANSLATION_API_KEY`.

Compatibility Notes:

- If the old task directory is still `originPDF/jsonPDF/transPDF/typstPDF`, the current backend will directly reject detail/download requests. Please re-run the task.

## Collaboration Guidelines

If OCR maintenance is handled by a separate team, this layer is responsible only for "receiving the provider's results and organizing them into OCR input that can be consumed by the main pipeline."

- You can modify the provider API integration, download/unpacking, task directory organization, and provider compatibility in this layer.
- Do not directly add translation rules, terminology logic, or PDF rendering logic here.
- If you find that the downstream needs more fields, prioritize promoting them to stable fields through the `document_schema` rather than directly exposing raw provider fields to the translation/rendering processes.
- If you change the OCR output directory conventions, stdout labels, or main pipeline input location, you must also update the `document_schema`, `runtime/pipeline`, and corresponding tests.
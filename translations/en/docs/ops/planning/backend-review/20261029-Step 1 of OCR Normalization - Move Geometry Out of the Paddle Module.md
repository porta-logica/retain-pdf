> English translation of [docs/ops/planning/backend-review/20261029-OCR归一化拆分第1步几何搬出Paddle模块.md](../../../../../../docs/ops/planning/backend-review/20261029-OCR归一化拆分第1步几何搬出Paddle模块.md). The Chinese original is authoritative.

# OCR Normalization and Decoupling - Step 1: Moving Geometry to the Paddle Module (2026-10-29)

This is the first step of the normalization and decoupling plan (documented in `docs/ocr-normalize-decoupling-plan` under the branch `ocr-normalization/20261029-归一化拆分方案.md`). The user indicates "Proceed to the next step."
(The "pre-requisite" box overflows the page margin; then, the decoupling will proceed). This is a complete refactoring: the snapshot guard (`test/ocr-synthetic-snapshots`) remains unchanged with 9 snapshots.

## What was moved

| Original Location | New Location | Content |
|---|---|---|
| `ocr_provider/paddle_normalize.py` (Paddle API layer) | `document_schema/pdf_geometry.py` | `rescale_document_geometry_to_pdf`, `scale_bbox`, line filling (renamed to `rebuild_estimated_text_geometry`) |
| `provider_adapters/paddle/content_extract.py` (Paddle adapter) | `document_schema/estimated_lines.py` | Estimated lines, tightening block boundaries, splitting inline formula fragments (`build_lines`, `tighten_text_bbox`, `build_segments`, and their constants) |

- The original names are preserved in the new locations (e.g., `paddle_normalize.post_rescale_rebuild_paddle_text_geometry`, `content_extract.build_lines`): This ensures compatibility with the Paddle adapter and the `provider_pipeline` (the architecture check requires these names to be retained as `build_paddle_lines`, `tighten_paddle_text_bbox`), and the tests associated with these names do not need to be changed.
- Only the Paddle-specific functionality "assigning coordinates to inline formulas based on layout boxes" (`assign_inline_formula_bboxes`) remains in `content_extract.py`.
- Only the Paddle-specific functionality for saving normalized documents (`save_normalized_document_for_paddle`) remains in `paddle_normalize.py`.
- `finalize.py`, `provider_pipeline.py`, and the tests are modified to import from `pdf_geometry`.
- In MinerU's Python code (in `job_flow.py`) and the command-line OCR (`local_command_driver.py`), `finalize` was imported within functions to avoid circular imports. Now that `finalize` no longer imports the API layer, it has been moved to the top of the file.
- New architecture rules (`devtools/architecture_checks/ocr_layers.py`): `pdf_geometry`, `estimated_lines`, `page_bounds`, and `finalize` are not allowed to import any adapter (except `common/normalize.py` under `provider_adapters`), nor are they allowed to import `ocr_provider` or `mineru_provider`.

## Results

- The core package (`document_schema`) no longer imports `ocr_provider`: All import cycles involving `ocr_provider` have been eliminated. The remaining cycles are between "core package ↔ each adapter" (the dispatch table `adapters.py` is in the core package) and "core package ↔ `mineru_provider`" (the `normalize_pipeline` imports MinerU's material processing), which will be addressed in step 2.
- The pipeline dependency report has been regenerated (`fitz` has been moved from `paddle_normalize.py` to `pdf_geometry.py`).

## Verification

- The snapshot guard remains unchanged with 9 snapshots; all tests in `document_schema` pass.
- New architecture rule: Add an import statement for `ocr_provider.paddle_api` to `pdf_geometry.py`, and the architecture check will highlight the file and module in red, indicating the violation.  Remove the green indication.
- The five entry points (`job_flow`, `local_command_driver`, `normalize_pipeline`, `ocr_provider`, `document_schema`) are each imported from a new process, avoiding circular imports.
- The complete pre-merge checks, pipeline, and translation tests can be found in the merge description.

This branch is based on `fix/ocr-page-overflow-clamp` (which is based on `test/ocr-synthetic-snapshots`), and the merge order is: snapshot guard → clamping → this change.
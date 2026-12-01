> English translation of [docs/ops/planning/backend-review/20261029-归一化的最后几步在每条路径上都做.md](../../../../../../docs/ops/planning/backend-review/20261029-归一化的最后几步在每条路径上都做.md). The Chinese original is authoritative.

# Final Steps of Normalization Performed on Each Path (2026-10-29)

OCR Normalization Review (2026-10-29): Two similar issues identified, with users reporting "bugs":

- MinerU has two normalization paths: The Rust-based `normalize worker` ( `build_normalized_artifacts`) performs "scaling from the original PDF -> rebuilding lines -> refreshing the report based on the final document".
  The Python-based MinerU (`mineru_provider/job_flow.py`) only performs adaptation, resulting in different documents for the same input.
- Command-line OCR (`local_command` / `remote_command`) also only performs adaptation when returning the raw output (payload): Coordinates remain in the OCR's own units (e.g., pixels for Paddle), but are labeled as `pt`. Validation checks use the page's own width and height, but cannot be found.

## Impact

The Rust-side routing (`ocr_flow/mod.rs` within `retainpdf-runner`) indicates that the built-in MinerU and the Paddle network interface use Rust for transmission and then run the `normalize worker`.
**Command-line OCR and the official Paddle command-line tools use a Python provider process**, where normalization is completed within that process, and the `normalize worker` is not run. Therefore:

- Command-line OCR returning raw output: This affects production tasks (users who have configured command-line OCR; and likely will affect those adopting GLM-OCR in the future).
- `job_flow`: MinerU never uses this in production tasks (it's only used when running OCR directly with Python commands without going through Rust), and fixing it ensures consistency across all three paths.

## Implementation

- New module `document_schema/finalize.py`: `finalize_normalized_document(document, report, source_pdf)` sequentially performs scaling from the original PDF, rebuilding lines (creating blocks without actual lines), and re-validating and refreshing the report based on the final document. `refresh_report_for_final_document` is moved from `normalize_pipeline.py` (and exported with the same name). It's separated into a module to avoid circular imports: `normalize_pipeline` imports modules from MinerU, while the `ocr_provider` package is imported into `job_flow`.
- This function is called in three places: the `normalize worker`, the raw output of command-line OCR, and `job_flow`. The latter two are imported within functions (for the same reason).
- The `document.v1.json` files that commands create will remain unchanged: The contract requires them to be PDF representations.
- The two tests that simulate "remote commands" previously wrote a fake PDF with only a header (`%PDF-1.4`) to the original directory (which was never read). Now, to read the page dimensions for scaling, they are changed to write a real 320x480 PDF.
- Documentation is updated to state that the original document returned by a "remote command" must be a valid, openable PDF.

## Verification

- New test `test_raw_payload_from_a_command_is_scaled_to_the_source_pdf`: This test returns a raw output of 640x960 for a single page, while the original PDF is 320x480. After normalization, the page size is 320x480, the block boundaries are halved, and the report shows `coordinate_space=pdf_point`. Removing this step from the command-line OCR test results in a failure.
- All 281 tests in `document_schema` passed. The pipeline architecture has been checked. A complete set of pre-merge checks, pipeline, and translation tests can be found in the merge description.

## Not Implemented

- `job_flow` treats `--model-version` (e.g., `vlm`) as the provider version, overriding MinerU's own `_version_name`: This only affects Python-based runs and has not been changed.
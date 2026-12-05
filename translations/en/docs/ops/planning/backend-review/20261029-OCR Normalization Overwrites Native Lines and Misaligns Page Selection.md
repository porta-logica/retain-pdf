> English translation of [docs/ops/planning/backend-review/20261029-OCR归一化原生行被覆盖和选页错位.md](../../../../../../docs/ops/planning/backend-review/20261029-OCR归一化原生行被覆盖和选页错位.md). The Chinese original is authoritative.

# OCR Normalization: Native Lines Overwritten, Misalignment During Page Selection (2026-10-29)

During the OCR normalization review (2026-10-29, three read-only sub-agents: Public Core, MinerU, Paddle), a confirmed bug was identified.  Users were requested to "fix this bug." This branch addresses items 1, 3, and 6, which were confirmed as false positives; items 2, 4, and 5, along with the issue related to figure captions, are located in other branches.

## 1. Rescaled Lines Overwrite Native MinerU Lines

In `normalize_pipeline.py`, the `build_normalized_artifacts` function calls `post_rescale_rebuild_paddle_text_geometry` for all providers.  This function, regardless of the provider, ultimately sets `block["lines"] = rebuilt_lines`.  This step was originally intended for Paddle (Paddle only provides blocks, and requires line reconstruction based on the number of characters), but in MinerU, each line and paragraph has a bounding box (`bbox_precision = provider_layout`), which is replaced by the estimated line.

During reverse inspection, it was observed that a three-line MinerU paragraph was compressed into a **single line**, and the fragment type within that line (e.g., formula) was lost. This occurs for all multi-line paragraphs processed by MinerU in the production environment, resulting in incorrect line positioning for rendering and reading.

Solution: For blocks that contain lines with `provider_layout`, the original lines should be preserved, and the block boundaries should not be tightened based on the height of the text (as they are not tightened when the fragment has a `provider_layout` box).  Table entries should be generated from the original lines. Blocks without real lines should still be reconstructed.

## 3. Remote Tasks with Selected Pages Misalign Pages Based on Position, Starting from Page 1

Before OCR processing, uploaded tasks are pre-split into the selected pages (by `prepare_uploaded_source_pdf` in `page_subset.rs`), and the page range is removed from the OCR service. Remote URL tasks do not have this pre-splitting; the page range is passed to the OCR service, which only processes the selected pages, while the original document is the entire book (Paddle downloads the entire URL; MinerU returns `*_origin.pdf`, which needs to be checked to see if it's the entire book, although this is not evident in the code).  During normalization and rendering, the OCR's nth page is mapped to the nth page of the original document based on position.

Solution:

- Rust: In `recover_remote_source_pdf`, after receiving the original document, call the new function `subset_downloaded_source_pdf` to split it into the selected pages, modify it in place, log the task, and record `ocr_page_numbers`.  Original documents that already contain only the selected pages will not be split further.  Their page number will be the same as the number of selected pages; parsing will either result in an out-of-bounds error or select the entire document.  Both cases will return the document as is.
- Normalization: If the OCR has more pages than the original document, an error should be thrown (previously, the extra pages were retained in the original coordinates and processed further). If the OCR has fewer pages, the document should be scaled as usual, and the `derived.page_count_mismatch` flag should be set and a log message should be generated (tasks should not fail due to missing blank pages at the end). If a block has no original dimensions, an error should be thrown (previously, the PDF dimensions were used, and the block remained in the original coordinates).

## 6. Two "Hardcoded Pass" Checks in the Validator - False Positives

The `geometry_bbox_consistent` and `segment_bbox_within_block` checks in the report are consistently `True`, which gives a false impression that they are being properly checked.  Verification revealed that `validate_document_payload` already enforces these checks: `geometry.bbox` and `block.bbox` must be consistent (an error is thrown if they are not), lines must be within blocks, and fragments must be within lines and blocks.  The report is only generated after these checks pass, so the consistent `True` result is correct. A comment was added to clarify this.  Boxes without an area are still considered out-of-bounds and are recorded in `zero_segment_bbox_count`, which remains unchanged.

## Not Implemented

- Page-Independent Page Mapping: The `page_idx` in MinerU is still not read; the "original document is already split into the selected pages" assumption is used to ensure positional alignment.  For MinerU remote tasks, it needs to be confirmed whether the uploaded original document is the entire book or a subset, and whether the actual output reflects this.  Both scenarios are handled by the new code.
- Rotation and Crop Box (cropbox) are not yet handled: Scaling only converts based on the page width and height ratio.
- The remaining items in the review are in other branches or will be addressed later (review conclusions are recorded in the development log and these fix commit messages).

## Verification

- `test_normalize_provider_lines.py`: Create a MinerU `middle.json` file with a three-line paragraph (the middle line contains an inline formula) and two figure captions.  Adapt it according to the production order, scale it to twice the original size, reconstruct it, and verify: all three lines are present, all have `provider_layout`, the line boxes are twice the original size, the fragment type of the second line is text/inline_formula/text, and the block boundaries are not tightened.  Verify that blocks without real lines are still reconstructed.  Remove the fix, and the first assertion will fail with "assert 1 == 3".
- `test_rescale_page_mapping.py`: Verify that an error is thrown when there are more pages than in the original document, that scaling and logging occur when there are fewer pages, that an error is thrown when a page has no dimensions, and that blank pages are assigned the PDF dimensions.
- `page_subset.rs`: Two new tests: Verify that the entire original document is split into the selected pages (modified in place); verify that the original document already contains only the selected pages (out-of-bounds error if using 5-6, selects all if using 1-2), that empty ranges are handled, and that `all` does nothing.
- `document_schema`: Verify that all 286 tests pass.  See the merge description for the complete merge checks and pipeline tests.
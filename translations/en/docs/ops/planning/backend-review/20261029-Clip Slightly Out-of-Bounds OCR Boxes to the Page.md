> English translation of [docs/ops/planning/backend-review/20261029-OCR框略微超出页边时夹回页内.md](../../../../../../docs/ops/planning/backend-review/20261029-OCR框略微超出页边时夹回页内.md). The Chinese original is authoritative.

# Adjust OCR bounding boxes that slightly exceed page margins to fit within the page (2026-10-29)

The first issue identified in the synthetic example within the [OCR normalization snapshot guard](20261029-OCR%20Normalization%20Snapshot%20Guard.md) has been flagged for user intervention.

## Issue

OCR coordinates can have rounding errors, causing blocks to often extend beyond the page margins by one or two units. Before scaling, the adapter performs validation (`build_validation_report` in `adapters.py` within `adapt_payload_to_document_v1_with_report`). This validation requires blocks to be within the page boundaries (with a tolerance of 0.001). If a block exceeds this boundary, the entire document validation fails, and the task fails.

- In the rejected version of `mineru_rare_labels_geometry`: one block's right edge extends 1.5 units beyond the page, resulting in the error: `$.pages[0].blocks[12].geometry.bbox: must stay within page bounds [0, 0, 612.0, 792.0]`.
- In the rejected version of `paddle_rare_labels_geometry`: the bottom right corner of the footer extends 2 pixels beyond the page, resulting in the error: `$.pages[0].blocks[3].geometry.bbox: must stay within page bounds [0, 0, 1224.0, 1584.0]`.

The adapter does not automatically adjust the bounding boxes to fit the blocks within the page (MinerU only clips lines and fragments within blocks: `clamp_descendant_bboxes` in `mineru/geometry.py`).

## Solution

A new module, `document_schema/page_bounds.py`, introduces a function called `clamp_page_overflow`. This function is executed within the adapter after the contract fields are added and before the initial validation (using the OCR's own coordinate units and page dimensions).

- It only clips blocks that "slightly" exceed the boundaries:  the block must exceed the edge of the page by no more than 1% of the page's width (`PAGE_OVERFLOW_TOLERANCE_RATIO`; 6 points for a 612-point wide page, 12 pixels for a 1224-pixel wide page). Blocks that exceed this threshold are not adjusted, and the validation will still report the error – this is likely due to incorrect units or a mismatched page size, and shouldn't be silently corrected.
- After a block is clipped, any lines, fragments within those lines, and fragments within the block are also adjusted to fit within the clipped block (as the validation requires these elements to be within the block). Elements that remain completely outside the block are not adjusted and will still trigger a validation error.
- Clipped blocks have their original bounding box recorded in `metadata.page_overflow_clamped = {"original_bbox": [...]}`. The document's `derived` data and the report record `page_overflow_clamped_block_count`. Documents that do not require clipping are unchanged (9 snapshots remain unaffected).

This step will be integrated into the "geometry" layer of the splitting scheme (and relies only on standard libraries).

## Verification

- `test_page_bounds.py` (4 tests): Verifies that blocks exceeding the right edge by 2 points, including lines and fragments, are clipped. Negative coordinates in the upper-left corner are adjusted to 0. Blocks exceeding the page width by 5% are not clipped. Blocks completely within the page are not modified.
- Snapshot Guard: The two rejected versions are renamed to `raw_page_overflow.json`. The tests are modified to expect that blocks are clipped to fit within the page instead of causing validation failure. This ensures that normalization is possible, the report records 1 clipped block, the clipped block is adjacent to the page edge, the original bounding box is recorded in the metadata, and the number of blocks is the same as the non-overflowing version. The 9 snapshots remain unchanged. Without this step, these tests fail.
- `document_schema` tests: All 311 tests pass. Full details of the merge, pre-commit checks, pipeline, and translation tests are in the merge description.

This branch is based on `test/ocr-synthetic-snapshots` (and should be merged first).
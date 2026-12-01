> English translation of [docs/ops/planning/ocr-normalization/20261101-GLM两栏被框成一块.md](../../../../../../docs/ops/planning/ocr-normalization/20261101-GLM两栏被框成一块.md). The Chinese original is authoritative.

# GLM: Two-Column Layout Merged into One

2026-11-01. User report (forwarded from the frontend session): Task 20261031160620-228194 (GEDIIS article, two-column layout, GLM-OCR), page 1: The phrase "I. Introduction" appears twice in the translated text;
The first paragraph of the left column and the top paragraph of the right column are merged into a single block that spans both columns, pushing the text in the right column down to the DOI/copyright line at the bottom of the page.

## Cause

The original output from GLM-OCR resulted in this: On page 1, block 9, the bounding box `[175, 1366, 1956, 1842]` (page width 2040) spans both columns, containing the text "I. Introduction" + the first paragraph of the left column + the top paragraph of the right column; Block 8 is a separate instance of "## I. Introduction". The normalization process followed these bounding boxes, resulting in a single block spanning both columns and the title appearing twice. This is not due to a typo on our part.

We reviewed all GLM results (approximately 170 two-column pages, including the entire 533-page textbook) and found only this instance. The other instance was a single line of annotation that already spanned the entire width on the index page of the textbook. Therefore, making the block narrower is preferable to incorrectly splitting it.

## Solution

- `ocr/ocr_provider/glm_ocr_repair.py`: Before the normalization process (applied to each version and the final document), we search for evidence within the original text layer to determine where to split the text:
  - There are normal-width text blocks in both the left and right columns of the page.
  - This block is a text block and exceeds the page width by more than 70%.
  - Within the block's boundaries (allowing for a one-line margin vertically to avoid including words that belong to other blocks), there is a vertical gap at least 8 points wide, with at least 10 words on each side.
  - The first 5 words (considering only letters) of the right column can be found in the GLM text.
  - If all three conditions are met, the text at this location is split into two blocks, one for the left side and one for the right side. The left block is placed to the left of the gap, and the right block is placed in the reading order of the right column (before the first block below it).
  - The original split remains unchanged, and the split location is recorded in the `_meta.cross_column_splits` of the result.
- Adapter: If a text block is pushing a title block and the text begins with that title, the repeated title at the beginning of the text block is removed.

## Verification

- Offline re-execution of the original result for this task: Block 9 is split into the left column: "Geometry optimization…would be welcome." (52-294 points) and the right column: "where g is the gradient…" (318-587 points). The right block is placed after the formula in the left column and before the original text in the right column; only the single instance of the title remains.
- Offline re-execution of the entire 533-page textbook: No blocks are split (the full-width annotation on the index page remains intact).
- Unit tests: Generated two-column PDFs have blocks spanning both columns that are split correctly, the reading order is correct, full-width annotations are not split, blocks are not split if there is no text layer, and repeated titles are removed. Snapshots are preserved.
- The changes will only take effect if the task has already been run and the OCR is re-executed (or the task is re-run).
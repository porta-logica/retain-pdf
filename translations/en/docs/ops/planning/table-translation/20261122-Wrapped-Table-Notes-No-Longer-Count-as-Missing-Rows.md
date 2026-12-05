> English translation of [docs/ops/planning/table-translation/20261122-折行说明表不再当漏行.md](../../../../../../docs/ops/planning/table-translation/20261122-折行说明表不再当漏行.md). The Chinese original is authoritative.

# Table Model: Explanatory Text in Cells Should Not Be Misinterpreted as Missing Rows by OCR

2026-11-22.

## Problem

In the regression sample editable-tables.pdf, Table 2 (comparison of three coating methods, 4x4 grid, with 3-5 lines of explanatory text per cell) was not translated: The table model flagged it with `row_swallows_rows`, and the table agent skipped it due to unreliable structure (`structure_unreliable:row_swallows_rows`).
In reality, the structure is completely correct (the original text and the OCR output are consistent, with a confidence score of 1.0).

The original rule for detecting missing rows states: If a table row contains two or more lines of text where "most of the columns have text," it is considered that the OCR has merged several table rows into a single row.
In tables with explanatory text, each cell has line breaks, and each line of text spans multiple columns, which triggers this rule.

## Solution

In `ocr/tables/model.py`, the `_wrapped_prose_row` function has been modified: If two adjacent rows in a table satisfy the following conditions, they are considered to be line breaks within the same cell, and a missing row is not flagged:

- The first character of the next row in a column is a lowercase letter (as mentioned in the previous sentence).
- The current row in a column contains 70% or more of the text within that column (i.e., it is mostly filled).

If the next row after a potential missing row contains new data (e.g., "B-02", "265.9", starting with uppercase letters or numbers), and the previous row is not completely filled, it will still be flagged as a missing row.  If the text contains characters that cannot be determined as uppercase or lowercase (e.g., Chinese characters), it will still be flagged.

## Results

- In the evaluation set of 55 tables with two OCR engines: All numerical values are the same as before (GLM: 97.3% consistency between original text and OCR output; PaddleOCR: 94.7%).  The table with structural errors was flagged by PaddleOCR 5/5 times, and by GLM 3/5 times. The number of misflagged tables with correct structure was 4/50 for GLM and 5/50 for PaddleOCR.  The 13 instances flagged by this rule in the evaluation set were all correct.
- In the regression sample of 8 tables: Table 2 is no longer flagged as having a problem, and the results for the other 7 tables remain unchanged.
- To apply this change, tasks that have already been translated must be re-processed (the table model is built during the translation phase).
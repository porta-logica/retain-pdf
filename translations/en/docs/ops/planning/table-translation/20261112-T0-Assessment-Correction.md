> English translation of [docs/ops/planning/table-translation/20261112-T0摸底更正.md](../../../../../../docs/ops/planning/table-translation/20261112-T0摸底更正.md). The Chinese original is authoritative.

# Translation of Table T0: Correction

**Date:** 2026-11-12

The number of cells in the table data from [T0: Initial Assessment](20261112-T0-Initial-Assessment.md) was underestimated. The `table_survey.py` script only extracted the first section of the table's HTML. When tables contained formulas, the OCR process would split the HTML into multiple sections (alternating text and formula sections), and the subsequent sections were discarded. This was discovered during the evaluation set creation (out of 55 tables from two OCR engines, 47 were truncated by GLM-OCR and 51 were truncated by PaddleOCR).  The script has now been modified to extract the entire `text` block of the table (with formulas formatted as `$…$`), and testing has been added.

The results after rerunning the script (with the table source, number of pages, continuation pages, and rotation remaining unchanged):

| Item | Original | After Correction |
|---|---|---|
| Number of Cells | 85310 | **110682** |
| Cell Content | Text: 39715, Numbers: 30236, Empty: 15359 | Text: 51960 (47%), Numbers: 40207 (36%), Empty: 18515 (17%) |
| Tables with Merged Cells | 873 (28%) | **913 (30%)** |
| Tables with > 150 Cells | 57 | **77** |

The conclusion remains the same: the proportions have hardly changed. The number of long tables is about 30% higher than originally estimated, which further emphasizes the importance of cost and segmentation considerations.

Furthermore, the evaluation set was initially truncated, and the previous statement that "the number of cells provided by the two engines for the same set of tables differed greatly (957 vs. 545)" was incorrect. After the fix, GLM-OCR had 7025 cells and PaddleOCR had 6929 cells, with a total that is close.  The structural differences between the two engines need to be examined on a table-by-table basis against the standard answers.
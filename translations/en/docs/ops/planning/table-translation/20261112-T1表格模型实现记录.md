> English translation of [docs/ops/planning/table-translation/20261112-T1表格模型实现记录.md](../../../../../../docs/ops/planning/table-translation/20261112-T1表格模型实现记录.md). The Chinese original is authoritative.

# Table Translation T1: Implementation Log for Table Model

**Date:** 2026-11-12
**Code:** `backend/pipeline/retainpdf_pipeline/ocr/tables/` (See README in the directory for details)
**Evaluation:** `backend/pipeline/devtools/table_model_eval.py`, using the standard answers for a test set of 55 tables.

## Order of Operations (User defined on 2026-11-12)

Prioritize the "tables with text layers" approach to achieve functionality as quickly as possible: T1 Table Model -> T3 Table Agent (focusing only on text initially) -> T4 Page Display -> T5 Return to PDF.
Image processing (T2, implementing all protocols) will be added later, followed by tables with images and tables representing text-to-curve conversions. The original plan remains unchanged, only the order of execution.

## Implementation

The structure is based on OCR-generated HTML (89%-91% accuracy for rows and columns). Cell positions and original text are extracted from the text layer (approximately 40% of the OCR-generated text within cells is incorrect).
Detailed steps are described in the README file within the code directory.

## Improvement Metrics (Percentage of cells where the original text matches the standard answer exactly)

| Modification | GLM-OCR | PaddleOCR |
|---|---|---|
| Using OCR-generated text within cells (baseline) | 63% | 61% |
| Version 1: Splitting columns based on the largest gap | 70% | 70% |
| Modifying column boundaries to use vertical whitespace (falling back to gap-based splitting if insufficient whitespace) | 82% | 80% |
| Symbol font error correction table (Advent font: `\x04` -> ×, `1` -> °, `D` -> Δ, etc. – checking each character visually) | 94% | 92% |
| Excluding diagonal watermarks from line breaks | 96% | 94% |
| Line breaks based on the baseline; merging isolated fragments into superscripts | **97.3%** | **94.7%** |

Accuracy based on text only (ignoring superscript and subscript markings) is 98% and 95%, respectively. Role identification (header / row label / data / empty) is accurate 97.6% and 96.3% of the time.

## Tables with Structural Errors

Tables where the OCR structure itself is incorrect (number of rows and columns differs from the standard answer): GLM-OCR (5 tables), PaddleOCR (5 tables). One rule correction was implemented: OCR incorrectly identified a table note as the last row.
Tables with errors that cannot be corrected by rules should be flagged as issues and passed to the image-based decision-making process.

| | Tables with actual structural errors identified | Tables incorrectly identified as having correct structure |
|---|---|---|
| GLM-OCR | 3/5 | 4/50 |
| PaddleOCR | 5/5 | 5/50 |

Two tables missed by GLM-OCR: Two superimposed table headers were merged into a single line, and an entire group header row was omitted – there were no clear signals in the text layer, requiring image analysis.

## To Do

- The rules for determining whether or not to translate are currently only a rough guideline (approximately 80% accuracy, with errors primarily occurring with compound names and reaction conditions being incorrectly suggested for translation) – T3 will pass this decision to the model, and the rules will only filter out cases that clearly do not need translation.
- Tables without text layers (approximately 20%): These will be processed after image analysis.
- Not yet integrated into the pipeline (no output generated): This will be integrated along with the table agent in T3 to avoid creating a file that no one will read.
> English translation of [tests/fixtures/tables/README.md](../../../../../tests/fixtures/tables/README.md). The Chinese original is authoritative.

# Table Translation Evaluation Dataset

This dataset contains evaluation samples for table translation (see the [solution](../../../docs/ops/planning/table-translation/README.md)). It only uses publicly available PDF samples already in the repository (`tests/fixtures/pdfs/`) and does not include user-provided files.

## Contents

| File | Description |
|---|---|
| `subsets.json` | Specifies which pages were selected from the sample PDF files (identified by the table title "Table N", with page numbers starting from 1 in the original document). |
| `ocr/glm_ocr.tables.json` | Records the results of GLM-OCR for each table on the selected pages. |
| `ocr/paddle.tables.json` | Records the results of PaddleOCR for each table on the selected pages. |

Each record (`table_eval_record.v1`): `table_id`, `provider`, `fixture` (name of the sample PDF file), `source_page` (original page number), `page_size_pt`, `bbox_pt` (table bounding box, in PDF points, with the top-left corner as the origin), `block_id`, `html` (the HTML representation of the table provided by the OCR engine), `captions`, `footnotes`.

OCR was run on November 12, 2026, on 8 sample files, totaling 52 pages. Both GLM-OCR and PaddleOCR identified 55 tables each. GLM-OCR detected 7025 cells, while PaddleOCR detected 6929. The total numbers are close, but the internal structure (merged cells, multi-level headers, cell segmentation) can differ. The ground truth does not favor either system and is based on the original document (see `labels/`).

## How to Regenerate

Running OCR incurs costs, so ask the user before running it. The subset PDFs and OCR tasks are placed in a temporary directory, not in the repository:

```bash
backend/.venv/bin/python backend/pipeline/devtools/build_table_eval_set.py \
  --ocr-jobs <OCR job root directory> --subsets <subsets.json> --out tests/fixtures/tables
```

## Ground Truth ( `labels/` )

All 55 tables have been annotated (November 12, 2026, by three agents who labeled the image and text layers of the original pages; verified for accuracy; format and rules are described in `labels/README.md`): 6980 cells, with 1105 marked as "to be translated" and 5875 marked as "not to be translated". All tables are based on text layers.

The ground truth was used to evaluate the two OCR engines (rough calculation: ignores whitespace, '$', HTML tags, and case differences when comparing text):

| Provider | Number of tables with the same row x column count as the ground truth | Percentage of ground truth cells that can be found exactly in the OCR output |
|---|---|---|
| GLM-OCR | 49/55 (89%) | 63% |
| PaddleOCR | 50/55 (91%) | 61% |

The structure is mostly correct, but approximately 40% of the cells have text that does not match the original (superscripts included in the main text, hyphens recognized as "1" or minus signs, `/` missing in `—/number`, incorrect symbol fonts, etc.). Some of these discrepancies are due to differences in writing style that are incorrectly counted as mismatches. The original text for each cell should be taken from the PDF's text layer, not from the OCR output.

## To Do

- Create synthetic examples (horizontal pages, text converted to curves, image tables, continued tables): These types of examples are not included in the public samples. They will be created in a future iteration, along with corresponding ground truth annotations.
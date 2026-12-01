> English translation of [backend/pipeline/devtools/tests/document_schema/fixtures/synthetic/README.md](../../../../../../../../../backend/pipeline/devtools/tests/document_schema/fixtures/synthetic/README.md). The Chinese original is authoritative.

# Synthetic OCR Raw Output Examples (Snapshot Guard)

Each directory contains a synthetically generated OCR raw output. The types and coordinates of the bounding boxes are defined by us, so "what it should look like after normalization" can be explicitly specified for each element.
2026-10-29: These outputs were created by several Sonnet sub-agents, reading real fields from the various adapters located in `../../../../../retainpdf_pipeline/ocr/document_schema/provider_adapters/`.  Each output has been reviewed to ensure it is adaptable, can be validated, has a consistent page count with `case.json`, blocks are within pages, lines are within blocks, fragments are within lines, and there are no zero-area bounding boxes.

| File | Content |
|---|---|
| `raw.json` | Raw output (MinerU middle.json, MinerU content_list_v2, Paddle VL, GLM-OCR, and a generic format for command-line OCR). |
| `case.json` | Information about the service provider, the dimensions of each page of the original PDF (`pdf_pages`, in points), the page dimensions of the original coordinates (`raw_pages`), the location of each key element (`features`: page, original path, expected value), geometric boundary conditions, and challenging cases. |
| `raw_page_overflow.json` | A version where a block is intentionally placed slightly outside the page boundaries by one or two units (the `page_overflow_variants` field in `case.json` indicates which block it is).  Prior to 2026-10-29, the entire document would fail validation with this version, but now normalization brings it back within the page. |
| `expected.document.v1.json` | The entire document after undergoing the complete normalization process (adaptation -> scaling to the size of the PDF specified in `pdf_pages` -> line completion -> validation). |
| `expected.report.json` | A report generated during the same normalization process. |

Coverage (2026-10-29):  All MinerU block types (42/42), all fragment types (8/8), all Paddle official labels (25/25), and all `content_list_v2` types (8/8) are covered.  Geometric challenges include cross-page paragraphs, rotated blocks, landscape pages, blank pages, pixel coordinates with 2x/1.5x scaling, a 1000x1000 canvas, overlapping blocks, lines extending beyond blocks, lines running outside the block boundaries, very small blocks, blocks close to the edges, and two columns of text crammed into a single block.

The `test_synthetic_snapshots.py` script compares the `expected.*` files byte by byte. When the normalization process is changed, and the output is expected to change, the following command is used:

```bash
UPDATE_OCR_SNAPSHOTS=1 backend/.venv/bin/python -m pytest backend/pipeline/devtools/tests/document_schema/test_synthetic_snapshots.py
```

After running the command, the `git diff` should only show the expected changes.

`glm_ocr_english_paper` (added 2026-10-31):  This was created to mimic the actual output of GLM-OCR, including features like titles with `#`, titles and captions wrapped in `<div align="center">`, `<table border="1">`, and image blocks without content, as well as inconsistencies in array order and `index`.

The raw outputs from real service providers will be added later (see `docs/ops/planning/ocr-normalization/20261029-归一化拆分方案.md`, "User Decisions", section 1).
Note that the field names for tables, images, lists, and code in the `mineru_content_list_v2*` examples follow the official MinerU format. The documentation in the repository only lists the type names, not the field definitions, so it's important to verify them against the actual outputs.
> English translation of [backend/pipeline/retainpdf_pipeline/render/output/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/render/output/README.md). The Chinese original is authoritative.

# rendering/output

## Responsibilities

This is the final output generation layer. It provides output writing, overlay merging, and PDF writing support capabilities that are external to Typst.

## External Interfaces

- `pdf_writer.py`
- `tables/`: This directory handles the process of translating tables and inserting the translated text into a PDF. After the main text is laid out, the `rpr` engine (`rpr-table.js`) is used to re-layout the entire table according to the original table's borders, replacing the original table.
- The `typst/` directory will gradually be moved to this location in the future.

## What Not to Do

- Do not perform OCR or translation judgments.
- Do not implement page redaction strategies.
- Do not handle bounding box font adaptation.

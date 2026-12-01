> English translation of [backend/pipeline/retainpdf_pipeline/render/document/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/render/document/README.md). The Chinese original is authoritative.

# render/document

## Responsibilities

Provides PDF document-level auxiliary functions during the rendering phase: page number mapping, table of contents/bookmark copying, link relocation to translated text, PDF saving and compression, and page-wise merging.

## External Interfaces

- `page_map.py`: Page number mapping.
- `metadata.py`: Copying table of contents/bookmarks (`copy_toc`, `copy_toc_for_page_map`).
- `link_relocation.py`: Relocates preserved link hotspots to the corresponding positions in the translated text.
- `pdf_ops.py`: Saving, compressing, and removing links using PyMuPDF.
- `pikepdf_pages.py`, `pikepdf_overlay.py`: Copying, extracting pages, and overlaying pages using pikepdf.
- `pikepdf_outline.py`: Copies bookmarks to the output containing only specific pages (used when `rpr_fit` only outputs translated pages, `copy_outline_for_pages`).

## What Not to Do

- Do not perform page redaction.
- Do not generate Typst code.
- Do not perform OCR or translation judgment.
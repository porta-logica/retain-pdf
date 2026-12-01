> English translation of [backend/pipeline/devtools/ocr_viewer/README.md](../../../../../../backend/pipeline/devtools/ocr_viewer/README.md). The Chinese original is authoritative.

# OCR Classification Viewer

This is a development tool for discussing and modifying the block classification system used within RetainPDF. It is not part of the production pipeline.

- `taxonomy.py`: This file contains the classification schema (version 2), which defines our own rules. Each block is assigned to one category (29 categories, divided into 9 major categories), and can have attributes (heading level 1-6, image type, orientation, numbering and page number for table of contents entries), and relationships (e.g., caption belongs to, footnote belongs to, numbering belongs to, table of contents entry points to, continuation). Inline elements (inline formulas, footnote markers, citation markers, diacritics) are listed separately.  There are no "zones." Each OCR service provider uses its own adapter to convert its output to this classification system. The classification is not tailored to any specific provider.  Changes to the classification are made only in this file, and the viewer automatically reflects those changes.
- `complex_sample.py`: This script creates a 3-page PDF document (including a table of contents page and 2 pages of two-column text).  During layout, each element is assigned a standard answer based on the classification (stored in `truth.json`: block boxes, line boxes, inline element boxes, attributes, relationships).  It only uses fonts included with PyMuPDF to ensure consistent results.
- `viewer.py` + `viewer_template.html`: These files generate an offline HTML page that displays the PDF page and the standard answer.  The viewer allows you to view by major category, toggle coloring, display relationship arrows, and view category definitions and unresolved issues by clicking on the boxes.

```bash
cd backend/pipeline
../.venv/bin/python -m devtools.ocr_viewer --out /tmp/ocr_viewer      # Create sample data and generate the viewer
open /tmp/ocr_viewer/viewer.html

# Use a different PDF and answer file
../.venv/bin/python -m devtools.ocr_viewer.viewer --pdf X.pdf --truth truth.json --out viewer.html
```

Tests are located in `devtools/tests/ocr_viewer/`.  The tests verify that the classification table is consistent, that the sample data uses all categories except `unknown`, that table of contents entries point to the correct headings and page numbers, that the boxes in the answer file are aligned with the characters displayed, that there are continuations that span columns and pages, and that the generated results are consistent.

Not yet implemented:  Overlaying the actual OCR `document.v1.json` onto the same page and comparing it to the answer (this requires first defining the mapping between each provider's tags and this classification system).
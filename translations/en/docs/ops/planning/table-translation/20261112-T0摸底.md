> English translation of [docs/ops/planning/table-translation/20261112-T0摸底.md](../../../../../../docs/ops/planning/table-translation/20261112-T0摸底.md). The Chinese original is authoritative.

# Table Translation - Initial Assessment

**Date:** 2026-11-12
**Tool:** `backend/pipeline/devtools/table_survey.py` (Read-only, provides counts only, does not output document content; each original document is counted only once, even if processed by multiple tasks).
**Data:** OCR results and original PDF documents for existing tasks in the local development environment (`data/jobs`), not stored in the repository. 39 different documents, totaling 12,746 pages, with 31 documents containing tables.

## 1. Summary Statistics

| Item | Count |
|---|---|
| Tables | 3092, with 85,310 cells |
| Cell Contents | Text: 39,715 (47%), Numbers: 30,236 (35%), Empty: 15,359 (18%) |
| Merged Cells | 873 (28%) |
| Tables with >150 Cells | 57 (2%) |
| Tables with "continued" in the header | 295 (10%, 291 of which are in the same manual) |
| Tables on Rotated (Landscape) Pages | 445 (14%, all in the same manual) |
| Tables Not Processed for HTML by OCR | 11 |
| OCR Service Providers | GLM-OCR: 3024, PaddleOCR: 68, No MinerU samples available locally.

## 2. Table Sources: Three Categories, Not Two

| Source | Count | How to Identify | Cell Position and Original Source |
|---|---|---|---|
| Text Layer | 2494 (80.7%) | ≥3 words are readable within the table frame | Text Layer |
| **Text Converted to Curves** | 436 (14.1%) | No text layer, no image, but ≥300 vector paths within the frame | Can only be viewed as an image or using OCR row boundaries |
| Image | 147 (4.8%) | No text layer, image within the frame | Can only be viewed as an image or using OCR row boundaries |
| Undetermined | 15 (0.5%) | Does not fit any of the above | — |

The "text converted to curves" category was not considered in the initial and second versions of the proposal. These appear as text characters but are represented as graphics (primarily in one manual, especially on rotated pages).
**Almost 20% of the tables cannot be read from the text layer**, so image-based processing is necessary (consistent with the user's decision that "all documents should be viewable as images").

When processing rotated pages, the OCR-generated bounding box coordinates may differ from the PDF content coordinates by a single rotation. Therefore, both coordinate sets must be considered during evaluation (using only one coordinate set resulted in 301 instances being misclassified as "undetermined").

## 3. Uneven Distribution

| Document | Page Count | Tables | Text Layer | Text as Curves | Image | Rotated Page | Continued Table | Merged Cells | Long Table |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 6574 | 1423 | 1394 | 0 | 24 | 0 | 291 | 320 | 9 |
| 2 | 1265 | 983 | 523 | 432 | 18 | 445 | 0 | 409 | 42 |
| 3 | 726 | 172 | 172 | 0 | 0 | 0 | 2 | 31 | 1 |
| 4 | 720 | 172 | 170 | 1 | 1 | 0 | 0 | 32 | 3 |
| 5 | 481 | 102 | 0 | 0 | 102 | 0 | 0 | 38 | 0 |
| 6 | 620 | 91 | 91 | 0 | 0 | 0 | 0 | 14 | 1 |
| Remaining 25 | — | 149 | Mostly Text Layer | | | | | | |

- Two manuals account for 78% of the tables; individual papers typically contain a few to a dozen tables.
- One document consists entirely of **image-based tables** (Document 5), while another is **almost entirely text converted to curves, primarily on rotated pages** (Document 2). Therefore, prioritization should not be based solely on the total number of tables, as each category appears in entire documents.

## 4. Proposal Refinements

1. **T1 Table Model:** Three source categories (`text_layer` / `vector_paths` / `image`); handle rotated page coordinates; the cell position for "text converted to curves" is determined using OCR row boundaries or image viewing, similar to image-based tables.
2. **T5 Adjustment:**  For tables with text converted to curves, the vector graphics representing the text should be masked out, but the **table lines should be preserved** (table lines are also paths and must be separated from the text characters). For image-based tables, background color estimation is required before processing.  Each category requires a different "original masking" method.
3. **Continued Tables:** These are more concentrated than initially anticipated (primarily in one manual, with 291 instances). They should remain in T6 and be included in the evaluation set.
4. **Cost:** When a single document contains over a thousand tables, a "one agent task per table" approach is necessary. This requires batching small tables into a single request, caching table content, and establishing budget and progress limits for entire documents.  This should be documented in T3.
5. **Evaluation Set:**  A dedicated evaluation set should include: MinerU samples (unavailable locally), text converted to curves, rotated pages, image-based tables, and continued tables.

## 5. Evaluation Set Creation

- **Repository-Stored Data:** Only use publicly available PDF samples already in the repository (`tests/fixtures/pdfs/`). Identify pages containing tables based on the table header:
  `d3cs00837a-69p.pdf` (35 pages, chemistry review, many tables), `babeldoc-10p.pdf` (4 pages), `cr5c00021-55p.pdf` (4 pages), `2.pdf` (3 pages),
  `1.pdf` (2 pages), `s41524-tibetan-plateau-21p.pdf` (2 pages), `navier-stokes-166p.pdf` (1 page), `yakubenko-halogen-lithium-10p.pdf` (1 page),
  totaling approximately 52 pages. These pages should be processed using OCR (GLM-OCR and PaddleOCR, which will incur costs; request user approval before running). The OCR results and manual annotations should be added to the repository.
- **Synthesized Data:** Create PDF files with standard answers (cell positions, whether to flip or not) for rotated pages, text converted to curves, image-based tables, and continued tables, which are not present in the public samples. This allows for precise scoring of structure and position. This should be done in T1.
- **Local Data:** Evaluate the local user's documents only locally, providing counts but not storing the results in the repository.
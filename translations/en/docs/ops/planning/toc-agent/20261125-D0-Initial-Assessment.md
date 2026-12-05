> English translation of [docs/ops/planning/toc-agent/20261125-D0摸底.md](../../../../../../docs/ops/planning/toc-agent/20261125-D0摸底.md). The Chinese original is authoritative.

# D0: Initial Assessment of the Local Book Repository

> Date: 2026-11-25
> Scope: This assessment covers 52 books in the development machine's book repository (a single-user development data catalog).  These books have successful OCR results, and the original PDF versions are available. For each book, the most recent OCR result is used. Only the quantity is recorded, not the book titles or content.
> Script: This is a one-time statistical analysis. The script reads the `jobs.db` file (read-only) and retrieves the `ocr/normalized/document.v1.json` file and the original PDF's `get_toc` for each book. The evaluation set script will be added to the repository later.

## Numbers

| Item | Count |
|---|---|
| Books (with OCR results and original PDFs) | 52 |
| Books with bookmarks | 28 (24 books have more than 10 bookmarks; the deepest level is 8) |
| Books with recognized table of contents pages | 13 |
| Books with both bookmarks and table of contents pages | 8 |
| Books with neither bookmarks nor table of contents pages | 19 (mostly short papers with less than 100 pages) |
| Books longer than 50 pages | 16 (of which 5 have no bookmarks: 2 have recognized table of contents pages, with 112/302 entries respectively; 3 have neither) |
| Books with title levels provided by OCR (`raw_title_level`) | **0**: All books in this batch were processed using either GLM-OCR (42 books) or PaddleOCR (10 books), neither of which provides title levels. |
| Books where the same "title" appears repeatedly on more than 3 pages (mostly headers) | 18 books; the book with the most repetitions has 6574 pages and 8670 sections, followed by 357, 147, and 65 sections. |

Examples of large books: 6574 pages (2356 bookmark entries, 17835 title candidates), 1265 pages (562 bookmark entries, deepest level 8), 863 pages (201 bookmark entries, 1166 title candidates).

## Impact on "harness" (likely a development tool or framework)

1. **No human annotation required for the evaluation set:** For the 24 books with more than 10 bookmarks, the bookmarks will be hidden during evaluation. The agent will only analyze the main text title candidates and table of contents pages to infer the structure, and then compare the results with the actual bookmarks (bookmark alignment rate, level accuracy).  In actual use, bookmarks are the strongest evidence, so they are hidden during evaluation to measure the agent's capabilities.
2. **Level determination relies solely on inference:** Since OCR does not provide any level information, all level assignments currently are guesses. The agent needs to infer the levels based on numbering, font size, table of contents indentation, and bookmarks.
3. **Headers need to be recognized:** In 18 books, significant portions of the headers are being treated as titles. The evidence package should include examples where "the same phrase appears repeatedly on many pages in a fixed position" to help the model learn to distinguish them.
4. **Large books need to be processed in batches:** Books with thousands of pages and tens of thousands of title candidates cannot be processed in a single context window. The evidence package will be divided into page segments, and the structure will be continued across batches. Bookmarks and table of contents entries will serve as the skeleton of the entire book.
5. **Low table of contents recognition rate:** Only 13 books have recognized table of contents pages. Even in longer books, the table of contents may not be recognized (e.g., the 250-page book has 4 table of contents sections and 0 entries). The evidence package should include "suspected table of contents pages" (pages with many lines ending in page numbers) for the model to evaluate.
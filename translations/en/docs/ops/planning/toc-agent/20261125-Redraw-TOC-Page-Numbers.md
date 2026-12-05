> English translation of [docs/ops/planning/toc-agent/20261125-目录页码补画.md](../../../../../../docs/ops/planning/toc-agent/20261125-目录页码补画.md). The Chinese original is authoritative.

## Appendix: Adding Page Numbers to the Table of Contents

2026-11-25. Following up on the issues discovered during the refactoring of the itemization rules (see [Refactoring Itemization Rules](20261125-Fix-Entry-Splitting-Rules.md)), the initial intention was to keep the page numbers on the original image when splitting the table of contents into individual entries. However, the text extraction process (`pikepdf_text_strip`) removes entire lines based on PDF drawing instructions. In many books, the title, bullets/dashes, and page numbers are part of the same drawing instruction. This means that when the title is removed, the associated page number is also lost. Furthermore, the translated text does not include these page numbers, resulting in a table of contents without page numbers. To simulate the effect, we performed a "wipe" using the item box boundaries: 3bfb0b: 348 items lost, 248 removed; 14e352: 200 items lost, 82 removed; d41f5f: 241 items lost, 195 removed; 80c3ad: 102 items lost, 46 removed; 16ddda, 02eb34, and d4f8c4: no items lost. We only recorded the quantity and layout, and did not copy any text from the original book.

## Approach: Each item is followed by a small block containing the page number, and the translation is simply the page number itself.

1.  **Normalization** (`ocr/document_schema/toc_pages.py`): After reading the page number, a small block is added immediately after it. This block has `structure_role = toc_page_label`, and the bounding box is `toc_entry_page_bbox` (representing the location of the page number on the original image). The text within this block is the page number.
    *   Metadata: `fixed_translation` = page number, `fixed_translation_source = "toc_page_label"` (no translation request), `toc_page_label`, `toc_page_label_source_font_size`, `toc_split_parent_block_id`, `toc_page_label_entry_block_id` (linked to the parent item, re-numbered after the entire page).
    *   `layout_role = toc`, `semantic_role = unknown`: Similar to items, these do not participate in cross-page continuation. The policy copies the original table of contents block. If the service provider does not translate the table of contents, the page number block is also not translated. The entire page is rendered as before.
    *   The block number is the same as the position of the block on the page (e.g., title, page number, title, page number...). Running normalization again will not re-split the items and page number blocks.
    *   **Do not include blocks that overlap other blocks:** This includes line breaks in titles and page numbers directly following the last line of text (books where page numbers are not in a column). In these cases, the page number falls within the item box, and the engine may shrink the item's translation to avoid overlapping text. In these cases, the original page number is kept on the image. In our tests, this occurred for 42 out of 3992 page numbers in 13 books (80c3ad: 10, 7826ab: 22, 4bdc13: 6, 8e0722: 3, bb6190: 1).

2.  **Translation:** `toc_page_label` is added to the structure role of the main translation process (in the translation package `json_extractor.py` and the rendering replica `source_page_records.py`).
    *   Both engines recognize `item_fixed_translation`. The standard translation places the fixed translation before the "keep original text if the block has only one number" section (in `translation-classic`'s `fast_path/keep_origin.py`; previously, blocks like "12" were automatically marked for keeping the original text, and blocks marked for keeping the original text were not erased or redrawn). The translation agent treats `BlockInput.fixed_translation` as the fixed translation. The table of contents agent only receives `toc_entry` and the page number block is not included in its item list. It only writes the fixed translation for the item.

3.  **Rendering** (shared by Typst and rpr_fit in `render/layout/payload/render_item.py`):
    *   The translated text and the original text of the page number block are both erased and redrawn in the same location (previously, "only render if the translation is the same as the original text").
    *   If the translated text of the item is the same as the original text (e.g., the model returns "References" or "Index" unchanged), it is also redrawn. If the page number is erased, the title on the same line will also be lost, so not redrawing that line will result in a blank line.
    *   If the item does not have a translation (e.g., translation failed or the model marked it for keeping the original text), the page number block is also marked to keep the original text (`render/layout/payload/toc_page_labels.py`, after reading the translated text in `render_plan.py`). The title and page number are kept on the original image. The page number block is placed immediately after the item, and the block number is the item's block number plus one.

### Always add page numbers, not just when they would be erased.

Choose **always add page numbers** (if there is a page number, there is a page number block).

*   In some pages, the page number and title are part of the same drawing instruction, while in others they are not (e.g., 14e352, 3bfb0b: the page number for a chapter title is a separate instruction, but the page number for a section title is not). We are only adding page numbers for those that would be lost. In the past, when we didn't add page numbers, they were inconsistently displayed, sometimes on the same line as the title, other times not.
*   The chapter number is redrawn along with the title (since the chapter number is often on the same instruction as the title when the original text is erased), and the page number is also redrawn, so the numbers on the same line have the same font.
*   We need to know which page numbers would be erased by analyzing the content stream and simulating the erasure process during normalization. Normalization should not rely on the rendering's erasure code.

Cost: Books that did not originally have page numbers (e.g., 16ddda) now have their page numbers rendered in the engine's font (without serifs, not bold, and one size smaller than the original text, the same size as the item translation).

### Do not add bullets/dashes.

Bullets/dashes (e.g., `. . . .`) are often on the same drawing instruction as the title and page number, and will be lost when erased. We are not adding bullets/dashes in this process. It is common in Chinese tables of contents not to use bullets/dashes, and page numbers right-aligned in a column can still show the correspondence. If we want to add them, we can draw a line from the right end of the item box to the left end of the page number box during rendering, and leave it for later.

## Results

We created a copy of the task (`data/` is read-only: a few pages of the table of contents PDF and the normalized document were copied to a temporary directory). We used Haiku for translation and rpr_fit for rendering (the logs confirmed that Typst was not rolled back). "Previously" referred to the same itemization process but without the page number block. We counted the page numbers that were still readable within the page number box in the translated PDF:

| Task | Page(s) | Page Number | Previously | Now |
|---|---|---|---|---|
| 20261102003842-3bfb0b | 4 | 164 | 9 | 164 |
| 20261102054308-d41f5f | 3 | 116 | 0 | 116 |
| 20261103005046-14e352 | 3 | 90 | 38 | 90 |
| 20261102093422-80c3ad | 3 | 92 | 90 | 92 |
| 20261125022856-16ddda | 3 | 62 | 62 | 62 |

We visually inspected the images page by page: the page numbers are in their original positions, right-aligned in a column, and aligned with the title (when the title is on the same line as the page number). No text is overlapped. The table of contents agent is still used for the items (3bfb0b: 2 requests, d41f5f: 3 requests, 16ddda: 1 request), and no requests are sent for the page number block. The redrawn page numbers are in the engine's font, the same size as the item translation (16ddda: page number 8.85pt, item 9.13pt, original 11.46pt), and bold page numbers are rendered as regular.

## Not yet implemented / Known issues

*   The 42 page numbers that overlap the item box are still rendered in the original image, while the page numbers that are on the same instruction as the title are still erased (e.g., 80c3ad, the first page). We need to make the engine's rendering boundaries avoid the page number (only change the replica of the document given to the engine, the original text is still erased according to the entire box).
*   Table of contents blocks that are not split (e.g., items that cannot be recognized, scans, "Preface vii" which are two or three lines long) are not within the scope of this process, so the page numbers may still be erased.
*   Bullets/dashes are not added. Bold and italic page numbers are redrawn as regular.
*   For existing tasks, the page number block only appears after re-running the OCR normalization. The old process is still used for re-translation and re-rendering.

## For the frontend

No changes are needed. The page number block is a new block that appears on the reading page, and the hover box appears on the page number. The block number is different from before (this only affects new tasks).
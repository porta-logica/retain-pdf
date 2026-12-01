> English translation of [docs/ops/planning/toc-agent/20261125-目录页拆条目第一步.md](../../../../../../docs/ops/planning/toc-agent/20261125-目录页拆条目第一步.md). The Chinese original is authoritative.

# Table of Contents Entry Extraction (Phase 1: Text Layer Only, No Model Used)

2026-11-25. The user first creates the layout for the table of contents (e.g., task `20261125022856-16ddda`, 3 pages of the table of contents). The overall structure of the book is temporarily paused.
This phase only uses the text layer of the PDF. The table of contents pages and any pages where the text layer is unreadable are left for the second phase, which will use a model to recognize the content.

## Previous Issues

- GLM-OCR treats an entire page of the table of contents as a single block, and the line boundaries are estimated (the left margin is always 50 points). The translation system treats the entire block as a single paragraph, and pages 1 and 2 are incorrectly merged into a cross-page group.
  "References 47" ends up on page 2 and is mixed with the header.
- The header "xvi Contents" is located within the table of contents block and is translated and erased.
- The engine formats the text in large blocks, losing the chapter numbers, indentation, and right-aligned page numbers.

## What Was Done in This Phase

1. **Normalization** (`ocr/document_schema/toc_pages.py`, following the `pdf_geometry.py` text layer recovery): For table of contents blocks with a text layer, the text is split into individual lines:
   - The number (or Roman numeral) on the far right of each line is the page number. The number at the beginning of the line is the chapter number (and any title attached to it within a paragraph is also separated).
   - The title is accumulated until the page number appears. A new chapter number cancels out the previous one.
   - Headers (the top 10% of the page, containing only "Contents/目录" and the page number) are excluded from the entries.
   - Level: If a line has a chapter number, it is assigned a level based on the number of periods (e.g., `1` for level 1, `1.2` for level 2). If a line does not have a chapter number, lines starting in the chapter number column are level 1 (e.g., conclusions, appendices, indexes), and lines starting in the title column are level 2. Lines that are indented further are incremented by one level.
   - If there are fewer than 3 entries, or the page numbers are in reverse order, the block is considered unrecognized and remains as a single block.
2. **Entry Block:** `structure_role = toc_entry`, `layout_role = toc`, `semantic_role = unknown` (not included in cross-page continuation). The bounding box extends from the chapter number (if present) to 6 points before the page number column. The text is "Chapter Number Title" - the original text is erased within the bounding box, and the entire paragraph is deleted. Because the chapter number is often part of the same paragraph as the title, the entire paragraph is erased. Only the title is included within the bounding box, and the chapter number is redrawn. The page number column and header are left unchanged in the original image. The policy is to copy the original table of contents block (if the service provider does not translate the table of contents, it will not be translated).
   Metadata includes `toc_entry_number`, `toc_entry_page_label`, `toc_entry_level`, `toc_entry_source_font_size`, `toc_entry_line_count`, and `toc_split_parent_block_id`. Multi-line titles are each placed within their own line box.
3. **Block Number:** The entire page is renumbered. The block number is equal to the position of the block on the page (all adapters use this numbering system. The translation translates the entry number as `pNNN-bNNN`, and the rendering engine also uses the position to calculate the translated text. It starts numbering from the highest number and goes backward, but the rendering engine was misaligning the translated text by one position). All previous block numbers in the document are replaced with the new numbers.
4. **Translation:** `toc_entry` is added to the main translation structure (in the `json_extractor.py` and the `source_page_records.py` copies for rendering). Each entry is a separate item, and only the title is translated.
5. **Layout** (rpr_fit, `render/output/rpr_fit/toc_entries.py`): For entries where the original text takes up two lines, but the translated text fits in one line, the bounding box in the rendering engine's document copy only includes the last line (the page number line). The translated text is aligned with the page number. The background color is applied based on the entire bounding box from the `visual_profile`, and the original text is erased within the bounding box of the translated entry. The estimated width is 0.8 times the font size of the original text (rendering engines typically make the Chinese table of contents slightly smaller).

## Results (`20261125022856-16ddda`, Haiku)

- 16 + 26 + 20 entries were extracted from the three pages. The headers (two lines) are retained in the original image. 63 items were translated (the title "Contents" on page 1 is an additional item). There are no cross-page continuation groups, and there were 0 QA issues.
- The translation includes chapter numbers, indentation for subsections, and right-aligned page numbers. Conclusions, appendices A-D, the glossary, and the index are all level 1. Multi-line entries and page numbers are on the same line.
- The page numbers in the translation are slightly smaller than in the original text (9.1pt in the engine vs. 11.46pt in the original), and the font size is mostly consistent for the entries. Some longer entries were slightly larger in the rendering (9.8pt).

## Next Steps

- Scanned table of contents pages (without a text layer): In the second phase, the model will recognize the entries from the lines and perform rule checking.
- The table of contents for 13 other books has not yet been reviewed individually. Unrecognized pages will remain as single blocks, which will not make things worse.
- Existing tasks must be re-run with OCR normalization to use the new extraction method. Only running the translation or layout will use the old, single-block approach.

## For the Front-End

No changes are required. The front-end receives individual blocks, and the hover box will follow the entry. The block numbers will be different from the previous version (this only affects newly processed tasks).
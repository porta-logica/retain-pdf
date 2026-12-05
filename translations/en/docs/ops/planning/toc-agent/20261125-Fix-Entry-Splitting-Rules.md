> English translation of [docs/ops/planning/toc-agent/20261125-拆条目规则修正.md](../../../../../../docs/ops/planning/toc-agent/20261125-拆条目规则修正.md). The Chinese original is authoritative.

# Rule Correction for Splitting Entries (for books with a table of contents)

2026-11-25. [First step for splitting table of contents entries](20261125-First-Step-Splitting-TOC-Page-Entries.md) has only been adjusted for one book (`20261125022856-16ddda`);
[Measurement from line 1](20261125-Track-1-TOC-Agent-Translation.md) revealed that two books were split incorrectly (the table of contents agent flagged them, but they were returned to regular translation, and the splitting itself was incorrect).
This time, we're using the 13 books identified in [Initial Assessment](20261125-D0-Initial-Assessment.md) as a regression set, examining the text layer of each book, and adjusting the rules in `ocr/document_schema/toc_pages.py`.
We are only recording the quantity and formatting, not the book title or the text within the book.

## What went wrong

| Formatting | How it was previously split | Reason |
|---|---|---|
| Leading dots and lines, with the title, dots/lines, and page number all in the **same segment** (`Title . . . . 105`), chapter number format "4-2" | The entire row was combined into a single entry (with 10-15 lines, and the page number embedded within the title) | The page number is only recognized if it's a "separate segment" and located in the right-hand column; "4-2" is not recognized as a chapter number, so it cannot start a new entry. |
| The page number is directly after the title, not in a separate column (`Some Title 37`) | The page number remains within the title; appendix rows without page numbers are concatenated to the next row | Same as above; the page number is not recognized if it's not in the right-hand column within the block width. |
| The leading dots are in a separate segment | The leading dots remain within the title | The leading dots were not extracted. |
| Page numbers are in formats like "1-7" (chapter-page), "S2" (supplement), "5-35" (start/end page), or "57.1" | The page number is not recognized, or the entire block is not split | Only pure numbers and Roman numerals are recognized as page numbers. |
| Superscripts/subscripts (e.g., "2" and "+" in H₂⁺) are positioned half a line higher than the main text | They form a separate line, creating an entry that only contains "+". | This is due to the y-center alignment, which positions the superscript/subscript too far from the main text. |
| Accents (e.g., "¨") are written as "¨" followed by the letter | The title contains a space followed by an accent mark before the letter "o". | The accent mark was not converted back to a proper character. |
| The OCR software misreads a page number in the text layer (149 is read as 159) | The entire page is not split | If the page number is incorrect even once, the entire page is not recognized. |

## New Rules

1. **Page Number:** Arabic numerals (with optional prefixes, hyphens, or periods: "12", "S2", "A-3", "1-7", "5-35", "57.1") or Roman numerals.
   (Recognize Roman numerals according to their standard format; words like "Civil" and "Mix" are not considered page numbers). The page number can be a separate segment or part of the same segment as the title and leading dots/lines.
   We are switching to `PyMuPDF`'s `rawdict` to split segments based on the position of each character, so that the entry box does not overlap the page number.
   - **Reliable:** Located in the right-hand column, or preceded by leading dots/lines.
   - **Not as Reliable:** Directly after the title, or an Arabic numeral separated only by a space (only pure numbers are recognized within the same segment).  The page number is **not recognized** if it is formatted like this. If it is formatted this way, the page number is considered a title number ("Part 2"); if it is not formatted this way, it is recognized, and then the page number might "go backward" (e.g., 150, 149, 148), which will cause the system to stop recognizing it.
2. **Leading Dots/Lines** (`. . .`, `....`, `…`, `·`, `•`, etc., including short dashes within the scanned text): Remove these from the title and treat them as a gap between the title and the page number.
   A row with leading dots/lines but no page number also ends an entry (previously, these would be concatenated to the next row).
3. **Chapter Number:** "1", "1.2", "4-2", "4–2", "A-3", "A.", "IV." If the chapter number is in a separate segment, it is directly recognized (numbers and Roman numerals must be at least 4 points away from the title to avoid mistaking "A" for a chapter number). If the chapter number is part of the same segment as the title, such as "4-2 Title" or "A-3 Title", it is also split (based on the position of the characters). The level is determined by the number of separators in the chapter number (e.g., "4-2" or "1.2" are level 2).
4. **Where a new entry begins:** A row that starts with a chapter number; a row that starts with "Appendix", "Annexure", "Annex", "Chapter", "Part", "Приложение", "Глава", "Раздел", "Часть", or "附录" (the words are kept within the title and passed to the model for translation). A row that is more than 8 points to the left of the starting point of a row without a chapter number (e.g., in a collection of papers, the author's line below the title). The author's line is a separate entry without a page number. Entries with chapter numbers often start from the chapter number column, or even further to the left, and this is treated the same way as a line break. A single line with only a page number (or leading dots/lines followed by a page number) ends the title of the previous entry.
5. **Superscripts/Subscripts:** If the font size is less than 0.8 times the median font size of the block, and the segment contains no more than 3 characters, attach it to the nearest line (if it is far from any line, it forms its own line).
6. **Accents:** Combine diacritics (e.g., "¨ ´ ˆ ˜ ˇ ˚") with letters to form a single character (only combine with vowels and common consonants; do not combine "don't").
7. **Is this a table of contents?** (If not, treat the entire block as a single entry): The entry must contain at least 3 entries; at least 2 entries must have page numbers, and this represents no less than one-third of the total entries. The author lines in a collection of papers are considered the same as having a page number. Lists with bullet points, and regular paragraphs are not considered. The page number should not "go backward" (compare with the previous entry only, allow one backward entry every 15 page numbers to account for misread page numbers). Index pages and pages from the main text that are incorrectly recognized as a table of contents will have page numbers that jump back and forth repeatedly, far more than just a few.
8. **Level** (for entries without chapter numbers): If the entry is in the leftmost chapter number column, or further to the left, it is level 1; if it is in the same column as a deeper-level chapter number, it is that level; if it is in the same column as a level 1 title, it is a subsection; if it is in the same column as level 2 or lower titles, it is the same level (e.g., "习题" (Exercises) and "小结" (Summary) are next to sections with numbers). If there are no entries without chapter numbers on a page, the entries are considered to be level 1 from left to right.
9. The metadata for each entry block now includes `toc_entry_page_bbox` (the bounding box of the page number in the original image; if the page number was not recognized, this will be `null`), which is used for the supplemental page number drawing mentioned above.

The table of contents agent has been modified in one place: the chapter number prefix for main section titles is now recognized as "4-2" (in `match.py` and `validate.py`'s `tidy` function), whereas previously it only recognized "2.3".

## Results

Splitting entries (only looking at the table of contents pages, running the copied document, not creating a task directory):

| Task | Table of Contents Block | Split Blocks (Before → After) | Number of Entries (Before → After) | Notes |
|---|---|---|---|---|
| 20261101154521-25e53c | 5 | 0 → 0 | 0 → 0 | Scanned document, no text layer (step 2) |
| 20261102003842-3bfb0b | 9 | 9 → 9 | 348 → 348 | Appendix section "B.1" is now recognized as a chapter number (level 2) |
| 20261102054308-d41f5f | 7 | 7 → 7 | 83 → 241 | Leading dots/lines + "4-2" chapter number; 15 rows concatenated, 14 rows without page numbers → 0 |
| 20261102084544-02eb34 | 2 | 2 → 2 | 23 → 23 | Accents are combined |
| 20261102093422-80c3ad | 6 | 4 → 4 | 98 → 105 | Page number not in a separate column; 47 rows without page numbers → 3 (these were originally chapter title rows); two index pages are still not split |
| 20261103005046-14e352 | 7 | 7 → 7 | 200 → 200 | No change |
| 20261103044311-4bdc13 | 89 | 0 → 72 | 0 → 2419 | "1-7" format page number + leading dots/lines; 17 blocks that were not split are short rows (not enough for 3 entries) |
| 20261104101431-7826ab | 21 | 18 → 18 | 487 → 568 | Leading dots/lines and page number in the same segment, "57.1" and "5-35" page numbers; 480 rows without page numbers → 13 (misread characters in the text layer of the scanned book) |
| 20261107112510-8e0722 | 4 | 2 → 2 | 12 → 20 | Collection of papers, author lines are separate entries; the text layer is recognized from the scan, so there are OCR errors in the page numbers |
| 20261116102404-b3ab48 | 1 | 1 → 1 | 9 → 9 | No change |
| 20261120140732-bb6190 | 1 | 1 → 1 | 7 → 8 | "S2" format page number; previously, no page numbers were recognized, and two rows were combined into one |
| 20261125011331-d4f8c4 | 2 | 2 → 2 | 19 → 19 | No change |
| 20261125022856-16ddda | 3 | 3 → 3 | 62 → 62 | 16 + 26 + 20, the same as before |

The table of contents agent only runs on the split entries (Haiku, `toc_fixed_translations`), with the results in a temporary directory:

| Task | Entries | Requests | Returns | Matched main section titles | Previous (line 1) |
|---|---|---|---|---|---|
| 20261102054308-d41f5f | 241 | 6 | 0 | 188 (before changing `match.py`) 35 | 83 entries, 3 requests, 15 returns, 60 |
| 20261102093422-80c3ad | 105 | 3 | 0 | 96 | 98 entries, 6 requests, 51 returns, 41 |
| 20261107112510-8e0722 | 20 | 3 | 0 | 2 | 12 entries, 2 requests, 0 returns, 5 |
| 20261120140732-bb6190 | 8 | 1 | 0 | 3 | — |
| 20261125022856-16ddda | 62 | 1 | 0 | 0 (no main section titles) | 62 entries, 1 request, 0 returns |

For task d41f5f, the number of matches was 60 because the chapter number prefix ("1-1") was included in the main section title. After changing `match.py`, you need to compare without the chapter number prefix.
For task 8e0722, the number of matches went from 5 to 2 because the text layer in this book was recognized from a scan, and the writing style of the main section titles didn't match the table of contents titles in the first place; 3 of the entries were not thoroughly checked.

## Issues that haven't been addressed / discovered

- **The original text will be erased when the page number is deleted** (this has been happening since the first step, and it's not caused by this change): When erasing the original text, the PDF drawing instructions are used to delete the text. If a drawing instruction overlaps even partially with the entry box, the entire instruction is deleted.
  In some books, the title, leading dots/lines, and page number are all part of the same drawing instruction. Even if the page number is not within the entry box, it can be erased, and since the translated text does not include the page number, the line will appear to have no page number.
  Simulate the erasing process by running the entry box and check if the page number is still present: For 16ddda, all 62 page numbers are present; for 02eb34, 23 of the 23 page numbers are present; for d4f8c4, all 16 page numbers are present;
  For 3bfb0b, 248 out of 348 page numbers are missing; for 14e352, 82 out of 200 page numbers are missing; for d41f5f, 195 out of 241 page numbers are missing; for 80c3ad, 46 out of 102 page numbers are missing.
  This needs to be fixed in the rendering part: Add the page number (and leading dots/lines) back using `toc_entry_page_bbox`, or split the drawing instruction before erasing.
- Scanned documents (25e53c) have poorly recognized table of contents pages, and the text layer recognition is very poor for some books (8e0722: page numbers are recognized as symbols, and the author and title are merged together): Use the second step to recognize the image.
- Short entries (4bdc13 has 17 such entries) that consist of only one or two lines are not split and are treated as a single block.
- Tables of contents with two columns (two entries per line) are not handled; they will be blocked by the "page number going backward" and treated as a single block.
- Some OCR errors in the text layers of scanned books (e.g., "71 .1", "11 О", colons in leading dots/lines): These cases should be handled by the translation system.
- Existing tasks need to be re-run from the OCR normalization step to get new splitting results.
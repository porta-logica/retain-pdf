> English translation of [docs/ops/planning/toc-agent/20261129-R1：目录原位替换渲染.md](../../../../../../docs/ops/planning/toc-agent/20261129-R1：目录原位替换渲染.md). The Chinese original is authoritative.

# R1: In-place replacement rendering of the table of contents

> Date: 2026-11-29 (start on 11-28)
> Previous: [User defined: In-place replacement of the table of contents page](20261128-User%20Defined%20-%20In-place%20Replacement%20on%20the%20Catalog%20Page.md) (Step-by-step for R0-R4). Branch `feat/toc-replace`, base `feat/toc-title-spans` (R0).

## 1. What was done

The `toc_mode` parameter is rendered: `reflow` (default, the old way of rearranging entire entries + adding page numbers, no change) / `replace` (in-place replacement). The parameter location is the same as `source_cleanup_strategy`: `params.toc_mode` in the rendering spec (provider/book spec in `render.toc_mode`), and it goes into `foundation/config/layout.py` as `TOC_MODE`. Rust job parameters, contracts, and frontend switches will be left for R4 (users will decide the default based on the visual results).

The code is in `backend/pipeline/retainpdf_pipeline/render/output/toc_replace/` (see the README there):

1. **Planning** (`render_plan.py` → `plan.py`, before main text layout): For each page, read the `toc_entry_title_lines` from R0, and on the original PDF, determine which lines each translation should be written on, the font size, and which characters to erase. On a copy of this page, actually erase the characters and run checks. If characters that should be erased are not erased (R1), or if the erasure is incomplete (R1), the entry is changed to preserve the original text and try again. If the text layer is erased but characters are still visible on the image (invisible text layer, characters are on the image), the entire page is converted to a scanned image. If that still doesn't work, the page is reverted to reflow. For pages where planning is complete, the table of contents entries and page number blocks are changed to preserve the original text (`toc_page_labels.held_item`): the main text layout does not erase or rearrange them.
2. **Character Replacement** (`executor.py` → `apply.py`, after main text layout, before the table section): The same process is used as for the table section – on the translation PDF, erase characters according to the plan, create a small PDF with the translation, overlay it, run checks again, and write the results into the rendering diagnostics under `toc_replace`.
3. **Reader Page** If there is a layout (from `rpr_fit`), it is added (`reader_layout.add_reader_layout_toc`): For each page, add a frame around the title and original text (`erase`, background color is taken from the original page; for scanned pages, it's a frame over the text), and add the table of contents blocks (the same as the engine's blocks, one character per cluster, `font` is the key for the regular body font). The reader page does not need to be modified.

rules: [
{
"action": "erase",
"description": "For each line of text, a fine probe is inserted from the center of the first character to the center of the last character. PyMuPDF only removes characters that the probe touches. Chapter numbers, punctuation, and page numbers within the same drawing instruction are preserved; superscript and subscript characters that are not on the baseline are treated as individual points. Scanned images (of invisible text layers) are framed with a solid color based on the title row. The scope of the color fill is determined by outlining the chapter numbers, punctuation, page numbers, and author lines, and then extending the fill outwards from the OCR bounding box (which is often smaller than the actual characters in the image) until it reaches the ink. The fill color is taken from the most common color in the surrounding area of the line."
},
{
"action": "write",
"description": "The original x-coordinate of the first character, the original baseline, the font size of the original title, and a standard black font (same font as the main text: a fine weight W300 static instance; if unavailable, use the Source Han Serif regular font) are used. The line width is set to 0.3 characters before the first character that remains on the line. Multiline titles are wrapped according to the original text (see section 1.1). If the text does not fit, it is reduced by 2% at a time, with a minimum reduction of 0.8 times the original size. If it still does not fit, the original text is preserved and flagged in the diagnostic `needs_model` (to be handled by R2)."
},
{
"action": "no_change",
"description": "No translation is provided, or the translation is identical to the original text, or the translation contains no Chinese characters (names, code names, and models are only returned as the original text). If the translation contains formulas or tags (e.g., '$', HTML tags, which must be rendered using a typesetting engine; R1 does not handle this), or if the font contains characters that are not present in the original font. For label columns: If an entry has a `toc_entry_label`, the original label or the translated version (e.g., 'Chapter 1', 'Appendix A') is removed from the beginning of the translation, and only the title is displayed."
},
{
"action": "measure_width",
"description": "PyMuPDF reads the character width from the same font file as the main text (the engine's character width table is derived from this). A spacing of 1/4 character is added between Chinese characters and Latin letters/numbers (using the `add_cjk_latin_spacing` function in the engine and Typst). Spacing adjustments for Chinese punctuation and leading/trailing punctuation have not been implemented. The engine does not have a command-line interface for 'measuring a line of text', so its internal modules cannot be modified without being tightly coupled to the engine's private code. Therefore, the engine is not used to measure the width. The PDF is rendered one segment at a time (with a 1/4 character spacing added between segments), and the x-coordinate of each glyph in the rendered layout is the same as the original."
}
]

### 1.1 Multiline Titles Follow Original Text Wrapping (2026-11-29 User Defined)

After reviewing the approach from 11-28 (where the original text was two lines, and the translation was placed on the page number line when it fit, starting with the first line if there was a chapter number), the user said: \"Our table of contents has line breaks, but our translation becomes a single line.\" This has been changed to **follow the original text wrapping**. The following two rules from 11-28 are now superseded:

1. If the original text title spans multiple lines, the translation is also divided into the same number of lines. Each line of the translation is placed at the starting point and baseline of the corresponding line in the original text, and each line contains characters. The page number is kept in the original image and is placed after the last line.
2. The breaking point is located near the proportionally calculated position where a break can occur: For Chinese text, breaks are made between characters, avoiding the beginning and end (punctuation and right parentheses are not placed at the beginning of a line, left parentheses are not placed at the end of a line). For Latin words, numbers, and formulas, they are not split (if both sides are not Chinese characters, and there is no space in the middle, they are not split). Each line must have at least 2 characters. If the last line, calculated proportionally, does not fit, the process is repeated to try to fill each line as much as possible.
3. If the translation is too short to be broken (the number of characters is less than 2 times the number of lines), it is reverted to the original state: The entire translation is placed on the page number line (if there is a chapter number, it is also placed on the page number line, and the chapter number remains in the original image).
4. If a line does not fit, the font size is reduced proportionally (with a minimum reduction of 0.8), and if it still does not fit, the original text is preserved.

The code is located in `text.py` (`split_by_lines`) and `plan.py` (`_place_lines`). The R5/R6 checks are updated to record the number of lines that follow the original text wrapping, the number of lines with fewer than 2 characters, and the number of lines that are reverted.

### Fields Written by the Agent (R2, PR #252) that Understand Context

- `toc_entry_keep_original`: If set to true, the original characters in the entry will be preserved and not altered (status `kept_original`).
- `toc_entry_author_lines`: Author lines are marked as protected boxes. The background color of the scanned image should not cover these; otherwise, it will be flagged in the R2 report.
- `toc_entry_text_layer`: `invisible` / `visible` determines whether the page is processed based on the scanned image or the text layer. If this field is missing, the system checks the number of visible characters in the title (text rendering mode 3). These fields do not exist when R2 is not run; in that case, the default settings are used.
- `toc_entry_text_layer = none` (for scanned images without a text layer): R2 reconstructs the entry based on OCR boxes. R3 testing on 25e53c, page 5, revealed that previously, nothing had been altered.
- Similar to `invisible`, the scanned image is used. If characters cannot be read from the page, a "dummy" character is created for each row based on the `toc_entry_title_lines` boxes, and the background color is added before writing.
- The boxes for chapter numbers, labels, and page numbers also limit the width of the characters that remain on the right side. The font size uses the `size` value recorded in the box (R2 overestimates the height, which is consistent with the text layer page size). R1 does not reduce the font size.
- R3 replica verification: For 25e53c-p4, the model was modified, and all 25 items were changed. For 8e0722-p18, 11 items were changed. R1 shows the outer edge, R2 shows the covered area, and R3 shows all characters with a 0 value (images are in scratchpad/r3/png-r1fix/).

## 2. Checks (R1–R9)

During the planning phase, the process is run once on the replica (to determine which lines to preserve original and which pages to return). When replacing characters, the process is run again on the translation PDF (and the results are written to the `toc_replace.checks` and `totals` diagnostics):

| # | Metric |
|---|---|
| R1 | Text layer: Number of remaining characters after erasing the characters in the title; Visual inspection: Number of rows with ink residue within the title boxes; Scanned image: Number of lines with ink residue outside the edges of the boxes (1.2pt). |
| R2 | Text layer: Number of characters before and after erasure that are the same (±0.3pt difference in position); Scanned image: Number of times the background color covers other characters, chapter numbers, labels, page numbers, and author lines. |
| R3 | For each newly written row, check if any original characters remain. |
| R4 | Original font size used / font size reduced (minimum factor) / font size too small, and the original is preserved. |
| R5 | The number of lines used is not greater than the number of original lines. (Always true); Number of empty lines. |
| R6 | The number of lines in a multi-line title that are divided according to the original (split into the same number of lines); Number of lines with fewer than 2 characters. Number of lines that are too short and are returned (the line with the page number). |
| R7 | The written characters are the same as the translation title. |
| R8 | The written characters do not contain `$` characters, HTML tags, or Markdown markers. |
| R9 | Distance (in characters) from the end of the title to the period/line or page number; Median distance (in the original and translation), record only the count. |

Test `backend/pipeline/devtools/tests/rendering/test_toc_replace.py` (28 items, merged into a PDF): Period and title on the same instruction, one instruction per period, page number immediately follows the title, divided according to the original (two lines of Chinese, two lines of Chinese-English mixed, three lines), too short lines are returned (the line with the page number), avoid word breaks at the beginning and end of lines and for non-Chinese words), label column, translation is missing or matches the original, reduced to 0.8, font size too small, and the original is preserved, scanned image (text layer is invisible), text layer is placed on top of the image (characters remain after erasure, so process as a scanned image), R2's three fields; R1, R2 (text layer and scanned image), R3, R5, R7, and R8 each have counterexamples; reader layout filling.

## 3. Regression (replica of the local job, no cost)

`devtools/toc_replace_compare.py`: The same translation is used with reflow and rendering (rpr_fit) to create three-column tables (Original | reflow | replace) and a checklist.
A copy in the scratchpad:data directory, document.v1 (the table of contents block is not split), extracts the table of contents pages, and re-splits the entries using the R0 code. For 5 small job, the translation uses the original version (toc-agent + Haiku, 537 entries, 536 of which match the newly split entries; d41f5f, one original entry contains control characters that do not match, so there is no translation); 8e0722 uses the old, complete translation and checks each line against the entries.

After splitting the lines according to the original text (2026-11-29, R0 has added label splitting and directory rows that were previously outside the table of contents block; 80c3ad, 4 old translations that were newly added to the table of contents are missing, and are using fake Chinese:
Preface, Acknowledgements, "1. Fluid dynamics, energy quantization, and atomic structure", "4.3 Electron spin resonance spectrum"):

| Book | Page | Entry | Original font size | Reduced font size | Not applicable | Not changed (same as original / no translation / other) | Multiline | Split according to original | Returned due to being too short | Empty lines | R1 | R2 | R3 | R7 | R8 | Gap (characters, original → translated) | Scanned page | Re-layout | Reader layout (characters) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 16ddda | 3 | 62 | 52 | 0 | 0 | 10/0/0 | 11 | 11 | 0 | 0 | 0/0 | 0/0 | 0 | 0 | 0 | 14.24 → 18.75 | 0 | 0 | 514/514 |
| 3bfb0b | 4 | 164 | 164 | 0 | 0 | 0/0/0 | 5 | 5 | 0 | 0 | 0/0 | 0/0 | 0 | 0 | 0 | 23.99 → 28.95 | 0 | 0 | 1368/1368 |
| d41f5f | 3 | 116 | 115 | 0 | 0 | 0/1/0 | 5 | 5 | 0 | 0 | 0/0 | 0/0 | 0 | 0 | 0 | 0.67 → 8.0 | 0 | 0 | 908/908 |
| 14e352 | 3 | 90 | 90 | 0 | 0 | 0/0/0 | 4 | 4 | 0 | 0 | 0/0 | 0/0 | 0 | 0 | 0 | 13.15 → 18.27 | 0 | 0 | 541/541 |
| 80c3ad | 3 | 109 | 109 | 0 | 0 | 0/0/0 | 11 | 11 | 0 | 0 | 0/0 | 0/0 | 0 | 0 | 0 | 1.0 → 8.69 | 0 | 0 | 1028/1028 |
| 8e0722 (scanned) | 2 | 20 | 9 | 0 | 0 | 7/4/0 | 8 | 7 | 1 | 4 | 0/0 | 0/0 | 0 | 0 | 0 | 14.1 → 29.28 | 2 | 0 | 456/456 |

- 5 documents, 541 items: 540 items with the original font size, 0 items with a smaller font size; 36 multi-line headings are all formatted according to the original text, with no items being rejected; each line has at least 2 characters; page numbers, leaders, chapter numbers, and tags are all present (R2 has 0 errors); the 13 Annexure tags with the ID 80c3ad and the 6 CHAPTER tags with the ID 14e352 remain in their original positions in the layout; in the reading page layout, each character can be found at the same position (±0.6pt) in the translation PDF (characters retrieved using NFKC: the font subset's ToUnicode converts "力" to a Kangxi radical and "-" to U+2010).
- 8e0722: The scanned images have passed the geometric checks (no characters are visible outside the boxes, and page numbers are not covered), but the content itself is incorrect (the author's name is merged with the heading, the OCR for page number "xvii" is "XVli", and the entire translation is incorrectly aligned line by line); the characters that were replaced are incorrect – this requires understanding the context (R2); R2 removes the author's name row and then checks the page number.
- The images are located in the scratchpad directory at `r1/cmp/png/<book>-p<page>.png`.

## 4. Remaining Tasks

- The tags in R0 were not correctly cut (e.g., "Annexure iV" has mixed capitalization, the number and heading are in the same fragment, "CHAPTER 2" is on a separate line) and have been corrected in R0 (commits 43b04180a, 5e97fe975).
- The entries for formulas (`$...$`) should remain in the original format; if they need to be changed, these items should be sent to the rendering engine.
- The compression of Chinese punctuation and the removal of punctuation at the beginning and end of lines have not been implemented (rarely seen in the table of contents headings).
- The default values remain unchanged; the final decision will be made after reviewing the three-column layout (R4).

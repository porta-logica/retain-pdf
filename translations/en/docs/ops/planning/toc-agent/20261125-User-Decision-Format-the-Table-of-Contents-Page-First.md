> English translation of [docs/ops/planning/toc-agent/20261125-用户定：先做目录页的排版.md](../../../../../../docs/ops/planning/toc-agent/20261125-用户定：先做目录页的排版.md). The Chinese original is authoritative.

# User Story: Prioritize Table of Contents Layout

> Date: 2026-11-25
> Previous: [User Story: Build a Harness with Models and Simple Rules](20261125-User-Decision-Build-a-Harness-with-a-Model-and-Simple-Rules.md), D0 Baseline, D1 Harness (branch `feat/toc-agent-harness`, not merged).

## User Feedback

"With over 6000 pages, the main issue with the table of contents is the layout, for example, as seen in 20261125022856-16ddda." After discussing the approach, the decision was made: **Implement using the "Table of Contents Agent" approach.** The previous work on "overall book structure" will be paused, and the branch will remain unmerged.

## Problems with the Current Task (3 pages of the Table of Contents, using the rpr layout engine)

- The translated text is left-aligned and presented as a continuous line: The page number is placed after the title, instead of being right-aligned in a column; chapter numbers and titles are crammed together; sub-sections are not indented; there are no blank lines between chapters; the font is too large, leaving a large empty space at the bottom of the page.
- The last entry on the first page, "References 47," appears at the beginning of the second page, merging with the second page's header "xvi Contents" to create "References 47 xvi Contents."

Reasons (based on code and product verification):

1. The OCR (GLM-OCR) processes an entire page of the table of contents as a single block, with estimated bounding boxes (all lines have the same left edge), losing indentation information. The rule for parsing entries requires a delimiter (e.g., a dot or two spaces) between the title and the page number, but none were recognized for sub-sections (only 6 out of 27 lines were recognized on the second page), causing the layout to revert to plain text.
2. The two pages of the table of contents are concatenated into a single cross-page continuation group (`cg-001-001`), and the line-by-line splitting is incorrect.
3. The OCR includes the page header "xvi Contents" within the table of contents block.
4. Only the older Typst pipeline supports structured table of contents entries. The current default rpr pipeline does not consider `toc_entries`. Additionally, in the Typst pipeline, if the number of entries is less than the number of lines, the translated text for the i-th line is paired with the i-th entry, causing misalignment of the titles.

## Approach

**Do not modify the layout engine. Instead, break down the table of contents block into individual blocks, each containing only the title.** The chapter numbers, page number column, and page header from the original image will remain unchanged and will not be included in any block. Each title will be a separate, independent block, placed in its original position with the original indentation. The translated text will be placed accordingly. Indentation, right alignment of page numbers, and spacing between chapters will naturally match the original. During translation, each entry will be treated independently and will not be part of a cross-page continuation.

**The Table of Contents Agent (model + simple rules) will identify entries:**

- **With Text Layer:** The rules will measure the characters and position of each line from the text layer (chapter number column, title, page number column) to generate candidate entries (combining multi-line titles into a single entry, highlighting the header separately). The model will then use this information ("line + position + candidate") to verify and correct (merging, splitting, header identification, level adjustment). Rules will check for completeness (ensuring each line is accounted for, page numbers do not decrease within a page, and numbers and page numbers remain consistent).
- **Without Text Layer (Scanned Document):** Only the OCR output is available, and the position information is unreliable. The model will identify entries based solely on the text. When placing the text, it will revert to the entire block and re-layout according to the table of contents style (second step).

## Order of Operations

1. **Text Layer Approach:** Break down the table of contents into blocks and use the model for verification. This will be implemented for the 3 pages of the current task, and the results will be compared side-by-side with the current version.
2. Run this process on other books in the local library that have been identified as containing table of contents pages (D0: 13 books) to verify the accuracy of the block separation.
3. Implement the process for scanned table of contents pages.
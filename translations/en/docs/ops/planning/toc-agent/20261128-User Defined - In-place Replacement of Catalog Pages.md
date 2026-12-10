> English translation of [docs/ops/planning/toc-agent/20261128-用户定：目录页原位替换.md](../../../../../../docs/ops/planning/toc-agent/20261128-用户定：目录页原位替换.md). The Chinese original is authoritative.

# User Requirement: In-place replacement of the directory page, without reformatting.

> Date: 2026-11-28
> Previous: [User Requirement: Agent translation of tables and directories, and layout](20261125-User-Decision-Agent-Translation-and-Layout-for-Tables-and-TOCs.md) (Line 2, the item "Directory: Rule layout" is deprecated),
> [Adding page numbers to the directory](20261125-Redraw-TOC-Page-Numbers.md).

## What the user said:

"Next, we need to create an agent for directory layout. First, let one agent gather information about various directory structures. Then, we only need to replace the text in the directory section; the two agents will collaborate."

After reviewing the sample of rule layout (uniform font size, original indentation, page number alignment, adding dotted lines), the user rejected it: "We only need to replace the original text. We will not re-layout the directory...
Many directories are very messy, and it's simply impossible to layout them successfully! What we need to do is understand the relationships within the context. Some directories are very complex, for example, some text is written on two lines."

A paragraph is left blank between the title and the dotted line: "It's nothing, it's not a big problem, people can understand it."

## Research and Prototype (no cost, all done on copies)

- Samples: 91-page directories (15 copies on this machine, 71 pages; 12 public PDF files, 20 pages each), divided into 28 categories (dotted lines, page numbers on the right side / immediately after the title / on the left / at the beginning of the line, multi-line titles,
label columns, collections of papers with authors, two-column layout, across pages, scanned documents, Chinese and Japanese original...). The most common problems in the current translations: incorrect indentation levels (35 pages), page numbers placed after the title (29 pages), dotted lines erased or drawn incorrectly (17 pages), font size inconsistent with the original text (13 pages) – these are all caused by "complete re-layout". In-place replacement does not have these issues.
- In-place replacement prototype: Extract the characters of the title from the text layer, character by character, and only erase these characters (the chapter numbers, dotted lines, and page numbers in the same drawing command remain on the original image). The translation is written on the x-coordinate of the original first character and on the original baseline, and the width extends to the first remaining character (dotted line or page number) on the right side of the line. Multi-line titles are split back into their original lines based on the width of each line.
5 small job, 16 pages, 537 entries, with existing translations: 527 entries retain the original font size, 0 entries have reduced font size (10 entries are the model returning the "References" unchanged, the original font remains unchanged);
534/534 page numbers and 2361/2361 dotted lines remain in place; 42 multi-line title translations are displayed on a single line. Complex samples (centered entries, Part separators, five-line long title in a Russian figure frame) are also displayed correctly;
The failure case is the scanned book 8e0722 (invisible OCR text layer, erasing the text layer does not erase the characters on the image).

## Requirements:

| # | Issue | Resolution |
|---|---|---|
| 1 | When the original text takes two lines and the translation takes one line, where should they be placed? | Place them on the same line as the page number; if there is a heading number, place it on the first line (the heading number is on the first line, so it doesn't have to be separated). |
| 2 | What to do when it doesn't fit? | Use a smaller font size for this line, with a minimum of 0.8 times the normal size; if it still doesn't fit, consult the model (for incorrect entries or when line breaks are needed); if the model can't handle it, keep the original text. |
| 3 | Labels (Chapter 1, Annexure I, Part II) | Do not translate; leave them as they are in the original image (same as heading numbers). |
| 4 | Boldness, color, and font of the translation | Use a standard font, black color (Song font, the same font as the main text). |
| 5 | Entries that are not translated (References, names, code names) | Leave the characters as they are; do not erase or redraw. |
| 6 | Characters on the table of contents page that are not entries | Translate the main title (Contents) normally; keep the original text in the header. |
| 7 | When to ask the model for context? | Only ask when the rule is unclear (few entries, monotonous page numbers, double columns, page numbers on the left, author line present, invisible text layers, main text title does not match). |
| 8 | Scanned documents | Do the initial processing together: cover the text with a background color based on the OCR line boxes and then write; if the boxes are inaccurate, you may erase parts of the lines, page numbers, etc.; carefully check the image. |
| 9 | Old "re-layout + manual page number addition" | Keep as a backup: enable/disable the `reflow` / `replace` switches; merge it in without changing the default behavior initially; users can compare it with images from other books before deciding. |
| — | The space between the title and the lines | Ignore; just count the lines. |

Technically, it is recommended to put context recognition in the `toc-agent` (this is a specific implementation of line 1 "recognize entries", not a separate module); use the `layout` engine for measuring width and line breaks; and define default values step by step.

## Steps (Each step can be merged independently, and merging does not change the default behavior)

| Step | Branch | What to do | Cost |
|---|---|---|---|
| R0 | `feat/toc-title-spans` | When splitting entries, record each line containing only the title characters (box, baseline, font size, text), heading number box, and labels; the period at the end of the title will no longer be treated as a line. | None |
| R1 | In-place replacement | Rendering: Erase the title characters, write the translation on the original baseline, do not erase or draw the page number block, and do not move the line if there is a heading number; for scanned documents, cover the text with a background color based on the OCR line boxes; enable/disable the `replace` switch; create a regression set with three columns and a checklist. | None |
| R2 | Agent for context recognition | For pages where the rule is unclear, show the model a screenshot and line fragments; the model can only change the category and role (merge, split, hang, label, author, do not translate, not in the table of contents), and then check; a maximum of 3 rounds. | None (pre-recorded responses will be played back) |
| R3 | Haiku testing | For pages in the regression set where the solution is uncertain: how many pages were asked, how many pages were corrected, and how much time was spent. | Requires user consent |
| R4 | Define defaults | Users should decide whether to use `replace` based on the images in R1; add `job` parameters and contracts. | — |

R1 and R2 only rely on the data recorded by R0 and can be performed simultaneously in separate worktrees.

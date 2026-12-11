> English translation of [docs/ops/planning/toc-agent/20261128-用户定：目录页原位替换.md](../../../../../../docs/ops/planning/toc-agent/20261128-用户定：目录页原位替换.md). The Chinese original is authoritative.

# User Requirement: In-place Replacement of Directory Pages, No Re-layout

> Date: 2026-11-28
> Previous: [User Requirement: Agent Translation of Tables and Directories and Layout](20261125-User-Decision-Agent-Translation-and-Layout-for-Tables-and-TOCs.md) (Line 2, the item "Directory: Rule Layout" is obsolete),
> [Drawing Page Numbers](20261125-Redraw-TOC-Page-Numbers.md).

## What the User Said

"Next, we need to develop an agent for directory layout. You should first have an agent gather information about various directories, and then we only need to replace the text in the directory sections. The two agents will work together."
After reviewing the prototype of "rule layout" (uniform font size, original indentation, page number alignment, adding dotted lines), the user rejected it: "We only need to replace the original text. We will not re-layout the directory...
Many directories are very messy, and it's simply not possible to layout them successfully! What we need to do is understand the context of the relationships. Some directories are very complex, for example, some text is written across two lines."
There is a blank line between the title and the dotted line: "It's nothing, the problem is not big, people can understand it."

## Research and Prototype (No Cost, All on Copies)

- Samples: A 91-page directory (15 copies on this machine, each with 71 pages; 12 public PDF copies, each with 20 pages), divided into 28 categories (dotted lines, page numbers on the right side / immediately after the title / on the left / at the beginning of the line, multi-line titles,
label column, collections of papers with authors, double columns, across pages, scanned copies, Chinese and Japanese original text...). The most common problems in the current translation: incorrect indentation level (35 pages), page numbers placed behind the title (29 pages),
dotted lines erased or drawn incorrectly (17 pages), font size inconsistent with the original text (13 pages) – these are all caused by "complete re-layout". In-place replacement does not have these issues.
- In-place Replacement Prototype: From the text layer, extract the characters of the title and only erase these characters (the chapter number, dotted line, and page number in the same drawing instruction are left on the original image). The translation is written on the x-axis of the original first character and on the original baseline,
and the width extends to the first character on the right side of the line (dotted line or page number). Multi-line titles are split back into their original lines based on the width of each line.
5 small job, each with 16 pages, totaling 537 entries, have an existing translation: 527 entries retain the original font size, 0 entries have a reduced font size (10 entries are the model returning the "References" as is, without changing the original font);
534/534 page numbers and 2361/2361 dotted lines are still present; 42 multi-line title translation entries are displayed on a single line. Complex samples (centered entries, "Part" separators, Russian figure captions with five-line titles) are also displayed correctly;
The failure case is the scanned book 8e0722 (invisible OCR text layer, erasing the text layer does not erase the characters on the image).

## User Requirements:

| # | Problem | Solution |
|---|---|---|
| 1 | When the original text takes two lines and the translation takes one line, where should the translation be placed? | Place it on the same line as the page number. If there's a section number, place it on the first line (section number on the first line, avoiding line breaks). |
| 2 | What to do if it doesn't fit? | Use a smaller font size, at a minimum 0.8 times the normal size. If it still doesn't fit, consult with the model (for misidentified entries or entries that need to be split into multiple lines). If the model can't handle it, keep the original text. |
| 3 | Labels (Chapter 1, Annexure I, Part II) | Do not translate. Keep them as they are in the original image (same as section numbers). |
| 4 | Boldness, color, and font of the translation | Use a standard font, black color (Song font, the same font as the main text). |
| 5 | Entries that are not translated (References, names, code names) | Leave the original characters unchanged, do not erase or redraw. |
| 6 | Characters on the table of contents page that are not part of an entry | Translate the main title (Contents) normally. Keep the original text in the header. |
| 7 | When to ask the model to understand the context? | Only ask when the rules are unclear (e.g., few entries, inconsistent page numbers, double-column layout, page numbers on the left, author line present, invisible text layers, main text title doesn't match). |
| 8 | Scanned documents | Perform all steps in the first pass: Cover the original image with a solid color based on the OCR line boxes, then write the text. If the boxes are inaccurate, you may erase lines, dots, and page numbers. Carefully check the image. |
| 9 | Old method of "re-layout + manually add page numbers" | Keep as a backup: Use the `reflow` / `replace` switches. Don't change the default behavior initially. Let users compare the output with the default and with the re-layout version before deciding. |
| — | The space between the title and the dotted line | Ignore it, just count the lines. |

Technically, place the context understanding logic in the `toc-agent` (this is a specific implementation of line 1, "understand the entry"). Use the layout engine for measuring width and line breaking. Determine default values step by step.

## Steps (Each step can be merged independently, and merging doesn't change the default behavior)

| Step | Branch | What to do | Cost |
|---|---|---|---|
| R0 | `feat/toc-title-spans` | When splitting an entry, record each line of text that only contains the title (box, baseline, font size, text), section number box, and label column. The period at the end of the title is no longer considered a dotted line. | None |
| R1 | In-place replacement | Rendering: Erase the title, write the translation on the original baseline, do not erase or draw the page number block, do not move lines if there's a section number. For scanned documents, cover the original image with a solid color based on the OCR line boxes. Use the `replace` switch. Create a regression set with three columns and a checklist. | None |
| R2 | Context understanding agent | If the rules are unclear, show the model a screenshot and line fragments of the page. The model can only change the affiliation and role (merge, split, hang line, label, author, do not translate, not in the table of contents). After making changes, check the results. Maximum of 3 rounds. | None (pre-recorded responses are replayed) |
| R3 | Haiku testing | For pages in the regression set where the context is unclear: how many pages were tested, how many were corrected, and how much time was spent. | Requires user consent |
| R4 | Determine defaults | Users should see the images from R1 before deciding whether or not to use the `replace` switch. Add job parameters and contract information. | — |

R1 and R2 only rely on the data recorded by R0, so the two agents can run simultaneously in separate worktrees.

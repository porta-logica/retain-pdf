> English translation of [docs/ops/planning/body-typesetting/20261123-列表和同一框里的几段合成一块排.md](../../../../../../docs/ops/planning/body-typesetting/20261123-列表和同一框里的几段合成一块排.md). The Chinese original is authoritative.

# Combining Lists and Segments Within the Same Box into a Single Block

2026-11-23. User: "Merging lists and understanding the contextual relationships... The OCR engine breaks them into three separate blocks, but they should be treated as one. This approach, where the bounding box encompasses the entire block, is better because it ensures consistency in font size and other attributes." "Since most bounding boxes have similar lengths, the font sizes should also be similar."

## Problem

The OCR engine breaks down lists into individual bounding boxes for each item. Smaller text blocks (e.g., example boxes) are also broken down into individual bounding boxes. The engine then assigns font sizes to each bounding box independently:

- In "Electromagnetism" (p80-279), 51 lists were identified (132 items), but were broken into separate boxes. Most are already close in size (having a text layer, rendered with the original font size), but the few items where the bounding box is too small are individually reduced in size: p181, Exercise 3.13, (a)-(d) are rendered at 9.3pt, (e) at 10.5pt; a set of paragraphs on p72 in "Computational Chemistry" are rendered at 9.8-11pt.
- Paragraphs in the original book that are 9pt in size (e.g., example boxes, footnotes in "Electromagnetism," 154 paragraphs) are treated as body text and enlarged to the body text size. If the bounding box is still too small, they are further reduced in size:
  This results in 19 different sizes ranging from 7.9 to 11.2pt, with 41 paragraphs deviating from the median by more than 3%. In the example box on p272, two paragraphs that were the same size in the original book are rendered at 7.9pt and 10.1pt.

## Solution (Engine `retain/list-groups.js`, during model training)

1. **Combine into a Single Block:**  For blocks on the same page that are continuous in sequence, aligned to the left (difference ≤ max(6pt, 1 character)), vertically adjacent (spacing -0.5 to 1.6 characters), and do not contain other elements (e.g., images, formulas, other text), combine them into a single flow if they belong to the same category:
   - List items: Begin with markers like `(a)`, `1.`, `(iv)`, `-`, `•`, and have the same font size as the body text.
   - Paragraphs with the same font size as the original book but significantly different from the body text (> max(0.4pt, 4%)): Example boxes and footnotes (containing lists).

   The bounding box encompasses the entire combined block. The inter-item spacing is set to the median spacing from the original book. The text range from the original book is also taken into account for the combined block. The font size is determined for the entire block, allowing longer items to utilize the space freed up by shorter items.
2. **Render with Original Font Size:** For body text flows (both combined and individual) that have a font size that is significantly different from the body text, move them out of the main body text font size group and render them using the formula "original font size × body text size multiplier," using the line spacing defined for the body text (instead of the tighter line spacing typically used for non-body text).
3. Paragraphs that span across bounding boxes (`translations[].flow`) are not included in either of the above processes: Segmentation must be done between body text flows, and moving them out for segmentation would cause issues (an error occurred on p112 during testing).

In the report, the `members` column lists the IDs of the items within each combined block (the typesetting engine records blocks for typesetting diagnostics). The `adapter` contains `listGroups`, `listItemsGrouped`, and `sourceSizeDetached`.

## Results

| | main | After Modification |
|---|---|---|
| Electromagnetism: Combined Groups | — | 50 list groups, 26 same-size paragraph groups, totaling 192 items |
| Electromagnetism: 154 paragraphs originally 9pt | 7.90–11.18, 19 sizes, 41 paragraphs deviating by more than 3% | 8.90–11.18, 7 sizes, 14 paragraphs deviating (the remaining paragraphs span across boxes) |
| Electromagnetism: Overflow / Exceeds 3pt / Collision | 176 / 92 / 0 | 140 / 62 / 0 |
| Computational Chemistry: Combined Groups | — | 3 list groups, 12 items |
| Computational Chemistry: Overflow / Exceeds 3pt / Collision | 18 / 7 / 0 | 17 / 8 / 0 |

- After moving the 9pt paragraphs out of the body text group, the unified body text size changed from 10.49 to 10.58 (they were previously pulling the body text size down). The new overflow cases are mostly due to the body text being enlarged by 1-4pt.
- The list on p72 in "Computational Chemistry" is combined into a single group and rendered at 10.55pt (body text: 11pt). The group is rendered with a consistent size, slightly smaller than the body text. The last item extends 4.3pt beyond the bounding box, but does not overlap with anything.
- Footnotes in "Electromagnetism" (p86, "1. Remind the reader...") that were previously treated as body text and rendered at 10pt are now rendered at the original 8pt size.

## Not Done

- Paragraphs that span across bounding boxes and have a font size that is significantly different from the body text (e.g., example boxes spanning pages) are still remaining in the body text group (14 paragraphs).
- General body text paragraphs are not merged: Each paragraph remains anchored at its original position (see the "No vertical spacing" section in the [Typesetting Details Checklist](20261122-Typesetting%20Details%20Checklist.md)). Only lists and paragraph blocks within bounding boxes that have a font size different from the body text are merged.
- For books that are scanned (without a text layer), the original font size cannot be determined, so only the list merging functionality works. The merging of paragraphs with the same font size and rendering them separately do not occur.
- The list indentation (level 4) has not been implemented.
> English translation of [docs/ops/planning/body-typesetting/20261123-按原书字号另排先关掉.md](../../../../../../docs/ops/planning/body-typesetting/20261123-按原书字号另排先关掉.md). The Chinese original is authoritative.

# Reverted to original font size layout, temporarily disabled

2026-11-23.  The second item in the list [merging lists and paragraphs within the same box](20261123-Typeset%20Lists%20and%20Paragraphs%20in%20the%20Same%20Box%20as%20a%20Single%20Block.md) was implemented. However, a user reported that the formatting of a JACS paper became worse, so it was temporarily disabled.

## What went wrong?

In this paper, the "COMPUTATIONAL METHODS" section had a font size of 9pt in the original manuscript, while the main text was 10pt. This section consists of four paragraphs:

- The first two paragraphs were recognized as belonging to the same font size group and were moved out of the main text section and formatted at 9pt.
- The third paragraph was a continuation across columns and, according to the rules, remained in the main text section (column continuation should be handled within the main text flow) and was formatted at the main text size of 10pt.

This created a situation where the font size varied within the same section, which looked worse than simply using the main text formatting. Moreover, the paragraphs that were moved out of the main text section lost the main text's layout filling strategy, leaving a gap at the bottom of the box.

## How was it changed?

In the engine, this step has been changed to be disabled by default (`sourceSizeClasses: true` is no longer the default). List merging, hanging indentation, and two-character indentation remain unchanged.
In this paper, the "COMPUTATIONAL METHODS" section now has all three paragraphs formatted with the main text size (9.98pt), the second paragraph has a two-character indentation, and the box is now filled completely. Overflow and collision issues remain the same.

The consequence: Paragraphs with the original 9pt font size within the electromagnetism example box are now formatted with the main text size, resulting in an overflow of 169 (more than 3pt, which was 92) and is almost the same as before the change (176 / 92).  The computational chemistry section remains unaffected (16 / 7).

## How to do it correctly?

In the main text layout, paragraphs with font sizes that deviate from the main text should be treated as a separate font size class (and remain within the main text section), along with any paragraphs that continue across columns. This way, the font sizes of paragraphs within the same section (including those that continue across columns) will be consistent.
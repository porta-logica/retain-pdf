> English translation of [docs/ops/planning/body-typesetting/20261123-段首缩进两个字.md](../../../../../../docs/ops/planning/body-typesetting/20261123-段首缩进两个字.md). The Chinese original is authoritative.

# Indentation of the first line of paragraphs: Two characters

2026-11-23. In the "Structure" section (level 4) of the formatting details, the "first-line indentation should be the same as in English (less than two characters)."

## Phenomenon

The `retain-pdf` tool extracts the first-line indentation from the original PDF (`first_line_indent_pt`), and the `rpr` engine applies this indentation in points (pt). However, the amount of indentation used in English books does not translate directly to Chinese font sizes:
In "Electromagnetism" (14e352), the indentation is mostly 1.7 characters. In "Computational Chemistry" (3bfb0b), it's mostly 0.9 characters. Chinese paragraphs typically use an indentation of two characters.

## Solution (Engine Modification)

The original indentation was only used to determine "whether this paragraph has an indentation." If a paragraph's indentation is more than half the size of the seed font, it's rendered with two characters (based on the final font size). Smaller indentations (often due to measurement errors) are kept as is, in points.
List items are formatted with a hanging indent, and the first line is not indented (see [Hanging Indent for Lists](20261123-Hanging%20Indents%20for%20Lists.md)). Only the `rpr` path was modified; the Typst path was not changed.

## Results

| First-line Indentation / Font Size | Before | After |
|---|---|---|
| Electromagnetism p80–279 | Mostly 1.7 (250 paragraphs) | Mostly 2.0 (257 paragraphs) |
| Computational Chemistry p40–79 | Mostly 0.9 (90 paragraphs) | Mostly 2.0 (87 paragraphs) |

Overflow: Electromagnetism 143 → 144 (one extra line, 5.7pt, no overlap), Computational Chemistry 16 → 16; Collisions: 0.

## Incidental Finding

On page 44 of "Computational Chemistry," there's a translated passage that starts with the English phrase "given such an energy function of the nuclear coordinates," followed by the translation that should accurately reflect the meaning.
It appears that the translation model may have inadvertently included the prompt in the translated text. This is a translation issue (level 5 in the checklist), and is noted here, but not modified.
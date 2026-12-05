> English translation of [docs/ops/planning/body-typesetting/20261123-列表悬挂缩进.md](../../../../../../docs/ops/planning/body-typesetting/20261123-列表悬挂缩进.md). The Chinese original is authoritative.

# List Hanging Indentation

2026-11-23. This task, listed under "Structure" in the detailed checklist (level 4), addresses the issue of "lists and sub-topics not having hanging indentation," and follows up on the previous task [combining lists and paragraphs within the same block](20261123-Typeset%20Lists%20and%20Paragraphs%20in%20the%20Same%20Box%20as%20a%20Single%20Block.md).

## Phenomenon and Original Book

In the translated text, the second line of each list item recedes to the position below the bullet point (the second line of "(a) Explanation..." starts from the bottom of the "("), while in the original book, it uses a hanging indentation: the second line and the text after the bullet point are aligned.

The OCR's line boxes start from the left edge of the block, making it difficult to discern the hanging indentation. However, the original PDF text layer clearly shows the hanging indentation:

| | Multi-line list item | Hanging | Aligned | First-line indentation |
|---|---|---|---|---|
| Electromagnetism p80–279 | 159 | 150 | 3 | 6 |
| Computational Chemistry p40–79 | 11 | 10 | 0 | 1 |

## Solution (Engine)

- Original text items that start with a list marker (both combined and standalone) are marked as list items (`listItem`).
- During layout, apply the `hangEm` attribute to these sections: the width of the bullet point plus the following space (e.g., "(a) ", "(b) ", "1. ", "1. ", "· ").
- The second line is indented by this amount, and the first-line indentation is set to zero. Based on the number of bullet points in the translated text, the indentation amount should not be copied directly from the original book, but rather adjusted to align the text after the bullet point.
- Do not check whether each item in the original book uses hanging indentation: in 90% of the cases, it does. Apply hanging indentation consistently, even for scanned documents without a text layer.
- If a bullet point is missing in the translated text, do not apply hanging indentation.

## Results

- The list items (b)–(e) in Electromagnetism exercise 3.13 and the bulleted list on page 72 of Computational Chemistry have been formatted with hanging indentation. The excessive first-line indentation that was mistakenly applied to a large section before the first item on page 72 has been removed.
- Overflow: Electromagnetism increased from 140 to 143 (the extra 3 characters were due to the hanging indentation, which takes up an extra line, 2.5–4.8pt, without overlapping anything), and Computational Chemistry decreased from 17 to 16. Collisions are 0.

## Additional Observation

The last three items ("approximately...") on page 72 of Computational Chemistry were originally bulleted list items in the original book. However, the bullet points were removed in the translation, so they are not formatted with hanging indentation and appear as regular paragraphs. This is a translation issue (checklist level 5) and will not be addressed here.
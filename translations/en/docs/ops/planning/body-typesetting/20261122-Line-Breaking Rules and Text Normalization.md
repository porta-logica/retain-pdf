> English translation of [docs/ops/planning/body-typesetting/20261122-断行规则和文字规范化.md](../../../../../../docs/ops/planning/body-typesetting/20261122-断行规则和文字规范化.md). The Chinese original is authoritative.

# Line Breaking Rules and Text Normalization

2026-11-22. The user selected "line breaking" and "text normalization" from the list of layout details.

## What was done

**rpr engine line breaking** (in the `feat/cjk-linebreak` branch of `retain-pdf`, located in `src/text/linebreak.js`).  Line breaking rules have been added in the `rules` configuration:
- The default is `"cjk"`.  `"typst"` remains unchanged from Typst 0.15.1 (used for 1196 samples that are line-by-line compared to Typst, to ensure that the core line breaking behavior remains consistent).  `"cjk"` includes the following:
    - Prevents line breaks in the following situations:  alphanumeric characters on either side of `– / —` (e.g., 10–20, kJ/mol, C—H); hyphens followed by Chinese characters in numbered lists (e.g., 1,3-丁二烯); before `·`;  references immediately followed by numbers (e.g., 图3.23, 式(1.22), 第3章); numbers immediately followed by quantifiers (e.g., "3|章" in 第3章).
    - Optimizes line breaks for isolated characters at the end of paragraphs (paragraphs containing Chinese characters where the last line contains only one or two characters):  The optimized line breaking algorithm assigns a penalty of 200 (approximately equivalent to wanting to stretch the previous line by 0.13 character widths). The rpr engine uses greedy line breaking for normal text.  When greedy line breaking results in an isolated character, the optimized line breaking is used to re-arrange that section of text, maintaining the number of lines and removing the isolated character.

**retain-pdf text normalization** (`render/layout/inline_content/core/cjk_text.py`, applied in the final step of `mode_router.build_item_render_markdown`, affecting both Typst and rpr engine rendering;  formulas are rendered as is, and non-Chinese text remains unchanged):
- Spaces that should not be broken are replaced with non-breaking spaces: between references and numbers (e.g., 图 2.7, 式 $(2.21)$, 第 3 章); between numbers and units (e.g., 300 K, 40 kJ/mol); missing spaces between numbers and units are added (e.g., 250kJ/mol). Only the letter 'K' is accepted as a unit (e.g., 1s, 3d orbital are not treated as units).
- Quotation marks: English straight quotation marks are replaced with double quotation marks (""); 「」『』 are replaced with “”‘’
- Parentheses: Half-width parentheses containing Chinese characters are replaced with full-width parentheses; full-width parentheses containing only Western text are replaced with half-width parentheses, and any full-width commas, semicolons, and colons within them are also replaced with half-width characters (full-width commas outside parentheses, which are Chinese punctuation, are not changed).
- The list symbols `- ` and `* ` at the beginning of paragraphs are replaced with `• `; single occurrences of `…` between Chinese characters are replaced with `……`.
- Superscripted formulas (e.g., `$^{14}$`) are not given extra space by `surround_inline_math_with_spaces`, and the existing spaces between them and Chinese characters are removed.

## Results

| | Computational Chemistry (40 pages) | Electromagnetism (200 pages) |
|---|---|---|
| References and numbers split | 5 → 0 | 52 → 0 |
| Numbers and units split | 1 → 0 | 2 → 0 |
| Ranges, slashes, and chemical bonds split | 3 → 0 | 1 → 0 |
| Isolated characters at the end of paragraphs (paragraphs with more than two lines) | 6 → 5 | 71 → 57 |

Most of the remaining isolated characters (approximately three-quarters) are associated with inline formulas. Because inline formulas cannot be stretched, forcing a character down requires stretching the previous line significantly, incurring a penalty that exceeds the assigned value.  Therefore, by design, isolated characters are preferred.

To further reduce the number of isolated characters, fine-grained character spacing (which the engine does not yet have) or slight font size reduction would be necessary, and this is a separate task.

## Regarding Typst

On 11-22, the user inquired about whether Typst should still be used: Out of 82 real-world tasks, 79 were rendered by the rpr engine, and 3 were reverted to Typst (2 due to engine errors, 1 due to missing document).

The suggestion is to phase out Typst (first address the reasons for reversion → then stop including Typst by default → then remove the Typst dependency), as a separate task.  Non-breaking space rules are placed in the text normalization section, affecting both rendering paths.  The line breaking and isolated character rules only apply to the rpr engine path.
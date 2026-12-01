> English translation of [docs/ops/planning/body-typesetting/20261122-正文填充策略和加宽策略.md](../../../../../../docs/ops/planning/body-typesetting/20261122-正文填充策略和加宽策略.md). The Chinese original is authoritative.

# Body Text Filling and Width Adjustment Strategies

2026-11-22. Engine commit: retain-pdf-rendering main 99ba91f (branch `feat/body-leading-fill`). Code located in `src/fit-model/fill-policy.js` and `src/fit-model/widen-policy.js`, called within `passes/retain-body.js`.

## Quantifiable Observations

Three textbooks (Electromagnetism, Quantum Chemistry, Computational Chemistry), each with thousands of paragraphs of body text:

- Chinese typesetting width is approximately **0.57–0.63** (for the same font size) as English, which is quite stable across the books. Shorter paragraphs have a wider variance (median 0.64–0.70).
- Using the original settings (uniform font size throughout the book, leading of approximately 1.24), paragraphs with three or more lines only fill **67–83%** of the original box, with the empty space primarily at the bottom of the paragraph.
- In paragraphs with a single line, **1–6%** of the translated text is actually longer (exceeding the original width by a median factor of 1.12–1.45, with 90% within a factor of 1.9), which was previously accommodated by reducing font size or hyphenating.

## User-Defined Requirements (in order of 11-22)

1. Table font size is one size smaller than body text (see `table-translation/20261122-table-font-size-and-leading`).
2. "Prioritize adding leading to Chinese text, then adjust font size" – initially implemented as "Add leading to create whitespace, fill the original box, with a maximum of 1.8".
3. "The text feels cramped, the leading is too large" and "Don't solely focus on filling the box" – changed to a maximum of 1.45, a half-line of whitespace below each paragraph, and uniform leading per page.
4. "Relying solely on leading is incorrect; the increase should be slightly more, or dynamically adjusted. Dynamic algorithms are crucial" and "The fill rate must also consider the contrast between Chinese and English text" and "Use dynamic length ratios and functions" – implemented in the following filling strategy; c = 0.3, font size contributes 40%, font size maximum increase of +6%, leading maximum of 1.5, page-to-page variation of ±0.1.
5. "Create an encapsulated module for the algorithm to facilitate future adjustments" – implemented as a pure function module under `fit-model/`, with parameters that can be overridden externally, and reports that include the calculated values.
6. When a single-line paragraph's translation is longer than the original, "extend the bounding box instead of using the original bounding box" – implemented in the width adjustment strategy.

## Filling Strategy (`fill-policy.js`)

- Length Ratio (ρ): The ratio of "translated width / original width" for each paragraph. The median is calculated across the entire book, weighted by the original length. For each page: (n × page median + 3 × book-wide median) / (n + 3).
- Target Fill Rate (F*(ρ)) = 1 − 0.3 × (1 − min(ρ, 1)): The more concise the translation, the more whitespace is added.
- Amplification Factor (k) = F* / Actual Fill Rate (must be greater than or equal to 1); Text height is approximately proportional to "font size² × leading". 40% of the ln(k) value is allocated to the overall book font size, and the remainder is allocated to the leading per page. Both are smoothed with a sigmoid function (S(x, m) = m·tanh(x/m)) to limit the maximum values (font size maximum increase of ×1.06, leading maximum of 1.5, page leading within ±0.1 of the overall book leading).
- Implementation: The font size is amplified based on the rules applied when using the uniform font size throughout the book (without affecting other elements, and allowing expansion into the bottom whitespace of the box). The leading is adjusted for each paragraph to leave a half-line of whitespace below the text, ensuring it does not overflow the box and does not affect other elements. Leading is not added to single-line paragraphs or paragraphs where the translation is longer than the original.
- Parameters: `rpr_fit_input_v1`'s `fill_policy` (overrides `FillPolicy.DEFAULTS`); `retain-pdf` currently does not pass this value, so the engine's default is used.
- Reporting: The `fill_policy` reports ρ, fill rate, target value, k, font size multiplier, and leading for the entire book and for each page.

Results (40 pages each): Electromagnetism: ρ 0.55, fill 0.84 → font size +0.5%, leading 1.26; Computational Chemistry: ρ 0.50, fill 0.74 → font size +2.5%, leading 1.34.
Overflowing paragraphs: +3～4 (extending into the bottom whitespace, without affecting other elements; if strictly adhering to the box, 22 paragraphs would have a font size one size smaller than others, so the overall font size consistency was prioritized).

## Width Adjustment Strategy (`widen-policy.js`)

For paragraphs that are one line long (body text, non-body text, titles, captions; centered text is excluded), if the translation cannot fit within the original font size, the right edge is extended to just fit (a +2% increase) but not beyond the right edge of the column (the rightmost edge of the neighboring text above or below), without affecting surrounding elements (leaving a 2pt margin), and without exceeding the page margin. For body text, the inner margins (left 2pt, right 4pt) must be considered. This replaces the fixed rules previously imported from `retain-pdf` (which allowed a maximum width increase of 30% when there were two paragraphs above). Parameter: `widen_policy`; Reporting: `widened`.

Results (200 pages of Electromagnetism): Width adjusted for 31 paragraphs (median 11.7pt); Paragraphs with a single line of text and a longer translation no longer wrap or overflow.

## Lessons Learned

- Filling the original box and leading up to 1.8: Eliminated the whitespace between paragraphs (rejected by user).
- Fixed maximum of 1.45 and adding leading only when a line is empty: Created a "loose" feel for long paragraphs (1.45) and a "tight" feel for short paragraphs (1.24), and it was a rigid rule (rejected by user).

## Issues Not Yet Resolved

- In some sections, the title fits on a single line after width adjustment, but the font size is still reduced due to "text not exceeding 94% of the box height" (the box is too short) – this is a separate issue related to title height margins.
- After amplifying the font size of the body text, the title font size does not increase, and some section titles are smaller than the body text (see "Typographical Detail Checklist, Category 4").
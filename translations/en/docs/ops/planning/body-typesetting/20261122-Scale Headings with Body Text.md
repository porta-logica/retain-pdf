> English translation of [docs/ops/planning/body-typesetting/20261122-标题跟着正文放大.md](../../../../../../docs/ops/planning/body-typesetting/20261122-标题跟着正文放大.md). The Chinese original is authoritative.

# Title Size Relative to Body Text (2026-11-22)

From the list of typesetting details ( [20261122-排版细节清单](20261122-Typesetting%20Details%20Checklist.md) ), item 3 under "Font Size Relationships": Sub-section titles are smaller than the body text after scaling.
On the same day, I also verified the remaining items under "Left and Right Alignment Stretches Kerning Too Much" (Level 1), see the end of this document.

## Problem

Measurements taken from two books (same translated text, using the rpr engine):

| Book | Original Text Layer: Body / Title | Typeset Body Text | Typeset Title Text |
|---|---|---|---|
| Electromagnetism p80–279 | 9.96 / 9.96 (225 titles are the same size as the body text) | 10.52 (Scaled by 1.056) | Median 9.95, 230/295 titles are smaller than the body text |
| Computational Chemistry p40–79 | 10.00 / 11.00 (Title is 1.1 times the body text size) | 11 (Scaled by 1.10) | 11, same size as the body text |

Reason: The rpr engine scales the body text to the overall font size of the book (usually slightly larger than the original), while the titles are capped at their original font size ( `source_font_size_pt`, as of 2026-11-09) and do not scale along with the body text. This results in a loss of the original ratio between titles and body text: titles that were the same size as the body text become smaller, and titles that were one size larger become the same size as the body text.

## Solution

After determining the body text size, titles with an original font size are scaled to **Original Font Size × (Typeset Body Text Size / Original Body Text Size)**, with a maximum scaling factor, and then standard collision detection and adjustments are applied.

- Original body text size: The retain-pdf script measures the font size of the body text ( `title_source_size.py`, using the same method for titles: taking the median based on the number of characters within the bounding box, considering only the text layer, not inferring from other elements). This measured size is written to the script's `source_font_size_pt` and passed to the engine along with the translated text. The engine then uses the median of the body text size. Measurements are only taken on pages containing titles, and if there are fewer than 30 pages, the measurement is uniformly distributed across a maximum of 20 pages.
- The `followBody` function in the engine's `fit-model/passes/retain-titles.js` is executed between determining the body text size and applying collision detection. The scaling factor is limited to 0.8–1.4, only scaling up, not down. Text layers (scanned documents) are not modified. The `report.json` file includes `title_follow` (original body text size, determined body text size, scaling ratio, and scaling factor).
- Because the engine cannot obtain the text layer when using the "estimate initial font size based on geometry" preset, the original body text size is measured by the host system and not within the engine.

## Results

| Book | Number of Titles Smaller than Body Text | Collisions | Overflow |
|---|---|---|---|
| Electromagnetism p80–279 | 230 → 13 (294 titles scaled by 5.3%) | 0 → 0 | 176 → 176 |
| Computational Chemistry p40–79 | 2 → 0 (18 titles scaled by 10%, subsection title 12.1, body text 11) | 0 → 0 | 17 → 18 (The new one has a title ink bleed of 0.6pt, not hitting anything) |

## Verification: Left and Right Alignment Stretches Kerning Too Much (Level 1)

After improving the line breaking rules, measurements were taken on two books (Computational Chemistry: 694 lines, Electromagnetism: 3896 lines with left and right alignment): The maximum spacing between Chinese characters is 0.15em, and 99% of the lines are within 0.13em; The widest space (including itself) is 0.53em; Only 2 lines have fewer than 3 Chinese characters and are left-aligned, and these lines contain entire formulas. This issue no longer exists and does not require further action. The engine's approach is the same as Typst's: First, spacing is added (up to half a space per line), and the remaining space is evenly distributed among the characters after the spaces. In Chinese lines, where there are many characters, only a small amount is distributed to each space.
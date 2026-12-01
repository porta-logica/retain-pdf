> English translation of [docs/ops/planning/body-typesetting/20261123-图注和单独排的文字按原书字号排.md](../../../../../../docs/ops/planning/body-typesetting/20261123-图注和单独排的文字按原书字号排.md). The Chinese original is authoritative.

# Font Sizes for Captions and Standalone Text Should Match the Original Book

2026-11-23. The following are details of the typesetting process, specifically concerning font sizes, as outlined in the "Font Size Relationships" section of the typesetting checklist (level 3): captions should use one of three font sizes, large headings that are incorrectly identified are rendered in a smaller font size, and font sizes within the same list should be consistent. The "Title Height Margin" verification step is not required.

## Observations

In "Electromagnetism" (14e352), 193 captions on pages 80–279 use font sizes of 8.45, 8.97, and 9.1 (with a few other variations). In "Computational Chemistry" (3bfb0b), 17 captions on pages 40–79 use font sizes of 8.45–8.82.  On the same page, the captions for figures 2.13 and 2.14 are noticeably smaller than the caption for figure 2.15.

In the original book's text layer, these captions are all 9pt (in "Electromagnetism," 52 captions are 8pt, which were originally annotations in the figures and were misidentified by OCR).

## Reasons

- The engine overestimates the font size of captions based on OCR line height: For captions that are nominally 9pt, the engine estimates sizes of 8.4, 9.09, 9.32, and 10, while the bounding box is estimated to be too small.
- The `unify_annotation_fonts` function in the `retain-pdf` tool aims to standardize caption font sizes by using the 25th percentile as the target, only shrinking and not enlarging: the underestimated 8.4 remains unchanged.
- The font size is then capped at 0.88 times the body text size: the upper limit is tied to the body text magnification, leading to different capping values in different batches.

## Proposed Solution

Use the same magnification factor for captions as is used for the body text:

- The `retain-pdf` tool will measure the font size of captions, figure notes, and footnotes (in `render/layout/title_source_size.py`), reading the text layer for pages containing captions. This measured font size will be passed to the engine as `source_font_size_pt`.
- The engine (in `fit-model/passes/retain-body.js`, using the `followSourceSizes` function) will render each caption as "original font size × body text magnification". This allows for both expansion and contraction, and the 0.88 cap will be removed. If a font size is not measured, the median font size for that category will be used. If the caption is too large, it will be shrunk using the safety net.
- For categories where less than half of the captions have a measured font size (e.g., scanned documents, discrepancies between the text layer and OCR), the original unification rules will be applied.
- A report will include the original font size, target font size, magnification factor, and number of captions for each category.

## Results

| | Before | After | Collisions | Overflow |
|---|---|---|---|---|
| Captions in "Electromagnetism" p80–279 | 8.45 / 8.97 / 9.1, etc. (8 types) | 182 out of 183 captions originally 9pt are rendered at 9.45 (× 1.053); 1 caption is shrunk to 8.7 because it is too large;  | 0 → 0 | 176 → 176 |
| Captions in "Computational Chemistry" p40–79 | 8.45–8.82 (4 types) | All 17 captions are rendered at 9.9 (9pt × 1.1) | 0 → 0 | 18 → 18 |

In "Computational Chemistry," the body text is 11pt, the section headings are 12.1pt, and the captions are 9.9pt, maintaining the same ratio (10:11:9) as the original book. The font size of figure notes (originally 8pt) is rendered at 8.8pt, which is smaller than the pre-change value of 9.02 and matches the original book.

## Standalone Text: List Items, Paragraphs on a Single Line, Misidentified Chapter Headings

Standalone text (OCR-identified as body text but determined by the engine to be too short or narrow for body text rendering, such as single-line paragraphs, "(a) (b) (c)" list items, and notes) was previously rendered using the font size estimated by OCR. In "Electromagnetism," 47 such items were rendered with font sizes of 9.55–11.42.

The proposed solution: Use the same magnification factor for standalone text as is used for the body text. Measured original font sizes will be multiplied by the body text magnification factor. Standalone text that is within 0.1pt of the body text size will be rendered using the body text font size (to maintain consistency in font family). Unmeasured text will retain the original rendering. To ensure that all items are measured, `retain-pdf` will no longer only sample 30 lines of body text; it will read the text layer for all pages containing headings, body text, or captions (approximately 2–5 seconds per 200 pages in "Electromagnetism," with longer processing times during periods of high machine load).

| Standalone Text in "Electromagnetism" p80–279 | Before | After |
|---|---|---|
| Original 10pt (29 items) | 9.55–10.97 | 27 items at 10.49 (= body text), 1 item shrunk to 10.3, 1 item at 10.39 |
| Original 9pt notes (15 items) | 9.9–10.9 | All at 9.45 |
| Original 19.9pt chapter headings (2 items) | 11.4, 11.3 | Both at 20.99 |

The number of collisions (0), overflows (176, 18), and items overflowing by more than 3pt (92, 7) are the same before and after the change for both books.

## Misidentified Chapter Headings Rendered as Footnotes

Some of the instances of large headings being rendered as small text (as described in the "Misidentified Large Headings Rendered as Small Text" section of the checklist) are caused by the same issue. In "Electromagnetism," the chapter heading "The electric potential" on page 2 of chapter 2 was misidentified by OCR as a figure footnote (`image_footnote`). The original font size was 19.9pt, but it was previously rendered as 8.6pt (footnote size × 0.82) and shrunk to the corner. Now, it is rendered at 21pt (original font size × 1.053), matching the original font size. This change does not apply to books without a text layer (scanned documents), and misidentified large headings will still be rendered in a smaller font size.

## Title Height Margin: Verification Not Required

The "Title Height Margin" entry at the end of the checklist states that the text band of a heading should not exceed 94% of the frame height. When OCR identifies the text and the frame is placed directly against the text, single-line headings are shrunk below the original font size.

The headings were measured after applying the body text magnification (headings with a font size less than the original font size × body text magnification × 0.98 are considered too small):

| | Headings | Too Small | Maximum Undersizing |
|---|---|---|---|
| "Electromagnetism" p80–279 | 295 | 12 (all single-line, frame height is only 0.97–1.17 times the target font size) | 6% ("4.46 …" is 9.9pt, should be 10.53) |
| "Computational Chemistry" p40–79 | 18 | 0 | — |

The undersizing is not noticeable to the naked eye, so no rules will be changed. To fix this, it would be necessary to allow headings to extend beyond the OCR frame, and collision detection would need to be adjusted accordingly.
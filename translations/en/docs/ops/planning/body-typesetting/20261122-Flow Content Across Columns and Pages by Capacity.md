> English translation of [docs/ops/planning/body-typesetting/20261122-跨栏跨页按容量顺流.md](../../../../../../docs/ops/planning/body-typesetting/20261122-跨栏跨页按容量顺流.md). The Chinese original is authoritative.

# Paragraphs Spanning Columns or Pages: Flow-Based Segmentation (2026-11-22)

## Problem

When a paragraph in the original text spans across columns or pages (using the `continuation_group`), the translation process initially combines the entire paragraph for translation.  Then, `translation/core/payload/parts/group_split.py` splits it back into individual segments based on the original text segments' lengths.  The original text segments are split at punctuation marks (periods).

The problem is that simply splitting based on length ratios and punctuation marks doesn't always work well. The length of English sentences often doesn't correspond to the length of Chinese sentences. Splitting at punctuation marks frequently results in some segments being too short to fill a column, while others are too long and might overflow, potentially being squeezed into the header (as seen in 3bfb0b on page 63). Furthermore, the translation process doesn't have information about the layout, font size, or the number of characters that can fit on each line.

User comment (11-22): "The current approach of splitting based on punctuation marks is not ideal." The proposed solution, "flow-based segmentation," aims to address this issue, with the important caveat that "formulas should not be split."

## Solution

The segmentation process has been moved into the rpr engine (specifically, `src/retain/continuation-balance.js`) to allow for layout-aware segmentation:

1.  The `retain-pdf` component (`render/output/rpr_fit/renderer.py`'s `_continuation_flows`) takes the engine text for each segment within a group and concatenates them into a single paragraph (adding spaces between segments only when both segments are in English). This combined paragraph is annotated with `flow { group, index, count, text }`. The original segmentation information from the translation stage is retained within each segment's `translated_text`. The engine uses this information when it doesn't perform its own segmentation. This information is also used for page rendering and text export.
2.  The engine then lays out the entire paragraph, segment by segment, within the available space. Segmentation occurs at the **end of each line**, prioritizing filling each container (frame) completely before moving to the next. This creates a cascading effect.
3.  The container's capacity is calculated based on its height, taking into account: an estimated uniform font size for the entire document (the median font size of all body text frames), a baseline line spacing, and a reserved space (`reserveEm`) after each paragraph. Initially, the number of lines from the original text was used as a starting point, but this often resulted in overflowing segments (e.g., 4 lines overflowing into 18). This approach has been discarded.
4.  When a segment cannot fit into the current container, the segments are adjusted to proportionally exceed their intended size (balancing the layout) instead of forcing everything into the last container.

### Formula Handling

-   Inline formulas are treated as an indivisible unit.  Segmentation points are only allowed before or after the formula. If a formula cannot be rendered, it is treated as a single block and the LaTeX code (`$...$`) is preserved.
-   The subsequent segment will not start with a closing punctuation mark (as per the segmentation rules).
-   The engine does not perform its own segmentation of these groups. The segmentation information from the translation stage is preserved: this includes independent formulas between group members, cases where the translated text contains unpaired `$$` or `$`, line-by-line segments, line breaks within the text, missing translated text for some members, members that are not included in the current rendering, or members that are not contained within body text frames.

## Results (Same translated text, before and after the change)

| Book              | Continuation Group | Overflow (Original) | Overflow (After) | Smaller Font Size |
|-------------------|--------------------|---------------------|--------------------|--------------------|
| Computational Chemistry (p40–79) | 23                 | 4 → 3              | —                 | 2 → 0              |
| Electromagnetism (p80–279)        | 118                | 46 → 41            | 26 → 23 (total 247 → 213pt) | 11 → 10             |

In the case of Electromagnetism, many of the remaining overflows were due to the entire translated paragraph being longer than the combined capacity of several containers. It was impossible to fit them without splitting. Also, 2 groups contained members that were not body text frames, and therefore were not segmented.

The variation in fill percentage between segments within a group has increased (median 13% → 14% / 29%): This is inherent to the flow-based approach, where the initial containers are filled completely, and the remaining content is placed in the last container.

## Not Implemented

-   The page rendering should display the segmentation information from the PDF. Currently, the engine writes the segmentation information back, but there is a slight difference between the segmentation in the rendered page and the segmentation in the original PDF (the overall content remains the same).
-   The Typst fallback should still use the segmentation information from the translation stage.

The engine report (`report.json`) now includes a `continuation` section: this provides information about each group's members, mode (flow/balance), the number of lines in each segment, and the reason why a segment was not segmented.
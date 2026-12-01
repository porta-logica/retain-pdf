> English translation of [backend/rendering-engine/engine/src/fit-model/README.md](../../../../../../../backend/rendering-engine/engine/src/fit-model/README.md). The Chinese original is authoritative.



```
fit-model/constants.js
fit-model/rects.js
fit-model/content.js
fit-model/document.js
fit-model/typography-retain.js
fit-model/fill-policy.js
fit-model/widen-policy.js
fit-model/line-models/base.js
fit-model/line-models/measurer.js
fit-model/line-models/css.js
fit-model/line-models/retain.js
fit-model/line-models/index.js
fit-model/geometry.js
fit-model/collision.js
fit-model/tuning.js
fit-model/passes/titles.js
fit-model/passes/clamps.js
fit-model/passes/final-audit.js
fit-model/passes/formulas.js
fit-model/passes/retain-body.js
fit-model/passes/retain-titles.js
fit-model/passes/retain-smoothing.js
fit-model/passes/justify.js
fit-model/run.js
fit-model/serialize.js
fit-model/index.js
fit-model.js
```

An error occurs when a component is loaded before one of its dependencies, and the error message indicates the file that should be loaded first.

## Changing the fitter

Behavior-preserving changes (refactorings) should leave the following file byte-identical:
`scripts/fit-model-equivalence.js`

```
node scripts/fit-model-equivalence.js generate /tmp/before [--large FILE] [--job DIR]...
# modify code
node scripts/fit-model-equivalence.js check /tmp/before [--large FILE] [--job DIR]...
```

## "retain" typography profile

`createModelFitter({ …, typography: "retain" })` replaces the DOM fitter's single-body-font group with the body rules from `retain-pdf` (`retainpdf_pipeline/render/layout`, FONT_UNIFY_MODE "role_min"). All other options retain their original meaning. Without this change, nothing changes (`scripts/fit-model-equivalence.js` remains unchanged).

This switch selects:

- **Line Model `retain`**: Typst default edges (top-edge at cap height, bottom-edge at baseline): a line is the height of a capital letter, lines are spaced apart by the cap height plus the leading (space between lines), and `lineRatio` is calculated as cap height plus leading em. Each line reports its "fit band" (the Typst line box) and its actual rendered content ("ink"). Blocks containing formulas include content offsets (`formula_safety`).
- **Ink Collisions**: Text may extend beyond its designated box (retain-pdf renders unified paragraphs without box checks), but it never overlaps ink from other nodes, protected elements, the page edge, or another text box in the same column (a line band outside its box might extend into another box by up to 1pt).
- **`retain/list-groups.js`**: (Building the model, before fitting): OCR divides lists into one box per item and breaks text into paragraphs within each box. Consecutive OCR body items on a page – list items (starting with `(a)`, `1.`, `-`, `•`, etc.) at the body's default size, or paragraphs of a size different from the body's (by more than `max(0.4 pt, 4 %)`), are left-aligned, stacked vertically within a space of 1.6 em, and contain nothing else within their combined area. These items are grouped into a single "stream": the union box, one paragraph per item, the average spacing between items, and a single cover element. They are sized together, and a longer item uses the space available from a shorter one. With `sourceSizeClasses: true` (disabled by default since 2026-11-23), paragraphs of a size different from the body's are grouped in the same way. Any body stream of that size is separated from the main body group (`detachBody`, marked `sizeClass`) and uses its own source size with the body's leading (step 6 below). It's disabled because paragraphs that continue across boxes must remain within the body group. For example, a JACS methods section set at 9pt resulted in two paragraphs at 9pt and a third at the body's 10pt, and the 9pt paragraphs lost the body's default spacing. To correct this, the body pass needs to treat such paragraphs as a separate class, including those that continue across boxes. Paragraphs that continue across boxes (`translations[].flow`) are not included in this grouping. The report lists the item IDs of each group under `members`. The `adapter` module counts `listGroups`, `listItemsGrouped`, and `sourceSizeDetached`. A list item (OCR body text starting with a list marker, grouped or ungrouped) has a "hang": its paragraph receives a `hangEm` value, which is the width of the translation's marker and the space after it (e.g., `(a) `, `（b）`, `1. `, `· `). Lines after the first line start at this hang position, and the first-line indent is removed. The source text specifies this behavior (14e352's text layer: 150 of 159 multi-line items). Without a marker in the translation, there is no hang. The first-line indent of a paragraph is determined by the host's `first_line_indent_pt` (from the source PDF), which only indicates that the paragraph is indented. A portion of at least half the block's default size is set as a Chinese two-character indent (`indentEm` 2, scaled to the size determined by the fitter), while smaller indents are measured in points. A numbered heading (e.g., `2.2 `, `4.32 `, `A.1 ` at the beginning, numbers up to three digits) has an ideographic space after its number: one character, as Chinese headings typically use, where a regular space next to CJK characters is a quarter em.
- **`passes/retain-titles.js`**: (Before the body pass): Each heading is sized on its own box, similar to `solve_title_fit` (filling the cap, the band is less than or equal to 0.94 times the box height, heading/title leading). When the host provides the heading's source size (`source_font_size_pt` on the translation item), retain-pdf measures it, and that size becomes the cap: the heading maintains this size and only shrinks to fit, rather than filling a box sized by the source's line count. Once the body has been processed (`followBody`), headings with a source size grow proportionally to the source size multiplied by the ratio of the settled body size to the body's source size (i.e., the median `source_font_size_pt` provided by the host for body paragraphs). This ensures that the source's heading-to-body ratio is maintained when the body is set at a size larger than its source size. Without body sizes, nothing changes. The heading is then adjusted downwards in 0.25pt increments until its ink touches something, stopping at 0.72 × or 0.78 ×. Titles are measured using `measurers.bold` when the host provides that information and are serialized with `fontWeight: "bold"`. The main title is left-aligned.
- **`passes/retain-body.js`**: This module replaces the body group and the DOM non-body passes in `run.js`.
    1. **Prepare**: Short-region expansion (`_apply_short_body_region_expansion`: a short, narrow non-body text item under two body anchors in the same column is widened by up to 30% of its width, but never beyond the anchors. The 5% top margin is not applied because box tops are fixed. `fitOptions.retainRegionExpansion: false` disables this). Seed blend (`estimate_font_size_pt`: 86% of the page baseline, 42nd percentile, pitch-scaled; 14% block; clamped between 8.4 and 14.2). Body and non-body leading (`estimate_leading_em`). First-line ink floors.
    2. **Schedule non-body text**: `fit_translated_block_metrics` (non-body branch). These nodes are *not* finalized until step 7. For other nodes, they only interact with the ink within their own box.
    3. **Body block fit**: retain-pdf's own `fit_translated_block_metrics` (character-unit demand vs `box_capacity_units`, `dense_small_box` flags, aggressive gate before the emergency floor. `fitOptions.retainFaithfulSchedule: false` restores the earlier density approximation).
    4. **Short-body inheritance**: `inherit_short_body_fonts` (from `passes/retain-smoothing.js`), then unify to the book target (25th percentile of stable anchors).
    5. **Underfill growth → harmonize → recover**: Page body anchor → long-paragraph harmonizing → adjacent smoothing (from `passes/retain-smoothing.js`). Unify again → recover again. This follows the order in `body_pipeline.py` under `FONT_UNIFY_MODE "role_min"`. The second unification brings eligible paragraphs back to the book target, so the page anchor and adjacent smoothing have minimal impact where unification is applied (as in retain-pdf).
    6. **Annotation fonts**: `unify_annotation_fonts` + the body cap (caption ≤ 0.88 ×, footnote ≤ 0.82 × the body median). When the host provides source sizes (`source_font_size_pt` on most items of a role and on body paragraphs), each caption or footnote is set at its source size multiplied by the ratio of the settled body size to the body's source size. Headings follow this scaling as well. Items without a size take the role's median size. Other text set on its own (one-line paragraphs, list items, a chapter heading that OCR mistook for body text) follows its own size in the same way when it has one. A size within 0.1pt of the body's source size is considered the body size. The safety net still shrinks anything that doesn't fit. Reported as `annotation_follow` (`caption`, `footnote`, `text`).
    7. **Non-body safety net**.
Each size or leading requested by a rule is checked against the ink collision test. If a collision occurs: the first line touched by ink from above receives a lower ink floor. If ink reaches the node below, that node's first line is pushed down, and this node's first line is lifted into the free space above (each by at most 0.5 em of the moved node and 40% of its box, and only if everything still passes. `fitOptions.retainPushLowerFirstLine: false` disables both of these—they are not part of retain-pdf's rules, which would cause overprinting). Then, the leading is restored to at least `BODY_/NON_BODY_LEADING_MIN` (`fitOptions.retainLeadingFirstRepair: false` disables this). Finally, the font size is reduced to the largest size that avoids collisions.
- **Justification**: (retain profile defaults): The retain line model paints a justified line at most `natural + gaps × justifyCap` wide (0.15 em per Typst-justifiable gap—spaces and CJK characters). A line without such a gap is not justified. `passes/justify.js` re-breaks justified text after the initial fit, only keeping it if the line count, the vertical extent of each line, and the collision state remain unchanged (`config.justifyCap`, `config.balanceLines`).
6. **Fill**: (Default; `fitOptions.retainFill: false` restores the underfill size growth of 5): `fill-policy.js` plans how much of the available space goes to the book size (at most +6%), how much goes to each page's leading (line ratio at most 1.5, a page within the book's +- 0.1), and how much remains white (target fill 1 - 0.3 (1 - rho)). This stage applies these values within the ink safety net, leaving half an em of white space under each paragraph. Chinese text from English text typically occupies about 60% of the width (measured in three textbooks), so body boxes were 67-83% full with the old 1.24 leading. (Earlier versions filled boxes up to 1.8, then capped at 1.45 with fixed thresholds; both were replaced by this).

The following features are not ported from retain-pdf: low-height body inheritance (it only sets a reference size), `relax_short_body_context_heights`, comfort leading, the leading refit after unification, the body tight-gap inset of `build_effective_inner_bboxes`, the annotation underfill growth, typography memory. Approximations are made in the smoothing stages: `prefer_typst_fit` and continuation groups are not modeled (treated as false / none).

`fitOptions.retainBandFit: true` additionally keeps each body band inside its box (Typst `measure() <= fit_height`); retain-pdf itself does not require this.

Densities use retain-pdf's estimate (`lines × fs × max(1.02, 1 + leading) × formula discount / box height`) with the real line count instead of its character-unit estimate, so its thresholds (0.60, 0.80, 0.98, 1.08, 1.18) maintain their calibration.

Dense blocks use retain-pdf's own `is_dense_small_box` / `is_heavy_dense_small_box` (block_seed_body_policy: translation density ratio, layout density, and page box area), which are ported as `denseSmallBox` / `heavyDenseSmallBox` in `typography-retain.js` and applied by the block-fit schedule in `passes/retain-body.js`.

First-level nudges (move the paragraph below down, or lift this one into the free space above, before resizing) shift a first line by a maximum of 0.5 em, relative to the size of that paragraph, measured from its original position before the nudge. The `retainTrace` events `push-lower` / `lift` report the geometry-based movement (`moved`), which is checked against a defined limit in `test/retain-nudge.test.js`.

The following features have not been ported: low-height body inheritance, `relax_short_body_context_heights`, `restore_comfort_body_leading`, `refit_body_leading_after_font_unify`, `annotate_tall_body_density_heights`, the compactness/formula-ratio inputs for the leading blend (which are 0 unless provided by a host), and typography memory.
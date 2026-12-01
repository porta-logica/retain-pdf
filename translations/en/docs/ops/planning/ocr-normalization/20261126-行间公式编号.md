> English translation of [docs/ops/planning/ocr-normalization/20261126-行间公式编号.md](../../../../../../docs/ops/planning/ocr-normalization/20261126-行间公式编号.md). The Chinese original is authoritative.

# Attaching Formula Numbers to Formula Blocks

2026-11-26. Branch `feat/formula-number-normalize`. In `document.v1`, inline formula blocks previously couldn't obtain their own numbering. Paddle and MinerU have separate numbering blocks that aren't associated with the formula itself, while GLM-OCR often lacks numbering altogether. Readers, renderers, and future "cross-referencing" features all need to know "this formula is (2.19)".

## How Different Services Handle Numbering

| Service Provider | Where the Numbering Is | How We Previously Handled It |
|---|---|---|
| PaddleOCR-VL | A separate block within `parsing_res_list` with `block_label: "formula_number"`, a bounding box, and content like `"(1)"`, typically located immediately after the formula, on the same line and to the right. | Classified as a `metadata` type with `structure_role = "formula_number"`, not associated with the formula. The official method in Markdown is to use `\tag*{(1)}`, but this has very limited applicability: the block immediately following the formula in the reading order must be the number. |
| MinerU | A `formula_number` block (listed in the label table). | Classified as metadata (`structure_role = "metadata"`) with the original label in `provenance.raw_label`. The `NORMALIZATION.md` document states that it is not associated with the formula block. |
| GLM-OCR | No numbering blocks (the layout detection is the same as Paddle, but in the 45 tasks with segmented results, there are 0 `formula_number` instances). A few formulas have the number recognized within the LaTeX code: `\tag{2}`, `\tag{2.19}`; a very few are written at the end as `\quad (u)` or as a separate text block like `"(1)"`. | Numbers are often lost. |

## How to Implement ( `ocr/document_schema/formula_numbers.py` )

Regardless of the service provider, apply the following in order, prioritizing correctness over missing implementation:

1. **Geometric Matching for Numbering Blocks** (`layout_block`): The adapter creates blocks, populates contract fields, and inserts them back into the page (coordinates are in the OCR's units, and thresholds are proportions of the page width and formula height).
   - The numbering block is recognized by `structure_role = "formula_number"`, `sub_type = "formula_number"`, or `provenance.raw_label = "formula_number"` (MinerU).
   - The vertical center of the number falls within a range of "formula height × 0.4" above and below the formula's top and bottom edges (at least half the number's height). It is also recognized as being on the right side of the formula. The horizontal spacing should not exceed half the page width.
   - The cost is calculated as: horizontal spacing / page width + 0.5 × vertical deviation (how far the center of the number is from the center of the formula, calculated in terms of formula height) + 0.03 for being on the left side. Vertical deviation is heavily weighted: if two formulas are vertically adjacent, the number associated with the one on the same line is preferred, even if the other is horizontally closer (in the first version, only the horizontal distance was considered, leading to mistakes).
   - Not matched if: the numbering is separated from the formula by other formulas, numbers, tables, or multi-line paragraphs; if a paragraph within 10% of the page height is covering the horizontal coordinate of the number, but not aligned horizontally with the formula (different columns); if the cost difference between two candidates is less than 0.02 (2% of the page width, indicating ambiguity); if the numbering is on a different page (only searches within the same page). Short text lines following the formula (e.g., ", x > 0") do not block the numbering.
   - If multiple numbering blocks are selected for the same formula, only the one that falls within the formula's top and bottom edges is used; otherwise, none are assigned (each multi-line formula gets one number per line, and each formula has at most one number).
   - The text within the numbering block must be a number: `(1)`, `(2.19)`, `（3）`, `(A.1)`, `(3a)`, `(2-5)`, Roman numerals, single letters, and asterisks are all recognized; `by Eq. 1.2` is not recognized.
2. **LaTeX `\tag`** (`latex_tag`): For formulas that don't have a numbering block, if there's a `\tag{X}` (rendered as `(X)`) or `\tag*{X}` (rendered as `X`) in the LaTeX code. Several different `\tag` elements are not selected.
3. **Fallback to Original PDF Text Layer** (`pdf_text_layer`): After rescaling the PDF (in `pdf_geometry.rescale_document_geometry_to_pdf`, after recovering from encoding errors), for formulas that still don't have a number: the text outside the formula's bounding box, on the same line (with a 0.2x height buffer above and below the formula), is concatenated using PyMuPDF's line-joining functionality to create a line that includes parentheses and numbers (e.g., `[4]` is a citation, `(a)` is a list item - these are not considered numbers). If the text falls within another block (e.g., a citation `(1)` in the main text), or if there are other characters or blocks between the formula and the number, or if the numbering spans columns, or if the numbering block is covering it (this is handled in step 1), it is not considered. The left-side numbering requires that there is no text on the right side of the formula on the same line (if the OCR only boxes half the line, the left-side list index is not considered a number). If both sides are found, or if two formulas have the same string of text, it is not matched. If no text can be extracted from the page (e.g., a scanned image), this method is not used.

**When Both a Numbering Block and `\tag` Exist:** The numbering block takes precedence. It is the sequence of characters that is printed separately on the page and allows for bidirectional linking to block IDs. The `\tag` is recognized by the formula recognition system. If `in_latex = true`, the formula already has a number in the original text, so don't add another one during rendering. In real-world data, Paddle has 8 formulas with `\tag`: 6 of them don't have a numbering block, so the `\tag` is used; 2 of them have both a numbering block and a `\tag`, but the `\tag` only recognized the beginning of the number (e.g., the chapter number, missing the subsequent sequence), and the numbering block is complete, so prioritizing the numbering block is correct.

## How to Record

Use the same approach as for figure captions ( `paddle/caption_asset_relations.py`'s `_attach_relation`): the relationship is recorded in the `content` field, bidirectionally. Only add, don't modify:
The original formula text remains unchanged; the numbering block remains in `metadata`, and translation is still disabled (`policy.translate = false`).

- Formula block `content.formula_number`: `text` (original, e.g., `"(2.19)"`), `label` (without parentheses, e.g., `"2.19"`), `source` (`layout_block` / `latex_tag` / `pdf_text_layer`), `in_latex`, `block_id` (the numbering block ID, only for `layout_block`).
- Numbering block `content.number_of_block_id` (the name is borrowed from the development tool `ocr_viewer/taxonomy.py`'s relationship `number_of`), `content.related_block_ids` appends the formula ID.
- Document `derived.formula_numbers`, report with the same name: number of formulas, number of each source that has been matched, number of numbering blocks, and a count of why numbering blocks were not matched. Documents without formulas or numbering blocks are not included.
- Add `$defs/formula_number` and the three fields in `content` to `document.v1.schema.json`; `validator.py` checks that `formula_number` only appears on formula blocks, the `source` value, and that `block_id` and `number_of_block_id` are mutually referencing within the same page. This is documented in `document_schema/README.md` under "Inline Formula Numbering."

Example:

```json
{"block_id": "p012-b0007", "content": {"kind": "formula", "text": "E = m c^{2}",
  "formula_number": {"text": "(2.19)", "label": "2.19", "source": "layout_block", "in_latex": false, "block_id": "p012-b0008"}}}
{"block_id": "p012-b0008", "structure_role": "formula_number", "block_class": "metadata",
  "content": {"kind": "text", "text": "(2.19)", "number_of_block_id": "p012-b0007", "related_block_ids": ["p012-b0007"]}}
```

## Real-World Data (Read-Only, in `data/jobs` on the local machine)

Re-run normalization on the local, raw results using the code from this branch (Paddle: `ocr/paddle_result.json` for 11 tasks; GLM: 45 directories out of 46 in `ocr/glm_ocr_raw/`, with segmentation, merged using `merge_chunks` from the calling layer). The original PDF files use the task's own file (if a page was selected, use `.pages.pdf`). No changes are made to anything in `data/`.

| | Inline Formulas | Matched with Numbering | Numbering Blocks | Numbering Blocks (Not Matched) |
|---|---|---|---|---|
| PaddleOCR-VL (11 tasks) | 821 | 478: 470 with numbering blocks, 6 with `\tag`, 2 with text layer | 481 | 11: 7 that don't look like numbers, 4 where the same formula has two numbering blocks |
| GLM-OCR (45 tasks) | 14385 | 7593: 108 with `\tag`, 7485 with text layer | 0 | — |
| MinerU | No raw results for MinerU available locally, only synthetic examples (3 numbering blocks are all matched in the snapshot) |  |  |  |

For the 11 formulas that Paddle didn't match, each bounding box was reviewed:

- 7 "don't look like numbers": Paddle incorrectly identified descriptions next to formulas (e.g., references like `by Eq. x.y` or short phrases) as `formula_number`. Not matching is correct.
- 4 "same formula has two numbering blocks": In two multi-line formulas, Paddle created a single formula block, and each line had a separate number. Only one number is allowed per formula, so none were matched.
- 9 ambiguities or mis-matches in the first version (which only considered horizontal distance, not columns): a number on a vertically adjacent formula was closer horizontally, a number on the left column was grabbed by a formula on the right column, a small amount of text was between the formula and the number. These were all fixed by adjusting the cost (increasing the weight of vertical deviation), adding column awareness, and preventing short lines from blocking the numbering. All 470 matched formulas now pass visual inspection.
- Of the 470 that were matched, 8 had the center of the number below the bottom edge of the formula (the number would be on the next line), which is correct.

For the 7485 from GLM that came from the text layer: 16 were drawn and verified to be correct (the chapter-number and appendix letter+number combinations on the right, tertiary numbering, bold numbering, list indices on the left). These were re-checked using book labels to avoid repetition (92 cases) and in reverse order (73 cases): most were in books where the numbering restarts from (1) for each chapter or appendix (59 cases in the 720-page book), which is not a mistake. One common edge case: a list of "(1) formula" "(2) formula" on the same page (the OCR boxes each line as a separate formula), and the (1) and (2) will be considered numbers – these are kept; also added a rule that the left-side numbering requires that there is no text on the right side of the formula on the same line to prevent list indices from being recognized as numbers when the OCR only boxes half the line.
The main reasons GLM didn't match: scanned documents without a text layer (2 tasks, 2008 formulas - only `\tag` could be used, 18 were matched); formulas that didn't have a number (intermediate steps in derivations, examples); text or blocks between the number and the formula, or the number was in the OCR's main text block (being conservative and not matching).

## Not Implemented

- GLM's few `\quad (u)` written at the end of the LaTeX code, or the separate text block `"(1)"`: Not specifically recognized (the text layer in step 3 usually finds it if it's in the original text, and the separate text block case is handled in the text layer step).
- The `splitTeXEquationTag` function in the rendering engine (`backend/rendering-engine/engine/src/render.js`) only recognizes `\tag{…}`, not `\tag*{…}`; this will not be changed in this iteration.
- The reading interface and frontend haven't read `content.formula_number` yet; this will be added separately when needed (only add, don't modify).
- These fields are only available after re-running normalization (or the task) on existing data.

## Verification

- `devtools/tests/document_schema/test_formula_numbers.py`: Tests for Paddle: right-side and left-side numbering, two adjacent formulas each with their own numbering, numbering between two formulas (ambiguity not matched), one formula with two numbers, across columns (column seams not bridged), numbering on a different page, not matching, not matching numbers that don't look like numbers, numbering blocks and `\tag` together, running repeatedly without change, MinerU's original labels; GLM: `\tag` and `\tag*`; text layer right-side, left-side, list indices not counted, scanned documents not processed, not matching if the numbering is on another block, not covering the `\tag`; the validator should catch bad data.
- Real-world data statistics (script in the temporary directory of the session, not in the repository): only read access to `data/jobs`, re-running normalization and post-processing, counting by task, drawing bounding boxes for manual verification.
- The snapshot guard (`test_synthetic_snapshots.py`) regenerates the snapshots with `UPDATE_OCR_SNAPSHOTS=1`: the documents and reports only have the addition of `derived.formula_numbers`, the `content.formula_number` field for formula blocks, and `number_of_block_id` / `related_block_ids` for numbering blocks; nothing else has changed.
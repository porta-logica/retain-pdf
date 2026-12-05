> English translation of [docs/ops/planning/frontend-migration/20261126-MinerU行间公式悬停与渲染.md](../../../../../../docs/ops/planning/frontend-migration/20261126-MinerU行间公式悬停与渲染.md). The Chinese original is authoritative.

# MinerU: Issues with Inline Formula Hover and Markdown Rendering

Issue date: 2026-11-26. Responsible module: Frontend reader `@retainpdf/reader`. Fixes for formula classification and Markdown rendering in the workspace have been implemented and are awaiting verification in the Windows build.

## Reproduction

Open task 20261126084948-f748c5 for comparative reading on your local machine. On page 1, in the right column, hover the mouse over formulas (1) and (2). Users report that the hover box does not appear on Windows 10/11 desktop. The new web version displays the hover box, and the regular "Copy" button on the toolbar copies the formula source code. Open the Markdown panel, and both formulas display "Formula rendering failed." [Local task](http://127.0.0.1:40001/reader.html?job_id=20261126084948-f748c5)

The `/reader/regions` response for this task includes two formulas: `p001-b0008` and `p001-b0010`. The coordinates for both formulas are as follows: `[321, 293, 534, 320]` and `[342, 384, 526, 415]`, respectively. These coordinates are consistent in both the original text and the translated text columns. The page dimensions are 612 × 792 points.

| Field | Value |
| --- | --- |
| `region_type` | `unknown` |
| `sub_type` | `display_formula` |
| `asset_ids`、`asset_urls` | Each contains one formula image resource |
| `source.text` | Complete raw LaTeX, including spaces, parameterized commands, and the trailing `\tag` |
| `translated.text` | Empty, block status is `kept_origin` |

## PDF Hover and Copy

The older `readerRegionKindForRegion()` function incorrectly classified the two formulas as `figure` based on the image resource when encountering `unknown`. The reader script hash prefix for the Windows 11 native installation version `2026.11.23` is `24734b7476`, which matches the corresponding release tag. The hover target filter in this version excludes `figure`. The new web version supports image hover, so it draws a box around these two incorrectly classified formulas. [Block classification](../../../../../../frontend/packages/reader/src/shared/data/reader-regions.ts#L182) [Hover target filtering](../../../../../../frontend/packages/reader/src/pdf/ReaderTextHoverLayer.tsx#L18) [Commit adding image hover](https://github.com/wxyhgk/retain-pdf/commit/2947637e00355a0bdd472cb249849c925a0c1856)

The toolbar displays the "Copy" button based on whether the copied text is empty. When the translated text is empty, it uses `source.text`, so both columns can retrieve the original LaTeX using the regular "Copy" button. After the formulas are correctly classified, the button prompt should display "Copy LaTeX". [Logic for retrieving copy text](../../../../../../frontend/packages/reader/src/shared/data/reader-regions.ts#L218)

## Markdown Rendering

The Markdown panel recognizes formula blocks based on the `subType`, but the older `readerMdBlockMarkdown()` function passes the raw LaTeX directly to a generic extractor. The `bareLatex` extractor extracts fragments of consecutive characters, separating commands and parameters with spaces. MathJax receives an incomplete expression and falls back to an error style. Both original formulas, when enclosed in `$$...$$`, are converted into complete block-level expressions and generate SVG. [Markdown block generation](../../../../../../frontend/packages/reader/src/shared/content/reader-blocks.ts#L118) [LaTeX extraction and rendering](../../../../../../frontend/packages/reader/src/shared/content/markdown-math.ts#L72)

## Fixes and Verification

1. In the shared block classification function, prioritize `display_formula` over image resources. Regression tests should cover formula blocks with both image resources and raw LaTeX, as well as regular image blocks. Formulas should be hoverable in both columns, and the copy value should be the complete LaTeX.
2. When rendering Markdown as blocks, pass the recognized formulas as a whole to MathJax. Verify that each block generates a block-level SVG using raw LaTeX with spaces and formula numbering, and override existing formulas enclosed in double dollar signs.
3. Compare the web version and the fixed Windows installation package using the same task data. Check the formula hover, copy, and rendering in the Markdown section in both the original text and translated text columns.

The hit functions for the two versions were compared using the real API response. In the older version, both columns generated 0 formula hover targets. In the new version, both columns correctly identified the center of both formulas. The local library for the Windows machine returns a 404 for this task ID. Verification and acceptance testing of the fixes on the Windows interface for this task are still pending.
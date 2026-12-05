> English translation of [docs/ops/planning/layout-agent/20261122-表格排版agent方案.md](../../../../../../docs/ops/planning/layout-agent/20261122-表格排版agent方案.md). The Chinese original is authoritative.

# Table Layout Agent Proposal

**Status:** Proposal, to be reviewed by the user before implementation.
**Date:** 2026-11-22

## 1. Problem Statement

The current table translation system (T5) at `docs/ops/planning/table-translation/20261122-T5译文PDF放回表格.md`, branch `feat/table-pdf-overlay`) can rearrange entire tables within the original table's borders. It uses a rules engine (`rpr-table.js`) that automatically calculates column widths and line breaks, similar to an HTML table, scaling down font sizes as needed to fit the content. However, this rule-based approach doesn't solve all table layout issues:

- **Content Overflow:** Some tables are too large to fit within the original borders, even when scaled down to 70% of the original text size. In these cases, the entire original table is preserved.
- **Formatting Loss:** Some cells in the original table may contain superscripts, subscripts, or multi-layered text that are not properly translated or rendered. For example, "LiFePO₄" may become "LiFePO4," and superscripts like "g⁻¹" may be lost.
- **Poor Layout:** The automatic column width calculation may create uneven or unattractive layouts, with the longest column dominating the space, narrow columns forcing text to wrap excessively, and misaligned elements.

User 11-22's suggestion: Design an agent that **iteratively refines table layouts by drawing and evaluating the results, essentially writing code through a visual process**.

## 2. Prior Art (Searched by 11-22)

While the "render → compare → modify code" loop is common in research, there are few examples of applying this to "re-rendering translated tables within the original PDF":

- [LATTE](https://arxiv.org/pdf/2409.14201) (AAAI 2025): Converts table images to LaTeX, renders the LaTeX, and compares it to the original image to identify differences. Iterative refinement achieves 25.51% accuracy in table correction.
- [ChartIR](https://arxiv.org/html/2506.14837v1), [RRVF](https://arxiv.org/html/2507.20766v4), [VisRefiner](https://arxiv.org/html/2602.05998v1): Converts chart/webpage screenshots to code, renders the output, compares it to the original, and makes adjustments. The trend is to incorporate the iterative loop into the training process ([Visual-SDPO](https://arxiv.org/pdf/2606.10334): Each iteration of inference adds rendering and visual inspection costs).
- [Closed-loop table recognition: model scores cannot be used as optimization signals](https://arxiv.org/pdf/2607.13347): Relying solely on model scores for optimization can lead to divergence.
- [BabelDOC](https://arxiv.org/html/2605.10845v1) (Recent translation product): Uses an intermediate representation and a layout engine, but lacks a visual feedback loop for correction.

Therefore, a custom solution is needed. The approach will draw on two key principles: **rely primarily on rule-based checks for quality assessment, with model-based visual inspection as a secondary tool; and make small, easily verifiable changes**.

## 3. Proposed Solution: The Agent "Writes" Table Layout Descriptions

The agent doesn't write arbitrary code. Instead, it modifies the layout description provided to the rendering engine (`rpr_table_input_v1`). This description serves as the "source code" for the table, and the engine acts as the "compiler":

```json
{ "fontSize": 9.5, "minFontSize": 6.65, "lineHeight": 1.2,
  "padding": { "x": 3.8, "y": 2.0 },
  "columns": [0.18, 0.42, 0.2, 0.2],            // New: Column width ratios, defaults to automatic if not specified
  "headerRows": 1, "rules": { "kind": "booktabs", "top": 0.9, "mid": 0.5, "bottom": 0.9 },
  "cells": [{ "row": 1, "col": 0, "text": "LiFePO$_{4}$", "align": "left", "bold": false, "noWrap": true }, ...] }
```

This approach allows for:

- **Reproducibility:** The same description produces the same table layout.
- **Comparability:** Changes to specific fields are immediately visible.
- **Reversibility:** Each version of the layout is saved, allowing for easy rollback.

The engine needs to be extended with the following knobs: `columns` (column width ratios), `noWrap` (cell text wrapping), `valign` (vertical alignment, already implemented), and `lineHeight` (line height, already implemented).

The agent's "tools" allow for modification of these aspects of the description:

| Tool | Modification | Example |
|---|---|---|
| `set_columns` | Column width ratios | "Widen the column containing the description," "Narrow the numeric column." |
| `set_font` | Font size, minimum font size, line height, padding | "Reduce line height and padding when content overflows," "Reduce font size to fit." |
| `set_cell` | Cell text (only allowed to add superscripts/subscripts and punctuation), alignment, text wrapping | "LiFePO4" → "LiFePO$_{4}$"; "g⁻¹" → "g$^{-1}$" |
| `shorten` | Request the translator to shorten the text in a specific cell (using paraphrasing with a word count limit). | "Shorten the long translation in this narrow cell." |
| `keep_original` | Give up and preserve the original table. | "Unable to improve the layout; keep the original table." |

The `set_cell` tool only allows for adding formatting; it does not allow modification of the text content. After each modification, the rendered table is compared to the original/translated text using predefined rules, and the change is rejected if the text does not match.

## 4. Workflow

1. **Initial Layout (Rule-Based):** The table is initially laid out using the existing T5 system (no model cost).
2. **Rule-Based Checks:** Each version of the table is automatically checked for:
   - **Fit:** Whether the table fits within the original borders (engine reports `fits`, height, and width).
   * **Content Integrity**: Whether all characters in the original table are present and whether numerical values remain unchanged (the rendered text is read back and compared to the original/translated text cell by cell).
   - **Superscripts/Subscripts:** Whether superscripts and subscripts from the original PDF are preserved.
   - **Font Size:** Whether the font size has been reduced below 80% of the original size.
   - **Layout:** Whether any narrow cells have excessive text wrapping or whether the table header is misaligned.
3. **Success:** If all rule-based checks pass, the rule-based layout is used, and no model is invoked. This should be sufficient for most tables.
4. **Agent Invocation:** If any rule-based checks fail, the agent is invoked. It receives:
   - A screenshot of the original table.
   - A screenshot of the currently rendered table (same frame, same resolution).
   - The current layout description.
   - The list of failed rule-based checks.
   The agent can only suggest a sequence of calls to the tools described in section 3. The engine rerenders the table, and the rule-based checks are run again.
5. **Maximum 3 Iterations:** The layout with the highest rule-based check score is selected (the score is based solely on the rule-based checks, not the model's subjective assessment). If the layout is worse than the initial layout or if no checks pass, the `keep_original` option is used.
6. **Logging:** The layout description, screenshots, check results, and tool calls for each iteration are saved to `table-layout-fixes.v1.json` for each table. The rendered table uses the selected version from the log file, and no further model calls are made.

## 5. Prerequisites and Costs

- **Model Request with Image Support:** The current translation model client only sends text. This needs to be extended to support sending images (11-22 checked, `retainpdf_translation/llm` does not currently support image input). This is a shared requirement with the table image recognition proposal (T2).
- **Model:** Haiku will be used for initial testing. The accuracy of the model in assessing table layouts needs to be evaluated.
- **Selective Image Processing:** Only tables that fail rule-based checks will be processed with the model. This minimizes the cost of image processing. A single table may require a maximum of 3 image requests (two screenshots, each with a maximum side length of 1000 pixels).
- **Execution Environment:** The rendering stage (which requires the engine and screenshot generation) will be integrated with the table translation pipeline, but will be disabled by default and only enabled for evaluation.

## 6. Evaluation

- **Evaluation Dataset:** A dataset of 55 tables plus 8 regression samples will be used. Each table will be processed using both the "rule-based only" method and the "rule-based + agent" method. Metrics will include:
    - Percentage of tables that fit within the original borders.
    - Number of cells with lost superscripts/subscripts.
    - Degree of font size reduction.
    - Number of model requests and associated costs.
- **Human Review:** A random sample of tables will be visually compared by humans, showing the original table, the rule-based layout, and the agent-enhanced layout side-by-side.
- **Rule-Based Check Accuracy:** The accuracy of the rule-based checks will be evaluated against a human-labeled dataset to determine how well they correlate with human judgment of table quality.

## 7. Phased Implementation

| Phase | Task | Cost |
|---|---|---|
| A1 | Rule-based checks (section 4, step 2) + check report, integrated into T5 diagnostics; evaluate current performance on the evaluation dataset. | No cost |
| A2 | Engine extensions (adding `columns`, `noWrap`), and description saving format (`table-layout-fixes.v1.json`). | No cost |
| A3 | Use rule-based methods to fix common issues: restore missing superscripts/subscripts from the original PDF text layer, merge narrow columns to avoid text wrapping, and reduce line height/padding when content overflows. | No cost |
| A4 | Enable model requests with image support (shared with table image recognition T2). | No cost |
| A5 | Agent loop (section 4, steps 4 and 5), Haiku testing. | Cost only with user consent |

Phases A1-A3 can address a significant portion of the problems without using the model, and also provide a baseline for A5 (the check results from A1-A3 will serve as the scoring mechanism for the agent).

## 8. User Input Required

1. Should the implementation begin with phases A1-A3 (the rule-based portion), or should it proceed directly to phase A5?
2. Should the agent run as part of the rendering stage (potentially triggering model calls on every rendering), or as a separate post-processing step (resulting in a final archived version and allowing users to view the "modified table" on the reading page)? The proposal favors the latter approach: archiving the result allows for re-rendering without incurring additional costs and allows users to see the "modified table" on the reading page.
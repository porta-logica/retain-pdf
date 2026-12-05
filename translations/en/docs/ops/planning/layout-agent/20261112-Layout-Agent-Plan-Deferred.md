> English translation of [docs/ops/planning/layout-agent/20261112-排版agent方案（暂缓）.md](../../../../../../docs/ops/planning/layout-agent/20261112-排版agent方案（暂缓）.md). The Chinese original is authoritative.

# Layout Agent Solution (Postponed)

**Status:** Postponed. User specified on 2026-11-12: "Let's put the plan on hold for now and focus on translating the tables first ( [table-translation](../table-translation/README.md) )."
**Date:** 2026-11-12

## 1. Problem Statement

The user's idea is to first apply existing layout algorithms, and then have an agent review each page, examining the font size, layout, and spacing, and making adjustments until satisfactory.

Currently, no part of the process "views" the rendered page:

- The `rpr_fit` engine calculates font sizes for each block, shrinks text if necessary, and resorts to emergency measures, recording overflows and scaling ( `fit_report.v1.json` ).
- Proofreading (review and rewriting of translated text) only examines the translated text, not the layout.
- The translation quality report includes a "layout fit" item ( `retainpdf_translation/services/quality/qa/fit.py` ), but rendering hasn't been run during the translation phase, so this item is always skipped.

## 2. Proposed Solution: Rule-Based Page Selection, Agent-Driven Refinement

1. **Rule-Based Problem Page Selection** (without using the model's resources): Identify pages with overflows, excessively small text, inconsistent font sizes within a page, larger-than-original titles, inconsistent line spacing, or significantly longer translated text compared to the original.  This will also enable the layout check to move from "skipped" to actually performing the check (re-calculating after rendering).
2. **Agent Review of Problem Pages:** The agent will compare the original page and the layout-applied page side-by-side.  It will only be able to choose from a predefined set of options: font size, line spacing, allow/disallow text shrinking, and instruct the translation system to shorten the text (reusing proofreading rewriting capabilities).  The agent's decisions will be recorded in a "layout correction" file, which the rendering process will read. This file should be reproducible, reversible, and auditable.
3. **Re-layout Only Modified Pages:**  After the agent's adjustments, only the modified pages will be re-laid out, checked again, and the process will be repeated for a maximum of two rounds.  If the changes are detrimental, the original layout will be preserved.
4. **Create a Test Set:**  A set of several dozen real-world pages with known issues will be created to measure the effectiveness of the process.  Metrics will include the number of overflows before and after modification, font size consistency, and user-based visual inspection.

## 3. Prerequisites and Costs

- **Image Processing:** The model must support image processing (this is the same as the "table translation" feature planned for the future, and can be added concurrently).
- **Cost of Image Processing:**  Image processing is significantly more expensive than text processing.  Therefore, it's not feasible to have the model review every page of a 600-page book, so page selection is essential.  Initially, the model will only be tested on Haiku to determine its accuracy in interpreting layout images.

## 4. When to Revisit This

This solution can be revisited after the completion of the table translation T3 (including rendering feedback): at that time, a `table_cell` option will be added to the layout settings, and the format of the "layout correction" file can be finalized.
> English translation of [docs/ops/planning/toc-agent/20261125-用户定：表格和目录的agent翻译与排版.md](../../../../../../docs/ops/planning/toc-agent/20261125-用户定：表格和目录的agent翻译与排版.md). The Chinese original is authoritative.

# User Requirements: Both tables and catalogs will be handled by agents, with agent-based layout.

2026-11-25. User: "I think we need two separate components: 1. An agent for translating tables and catalogs. 2. An agent for laying out tables and catalogs." After reviewing the proposed plan below, the user said, "Okay, proceed as planned."
The original plan for the table component ( [Table agent as a separate package](../table-translation/20261123-Package-Table-Agent-Separately.md), G1-G6) remains the same. This document integrates the table and catalog components into two separate development lines and defines their order.

## Current Status

| | Translation | Layout |
|---|---|---|
| Tables | The table agent is now a separate package (G1). It only processes text, achieving 98.9% accuracy in Haiku translation and 100% accuracy for numbers. Tables with unreliable structures are skipped entirely. | Rule-based engine for rearrangement (`rpr-table.js`). The layout is applied after the translation. The agent does not process images, and cells that have not been translated will have superscripts and subscripts. |
| Catalogs | [Step 1](20261125-First-Step-Splitting-TOC-Page-Entries.md): Rule-based extraction of entries from the text layer, with each entry passed to a standard translation service. | Two entries are placed on the same line as the page number. Font size is determined by the engine (smaller than the original text, and not consistent across entries). |

Both development lines are currently blocked by the same issue: **The Rust model execution engine only accepts text input.** (The option to include images in the request, as mentioned in [Model requests with images](../layout-agent/20261122-Include-Images-in-Model-Requests.md), has not been implemented).
Most tasks in the UI that use the execution engine cannot handle images.

## Plan

**Step 0 (Shared by both lines, no cost):** The execution engine receives image fragments (G3 in the table plan). The request body includes the image, and the cache key includes the image hash. The request log only records the image hash, not the content.
Text-only requests remain unchanged.

**Line 1: Agent for Translation**

- Catalog: A new package `backend/toc-agent` (using `retainpdf-toc-agent` as a base). Similar to the table agent: the core uses only standard libraries, and model calls, screenshots, and text extraction are provided by the calling application.
  This connects to another Python package with an optional `[engine]` dependency.
  - Entry Recognition: Use the results of the rule-based extraction (from Step 1) as a draft for entries with a text layer, and then use a model for verification and correction, with manual adjustments using tools. For scanned documents, use page screenshots for recognition (as discussed in the original plan, Step 2).
  - Translation: First, check for existing translations of the corresponding chapter titles in the main text (linking the catalog entry to the main text title). If a translation exists, use it verbatim. If not, translate it manually, ensuring consistency within the same book.
  - Rule Checking: Verify that page numbers only increase, chapter numbers remain the same, and the number of entries is correct. If any of these rules are violated, the entry is rejected, and the entire page may be preserved in its original state.
- Tables: G4: "Structure Definition" - Tables with unreliable structures are identified based on screenshots and then corrected using structure tools, instead of being skipped entirely. Full-text search is used to add translations to cells.

**Line 2: Agent for Layout** (Rule-based layout first, followed by rule checking. Only after the rules pass is the resulting screenshot passed to the model, which can only make corrections using tools, with a maximum of 3 iterations. The best version is selected based on rule compliance scores).

- Tables: G2 (rule checking, engine parameters `columns` / `noWrap`, `table-layouts.v1.json`, applying rules whenever possible) + the layout loop from G4.
- Catalogs: Rules: Consistent font sizes for entries on the same page, indentation based on level, alignment with page numbers, and line breaks if necessary. Only if the rules are violated are images used.

**Final Step:** Haiku testing - 55 table evaluation test cases + 14 books with catalog pages. This step incurs a cost, and the user will be consulted before proceeding.

## Detailed Requirements

- The catalog agent will be a separate package, not combined with the table agent: The tools and checks used are almost completely different. The possibility of creating a common component for image-based layout will be evaluated after both the table and catalog agents are functional.
- Order: Step 0 -> Line 1 -> Line 2 -> Testing. Each step can be completed independently. Once completed, the default behavior will not be changed until the testing phase is passed, at which point the default settings will be finalized.
> English translation of [docs/ops/planning/toc-agent/20261125-用户定：模型加简单规则建harness.md](../../../../../../docs/ops/planning/toc-agent/20261125-用户定：模型加简单规则建harness.md). The Chinese original is authoritative.

# User Requirements: Separate Structure, Model with Simple Rules, Build Harness First

> Date: 2026-11-25
> Previous: Section 5 of the "[Catalog Agent Solution](20261125-TOC-Agent-Plan.md)" document, focusing on four key aspects.

## User Requirements

1. **Separate Structure:** The structure should be stored in a separate file: `<task>/structure/toc.v1.json`.  Do not add fields directly to `document.v1` (User: "Store it as a separate file").
2. **Avoid "Rules First, Ask Model Only When Mismatched":** "I don't recommend using rules. I suggest using the model directly, combined with simple rules, to build a harness."
   This merges the original D1 (rule-based) and D3 (model-based) approaches into a single step: The model initially analyzes the evidence and generates the structure, while rules are used only for simple tasks (evidence organization and post-check).
3. Headers should only be removed from the structure and should not be translated.  The order should be: first the table of contents, then the G2 table.  The user has not changed this, so we will follow the original suggestion.

## Revised Approach

**Harness:** A framework for running agents that can be repeatedly executed, recorded, and scored. The model is the primary component, and the rules serve as scaffolding.

- **Evidence Package:** (Rule-based organization, without drawing conclusions): This includes candidate title blocks for each page (text, font size, bolding, page position, numbering style, OCR-assigned roles and original level), entries extracted from the book's table of contents, original bookmarks (if available), page number labels, and repeatedly appearing header/footer text. The entire book is compressed into a text format, allowing even hundreds of pages to fit within the context. If it doesn't fit, it's divided into page sections, with the structure continuing in each section.
- **Model Tools:** (JSON actions, similar to the table agent, without relying on specific vendor's native tool calls): `view_pages` (view details of specific pages), `propose` (submit a version of the structure), `set_level`, `drop_heading`, `promote_block`, `link_entry`, `insert_heading`.
- **Simple Rules as Checks:** The rules only serve as checks to ensure that the level doesn't skip, the page numbers are consistent, each item falls within the correct block, and that all entries in the table of contents and bookmarks have a proper destination.  The results of these checks are fed back to the model for correction, with a maximum of a few rounds of iteration. If the model fails to meet the criteria, the best available version is submitted along with a description of the issues.
- **Recording and Scoring:** The responses to each request can be recorded and replayed offline (for testing, without incurring costs).  The agent's performance is evaluated on a test set by comparing it to the standard answer (alignment rate of entries, accuracy of levels, removal of headers).
   **Books with Bookmarks Provide Built-in Standard Answers:** During evaluation, bookmarks are hidden, and the agent is tasked with deriving the structure from the main text and table of contents. This derived structure is then compared to the original bookmarks, eliminating the need for manual annotation.

The package structure follows the pattern of the other agents: `backend/toc-agent`. The core components use standard libraries (loops, tools, checks, evidence format, handover format) and connect to the underlying model calls.

## Steps (Revised)

| Step | Action | Cost |
|---|---|---|
| D0 | Initial Assessment: Determine the number of books in the library that have bookmarks and table of contents. Identify the number of books with incorrect headers and level assignments. Select a test set (prioritize books with bookmarks, which provide built-in answers). | No Cost |
| D1 | Build the Harness: Evidence package, tools, checks, loops, recording, replay, scoring, and generate `toc.v1.json`.  Offline testing using recorded responses. | No Cost |
| D2 | Haiku Testing: Measure accuracy and cost on the test set. | **Requires User Approval** |
| D3 | Integration: Read the table of contents from pages, book folders, chapters of the translation agent, translation bookmarks, and ensure consistency in titles and table of contents for translated text. | No Cost |
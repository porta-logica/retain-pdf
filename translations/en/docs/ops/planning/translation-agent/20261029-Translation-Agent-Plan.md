> English translation of [docs/ops/planning/translation-agent/20261029-翻译agent方案.md](../../../../../../docs/ops/planning/translation-agent/20261029-翻译agent方案.md). The Chinese original is authoritative.

# Translation Agent Solution (2026-10-29)

## Background and User Decisions

The user wants to develop a translation agent that mimics human behavior: **analyzing the overall context + understanding the text + considering the surrounding context**. This is necessary for accurate and well-formatted translations. The following decisions were made:

1.  **Avoid using images unless necessary.** The OCR system already provides the large language model (LLM) with information about the page layout, classification, text, and context. The LLM should use this information to make connections. Images should only be used when translating **images and tables**.
2.  **Move away from Typst for layout.**  HTML will be used for displaying the translated text (using the "live overlay" feature of the reader), with a potential future transition to HTML-in-Canvas (where the browser renders the HTML on a canvas). The Typst code will not be removed immediately, as it is still used for downloading PDF versions and exporting to Word. A separate branch will be created to investigate which users rely on this functionality before it is removed.

## Current Status (Code as of 2026-10-29)

The following describes the current implementation, relative to the `backend/translation/retainpdf_translation/` directory.

| Aspect | Current Implementation | Issues |
|---|---|---|
| Request Granularity | One request per block: `plain_batch_size = 1` in `llm/shared/control_context.py` (Note: Tagged batches can break `<<<END>>>`). |  Multiple requests per page; the LLM cannot see the entire page. |
| Context Provided to Model | The current text, with optional surrounding context of ±2 blocks, each with 360 characters (`services/context/windows.py`, default only added when continuing a sentence, with captions, or in a half-sentence), and matching terms (`core/terms/injection.py`). | **The LLM does not know the category of the block, its position on the page, which chapter it belongs to, or the size of the block.** |
| Output | Plain text (`translation_client.py`, `response_format=None`). | Translations can only be done one block at a time. |
| Validation | `llm/validation/quality.py`, `review_translation_item`: Checks for empty fields, mismatched `$` symbols, protocol violations, English language remnants, truncation (translation is less than 15% of the original), and placeholders. | Only checks for being "too short," not "too long." |
| Continuation | A complete segment is initially translated (`core/payload/parts/units.py`), and then split back into individual blocks based on the **original text length ratio** (`core/payload/parts/group_split.py`, `split_group_protected_translation`). | **The splitting process does not consider how much text each block can hold**, which can lead to overflow. |
| Overflow Handling | Web overlay (`frontend/packages/reader/src/pdf/LiveTranslationOverlay.tsx`, `computeLiveTranslationFit`): Uses a binary search to adjust font size. If the text still doesn't fit, the **smallest font size is used silently**; no feedback is sent to the backend. | Users may not notice if the font size is too small. |
| Rewriting | `workflow/refine.py` only restricts the translation from becoming "longer" (`length_budget = current_length * 1.10`); there is no option to "shorten" the translation. | — |
| Capacity Estimation | Existing: `backend/pipeline/retainpdf_pipeline/render/layout/payload/capacity.py`, `box_capacity_units` (how many characters a block can hold), `font_size_fit.py`, `chinese_body_fit.py`. | Within the pipeline, translation packages cannot be imported across stages due to the architecture. |
| Image Handling | Not implemented: The Rust model executor's `Message { role, content: String }` includes `deny_unknown_fields` (`backend/packages/retainpdf-providers/src/model_executor/policy.rs`), and the Python request body is also forced to be a string (`model_wire.py`). | Image and table translations require adding image support. |

The following components are already available and can be used directly:

-   **Writing back individual blocks:** `workflow/revision.py`, `revise_translation_item` (includes reasons, revision counts, quality checks, and writes to `revisions.v1.jsonl`).
-   **Re-translating individual blocks with instructions:** `POST /api/v1/jobs/:job_id/translations/:item_id/replay` (`backend/packages/retainpdf-jobs/src/translations/replay.rs`), which can already accept instructions like "shorten to N characters."
-   **Modifying with a character limit:** `services/refine/fix.py` passes `max_chars` and `may_grow` to the model. The editorial mode for re-writing entire blocks (`services/editorial/rewrite.py`) also has a character limit.
-   **Offline Testing:** `devtools/run_translation_tests.py`, uses a mock model (by replacing `request_chat_content` and `chat_fn`, injecting `SingleItemFlowDeps`), and prompt snapshot guards.

## Target State

The system should send **an entire page** (or split into chapters if too long) in a single request. The LLM should then see all the blocks on the page and their relationships, and return the translations for each block individually.

### What the LLM Receives

Each block is represented by a record:

```json
{
  "id": "p002-b014",
  "class": "figure_caption",
  "where": "Page 2, right column, below Figure 2",
  "text": "Figure 2: (a) Recall by column gap. (b) Recall by line spacing.",
  "max_chars": 46,
  "keep_lines": false,
  "group": {"id": "cg-3", "index": 1, "of": 2},
  "relations": {"caption_of": ["p002-b012", "p002-b013"]}
}
```

-   `class`: The category of the OCR block (draft in `docs/ops/planning/ocr-normalization/20261029-块分类草案和查看器.md`).  This will be converted to existing fields before being placed in `document.v1`.
-   `where`: An approximate location (page number, left/right column, top/middle/bottom, next to which figure/chart) derived from the block's coordinates (but **not the exact coordinates**).
-   `max_chars`: The character limit calculated based on block size and original font size (see "Overflow Handling" below).
-   Blocks that should not be translated (e.g., references, headers, footers, formulas) are provided as context, marked as "do not translate," and do not need to be returned.

The entire page also includes: the document title, the path to the chapter the page belongs to, matching terms, and the translation of the corresponding block from the previous page (for consistency).

### What the LLM Returns

```json
[{"id": "p002-b014", "translation": "图 2：(a) 召回率随栏间距的变化。(b) 召回率随行距的变化。"}]
```

The output should be a JSON array, with exactly one translated block per item.

### Validation (Ensuring Data Integrity)

1.  Block IDs must match: no missing, extra, or duplicate IDs.
2.  Inline formulas must be preserved (paired `$` symbols, consistent formula sets with the original text); numbers, reference markers (`[3]`), and footnote markers must not be lost.
3.  The length of the translation must not exceed 115% of `max_chars`.
4.  A second pass using the existing `review_translation_item` is required.

If a block fails validation, only that block will be re-translated using the existing single-block process. If the entire JSON cannot be parsed, the entire page will be re-submitted. The agent should only write the translation; it should **not modify the block layout, categories, or whether or not a block should be translated.**

### Continuation Paragraphs

The agent should see the several blocks within a continuation group and their respective `max_chars`. It should **decide how to distribute the text within each block**, replacing the current mechanical splitting based on the original text length ratio. This is a key area for reducing overflow.

### Overflow Handling

1.  **Estimate the limit before translation:** The capacity estimation code (e.g., `capacity.py`) should be moved to a base package (`retainpdf-base`) that can be used by both the rendering and translation processes. This allows calculating `max_chars` for each block and providing it to the model. Most blocks will fit within the limit.
2.  **Reduce font size on the web page first:** The overlay should continue to use the current binary search to adjust the font size.
3.  **Reduce the number of characters only if font size reduction is not enough:**
    *   The frontend will report these blocks to the backend (a new API endpoint will be created, only adding functionality without modifying existing endpoints, and placed under the `/jobs/translations` path).
    *   The backend will send these blocks, along with the "number of characters that can currently fit," to the agent for shortening. The shortened text will be written back using `revise_translation_item`, with the reason recorded as `layout_overflow`.
    *   The frontend will handle how to report the changes made to the frontend display.

Reduce font size before reducing the number of characters: avoid changing the translation if possible.

### Images and Tables (To be implemented later, requires image support)

*   **Tables:** Clearly identify the cell structure, translate each cell individually, and place the translated text back into its corresponding cell.
*   **Text within images:** Determine the position of each text segment within the image, translate it, and redraw it on the image.
*   **Prerequisites:** The model executor must support images (Rust's `Message` must be extended to include content segmentation, the Python request body must be updated accordingly, and cache keys and request logs must also be updated). This will be implemented as an "add functionality without modifying existing functionality" update.

## Evaluation

*   **Offline Testing:** Use a mock model and pre-recorded responses to test the validation and error handling logic (mismatched block IDs, missing formulas, exceeding the character limit, invalid JSON).
*   **Example Documents:** Use the 3-page complex document with OCR block classification (from `backend/pipeline/devtools/ocr_viewer/`). A small tool should be created to convert the ground truth of this document to `document.v1` format so that it can be translated without running OCR.
*   **Metrics:**  The percentage of blocks that overflow, the formula retention rate, the block ID error rate, and the number of requests and resource usage per page (compared to the current system).
*   **Comparison with a Real Model:**  With user authorization (which will incur costs and generate requests), run a small set of documents and compare the results with the current process side-by-side.

## Implementation Steps

| Step | Task | Impact on Current Translation Results |
|---|---|---|
| 1 | Move capacity estimation to the base package; calculate `max_chars` for each block and store it in the record; track how many translations currently exceed the limit. | No impact, only adds a new field. |
| 2 | Create an agent prototype: define input/output format, validation, and error handling; keep the switch disabled by default and only use a mock model for testing. | No impact (switch is off). |
| 3 | Allow the agent to distribute translation text within each block for continuation groups. | Only changes when the switch is enabled. |
| 4 | Implement overflow reporting: create a backend API and frontend reporting, and implement the shortening loop. | Only changes the blocks that overflow. |
| 5 | Compare with a real model (after user authorization). | — |
| 6 | Implement image and table translation (add image support). | — |

Create a new branch for each step. When modifying the translation package, run `run_translation_tests.py` in both directions. When modifying the API, update the documentation and regenerate the API snapshot in the same branch.

## Decisions to be Made

1.  **Page or Chapter Size:** Should the system send an entire page (recommended) or chapters at a time?
2.  **Model Selection:** Does the requirement of the LLM to see an entire page and process JSON output necessitate a different model or a dedicated model configuration?
3.  **Decision-Making Authority:** Should the system follow recommended rules (default values + existing policies) and only provide suggestions, or should the agent have the authority to make decisions about skipping translation?
4.  **Overflow Handling:** Should the system prioritize reducing font size first, and only reduce the number of characters as a last resort, or should it prioritize reducing the number of characters even if it means maintaining a consistent font size?
5.  **Real Model Comparison:** When and with which documents should the comparison with a real model be performed?
> English translation of [docs/ops/planning/toc-agent/20261128-R2：认上下文的agent.md](../../../../../../docs/ops/planning/toc-agent/20261128-R2：认上下文的agent.md). The Chinese original is authoritative.

# R2: Context-Aware Agent

> Date: 2026-11-28
> Previous: [User Defined: In-place Replacement of Table of Contents Page](20261128-User%20Defined%20-%20In-place%20Replacement%20of%20Catalog%20Pages.md) (R2 in the step-by-step guide; User Defined: "Ask the model only when unsure about rules").
> Branch: `feat/toc-context-agent`, based on R0 `feat/toc-title-spans`. No model tuning or OCR tuning was performed; all tests used pre-recorded responses.
> **2026-11-29: The user has changed the approach to "let the model view each page in a loop," as described at the end of this document ("User Defined: Ask the model for each page"). The following section, "Rules when unsure," should be followed accordingly.**

## What was done

In-place replacement only changes the characters in the title. The difficulty lies in determining "which sections of text belong to the same entry" and "what each section of text represents." R2 performs this task before translation: a draft of the rule is created, and the model is only consulted when there is "uncertainty." The model can only modify the role and entry affiliation of each section of text (it cannot change the characters or their position). After modification, the changes are checked, with a maximum of 3 iterations.
The results are written to the same entry fields in the regression and documentation. R1 (rendering) transcribes the text, and the translation extracts the title accordingly.

| Location | Action |
|---|---|
| Pipeline `ocr/document_schema/toc_pages.py` | `page_draft`: Uses the same rules as for splitting entries to create a draft (the role of each section of text, which entry it belongs to); unknown sections are also included as candidates (`accepted=false` + reason). `context_drafts`: Drafts of each section of the table of contents for the entire book. `apply_toc_context`: Reconstructs entry sections and page numbering sections based on the modified draft, and re-numbers the entire page. The original table of contents section is stored separately with its bounding box: `toc_split_parent_bbox`. |
| Core of the table of contents agent: `retainpdf_toc_agent.context` (uses only standard libraries) | Draft data, signals, tools, checks, and loops; prompt: `toc_context_system.txt` (version `toc_context.v1`, SHA256 hash is pinned for testing). |
| Connection for the table of contents agent: `retainpdf_toc_agent_engine.context` | Whether the text layer is visible, screenshots of the table of contents area (1400 pixels on the long side, with faded line numbers on the left), results, and cache: `translated/toc-context.v1.json`. Request tag: `toc-translate-context` (usage is tracked in `toc_translation`). |
| Pipeline wrapper: `translate/toc_context_stage.py` | Runs once before translation; sub-switch; only modifies the documents for the current job; errors are only logged. |

## Signals for when the rule is uncertain (core: `context/signals.py`)

| Signal | Calculation |
|---|---|
| `rules_rejected` | The system does not recognize this section (e.g., fewer than 3 entries, less than one-third of entries with page numbers, page numbers decreasing). Only candidate entries are passed – **entries rejected by the rules are sent to the agent**. |
| `few_entries` | Fewer than 3 entries. |
| `few_page_labels` | Less than half of the entries have page numbers. |
| `pages_not_monotonic` | Page numbers decrease in sequence (for double-column layouts, count the smaller number after counting from left to right). |
| `two_columns` | More than 3 lines, with page number-like characters in 55% of the left column, and header characters in the right column (both columns are squeezed into a single visual row). |
| `page_left` | More than 3 lines, the first paragraph consists only of numbers, and this line does not have a page number, and less than half of the entries have page numbers. |
| `many_fonts` | More than 3 font families are used for headings, labels, and author names (font families are counted as: Times-Roman / Times-Bold are considered one family; at least two paragraphs are required for a font family to be counted). When counting by font name, a regular table of contents with bold, regular, and mathematical fonts will also trigger this (regression set 20 pages). This was changed to counting by font family, resulting in 4 pages. |
| `author_line_unrecognized` | No text is marked as the author, but there is a full line of italicized header text (most headers on this page are not italicized), or the font size differs by more than 1pt between lines within the same entry. |
| `multiline_without_page` | Entries with headers spanning more than two lines and without page numbers. |
| `invisible_text_layer` | Most of the text in the table of contents area is invisible (OCR layer on the scan, drawing mode 3). |
| `headings_unmatched` | When there are 10 or more headings in the main text, less than 30% of the entries match the main text headings (when comparing, remove chapter numbers, `Chapter 1:`, and `Appendix A` prefixes). |
| `translation_rejected` | The previous table of contents translation (`toc-agent.v1.json`) was rejected due to number mismatches (chapter numbers and page numbers were mixed into the headings). |

Pages without any signals are not sent to the model, and no requests are made. Pages without a text layer (scans, C17) cannot generate a draft and will not be sent to the agent. They are recorded in the summary as `no_text_pages` and are reserved for the scanning stage.

### Regression Testing: Evaluating a Few Pages (Free: only runs rules, calculates signals)

The script runs in the scratchpad environment (`r2/prep_regression.py` extracts sample pages from the local job in read-only mode, `r2/regression_signals.py`). The sample data is from `samples.json`:
For local pages, the entries are first split based on R0. For online pages, there is no OCR, and the entire page is treated as a table of contents (including the large heading "Contents," which is not representative of the actual content).

| | Sample Pages | Can be sent to agent | Has signal (evaluated) | Rejected by rules | No signal (not evaluated) |
|---|---|---|---|---|---|
| 15 local copies | 71 | 53 (13 pages had OCR that was not marked as table of contents entries, mostly indexes; 5 pages had no text layer) | **19** | 8 | 34 |
| 12 online copies | 19 | 19 | 15 | 8 | 4 |

Page 19 of this document: 8e0722, a collection of papers, 4 pages (author lines and OCR text layers are not visible); 7826ab, 5 pages (Russian figure captions, 2 pages with invisible text layers); 4bdc13, 5 pages (3 pages with too few entries in the table of contents, 2 pages where the list of figures and the main text headings do not match); 80c3ad, 3 pages (2 pages are index entries from the OCR-generated table of contents, 1 page with multi-line entries without page numbers); 02eb34, d4f8c4, each 1 page. The table of contents pages for 3bfb0b, d41f5f, 14e352, 16ddda, b3ab48, and bb6190 are not being reviewed. Number of issues: 11 mismatches between main text headings and table of contents entries, 8 instances where the system does not recognize the rule, 6 multi-line entries without page numbers, 6 entries with too few items, 6 author lines, 6 invisible text layers, 2 instances of reversed page numbers, 2 instances of too few page numbers, and 1 double-column layout.

## Information for the Model

- Screenshots: The table of contents area (outline the original table of contents block, leaving 16pt on the left for line numbers). The longer side should be approximately 1400 pixels. The line numbers are a draft and are displayed as a semi-transparent light red. Draw these on a temporary document and do not modify the original page.
- Rule Draft (JSON): Each visual line is represented as a fragment: `{id, t (text), x (x-coordinate), s (font size), b (bold), i (italic), role (rule role), e (which rule it belongs to)}`. Entries are `{id, level, title, page}`. Include the signal and whether the rule was recognized.
- The screenshot should be placed before the text in the first user message. If the model does not accept images (e.g., DeepSeek), the upstream system will reject the request, resulting in a `request_failed` error. In this case, proceed according to the rule.

## Tools (Core: `context/tools.py`)

The model iterates through the `{"actions": [...]}` list in sequence, modifying the draft. If the parameters are incorrect, that step is skipped, and the reason for the skip is returned along with the results.

| Tool | Function |
|---|---|
| `set_role(fragments, role)` | Changes the role: title / number / label / leader / page / author / header / other; changing to header or other also removes the entry. |
| `merge(entries)` | Merges the following entries into the first entry. |
| `split(entry, at \| line)` | Splits the entry (or this line) into a new entry. |
| `attach(fragments \| line, entry)` | Attaches these characters to an entry (`entry: "new"` creates a new entry); standalone characters that are attached are by default treated as titles. |
| `keep(entry, reason)` | Keeps this entry unchanged (code name, person's name, etc.). |
| `set_level(entry, level)` | Sets the level to 1-6. |
| `continue_from_prev_page(entry)` | Continues this entry from the last entry on the previous page (this is only noted for now, see "not done"). |
| `not_toc` / `done` / `give_up` | Indicates that this is not part of the table of contents / the changes are complete / unable to recognize, so return according to the rule. |

## Checks (Core: `context/checks.py`, run after each modification; the rule draft also goes through the same process)

1. Each character in every segment has a role, and the number of characters in each segment is exactly as it should be (the tool cannot change characters, so double-check here);
2. The characters for "title," "number," "label," "leader," "page," and "author" must belong to only one item; "header" and "other" elements should not be included in the item;
3. Each item has only one title segment (the characters in the title are continuous, with no author lines in between);
4. Each item can have at most one page number; characters marked as page numbers should appear as page numbers, and characters marked as chapter numbers should appear as chapter numbers; page numbers should not be fewer than those in the draft;
5. The order of page numbers should not be more chaotic than the draft (the draft must recognize at least two page numbers before comparing; if the draft recognizes no page numbers, do not compare with the model's output);
6. Levels 1-6. The phrase "continue to the previous page" can only be the first item.

However, please provide the reason and the current draft, with a maximum of 3 rounds of revisions. The result for one page is:

| Status | When | Regarding the document |
|---|---|---|
| `rules` | No signal | No action |
| `not_asked` | Signal present, but the model has not been activated for this step | No action |
| `model` | The model has been modified and passed the check | Rebuild the items in this section if changes were made; sections that the rules do not recognize should be split according to the rules; scanned pages should also be rebuilt (note on the item that the text layer is not visible) |
| `not_toc` | The model says it is not a table of contents | If the rules recognize the page, keep the entire page with the original text; if the rules do not recognize it, no action |
| `rules_fallback` | Failed after 3 rounds / Abandoned, but the rules draft passes the check | No action (this is the rules draft) |
| `keep_original` | Same as above, the rules draft still fails | Keep the entire page with the original text |
| `unchanged` | Same as above, the rules do not recognize this section | No action (submit the entire section for regular translation) |
| `request_failed` | Request failed | No action; do not cache; try again next time |

## Switches and Default Values

This is configured under `translation.toc = agent`. The sub-switches initially use the environment variable `RETAINPDF_TOC_CONTEXT` (parameters such as the job, Rust spec, contract, and golden fixture will be added together when R4 defaults are defined):

- `off` (**default**): Does not run; identical to the previous version (testing ensures that the default behavior is to run the translation without writing any files or modifying the document);
- `rules`: Only calculates the signal; the result file records which pages will be queried; no requests are sent, and no document is modified;
- `model`: Queries the model for uncertain pages; writes changes back to `ocr/normalized/document.v1.json` (atomically); records `derived.toc_context` in the document; does not modify the document a second time if it is re-run.
If the document is not in the directory of the current job (e.g., translating the document for a different job), it will not be written. If the document is incomplete during OCR, it will not run.

Cache: If the input (draft, main title, previously translated title, model, whether it includes images, model, prompt version) is the same, replay `toc-context.v1.json` and do not send a request; pages with request failures will not be finalized.

## Endpoint for R1 (written to the metadata field of the item block)

R1 only reads these fields and does not need to know whether R2 has run: if R2 has not run, the fields from R0 remain the same; if a new field does not exist, it uses the default value.

| Field | R0 | R2 Writeback | Meaning |
|---|---|---|---|
| `toc_entry_title_lines` | Yes | Recalculate based on model ownership | Each line of characters in the title `{bbox, baseline, size, text}`: R1 erases these, and writes the translation on the original baseline. The author line is not included. |
| `toc_entry_title` | Yes | Recalculate | Title without chapter numbers or labels (the translation uses this). |
| `toc_entry_number` / `toc_entry_number_bbox` | Yes | Recalculate | Chapter number, preserves the original image. |
| `toc_entry_label` / `toc_entry_label_bbox` | Yes | Recalculate | Label column, preserves the original image (the model can identify labels with the same font as the title). |
| `toc_entry_page_label` / `toc_entry_page_bbox` | Yes | Recalculate | Page number, preserves the original image. |
| `toc_entry_level` | Yes | Model can modify | Level. |
| `toc_split_parent_bbox` | **New** (recorded during R0 splitting) | As is | The bounding box of the original directory block, used for redrawing the text layer. |
| `toc_entry_keep_original` | No ( = false) | Yes | This entry is not translated, and the original characters remain unchanged. Also, `policy.translate = false` (no translation requests are sent, and layout is not erased or redrawn), and this applies to its page fragments as well. |
| `toc_entry_keep_reason` | No | Yes | `name`, `code`, etc.; when preserving the entire page, it is `not_toc` / `keep_original`. |
| `toc_entry_context_source` | No ( = rule) | `model` etc. | Specifies who defined this (status name). |
| `toc_entry_author_lines` | No | Yes (can be empty) | Author line `{bbox, baseline, size, text}`, preserves the original image, and R1 does not modify it. |
| `toc_entry_continues_prev_page` | No | Yes | Continues from the last entry on the previous page. |
| `toc_entry_text_layer` | No | Yes | `visible` / `invisible`; `invisible` indicates a scanned image, and R1 needs to cover the image with a background color (erasing the text layer would remove the text from the image). |

Lines ( `leader` ), headers ( `header` ), and other elements ( `other` ) do not go into the entry fields: the in-place replacement does not affect them.

## Testing (without using the actual model)

- Core: `backend/toc-agent/tests/test_context.py`: Merging uncertain page entries – author lines (change role + link to previous entry), two-column layout (change role for left-column page number + separate), page numbers on the left (both single and multiple), entries incorrectly split by rules need to be merged, font consistency between label column and title, invisible text layers (screenshots included), blocks not recognized by rules; checking for forward/backward consistency for each entry; corrections are made after the second round of review; if issues persist after 3 rounds, the draft/entire page is preserved as the original text; discarding entries that are not part of the table of contents, returning invalid JSON, or failing requests; pages with no signal or pages with disabled switches do not trigger requests. `test_package_boundary.py`: This core component relies only on standard libraries, uses sha256 for prompts, and packages sub-components.
- Wiring: `test_engine_context.py`: Visible/invisible text layers, screenshots are PNGs generated by the engine (1000-1400 pixels on the longer side, original page is not modified), rules only record signals, the model includes screenshots, replaying the same input without invoking the model, re-asking with a different model, caching failures, the last translation failure signal, requesting labels.
- Pipeline: `test_toc_context_stage.py` (in translation tests): By default, translation is disabled, no files are written, and no documents are modified; rules do not modify documents; the model moves author lines from the title and rebuilds the entry (consecutive block numbers, the title retrieved by translation does not include the author); no changes are made during subsequent runs; pages with no signal are skipped; blocks not recognized by rules are split by the model; entries that are not translated are preserved with their original page numbers; request failures are not modified; documents for other jobs are not written. `test_toc_pages.py`: The role of each word in a paragraph is determined; candidate blocks are provided for blocks not recognized by rules; reconstruction and splitting are performed in the same way as with the original draft.

## Not Implemented / Uncertain Requirements

1. **Sub-switches are disabled by default, using environment variables:** In R3, the switches were not enabled by default; in R4, default settings will be included in the job parameters (Rust spec, contract, TS). The `rules` file (which only records signals and is cost-effective) should be enabled by default, pending user confirmation.
2. **Rewriting normalized documents:** Model-modified entries are written directly to `ocr/normalized/document.v1.json` (read by both R1 and the translator). Alternatively, only `toc-context.v1.json` is written, and the translator and rendering engine read separately. Modifying the rendering engine is a decision to be made on the R1 side.
3. **"Continued from previous page" only records, does not merge:** Half-entries that span pages are currently marked with `toc_entry_continues_prev_page`, but each half is translated separately. Whether to combine the last entry of the previous page with it for translation should be evaluated based on observations in R3.
4. **Translation check return signals:** The signal is not available on the first run (table of contents translation occurs after context recognition). It is only used in subsequent and repeated runs. To use it, the table of contents translation must be moved to the end and re-verified. This will be evaluated in R3.
5. **Scanned documents without text layers (C17) are not processed by the agent:** The model cannot modify text, so if there is no text, there are no fragments. This is left to the scanning stage (detecting text boxes from images, which is costly).
6. **Mismatched title on the page:** This signal is frequently encountered (11 pages on the local machine, List of Figures, Russian diagrams, copyright page titles). If R3 finds that there is nothing that can be improved even after investigation, the threshold will be raised or the signal will be removed.
7. For two-column layouts, only "left-column page number in the middle of a line" is recognized (visual lines combine the two columns); if the inter-column spacing is large, blocks are read as separate units, and this signal is not generated.

## User Requirement: Ask every page (2026-11-29)

The user stated: "My idea is that we can use a very simple YOLO bounding box plus the model to loop itself." They chose the latter option: "use a model to loop itself with bounding boxes" instead of "only ask when rules are uncertain."
The previous section ("only ask when rules are uncertain") is now obsolete. Instead:

| | 2026-11-28 | Starting 2026-11-29 |
|---|---|---|
| Questions asked on which pages? | Pages with signals | The model asks about the table of contents for each page (`resolve_page(always_ask=True)`); the rules section still only records signals and does not send requests; "off" does nothing. |
| Signals | Determines whether to ask questions | Still counted, included in the material as a hint: `hints` is "The rule suspects there may be a problem here: …" (`signals.SIGNAL_HINTS`); an empty list indicates no signal. |
| Blocks not recognized by the rule | Passed to the agent with `rules_rejected` | Unchanged: still provided as candidates. |
| Boxes | Fragments of the text layer; pages without a text layer are not passed to the agent | If a page has a visible text layer, a fragment of the text layer is used; for **scanned documents** (without a text layer, or with an invisible text layer), rapidocr is used to detect text lines on the image to define the box (new module `ocr/document_schema/toc_scan_lines.py`, using the same engine as the scanned document formula numbering: `formula_number_ocr.load_default_engine`). Text within the box is first recognized using the OCR layer; if that fails, rapidocr is used. The recognized text then goes through the same process of breaking down items according to the rule to generate a draft. A screenshot shows each box and its fragment ID. If rapidocr is not installed (`retainpdf-pipeline[scan-ocr]`), the model does not match, or nothing is detected, this section is skipped, and the reason is recorded in the summary as `skipped`. |
| Signal for scanned documents | Only activated if the text layer is not visible | Also activated if there is no text layer (`invisible_text_layer` hint: "Scanned document: the box was detected on the image, and the text was recognized by OCR"). |
| Writing back for scanned documents | Only reconstructs the invisible text layer | For pages where the text layer is not visible, and the model has passed the check, the box is reconstructed (`toc_entry_text_layer` is `invisible` or `none`), replacing the original text layer with a solid color on the image. |
| Loop, tools, checks, 3 rounds, fallback | — | Unchanged |
| Default | off | Unchanged: `RETAINPDF_TOC_CONTEXT` is off by default; requires user consent for real model testing (R3). |

The prompt has been upgraded to `toc_context.v2` (which discusses hints and boxes for scanned documents, and is pinned using SHA256). The cache key has also changed. In addition, boxes that were missed in the previous iteration are also recorded as `toc_split_parent_bbox`, along with the lines that were read and included.

### How many pages will the model ask about in the "model" section (the fake model is immediately done and doesn't cost anything; scanned documents use the locally installed rapidocr 3.10.0 for actual detection).

The script `scratchpad r2/regression_model_mode.py` (rapidocr is installed in the scratchpad and does not modify the environment of the repository).

| | Sample pages | Pages asked about | Table of contents blocks (one loop per block) | Expected requests | Number of scanned documents with detected boxes |
|---|---|---|---|---|---|
| 15 local copies | 71 | **58** | 64 | 64-192 (1-3 times per block) | **11 pages**: 25e53c (5 pages, no text layer), 8e0722 (4 pages), 7826ab (2 pages, text layer not visible); 5-208 boxes per page. |
| 12 online copies | 19 | 19 | 19 | 19-57 | 0 (all have text layers) |

The 13 pages marked as OCR in this document were not recognized as table of contents sections (mostly indexes; 5 pages of the 21446f section also failed to recognize table of contents sections). The size of each image in the screenshot is approximately 200 KB, with a maximum of 1.3 MB (the maximum size per image for the executor is 4 MB).

## R3 Test: Haiku processes 15 pages (2026-11-29, user agreed to "process 15 representative pages").

The model used is only `claude-haiku-5-5`, in the "model" setting, running on a copy of the scratchpad job (without accessing the `data/` directory, so it doesn't use the development stack). The bounding boxes for the scanned images use rapidocr 3.10.0 installed in the scratchpad.
The script `r3/run_r3.py` generates three-column images (Original text | Rule draft + R1 in-place replacement | Haiku after modification + R1). The images are generated using code from the `feat/toc-replace` branch of R1. The translation is in fake Chinese.
During the test, the script bypassed the stage entry point and did not register the connection. The first request to the OpenAI-compatible endpoint returned a 400 error (no charge). After explicitly specifying `protocol="anthropic"` in the script, it worked normally.
The stage entry points are registered within the pipeline (using `register_stage_connections`), and the documentation for `toc_chat_fn` clearly states this, with a test case added to confirm.

| Page | Type | Iterations | Model Action | Result | Human Review |
|---|---|---|---|---|---|
| 16ddda-p1 | Normal, two-line header | 1 | done | model, no change | Yes |
| 3bfb0b-p7 | Normal, multi-level | 1 | done | model, no change | Yes (checked against draft R0) |
| d41f5f-p10 | Dashed lines | 1 | done | model, no change | Yes (same as above) |
| bb6190-p2 | Dashed lines, S2 page number | 1 | done | model, no change | Yes (same as above) |
| 80c3ad-p11 | Page number follows header, Annexure label | 1 | done | model, no change | Yes |
| 14e352-p7 | CHAPTER label on a separate line | 1 | done | model, no change | Yes |
| 7826ab-p2 | Multi-line long header in Russian | 1 | done | model, no change | Did not review closely |
| 4bdc13-p5 | Entry is a command name | 1 | 49 items kept | Rebuilt, not translated | Yes |
| d4f8c4-p7 | Part separator | 1 | done | model, no change | Roughly yes; Roman numerals I/II/III for Part should be labeled, both the rules and the model treated them as headers |
| 8e0722-p17 | Collection of papers + text layer not visible | 2 | Split author, merge -> rejected -> give_up | rules_fallback | Incorrect: OCR misidentified page numbers as "XVli" and "4]", the "page number like a page number" and "page number not less than the draft" conditions conflicted |
| 8e0722-p18 | Collection of papers + text layer not visible | 2 | Author line moved out, column name made into a separate entry | Rebuilt | Yes; but the characters written were slightly smaller than the original text |
| 25e53c-p4 | Scanned document, no text layer | 1 | done | Rebuilt | Draft correct (rapidocr extracted 25 items into boxes); R1 correctly did not change pages without text layers (passed to R1) |
| 80c3ad-p716 | Index page misidentified as a table of contents, two columns | 3 | Tried to fix, give_up | unchanged | Did not recognize it as an index, so the result was harmless |
| 80c3ad-p720 | Index page misidentified as a table of contents | 1 | not_toc | No change | Yes |
| W-jpwp-p1 | Japanese, two columns | 2 | Split, modified characters | Rebuilt | Incorrect: Japanese "・" dot line not recognized, two columns squeezed into one line, the "・・・・2" in the left column was treated as a header |

Cost: 21 requests, input 250,825 tokens, output 36,858 tokens. Estimated at **$0.044** based on Anthropic pricing (Claude Haiku 5.5: $0.10 per million tokens for input, $0.50 per million tokens for output, taken from the price list cached in the claude-api skill, November 3, 2026). The most expensive was the index page p716, with 77k tokens across 3 iterations, with a single input ranging from 5k to 38k tokens (including the screenshot).

### Issues and Handling (Fixed within the same branch, did not use the real model, replayed recorded responses)

| # | Issue | Resolution |
|---|---|---|
| 1 | The script did not register the connection, leading to it using the OpenAI-compatible endpoint. | This is not a live issue (related to the registration protocol for the initial phase). The `toc_chat_fn` documentation clarifies this, and testing has been added: After registering with Anthropic, the output should go to `/v1/messages`. |
| 2 | The OCR engine is incorrectly recognizing page numbers, and the system gets stuck when the recognized page number is not less than the number of pages in the draft. | The check has been relaxed: Pages without visible text or without a text layer are considered valid if the page number is present in the designated area (right 40% of the page, or the corresponding column in a two-column layout), aligned to the right of the recognized page number, and contains no more than 6 characters without spaces. The same applies to chapter numbers. The response recorded in the first pass on p17 now passes the check in the new code. |
| 3 | The estimated font size based on the bounding box is 30% smaller than the actual font size. | The detection box is now adjusted to overestimate the font size: This has been verified on 514 lines of text in 6 books with text layers. The median ratio of font size to detection box height is 0.79 (ranging from 0.73 to 0.86 across different books), with the baseline being 0.26 times the box height above the bottom of the box. For the title on line 31 of 8e0722-p18, the median font size in the old code was 7.13pt, while in the new code, it is 10.73pt (0.73 times the old size, 1.10 times the new size), and the OCR layer provides 9.73pt. |
| 4 | R1 is not skipping pages without text layers. | This has been escalated to R1. |
| 5 | Japanese punctuation marks and characters are being squeezed into a single visual line. | R0: "・" and "･" are considered punctuation marks, and a single "…" or "‥" or "⋯" is also considered a punctuation mark. If punctuation marks and page numbers are on the same line and are followed by other characters with a spacing of 8pt or more, or if they appear on more than three consecutive lines within the same block (with a width of 30%-70%), the system will recognize a column break. The system reads the two columns separately, starting with the left column and then the right column (the draft records this as `column_cut`). Currently, jpwp-p1 reads the left column first and then the right column, and the page numbers are now correctly extracted. Titles no longer contain "・・・・2" (although there are still some isolated "・" characters at the end of some lines). In this batch of 15 books, no pages have been incorrectly identified as having column breaks (single-column pages are not affected). |
| 6 | Entries on double-column pages are appearing in a mixed order, causing the check to fail. | A new tool `move(entry, after)` has been implemented (where `after` can be `start`). The order of entries now reflects the reading order, and the system no longer automatically reorders them based on position (new entries are placed immediately after the original entry). The check "recognized page number is not greater than the number of pages in the draft" has been changed to reflect the order provided by the model, and the number of pages is counted separately for each column in a double-column layout. |
| 7 | The index page model is being modified, but the result is not being classified as "not_toc". | The prompt has been updated to include features of index pages (e.g., alphabetically ordered entries, commas after entries, multiple page numbers on a single line, often displayed in two columns). This should directly classify the result as "not_toc". The prompt is `toc_context.v3`, and its SHA256 hash is pinned. |
| — | Part Roman numerals are not being labeled. | This has been noted, but no changes have been made (the rules R0 only recognize labels that include the word "Part"). |

> English translation of [docs/ops/planning/toc-agent/20261128-R2：认上下文的agent.md](../../../../../../docs/ops/planning/toc-agent/20261128-R2：认上下文的agent.md). The Chinese original is authoritative.

# R2: Agent Aware of Context

> Date: 2026-11-28
> Previous: [User Definition: In-place Replacement of Table of Contents Page](20261128-User%20Defined%20-%20In-place%20Replacement%20on%20the%20Catalog%20Page.md) (R2 in the step-by-step instructions; User Definition: "Ask the model only when unsure about rules").
> Branch `feat/toc-context-agent`, based on R0 `feat/toc-title-spans`. No model tuning or OCR tuning was performed; all tests used pre-recorded responses.
> **2026-11-29 The user changed to "Have the model analyze each page in a loop," see "User Definition: Ask about each page" at the end of this document; the following section about "Ask the model only when unsure about rules" should be followed.**

## What was done

In-place replacement only changes the characters in the titles. The difficulty lies in "which sections of text belong to the same entry, and what is the content of each section." R2 performs this task before translation: a draft of the rules is created, and the model is only consulted when there is "uncertainty." The model can only modify the role and article affiliation of each section (it cannot change the characters or their position). After modification, it is checked, with a maximum of 3 rounds.
The results are written to the same article fields in the regression one-way document. R1 (rendering) simply copies and writes, and the translation extracts titles accordingly.

| Where | What is done |
|---|---|
| Pipeline `ocr/document_schema/toc_pages.py` | `page_draft`: Uses the same set of rules to create a draft as for splitting articles (the role of each section, which entry it belongs to); unrecognized sections are also given as candidates (`accepted=false` + reason). `context_drafts`: Drafts for each section of the entire book's table of contents. `apply_toc_context`: Reconstructs article blocks and page number blocks based on the modified drafts, and re-numbers the blocks for the entire page. Article blocks also record the original table of contents block's bounding box (`toc_split_parent_bbox`). |
| Core of the table of contents agent `retainpdf_toc_agent.context` (uses only standard libraries) | Draft data, signals, tools, checks, loops; prompt `toc_context_system.txt` (version `toc_context.v1`, sha256 value is fixed for testing). |
| Wiring for the table of contents agent `retainpdf_toc_agent_engine.context` | Whether the text layer is visible, screenshots of the table of contents area (1400 pixels on the long side, with faded line numbers on the left), results, and cache `translated/toc-context.v1.json`. |
| Pipeline shell `translate/toc_context_stage.py` | Runs once before translation; sub-switch; only modifies the documents of the current job; errors only log. |

## Signals for when rules are uncertain (core `context/signals.py`)

| Signal | Calculation |
|---|---|
| `rules_rejected` | The system rejects this because it doesn't recognize this section (fewer than 3 entries, less than a third with page numbers, page numbers decreasing). Only candidates are given – **pages rejected by the rules enter the agent from here**. |
| `few_entries` | Fewer than 3 entries. |
| `few_page_labels` | Less than half of the entries have page numbers. |
| `pages_not_monotonic` | Page numbers decrease in sequence (for double-column layouts, count from left to right, then right to left, and take the smaller number). |
| `two_columns` | More than three lines, with page number-like characters in 55% of the left column, and title characters in the right column (the two columns are squeezed into a single visual line). |
| `page_left` | More than three lines, the first paragraph consists of only numbers, this line has no page number, and less than half of the entries have page numbers. |
| `many_fonts` | More than 3 font families are used for the title, label, and author (font families are counted as: Times-Roman / Times-Bold are one family; at least two paragraphs are required per family). When counting by font name, a regular table of contents with bold, regular, and mathematical fonts will also trigger it (regression set 20 pages), which was then changed to count by font family, resulting in 4 pages. |
| `author_line_unrecognized` | The author's name is not marked, but there is a full line of italicized title (most titles on this page are not italicized), or the font size difference between lines in the same entry is more than 1pt. |
| `multiline_without_page` | Entries with more than two lines and no page number. |
| `invisible_text_layer` | Most of the characters in the table of contents area are invisible (OCR layer on the scanned document, rendering mode 3). |
| `headings_unmatched` | If there are 10 or more headings in the main text, less than 30% of the entries match the main text headings (when comparing, ignore chapter numbers, `Chapter 1:`, and `Appendix A` prefixes). |
| `translation_rejected` | The previous table of contents translation (`toc-agent.v1.json`) was rejected because the numbers didn't match (chapter numbers and page numbers were mixed into the titles). |

Pages without any signals are not sent to the model and no requests are made. Pages without a text layer (scanned documents, C17) cannot produce a draft and will not be sent to the agent. They are recorded in the summary as `no_text_pages` and are left for the scanning stage.

### Regression Testing: Checking a Few Pages (Free: Only runs rules, calculates signals)

The script runs on the scratchpad (`r2/prep_regression.py` extracts sample pages from the local job in read-only mode, `r2/regression_signals.py`), and the sample data is from `samples.json`.
For local pages, the entries are first split according to R0. For online pages, there is no OCR, and the entire page is treated as a table of contents (including the large title "Contents," which may not reflect the actual content).

| | Sample Pages | Can Enter Agent | Has Signal (Checked) | Rejected by Rules | No Signal (Not Checked) |
|---|---|---|---|---|---|
| 15 Local Versions | 71 | 53 (of which 13 pages were not marked as table of contents blocks by OCR, mostly indexes; 5 pages have no text layer) | **19** | 8 | 34 |
| 12 Online Versions | 19 | 19 | 15 | 8 | 4 |

Page 19 of the document: 8e0722, 4 pages (author line, OCR text layer not visible); 7826ab, 5 pages (Russian figure catalog, 2 pages with invisible text layer); 4bdc13, 5 pages (3 pages with too few section heading entries, 2 pages where the List of Figures and main text headings do not match); 80c3ad, 3 pages (2 pages are OCR-generated indexes, 1 page with multi-line entries without page numbers); 02eb34, d4f8c4, 1 page each. The table of contents pages for 3bfb0b, d41f5f, 14e352, 16ddda, b3ab48, and bb6190 are not being considered. Number of issues: 11 mismatches between main text headings, 8 instances where rules are not recognized, 6 multi-line entries without page numbers, 6 entries with too few items, 6 author lines, 6 invisible text layers, 2 instances of reversed page numbers, 2 instances of too few page numbers, 1 double-column layout.

## Information for the Model

- Screenshots: Table of contents area (frame around the original table of contents block, with 16pt space on the left for line numbers), approximately 1400 pixels on the long side. The line numbers are visual line numbers, displayed in a light red, semi-transparent color. Draw on a temporary document, do not modify the original page.
- Rules Draft (JSON): Each visual line fragment: `{id, t text, x, s font size, b bold, i italic, role rule assigned role, e which rule it belongs to}`. Entries: `{id, level, title, page}`. Signals, whether rules were recognized.
- The screenshot is placed before the text in the first user message. If the model does not accept images (e.g., DeepSeek), the upstream system will reject the request, resulting in a `request_failed` error. In this case, follow the rules for this page.

## Tools (Core: `context/tools.py`)

The model performs one cycle with `{"actions": [...]}` and modifies the draft accordingly. If the parameters are incorrect, that step will not be performed, and the reason will be returned along with the check results.

| Tool | Function |
|---|---|
| `set_role(fragments, role)` | Change role: title / number / label / leader / page / author / header / other; If changed to header or other, the entry will be removed. |
| `merge(entries)` | Merge the following entries into the first entry. |
| `split(entry, at | line)` | Split from this fragment (or this line) into a new entry. |
| `attach(fragments | line, entry)` | Attach these characters to an entry (`entry: "new"` creates a new entry); Unattached characters will default to being treated as titles. |
| `keep(entry, reason)` | Do not modify this entry; keep the original text (e.g., code names, names). |
| `set_level(entry, level)` | Set the level to 1-6. |
| `continue_from_prev_page(entry)` | Make this entry the first entry on this page, following the last entry on the previous page (only noted for now, see "not done"). |
| `not_toc` / `done` / `give_up` | Not a table of contents entry / Modified completely / Unable to recognize, return to rules. |

## Checks (Core: `context/checks.py`, run after each modification; the rules draft also goes through the same process)

1. Each segment of text has a rule, and the number of fragments and characters is exactly the same (the tool cannot change the number of characters, so check again);
2. The characters in "title", "number", "label", "leader", "page", and "author" must belong to only one item; "header" and "other" should not be included in the item;
3. Each item has exactly one title segment (the characters in the title are continuous, with no author lines in between);
4. Each item can have at most one page number; characters marked as page numbers should appear as page numbers, and characters marked as chapter numbers should appear as chapter numbers; the number of page numbers should not be less than the draft;
5. The order of page numbers should not be more chaotic than the draft (the draft is compared only when two or more page numbers are recognized; if a page number is on the left and no page number is recognized, it is not compared with the model's recognition);
6. Levels 1-6. "Continue to previous page" can only be the first item.

However, the reason and the current draft will be returned, with a maximum of 3 rounds. The result for one page:

| Status | When | Action on the document |
|---|---|---|
| `rules` | No signal | No action |
| `not_asked` | Signal received, but the model has not started this step | No action |
| `model` | The model has made changes and passed the check | Modify and rebuild the items in this section; sections that the rule does not recognize are split according to the rule; scanned pages are also rebuilt (note in the item that the text layer is not visible) |
| `not_toc` | The model says it is not a table of contents | If the rule recognizes the page, keep the entire page as the original; if the rule does not recognize it, no action |
| `rules_fallback` | 3 rounds have passed without success / abandoned, the rule draft passes the check | No action (it is the rule draft) |
| `keep_original` | Same as above, the rule draft also fails | Keep the entire page as the original |
| `unchanged` | Same as above, the rule did not recognize this section in the first place | No action (submit the entire section for regular translation) |
| `request_failed` | Request failed | No action; do not cache; try again next time |

## Switches and Default Values

This is located under `translation.toc = agent`, and the sub-switches initially use the environment variable `RETAINPDF_TOC_CONTEXT` (parameters such as the job require changes to the Rust spec, contract, and golden fixture, and will be added together when the default is determined in R4):

- `off` (**default**): No execution; identical to the previous version (testing ensures that the default runs the translation without writing any files or modifying the document);
- `rules`: Only calculates signals; the result file records which pages will be queried; no requests are sent, and the document is not modified;
- `model`: Queries the model for uncertain pages; if changes are made, they are written back to `ocr/normalized/document.v1.json` (atomically); the document records `derived.toc_context`; subsequent runs do not modify the second pass.
If the document is not in the same directory as this job, it is not written. If the document is not complete during OCR, it will not run.

Cache: If the input (draft, main title, previously translated title returned, model, whether it includes images, model, prompt version) is the same, replay `toc-context.v1.json` and do not send a request;
Pages with failed requests are not considered finalized.

## Relationship with R1's endpoint (field written to the item block metadata)

R1 only reads these fields and does not need to know whether R2 has run or not: if R2 has not run, the fields from R0 remain the same; new fields do not exist and take on default values.

| Field | R0 | R2 Writeback | Meaning |
|---|---|---|---|
| `toc_entry_title_lines` | Yes | Recalculate based on model ownership | Each line of characters in the title `{bbox, baseline, size, text}`: R1 erases these, and writes the translation on the original baseline. Author lines are not included. |
| `toc_entry_title` | Yes | Recalculate | Title without chapter numbers or labels (translation uses this). |
| `toc_entry_number` / `toc_entry_number_bbox` | Yes | Recalculate | Chapter number, preserves the original image. |
| `toc_entry_label` / `toc_entry_label_bbox` | Yes | Recalculate | Label column, preserves the original image (the model can identify labels with the same font as the title). |
| `toc_entry_page_label` / `toc_entry_page_bbox` | Yes | Recalculate | Page number, preserves the original image. |
| `toc_entry_level` | Yes | Model can modify | Level. |
| `toc_split_parent_bbox` | **New** (recorded during R0 splitting) | As is | Bounding box of the original directory block, used for the text layer. |
| `toc_entry_keep_original` | No ( = false) | Yes | This is not translated; the original characters remain unchanged; simultaneously, `policy.translate = false` (translation does not send requests, and layout does not erase or draw), and its page fragments are also unchanged. |
| `toc_entry_keep_reason` | No | Yes | `name`, `code`, etc.; when preserving the entire page as the original text, it is `not_toc` / `keep_original`. |
| `toc_entry_context_source` | No ( = rule) | `model` etc. | Specifies who defined this (status name). |
| `toc_entry_author_lines` | No | Yes (can be empty) | Author lines `{bbox, baseline, size, text}`, preserves the original image; R1 does not modify. |
| `toc_entry_continues_prev_page` | No | Yes | Continues from the last item on the previous page. |
| `toc_entry_text_layer` | No | Yes | `visible` / `invisible`; `invisible` indicates a scanned image; R1 needs to cover the background on the image (erasing the text layer will not erase the characters on the image). |

Dashed lines (`leader`), headers (`header`), and other elements (`other`) are not included in the item fields: in-place replacement means they are not modified.

## Testing (without using the real model)

- Core: `backend/toc-agent/tests/test_context.py`: Merging uncertain entries, one per line - author line (modify role + link back to previous), double column (change role on left column + split),
page number on the left (not monotonous, also included), merge rules that split incorrectly, font consistency between label column and title, invisible text layers (screenshots included), rule-based blocks that are not recognized;
check each entry for consistency; correct errors based on feedback in the second round; if not corrected after 3 rounds, keep the original draft / entire page unchanged / do not modify; discard entries that are not part of the table of contents, return incorrect JSON, or fail requests;
do not request pages without signals, and do not request pages with the switch turned off. `test_package_boundary.py` uses only the standard library for the core, uses sha256 for prompts, and packages sub-packages.
- Wiring: `test_engine_context.py`: visible/invisible text layers, screenshots are received as PNGs by the executor (long side 1000-1400, original page is not modified), rules only record signals,
the model includes screenshots, replaying the same input without re-invoking the model, re-asking with a different model, cache misses for failed requests, the last translation returned is a signal, request labels.
- Pipeline: `test_toc_context_stage.py` (in translation tests): by default, translation is disabled, no files are written, and no documents are modified; rules do not modify documents; the model moves the author line out of the title and reconstructs the entry
(continuous block numbers, the title retrieved by the translation does not include the author), do not modify the second run; do not ask pages without signals; rule-based blocks are split by the model; keep the original text of entries that are not translated, including page numbers;
do not modify entries with failed requests, and do not write documents for other jobs. `test_toc_pages.py`: role of each word in the draft, provide candidates for rule-based blocks that are not recognized, reconstruct and split according to the unchanged draft.

## Not implemented / Uncertain, User-Defined

1. **Sub-switch defaults to off, using environment variables**: R3 was not turned on before testing; R4 defines the default parameters when entering the job (Rust spec, contract, TS). Decide whether to pre-enable the `rules` file (which only records signals and is inexpensive), waiting for user definition.
2. **Rewrite normalized documents**: Entries modified by the model are written directly to `ocr/normalized/document.v1.json` (both R1 and translation read it). Another option is to only write to `toc-context.v1.json`,
and translation and rendering read separately - modifying rendering requires a decision on the R1 side.
3. **"Continues on previous page" only records, does not merge**: The half-entry that spans pages is now marked with `toc_entry_continues_prev_page`, but each half is translated separately; consider whether to translate the last entry on the previous page and combine it with the current one, to be determined based on R3.
4. **Translation check return signal**: The signal cannot be obtained on the first run (table of contents translation is performed after context recognition); only use the results from the previous run when running or re-running. To use the previous results, move the table of contents translation to the end and re-verify it, to be determined based on R3.
5. **Scanned documents without text layers (C17)** are not processed by the agent: the model cannot modify characters, and if there are no characters, there are no fragments; this is left to the scanning step (detect bounding boxes from the image, which is expensive).
6. **Mismatched main title**: This signal is the most frequent (11 pages on the local machine, List of Figures, Russian diagrams, copyright page titles). If R3 reviews this and cannot find a solution, the threshold should be raised or the signal should be removed.
7. Double columns only recognize the case where "the page number on the left column is in the middle of a line" (the visual line combines both columns); if the inter-column spacing is large, rule-based blocks are read as two separate blocks, and this signal is not triggered.

## User-Defined: Ask every page (2026-11-29)

The user said: "My idea is that we can use a very simple YOLO bounding box plus the model looping itself." They chose the latter option between "ask only when the rules are uncertain" and "let the model look at every page and loop".
The previous section ("ask only when the rules are uncertain") is now void, and has been replaced with:

| | 2026-11-28 | Starting 2026-11-29 |
|---|---|---|
| Which pages are queried? | Pages with signals | The rule asks for the table of contents for each page in the model ( `resolve_page(always_ask=True)`); the rules file still only records signals and doesn't send requests; "off" does nothing. |
| Signal | Determines whether to ask | Still counts as a hint and is included in the materials: `hints` is "The rule thinks there might be a problem here: ... " ( `signals.SIGNAL_HINTS` ); no signal means an empty list. |
| Blocks not recognized by the rule | Passed to the agent with `rules_rejected` | Unchanged: still provided as candidates. |
| Frame | Fragment of the text layer; pages without a text layer are not passed to the agent. | Pages with a visible text layer use fragments from the text layer; scanned documents (without a text layer or with an invisible text layer) use rapidocr to detect text lines on the image as frames (new module `ocr/document_schema/toc_scan_lines.py`, using the same engine as the scanned document formula numbering `formula_number_ocr.load_default_engine`). Characters within the frame are first recognized using the OCR layer, and if that fails, rapidocr is used. The same process is then used to split the items and generate a draft. A screenshot shows each frame and its fragment ID. If rapidocr is not installed (`retainpdf-pipeline[scan-ocr]`), if the model does not match, or if nothing is detected, this section is skipped, and the reason is recorded in the summary as "skipped". |
| Signal for scanned documents | Only lit when the text layer is invisible. | Also lit for documents without a text layer (`invisible_text_layer` hint: "Scanned document: the frame is detected on the image, and the text is recognized by OCR"). |
| Rebuilding frames for scanned documents | Only rebuilt when the text layer is invisible. | For pages where the text layer is not visible, and the model has passed the check, the frame is rebuilt ( `toc_entry_text_layer` is `invisible` or `none`), replacing the original frame with a background color on the image. |
| Loop, tools, checks, 3 rounds, fallback | — | Unchanged. |
| Default | off | Unchanged: `RETAINPDF_TOC_CONTEXT` is off by default; requires user consent for real model testing (R3). |

The prompt level is raised to `toc_context.v2` (which includes hints and the framing of scanned documents, with a SHA256 hash for consistency). The cache key also changes. Rows that are skipped and then included in the frame are also recorded as `toc_split_parent_bbox`, along with the lines that are read and included.

### How many pages will the model ask about in the regression suite (the dummy model simply returns "done" without incurring any cost; scanned documents use the locally installed rapidocr 3.10.0 for actual detection)?

The script `scratchpad r2/regression_model_mode.py` (rapidocr is installed in the scratchpad and does not modify the environment of the repository).

| | Sample pages | Pages queried | Table of contents blocks (one loop per block) | Estimated requests | Number of scanned document frames |
|---|---|---|---|---|---|
| 15 local copies | 71 | **58** | 64 | 64-192 (1-3 times per block) | **11 pages**: 25e53c (5 pages - no text layer), 8e0722 (4 pages), 7826ab (2 pages - text layer is invisible); 5-208 frames per page. |
| 12 online copies | 19 | 19 | 19 | 19-57 | 0 (all have a text layer) |

The 13 pages marked as "not asked" are due to the OCR failing to recognize them as directory blocks (mostly indexes; the 5 pages with ID 21446f also failed to be recognized as directory blocks). The image size is approximately 200 KB, with a maximum of 1.3 MB (the execution limit per page is 4 MB).

## R3 Test Results: Haiku processes 15 pages (2026-11-29, user agreed to "process 15 representative pages").

The model used is `claude-haiku-5-5`, in model mode, running on a copy of the job in the scratchpad (without accessing the `data/` directory, so it doesn't use the development stack). The bounding boxes for the scanned images use rapidocr 3.10.0 installed in the scratchpad.
The script `r3/run_r3.py` displays a three-column image (original text | rule draft + R1 in-place replacement | Haiku modified version + R1). The images are generated using the code from the R1 branch `feat/toc-replace`, and the translation is placeholder Chinese.
During the test, the script bypassed the stage entry point and did not register the connection. The first request to the OpenAI-compatible endpoint resulted in a 400 error (not chargeable). After explicitly passing `protocol="anthropic"` in the script, it worked normally.
The stage entry point is registered in the pipeline (using `register_stage_connections`), and the description for `toc_chat_fn` clarifies this. A test has been added to ensure this functionality.

| Page | Type | Iterations | Model Action | Result | Human Review |
|---|---|---|---|---|---|
| 16ddda-p1 | Normal, two-line header | 1 | done | model, no change | Correct |
| 3bfb0b-p7 | Normal, multi-level | 1 | done | model, no change | Correct (checked against draft R0) |
| d41f5f-p10 | Dotted line | 1 | done | model, no change | Correct (same as above) |
| bb6190-p2 | Dotted line, S2 page number | 1 | done | model, no change | Correct (same as above) |
| 80c3ad-p11 | Page number close to header, Annexure label | 1 | done | model, no change | Correct |
| 14e352-p7 | CHAPTER label on a single line | 1 | done | model, no change | Correct |
| 7826ab-p2 | Russian multi-line long title | 1 | done | model, no change | Did not review closely |
| 4bdc13-p5 | Entry is a command name | 1 | 49 entries kept | Rebuild, no translation | Correct |
| d4f8c4-p7 | Part separator | 1 | done | model, no change | Roughly correct; Roman numerals I/II/III for Part should be labeled, both the rule and the model treated them as headers |
| 8e0722-p17 | Collection of papers + text layer not visible | 2 | Split author, merge -> rejected -> give_up | rules_fallback | Incorrect: OCR recognized page numbers as "XVli" and "4]", the "page number looks like a page number" and "page number is not less than the draft" are stuck |
| 8e0722-p18 | Collection of papers + text layer not visible | 2 | Author line moved out, column name made into a separate entry | Rebuild | Correct; but the characters written are slightly smaller than the original |
| 25e53c-p4 | Scan, no text layer | 1 | done | Rebuild | Draft is correct (rapidocr's box split into 25 entries); R1 did not change the text for pages without a text layer (passed to R1) |
| 80c3ad-p716 | Index page recognized as a table of contents, double column | 3 | Tried to fix, give_up | unchanged | Did not recognize it as an index, so the result is harmless |
| 80c3ad-p720 | Index page recognized as a table of contents | 1 | not_toc | No change | Correct |
| W-jpwp-p1 | Japanese double column | 2 | Split, changed characters | Rebuild | Incorrect: Japanese "・" dot line not recognized, two columns squeezed into one line, "・・・・2" in the left column was treated as a header |

Cost: 21 requests, input 250,825 tokens, output 36,858 tokens. Estimated at **$0.044** based on Anthropic pricing (Claude Haiku 5.5, $0.10 per million tokens for input, $0.50 for output, taken from the price list cached in the claude-api skill, 2026-11-03). Single input of 5k-38k tokens (including screenshots), the most expensive was the index page p716, with 77k tokens across 3 iterations.

### Issues and Handling (Fixed within the same branch, not using the true model, using recorded responses for playback)

| # | Issue | Resolution |
|---|---|---|
| 1 | The script didn't register the connection, leading to an attempt to use an OpenAI-compatible endpoint. | This is not a live issue (related to the registration protocol at the entry point). The `toc_chat_fn` documentation should be clarified, and testing should be added: after registering Anthropic, the output should be directed to `/v1/messages`. |
| 2 | OCR recognition is failing on certain pages, and the error message "number of pages does not match the draft" is appearing. | Investigation: Pages without visible text layers or pages with no text layers are causing issues. The page number field (right 40% of the region, one column in a two-column layout) or the recognized page number should be right-aligned. Page numbers consisting of 6 characters or less, without spaces, should be considered valid. The same applies to chapter numbers. On page 17, the recorded response in the first round passed the check when replayed in the new code. |
| 3 | The estimated font size in the scanning process is 30% smaller than the actual size. | The detection box is being overestimated. In 514 lines of text-layered books, the ratio of font size to detection box height is 0.79 (ranging from 0.73 to 0.86 for each book). The baseline is 0.26 times the height of the box. For the title on line 31 of 8e0722-p18, the median font size in the old system was 7.13pt, while in the new system, it was 10.73pt. The OCR layer provides 9.73pt (0.73 times the old size, 1.10 times the new size). |
| 4 | R1 is not skipping pages without text layers. | Assigned to R1. |
| 5 | Japanese punctuation (periods and lines) are being squeezed into a single visual line. | R0: "・" and "･" are considered periods and lines. A single "…" or "‥" or "⋯" is also considered. If there are characters separated from a "period/line + page number" by more than 8pt, or if three or more lines fall within the same area (block width 30%-70%), it is considered a column break. The text is read in two columns, first left then right (the draft records this as `column_cut`). jpwp-p1 now reads the text first from the left column then the right column, and the page numbers are extracted. The title no longer includes "・・・・2" (although there are still a few isolated "・" characters at the end of some lines). In this batch of 15 books, not a single page has been recognized as having column breaks (single-column pages are not affected). |
| 6 | Entries on double-column pages are appearing in the wrong order, causing the check to fail. | A new tool `move(entry, after)` has been implemented (where `after` can be `start`). The order of entries now corresponds to the reading order, and the system no longer automatically reorders them based on position (new entries are placed immediately after the original entry). The check "number of pages does not match the draft" has been changed to reflect the order provided by the model, with each column in a double-column page being counted separately. |
| 7 | The index page model is being modified and not being flagged as "not_toc". | The prompt is being updated to include features of index pages (e.g., alphabetically ordered entries, commas after entries, multiple page numbers per line, and the common two-column layout). This should directly result in the page being flagged as "not_toc". The prompt used is `toc_context.v3`, and its SHA256 hash is fixed. |
| — | Part Roman numerals are not being labeled. | This is noted, but not being changed (the rule R0 only recognizes labels containing the word "Part"). |

> English translation of [docs/ops/planning/toc-agent/20261129-用户定：符号表原位替换和术语.md](../../../../../../docs/ops/planning/toc-agent/20261129-用户定：符号表原位替换和术语.md). The Chinese original is authoritative.

# User Requirements: In-Place Symbol Replacement and Terminology

> Date: 2026-11-29
> Branch: `feat/nomenclature-replace` (based on local main, includes #249–#254). Previous: [User Requirement: Default In-Place Replacement for Table of Contents](20261129-User%20Setting%20-%20Default%20Directory%20Replacement%20(In-Place).md).

## 1. User's Words and Agreed-Upon Tasks

The user provided a screenshot of an AIAA paper's nomenclature section (each line is "Symbol (A, C_D, ρ₀, L/D) | = | Description, Unit (vehicle reference area, m²)"),
and asked how to proceed. After reviewing the proposed solution, they said, "**Follow your suggestions and start working on it.**" The agreed-upon tasks are:

1. **In-Place Replacement, Similar to the Table of Contents:** The symbol column, the middle character ("=", or "-", or ":", just spacing), and the units at the end of the line (e.g., m², kg/m³, deg, N, m/s, s...)
should remain unchanged in the original image; only the descriptive text should be erased, and Chinese (regular font, black, consistent with the table of contents) should be written in the original position and baseline. Descriptions that wrap to the next line should follow the original line breaks.
2. **Descriptions Must Be Translated.**
3. **Automatically Add to Glossary:** "Description → Translated Term" should be added as a term for this book. The same translated term should be used for the same word in the main text (e.g., drag coefficient → 阻力系数).

## 2. Implementation

### 2.1 Recognition (Normalization, `ocr/document_schema/symbol_pages.py`)

- Title: The entire section consists of elements like Nomenclature, Notation, List of Symbols, Abbreviations, Acronyms, and Symbol Definitions (with optional section numbers preceding the title).
The main text/tables/lists following the title (or preceding the References section/metadata block) are potential candidates (OCR often misinterprets symbol tables as tables, breaking them into multiple segments and overlapping them).
Group names like "Greek" and "Subscripts" that are misidentified as subheadings by OCR are also considered. If a symbol table is recognized on one page, the system attempts to recognize it at the beginning of the next page (before the first title), up to a maximum of 6 pages, even if there is no title on that page.
- One line: Symbol (short: no more than 24 characters, 45% of block width) + separator (=, ≡, —, –, −, :, spaces on either side of -) or a space of 0.8 characters or more + description;
When the title is "Abbreviations" or "Acronyms," it recognizes acronyms separated by only one space, such as "AFM atomic force microscope" (the symbol should resemble an abbreviation: two or more uppercase letters or numbers).
The system only recognizes a line if more than 70% of the entries in a column have their symbol starting points aligned (±4pt), and either the separators are aligned in the same column (separator style) or the descriptions start in the same column (spaced style).
- Line breaks: The starting point of the next line is aligned with the starting point of the previous description, the line spacing is no more than 1.9 lines, and it continues from the previous line. Group names (Greek, Subscript(s), Superscripts, Acronyms, etc.) are treated as a single line (`kind = group`).
Isolated characters or groups of up to 3 characters that are not part of the symbol or description (e.g., "123" in a publisher's logo) are ignored and not moved.
- Two columns (one on the left, one on the right): If there are three or more lines with a space of more than 2 character widths within the range of 35%–65% of the block width, and no characters cross over, the system splits the content into two columns and processes each column separately;
The description in the left column is limited to the column line.
- Units: Descriptions are segmented by commas and semicolons outside the parentheses. The last segment that can be recognized as a unit (m, kg/m3, m/s, in-lb, deg, degrees, knots, lb, Pa, %, nondimensional, etc., including those with superscripts/subscripts, and also including bracketed units like "(lb)" and "[m]") is kept in its original form. The last few segments that are formulas (containing superscripts/subscripts, operators, single-letter multiplication/division, **and no words longer than three letters**) are also kept in their original form.
For example, "Dynamic pressure, 1/2ρV², Pa" is changed to "Dynamic pressure," while "m/C_D A, ballistic coefficient" is changed to "ballistic coefficient."
The commas that separate these segments are kept in their original form. If a formula is embedded within a description (e.g., "Kronecker delta (δ = 1 for i = j)"), the entire line is kept as the original ( `symbol_entry_keep_original`, not translated).
- If it cannot be distinguished, it is not processed: If a section contains lines that cannot be recognized, the entire section is left untouched. Any entry that spans into an untouched section is also not processed. If a page contains fewer than 3 recognized symbol entries, the entire page is left untouched. Scanned documents (without a text layer) are not split.
- artifact: For each entry, a block is created with `structure_role = symbol_entry` (`layout_role = list_item`, the text is the description), and metadata is recorded as `symbol_entry_kind / mode / symbol / symbol_bbox /
separator / separator_bbox / description / description_lines (each line only frames the characters in the description: bbox, baseline, size, text) / unit / unit_bboxes / formula /
formula_bboxes / right_limit / keep_original / source_text / heading`, `symbol_split_parent_block_id(s)`, and `symbol_split_parent_bbox`;
Symbol entries are also recorded with `fixed_translation_term_source = description` (for terminology). Symbol tables that are marked as tables by OCR (not translated according to policy) have their entries changed to be translated.
The document records the number of split entries in `derived.symbol_entries_split`. Block numbers are renumbered for the entire page (similar to splitting entries in a table of contents).

### 2.2 Translation and Terminology

- **Translation follows `translation.toc`** (no new creation): When the `agent` (default) mode is used, the same `fixed_translations_fn` is used for both the table of contents and the symbol table.
(toc-agent's `symbol_fixed_translations` / core `translate_symbols`, prompt `symbol_translate.v1`). Reason: Both the table of contents and the symbol table are "lists," and the same approach of "one book at a time, checking each item, and providing a fixed translation" is applied. It defaults to being enabled without requiring Rust job parameters or contracts. When `translate` is used, the user intends to perform a regular translation, and the symbol table entries are translated in the same way, block by block.
Errors in the table of contents and symbol table do not affect each other. A cache `translated/symbol-agent.v1.json` is used (separate from the table of contents). The request tag is `toc-translate-symbols`, and the usage is tracked under `toc_translation`.
- **Timing:** The fixed translation function runs in a separate thread at the beginning of the translation process (along with domain identification and pre-translation preparation), and the engine waits for it before starting the translation. After receiving the fixed translation, the translation engine uses the "original text → translation" entries from the `workflow/fixed_translations.book_terms` as terminology for that book, **before the main body of the text is translated.**
- **How to inject:** The regular engine injects terminology into the translation context via `term_base_entries` (the same entries used for pre-translation terminology scanning, and only used for matching injections; these are suggestions and not hard replacements or for review). The agent engine follows the glossary. Priority level: preferred, case-insensitive matching. Group names, entries that preserve the original text, entries where the translation does not contain Chinese characters, and entries where the original text is more than 8 words or less than 3 letters are not considered terminology. For the same original text, only the first translation is used.
- **Conflicts:** If an original text (case-insensitive) exists in the user's glossary, it takes precedence over the system's. The agent engine also receives the user's glossary and translates and checks it, but if it fails, it is rejected and needs to be resubmitted.
- Both terminology and fixed translations are model outputs and **do not participate in subsequent fingerprinting** (`TranslationExecutionPlan.glossary_entries` still only contains the user's glossary, and `book_terms` is kept separate).

### 2.3 Rendering (`render/output/toc_replace`, promoted to "list item")

- No copying of the renderer: `plan.py` adds a `_entry_fields` layer, reads directory entries using `toc_entry_*`, and reads symbol table entries using `symbol_entry_*`. The "title" is replaced with a description, and symbols, separators, units, and formulas are protected like chapter numbers and page numbers. Any remaining characters to the right are written in this column (`symbol_entry_right_limit`). Erasing, writing, the original text line breaks, shrinking to 0.8, scans, checks R1-R9, and the reader layout fill-in are all part of the same process. Symbols, equal signs, units, and periods from the translation are removed (`text.description_translation`). The `toc_replace.roles` diagnostic counts the number of states for each `toc_entry` / `symbol_entry` separately (only adds, does not modify).
- **Fixed a previously existing issue:** When planning, the system searched for blocks in the document based on the translation entry number (using metadata like `toc_entry_title_lines`), but the translation entry number is a three-digit block number (`p001-b001`, json_extractor), while the document block number is four digits (`p001-b0001`). **None of them matched in real jobs** (the tests for in-place replacement of the table of contents and the R1 regression were all created manually with fabricated entry numbers, and this was not detected). Now, it also searches based on the block's position on the page (roles must be the same). This will make the in-place replacement of the table of contents truly effective in real jobs, and after the merge, it is recommended that users view a book with a table of contents.
- `toc_mode = reflow`: No in-place replacement is performed. Symbol table entries are passed to the engine as ordinary blocks, and each is placed in its own section (symbols and units are not in the section and are erased character by character, leaving only the necessary characters). The suggested "entire block" option has not been implemented: breaking entries is done during normalization, and the rendering parameters are unknown. To process the entire block, the entries must be reassembled during rendering, and a separate document layout must be created for the engine, which is costly and offers little benefit.
- Table of contents behavior remains unchanged: All 29 tests for in-place replacement of the table of contents still pass.

### 2.4 Context Recognition (Not Implemented)

The symbol table has not yet been integrated with the toc-agent's context recognition model (new roles: symbol / separator / description / unit). The rules are unreliable (ASME style with no separators and misalignment, OCR missing lines) and are currently not processed as entire blocks. This functionality was initially disabled and will be implemented in a later stage.

## 3. Samples

The local library (read-only) contains two books: 3bfb0b (Jensen's "Introduction to Computational Chemistry" Appendix A Notation, 3 pages, OCR marked as a table), and d36704 (Langmuir's ABBREVIATIONS, ACS style, only one space). There are 11 NASA NTRS public papers (AIAA / ASME / Springer / AHS styles: = separator, single space, two columns, units, Greek/Subscript group names, cross-page continuation, formulas embedded in the description, Springer with line breaks for formulas), which are not OCR'd and are created as "text" blocks for the titles and symbol tables (one title block, one entire text block). Samples, scripts, and copies are located in `nomenclature/` on the scratchpad.

## 4. Regression (Copies, Fake Chinese, No Model)

Each sample has two versions: "Now" (no breaking, main behavior: entire block passed to the engine for reformatting) and "In-Place Replacement" (broken into `symbol_entry` entries). The translation is always fake Chinese, and each is run once with `render-only` (rpr_fit, `toc_mode = replace`). The three-column diagram (Original | Now | In-Place Replacement) is located in `nomenclature/out/png/` on the scratchpad.

| Sample | Entry | Group | With Unit | Multi-line | Preserve Formula | Original Size | Abbreviated Size | Not Fitting | R1 Erased | R2 Other Characters Missing | R3 Overlapping | Original Characters Preserved for Symbols/Separators/Units |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3bfb0b (3 pages, table) | 114 | 0 | 0 | 6 | 6 | 108 | 0 | 0 | 0 | 0 | 0 | 255/255 |
| d36704 (Abbreviated) | 11 | 0 | 0 | 0 | 0 | 11 | 0 | 0 | 0 | 0 | 0 | 29/29 |
| 20050207442 (2 pages) | 37 | 0 | 0 | 0 | 0 | 37 | 0 | 0 | 0 | 0 | 0 | 54/54 |
| 20120001471 (=, 2 pages) | 33 | 0 | 0 | 0 | 1 | 32 | 0 | 0 | 0 | 0 | 0 | 91/91 |
| 20120011936 (Unit) | 21 | 1 | 12 | 0 | 0 | 21 | 0 | 0 | 0 | 0 | 0 | 118/118 |
| 20120015363 (= Abbreviated) | 13 | 0 | 0 | 0 | 0 | 13 | 0 | 0 | 0 | 0 | 0 | 57/57 |
| 20140000347 (Unit) | 17 | 0 | 4 | 0 | 0 | 17 | 0 | 0 | 0 | 0 | 0 | 68/68 |
| 20140010038 (ASME) | 29 | 0 | 0 | 0 | 2 | 27 | 0 | 0 | 0 | 0 | 0 | 56/56 |
| 20150021959 (=) | 6 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 | 0 | 0 | 18/18 |
| 20160008996 (Springer) | 20 | 0 | 1 | 7 | 8 | 12 | 0 | 0 | 0 | 0 | 0 | 37/37 |
| 20160010016 (= Group) | 49 | 2 | 0 | 0 | 0 | 49 | 0 | 0 | 0 | 0 | 0 | 166/166 |
| 20170000940 (Two Columns) | 28 | 2 | 0 | 3 | 0 | 28 | 0 | 0 | 0 | 0 | 0 | 29/29 |
| 20180008646 (Unit, Line Break) | 7 | 0 | 2 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | 0 | 26/26 |

- 13 samples, 385 entries: 368 entries with original size, 0 entries with abbreviated size, 0 entries that don't fit, 17 entries where formula preservation is noted; R1-R3 are all 0; 1004 original characters are preserved for symbols, separators, and units, without any missing.
No pages were rejected for re-layout.
- For the "Now" column: The entire translation is re-formatted into a single paragraph, with symbols and explanations grouped together, and the units follow the pseudo-Chinese characters; The table in 3bfb0b is left unchanged (in its original English format).
- Observations: Commas before units are kept in their original positions, and when the Chinese explanation is shorter than the English, a gap is left in the middle (e.g., "攻角, degrees"). This is done according to the user's instruction to "keep the units in their original position and leave a gap regardless." This practice is consistent with leaving a blank line after directory titles.

## 5. Remaining Tasks

- The context-aware model does not connect to the symbol table (2.4).
- There is a space before the unit (last item in section 4).
- `toc_mode = reflow` does not perform "whole-block reflowing" (2.3).
- If the item numbers in section 2.3 are incorrect, the in-place replacement of the actual job table will only take effect the first time. After merge, check a book with a table of contents.

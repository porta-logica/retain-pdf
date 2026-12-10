> English translation of [docs/ops/planning/toc-agent/20261129-用户定：符号表原位替换和术语.md](../../../../../../docs/ops/planning/toc-agent/20261129-用户定：符号表原位替换和术语.md). The Chinese original is authoritative.

# User Requirements: In-Place Replacement of Symbols and Terminology

> Date: 2026-11-29
> Branch: `feat/nomenclature-replace` (based on local main, includes #249–#254). Previous version: [User Requirements: In-Place Replacement of Table of Contents](20261129-User%20Preference%20-%20Default%20In-Place%20Replacement%20for%20Directory%20Entries.md).

## 1. User's Direct Words and Requirements

The user provided a screenshot of the AIAA paper's Nomenclature section (each line is in the format "Symbol (A, C_D, ρ₀, L/D) | = | Description, Unit (vehicle reference area, m²)").
They asked how to proceed, and after reviewing the proposed solution, they said, "**Follow your suggestions and start working on it.**" The requirements are:

1. **In-Place Replacement, Similar to the Table of Contents:** The symbol column, the " =" (or "—", ":", just spacing), and the units at the end of the line (e.g., m², kg/m³, deg, N, m/s, s...) should remain unchanged in the original image. Only the descriptive text should be erased, and Chinese translations should be written in the original position and baseline (regular font, black, consistent with the table of contents). Descriptions that wrap to multiple lines should follow the original line breaks.
2. **Descriptions Must Be Translated.**
3. **Automatically Added to the glossary:** The "Description → Translation" should be added as a term for this book, and the same translation should be used for the same word in the main text (e.g., "drag coefficient → 阻力系数").

## 2. Implementation

### 2.1 Recognition (Normalization, `ocr/document_schema/symbol_pages.py`)

- Title: The entire section consists of elements such as Nomenclature, Notation, List of Symbols, Abbreviations, Acronyms, and Symbol Definitions (with optional section numbers at the beginning).
The main text, tables, or lists that follow the title (or precede the References section or metadata block) are potential candidates (OCR often misinterprets symbol tables as tables, breaking them into multiple pieces and causing overlaps).
Group names like "Greek" and "Subscripts" that are identified as subheadings by OCR are also considered. If a symbol table is recognized on one page, the system will attempt to recognize it again at the beginning of the next page (up to 6 pages, without a title).
- A single line consists of: a symbol (short: no more than 24 characters, occupying 45% of the block width) + a separator (=, ≡, —, –, −, :, or a space of 0.8 characters or more) + a description;
When the title is "Abbreviations" or "Acronyms," it will recognize abbreviations like "AFM atomic force microscope" (where the symbol should resemble an abbreviation: two or more uppercase letters or numbers), with only one space separating them.
The system will only recognize a line if 70% or more of the entries in a column have their symbols aligned vertically (±4pt), and either the separators are aligned in the same column (separator-aligned) or the descriptions are aligned in the same column (space-aligned).
- Line breaks: The starting point of the next line is aligned with the starting point of the previous description, the line spacing is no more than 1.9 lines, and it is appended to the previous line. Group names (Greek, Subscript(s), Superscripts, Acronyms, etc.) are treated as a separate line (`kind = group`).
Any isolated character or sequence of characters (up to 3 characters) that are not part of the symbol or description (e.g., "123" from a publisher's logo) will be ignored and not processed.
- Two columns (one on the left and one on the right): If there are three or more lines within a block, and there is a gap of more than 2 character widths within the range of 35%–65% of the block width, without any characters crossing over, the block will be split into two columns, each to be processed separately;
The description in the left column should not extend beyond the vertical line of the column.
- Units: The description is segmented by commas and semicolons outside the parentheses. The last segment, which can be identified as a unit (e.g., m, kg/m3, m/s, in-lb, deg, degrees, knots, lb, Pa, %, nondimensional, etc., including those with superscripts and subscripts), is kept as is. The last few segments that are formulas (containing superscripts, operators, and single-letter multiplication/division) are also kept as is (e.g., "Dynamic pressure, 1/2ρV², Pa" will only be translated as "Dynamic pressure"); the same applies to formulas at the beginning of a line (e.g., "m/C_D A, ballistic coefficient" will only be translated as "ballistic coefficient").
The commas that separate the description segments are kept in the original image. If a formula is embedded within the description (e.g., "Kronecker delta (δ = 1 for i = j)"), the entire line is preserved as the original text (`symbol_entry_keep_original`, which is not translated).
- If it cannot be distinguished, it will not be processed: If a block contains lines that cannot be recognized, the entire block will be left untouched; any entry that falls within an unrecognized block will also be ignored; if a page contains less than 3 recognized symbol entries, the entire page will be left untouched; scanned images (without a text layer) will not be split.
- artifact: For each entry, a block is created with `structure_role = symbol_entry` (`layout_role = list_item`, the text is the description), and metadata is recorded as `symbol_entry_kind / mode / symbol / symbol_bbox / separator / separator_bbox / description / description_lines` (each line only frames the characters in the description: bbox, baseline, size, text) `/ unit / unit_bboxes / formula / formula_bboxes / right_limit / keep_original / source_text / heading`, `symbol_split_parent_block_id(s)`, `symbol_split_parent_bbox`;
Symbol entries are additionally recorded as `fixed_translation_term_source = description` (for use as terminology). Symbol tables that are marked as tables by OCR (which is not translated) will have their entries converted to be translated.
The document records the number of entries in `derived.symbol_entries_split`. Block numbers are renumbered for the entire page (similar to splitting entries in a table of contents).

### 2.2 Translation and Terminology

- **Translations follow `translation.toc`** (not a new process): When the `agent` is active (default), the same `fixed_translations_fn` is used for both the table of contents and the symbol table (using `symbol_fixed_translations` / core `translate_symbols`, with the prompt `symbol_translate.v1`). The reason: Both the table of contents and the symbol table are "lists," and the same approach of "one book at a time, checking each item, and providing a fixed translation" is applied. By default, this is enabled without requiring additional Rust job parameters or contracts. When `translate` is called, the user intends to perform a regular translation, and the symbol table entries are translated in the same way, piece by piece. Errors in the table of contents and symbol table are independent of each other. The `translated/symbol-agent.v1.json` file is cached separately from the table of contents. The request tag is `toc-translate-symbols`, and the usage is tracked under `toc_translation`.
- **Timing:** The fixed translation function runs in a separate thread at the beginning of the translation process (along with domain identification and pre-translation preparation), and the engine waits for it to complete before starting the translation base (`workflow/fixed_translations.book_terms`). This function retrieves "original text → translated name" entries from the book and uses them as terminology for that book, **before the main text translation begins**.
- **How to inject:** The standard engine injects `term_base_entries` into the translation context (similar to the pre-translation terminology scan entries, but only for matching injections; these are suggestions and not hard replacements or for review). The agent engine follows the glossary list. The matching level is "preferred," and it is case-insensitive. The groups include the original term, entries that preserve the original text, translated names that do not contain Chinese characters, and terms where the original text is more than 8 words or less than 3 characters. For the same original text, only the first translated name is used.
- **Conflicts:** If an original text (case-insensitive) exists in the user's glossary list, it takes precedence over the user's entry. The agent engine also receives the user's glossary list and uses it for translation. If the translation or review fails, it is returned for re-submission.
- Both terminology and fixed translations are model outputs and **do not undergo subsequent fingerprinting** (`TranslationExecutionPlan.glossary_entries` still only includes the user's glossary list, and `book_terms` is kept separate).

### 2.3 Rendering (`render/output/toc_replace`, promoted to "list item")

- No <rendering>rendering</rendering>: `plan.py` adds a `_entry_fields` layer, reads directory entries using `toc_entry_*`, and reads symbol table entries using `symbol_entry_*`. "Title" is replaced with "description." Symbols, separators, units, and formulas at the beginning and end are protected like chapter numbers and page numbers. Any remaining characters on the right side are written to the rightmost column (`symbol_entry_right_limit`). Erasing, writing, line breaking of the <original>original</original> text, scaling to 0.8, scanned images, checks R1-R9, and layout filling for <reader>reader</reader> pages all use the same system. Symbols, equal signs, units, and periods from the <translation>translation</translation> are removed (`text.description_translation`). The `toc_replace.roles` diagnostic now counts the number of states separately for `toc_entry` and `symbol_entry` (only adding, not modifying).
- **Fixed a pre-existing issue:** When planning, the system searches for blocks in the document based on the <translation>translation</translation> entry number (using metadata like `toc_entry_title_lines`), but the <translation>translation</translation> entry number is a three-digit block number (`p001-b001`, from the translation package `json_extractor`), while the document block number is four digits (`p001-b0001`). **In a real <job>job</job>, none of these match** (the tests for in-place replacement of the table of contents and the R1 regression were all created with manually entered entry numbers and didn't reveal this). Now, it also searches based on the position of the block on the page (roles must be the same). This will allow the in-place replacement of the table of contents to actually work in a real <job>job</job>, and after <merge>merging</merge>, it is recommended that the user view a book with a table of contents.
- `toc_mode = reflow`: No in-place replacement is performed. Symbol table entries are passed to the engine as regular blocks and are placed in their own boxes (symbols and units are not in the boxes; the engine erases characters and leaves the units). The suggested "whole block" feature was not implemented: breaking entries is part of normalization and the <rendering>rendering</rendering> parameters are unknown. To implement the whole block feature, the entries would need to be reassembled during <rendering>rendering</rendering>, and a separate document would need to be created for the layout, which is costly and offers little benefit.
- The behavior of the table of contents remains unchanged: all 29 tests for in-place replacement of the table of contents still pass.

### 2.4 Context Recognition (Not Implemented)

The symbol table has not yet been integrated with the toc-agent's context recognition model (new roles: symbol / separator / description / unit). <rule>Rules</rule> are not being applied correctly (e.g., ASME style with missing separators and misalignment, OCR line breaks). The "whole block" feature is currently disabled and will be implemented in a later stage.

## 3. Samples

The local <library>library</library> (read-only) contains two books: 3bfb0b (Jensen's "Introduction to Computational Chemistry" Appendix A Notation, 3 pages, OCR marked as a table), and d36704 (Langmuir paper's ABBREVIATIONS, ACS style, single space separator). There are 11 NASA NTRS public papers (AIAA / ASME / Springer / AHS styles: separators, single spaces, two columns, units, Greek/subscript groups, cross-page continuation, formulas embedded in the description, Springer with line breaks for formulas). These do not have OCR, and "blocks" are created based on the text layer (title block, entire symbol table text). Samples, scripts, and duplicates are located in the `nomenclature/` directory on the scratchpad.

## 4. Regression (Duplicates, Fake Chinese, No Model Loading)

Each sample has two versions: "Now" (no breaking, the default behavior of main: the entire block is passed to the engine for re-layout), and "In-Place Replacement" (broken into `symbol_entry` entries). The <translation>translation</translation> is always fake Chinese, and each version is run once with `render-only` (rpr_fit, `toc_mode = replace`). Three-column images (Original Text | Now | In-Place Replacement) are located in the `nomenclature/out/png/` directory on the scratchpad.

| Sample | Entry | Group | Unit | Multiline | Keep Original Formula | Original Font Size | Abbreviated Font Size | Not Fitting | R1 Erasure | R2 Missing Characters | R3 Overlapping | Original Characters for Symbols/Separators/Units Preserved |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3bfb0b (3 pages, table) | 114 | 0 | 0 | 6 | 6 | 108 | 0 | 0 | 0 | 0 | 0 | 255/255 |
| d36704 (Abbreviation) | 11 | 0 | 0 | 0 | 0 | 11 | 0 | 0 | 0 | 0 | 0 | 29/29 |
| 20050207442 (2 pages) | 37 | 0 | 0 | 0 | 0 | 37 | 0 | 0 | 0 | 0 | 0 | 54/54 |
| 20120001471 (=, 2 pages) | 33 | 0 | 0 | 0 | 1 | 32 | 0 | 0 | 0 | 0 | 0 | 91/91 |
| 20120011936 (Unit) | 21 | 1 | 12 | 0 | 0 | 21 | 0 | 0 | 0 | 0 | 0 | 118/118 |
| 20120015363 (= Abbreviation) | 13 | 0 | 0 | 0 | 0 | 13 | 0 | 0 | 0 | 0 | 0 | 57/57 |
| 20140000347 (Unit) | 17 | 0 | 4 | 0 | 0 | 17 | 0 | 0 | 0 | 0 | 0 | 68/68 |
| 20140010038 (ASME) | 29 | 0 | 0 | 0 | 2 | 27 | 0 | 0 | 0 | 0 | 0 | 56/56 |
| 20150021959 (=) | 6 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 | 0 | 0 | 18/18 |
| 20160008996 (Springer) | 20 | 0 | 1 | 7 | 8 | 12 | 0 | 0 | 0 | 0 | 0 | 37/37 |
| 20160010016 (= Group) | 49 | 2 | 0 | 0 | 0 | 49 | 0 | 0 | 0 | 0 | 0 | 166/166 |
| 20170000940 (Two Columns) | 28 | 2 | 0 | 3 | 0 | 28 | 0 | 0 | 0 | 0 | 0 | 29/29 |
| 20180008646 (Unit, Line Break) | 7 | 0 | 2 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | 0 | 26/26 |

- 13 samples, 385 entries: 368 entries with original font size, 0 with abbreviated font size, 0 not fitting, 17 indicating that the original formula should be kept; R1-R3 are all 0; 1004 original characters for symbols, separators, and units are preserved;
No pages were returned for reformatting.
- In the "Now" column: The entire translation was reformatted into one paragraph, with symbols and explanations crammed together, and the units followed the pseudo-Chinese characters; The table in 3bfb0b was not translated (kept in the original English).
- Observed: The comma before the unit is kept in its original position, and when the Chinese explanation is shorter than the English, there is a gap in the middle (e.g., "攻角, degrees")—following the user's instruction to "keep the units in their original position without moving them." This is the same practice as with the space after the directory title, and no changes were made.

## 5. Remaining Tasks

- The context-aware model is not connected to the symbol table (2.4).
- There is a space before the unit (last item in section 4).
- `toc_mode = reflow` does not perform "complete reformatting" (2.3).
- If the item numbers in section 2.3 are not aligned correctly, the in-place replacement of the table of contents for the actual job will only take effect the first time. After the merge, check a book with a table of contents.

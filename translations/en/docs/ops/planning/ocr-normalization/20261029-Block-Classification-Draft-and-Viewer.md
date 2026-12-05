> English translation of [docs/ops/planning/ocr-normalization/20261029-块分类草案和查看器.md](../../../../../../docs/ops/planning/ocr-normalization/20261029-块分类草案和查看器.md). The Chinese original is authoritative.

# Block Classification Draft and Viewer (2026-10-29)

## Motivation

During discussions on normalizing block classifications, a user suggested: "**First, we design our own classification system, and then display it on a visualization page**."

The current classification in `document.v1` has evolved from various vendor's tags. What a block "is" is described in multiple fields: `block_class`, `layout_role`, `semantic_role`, `structure_role`, `sub_type`, `tags`, etc. The same concept appears in multiple places, and the sub-roles do not cross-check with each other (3 out of 9 snapshots have contradictory blocks), and the decision of "whether to translate" is made independently by four adapters (OCR engines do not translate captions, while MinerU and Paddle do).

This step only involves creating "our own classification system" and a tool to view it, without modifying `document.v1` or the normalization process.

## Draft (`backend/pipeline/devtools/ocr_viewer/taxonomy.py`)

- **One category per block**, with 29 categories divided into 9 main categories: Header (headers, footers, page numbers), Introduction (document title, author, institution, publication information, abstract, keywords),
  Heading (section headings with levels), Body (paragraphs, list items, table of contents entries), Figure (figures, figure captions, tables, table titles, figure and table notes, code blocks, algorithm blocks, code captions, stamps),
  Formula (inline formulas, formula numbering), Notes (footnotes, marginal notes), Conclusion (acknowledgments, reference list entries), Unknown.
- **Attributes**: Level of section headings and table of contents entries (1-6, leave blank if not recognized); Number and page number of table of contents entries; Type of figures (photograph, data graph, diagram); Text block writing direction (horizontal, vertical).
- **Relationships are recorded only once**, on the block that initiates the relationship: A caption belongs to (can point to multiple sub-figures, code captions also used for algorithm blocks), a note belongs to, a number belongs to, a table of contents entry points to (table of contents entry → section heading in the body),
  Continuation (the second half of a column or page points to the first half).
- **Table of Contents (user suggestion):** Each entry is a block with a level, number, and page number; The words "Table of Contents" themselves are section headings. Paddle's `content` is an entire table of contents, which needs to be split into entries.
- **Inline fragments are not blocks**: Inline formulas, footnote markers, citation markers, phonetic transcriptions.
- Each category specifies the carrier (text, image, table, formula, code) and the default translation setting.

### v0 → v1: Completing with PaddleOCR and MinerU tags

A user pointed out that PaddleOCR has algorithm blocks. After reviewing the layout analysis model PP-DocLayoutV2 (25 categories, output sorted by reading order) from PaddleOCR and the MinerU tag table, the following missing categories in v0 were added:

| Vendor Tag | Current Normalization | Draft v1 |
|---|---|---|
| `algorithm` (two vendors), `algorithm_caption` (MinerU) | Integrated into code (`legacy_compat.py`) | New **Algorithm Block** (translation setting to be determined: natural language in pseudocode); Captions use code captions |
| `chart` (two vendors) | Figure | Figure, `figure_type = chart` |
| `seal` (Paddle) | Figure | New **Stamp** |
| `aside_text` (two vendors) | Paragraph | New **Marginal Note** |
| `header_image`, `footer_image` (two vendors) | Header, Footer | Header, Footer, carrier is image |
| `vertical_text` (two vendors) | Paragraph | Paragraph, `writing_mode = vertical` |
| `vision_footnote` (Paddle), `image/table/chart/code_footnote` (MinerU) | Mixed handling | Expand table notes to **Figure and Table Note** |
| `phonetic` (MinerU) | Paragraph | Inline **Phonetic Transcription** |
| `reference` (Paddle, entire reference list section) | Region | Not a block, individual entries within are reference list entries |

Reference: PaddleOCR documentation https://www.paddleocr.ai/latest/en/version3.x/module_usage/layout_analysis.html

## To Be Determined

- Whether to translate document titles (MinerU and Paddle translate, command-line OCR does not).
- Whether to translate keywords; if so, translate each word.
- Whether to translate natural language within algorithm blocks (keywords, variable names, and symbols are not translated).
- How to implement this classification system in `document.v1`: Add new fields, or modify the existing role fields to derive the classification from them (see the two proposals in the block classification diagram). The data storage method to be determined during implementation will be discussed in the "Review" section below.

## Review: Five Sonnet discussions in two rounds (user request)

The first round involves parallel discussions from four perspectives: coverage of document types (books, textbooks, exams, official documents, etc.), downstream users (translation, rendering, readers, code in libraries), OCR vendor mapping (Docling, Azure, Google, Textract, Marker/Surya, GLM-OCR), and data model structure. The second round will consolidate redundant items, verify code basis, and prioritize.

### User Decisions

1. **No zones**. The original draft had "introduction zone, body zone, conclusion zone." The user: The structure of a book is not always like that, and zones can be misinterpreted by OCR. Adopted, with the reasoning:
   - The structure of a book is not fixed: each chapter may contain references and appendices in the middle of the chapter, or multiple prefaces; The existing "do not translate anything after the references" rule for translation layers will misinterpret books with references in each chapter as body text.
   - Zones can only be guessed based on section headings, and a single misidentified heading will cause errors in everything that follows.
   - The things that zones could do have already been addressed by categories: References are recognized as individual entries (reference list entries), authors, institutions, and abstracts have their own categories, and the title "References" is just an ordinary section heading;
     In the future, the knowledge base will be divided into chapters based on heading levels. Each block will only rely on its own category, so misclassification will only affect that block.
   - The disagreement in the review about "categories mixing form and role" disappears: Abstract, acknowledgment, and reference list entries are just ordinary categories.
2. **Only classification, the specific vendor is not important.** The classification is our rule, and adapters will convert from each vendor's tags; This review was influenced by suggestions to accommodate a specific vendor (forms, checkboxes, handwriting, signatures, 40 image types from Docling, and which tags are lost by GLM-OCR), but these will not be included in the classification this time.

### Items to be decided "when implementing in document.v1" (not the classification itself)

- Category IDs will never be reused; renaming can only be done by marking as deprecated and adding an alias; Data will include the classification version number.
- Each block will preserve the original vendor tags, confidence scores, and source (vendor, rule, human).
- Translation setting: The category will only have a default setting, and the block will store the final setting, reason, and source. Human-modified settings will be locked and not overwritten by re-running (the current `policy.translate` is already on the block and includes the reason).
- Continuations will be stored as groups (group number, ordered members, whether it's a column or page continuation, source, confidence), not as single-direction pointers (the current `continuation_hint` is already a group).
- Each relationship will be recorded only once (footnotes are currently recorded on both the footnote marker and the footnote itself), and dangling references will be checked.
- Table of contents entries are extracted from entire table of contents blocks and must be traceable back to the original block.

### To be addressed later

Block-within-block (sidebar boxes, sub-blocks within algorithm blocks), what "see figure 3" in the body refers to, whether text in figures should be translated, and whether to preserve line breaks ( `line_mode`).

### Not to be addressed

Watermarks, page borders, cartoon bubbles, right-to-left writing, vertical writing; font size, alignment, and indentation (which are measurement information and not part of the classification).

## Viewer

`python -m devtools.ocr_viewer --out DIR` (in `backend/pipeline`) generates `complex_paper.pdf`, `truth.json`, and `viewer.html`.
Sample: 3 pages (table of contents page + 2 pages of body text), 77 blocks, using 28 categories (only "unknown" is missing): Three-level table of contents (long headings with line breaks, bullet points, page number filled based on the actual location of the heading), continuations across columns and pages, two sub-figures sharing a caption, figure and table notes, algorithm blocks, marginal notes, stamps (placed on top of text), arXiv numbers in the vertical margin, formula numbering, paragraphs in Chinese and English, inline formulas, and footnote markers. The layout information is recorded during rendering, and the test checks that each bounding box falls on the actual text.

## Next Steps

1. Users will view and modify the classification draft in the viewer (only modify `taxonomy.py`).
2. Once finalized, map vendor tags to this classification system and overlay the results of real OCR engines onto the same page for comparison with the ground truth.
3. Then, determine how to integrate this into `document.v1` (first, after the split solution steps 2 and 3).
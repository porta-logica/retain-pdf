> English translation of [docs/ops/planning/toc-agent/20261125-目录agent方案.md](../../../../../../docs/ops/planning/toc-agent/20261125-目录agent方案.md). The Chinese original is authoritative.

# Catalog Agent Proposal

**Status:** Proposal, pending user feedback on several key aspects.
**Date:** 2026-11-25
**Reason:** User suggested on 2026-11-25: "I think it's worth doing a catalog agent."

## 1. Current Issues

Currently, there is no step that "clearly defines the chapter structure of the entire book." The following components each guess the titles and levels from OCR blocks, using different rules. See Section 6 for a detailed investigation, verified by code.

| Issue | Evidence | Affects |
|---|---|---|
| Missing or incorrect heading levels | `document.v1` lacks a level field; MinerU only stores the level in `metadata.raw_title_level`; Paddle/GLM-OCR do not provide levels (GLM removes "#"); the backend assumes title→1, heading→2 when reading blocks; the translation agent treats "2.3" as a number, and everything else as 3; the reading page flattens it to 1-2. | Reading page catalog, book folder chapter splitting, translation agent chapter context. |
| Headers are misidentified as titles | 74 blocks in "Electromagnetism"; the only defense is "if the number in the header matches the page number." | Creates entries in the reading page catalog, `toc.md`, which can split a book folder into chapters and pages. |
| Bookmarks are not used as a basis | They are copied directly into the translated PDF without modification. The title remains in English. | Bookmarks in the translated PDF are in English; books with existing bookmarks (common in publisher PDFs) do not utilize the existing structure. |
| Catalog page titles are not linked to main text titles | The catalog page can parse entries (number, title, page number, level), but it doesn't know which main text title they correspond to. Translations are inconsistent; 6 out of 24 examples in the sample data do not match. MinerU does not recognize catalog pages. | The translation of catalog pages does not match the main text titles; clicking on a catalog entry does not take you to the correct location. |
| Chapter names are not present in the main text | "CHAPTER TWO" on the chapter's first page, OCR often misses large chapter names or misinterprets them as regular text. Misidentified titles are rendered as small text (layout issue: "misidentified large titles are rendered as small text," fixed in 3 locations). | Chapter splitting, chapter name size. |

The `skip_title_translation` flag is currently empty (passed down but not read) and is unrelated to this proposal. It should be tracked separately.

## 2. Proposed Solution: Calculate and store the structure as a separate output, which all components will read.

A single file containing the **catalog structure** for each book: `<task>/structure/toc.v1.json`. Each entry contains:

- Level (starting from 1);
- Original title and translated title;
- The block where it is located: `block_id`, and the book's page number and the task's page number;
- Source: bookmark, catalog page, main text title, or model, with a confidence score;
- "Fake titles" (headers, large text in captions) are listed separately, with the reason for their exclusion.

The `document.v1` will only be updated, and no new fields will be added. The structure is a property of the entire book, and it is not appropriate to store it within each individual block's document. A separate file will be created, and the structure can be recalculated without affecting the OCR results.

### How to Calculate: Use rules first, and only ask the model when there is a mismatch (similar to the table agent).

Evidence is prioritized by reliability:

1. **Original book bookmarks** (`get_toc`): This is the foundation. Level, title, and page number are already provided. The rules map each entry to the corresponding title block (using text similarity and position).
2. **Catalog pages printed in the book:** These entries can be parsed, and they are also mapped to the main text title blocks. They are cross-referenced with the bookmarks.
3. **Titles in the main text:** These are clustered by size, and the level is determined by the numbering (e.g., "2.3", "第二章", "CHAPTER TWO") and page position. Headers are identified by their repeated appearance in the same position on multiple pages, or by text that is the same except for the page number.

If all three sources match, the information is used directly. If there is a mismatch, the model is used. For example:

- No bookmarks or catalog pages are available, so only the main text titles can be used.
- The level indicated by the size and numbering conflicts.
- The catalog page entry cannot be found in the main text.

The model can only use the provided tools:

- `set_level`: Changes the level.
- `drop_heading`: Removes fake titles, with a reason provided.
- `promote_block`: Converts text recognized as regular text into a title.
- `link_entry`: Links a catalog entry to a main text block.
- `insert_heading`: Inserts a missing title based on the catalog page entry.

After the model makes changes, the rules are used to verify the results: the level cannot be skipped, the page numbers must be sequential, and each entry must be located on the correct block. If the rules are not satisfied, the results are returned to the model. This process is repeated up to 3 times. If it still doesn't work, the rule-based approach is used.

### Who will use it?

| Component | Current Behavior | Behavior with the new system |
|---|---|---|
| Reading page catalog (`reader/regions`'s `heading_level`) | Levels 1-2, including headers | Reads the level from the structure, removes fake headers; old tasks will continue to use the current method. |
| Book folder chapter splitting, `toc.md` | Guesses the chapter based on the content | Splits chapters based on level 1 from the structure. |
| Translation agent chapter context | Calculates the chapter based on the number | Reads the structure. |
| Translated PDF bookmarks | Copies the English title directly | Creates bookmarks using the translated title from the structure; even if the original book does not have bookmarks, a set of bookmarks will be created. |
| Title and catalog page translations | Translated separately | Each structure entry is translated only once; the main text title and catalog page entries use the same translation. |
| Layout | Misidentified titles are rendered as small text | Blocks identified as titles (`promote_block`ed) are rendered according to the title style. |

## 3. Where will it run?

The structure calculation must consider the entire book and should be placed **after OCR normalization and before translation**, as a separate step. The rule-based part does not require a model and can be completed in a few seconds.

When OCR and translation run in parallel (streamed), translation may start before OCR is complete. In this case, translation will initially use temporary judgments based on each page. After OCR is complete, the structure is calculated, and the translations of the titles are unified, and the bookmarks are used during rendering. This timing must be confirmed during implementation.

Model calls should follow the same approach as the table agent: start with text and do not look at images. Large text on the chapter's first page that cannot be recognized must be analyzed with images. This will be added when the Rust model executor supports image processing (table agent G3).

## 4. Steps Involved

| Step | Task | Cost |
|---|---|---|
| D0 | Assessment: Determine how many books in the library have bookmarks, have catalog pages; count how many have missing heading levels or incorrect levels; select 8-10 books for a test set and manually create the structure. | No cost |
| D1 | Rule-based system: Align bookmarks, catalog pages, and main text titles; remove headers; create `toc.v1.json`; modify the reading page, book folder, and translation agent to use the new system (if not already using it). | No cost |
| D2 | Translate bookmarks and titles for consistency (translate each structure entry only once); render `promote_block`ed blocks as titles. | No cost (uses existing translation resources) |
| D3 | Model-based part: Create tools, implement the loop, and implement the rule checks; use pre-recorded responses for offline testing. | No cost |
| D4 | Haiku evaluation: Measure the accuracy of alignment, level accuracy, and header removal on the test set; manual spot checks. | **Requires user agreement** |

Steps D1 and D2 can solve the majority of problems without using a model: books with bookmarks and catalog pages already have a pre-existing answer, it's just a matter of using them.

The package should be structured like the other agents: `backend/toc-agent`, with the core using only standard libraries and connecting to the model using the existing infrastructure. The rule-based parts of D1 and D2 should also be included in the core, and the rules and model should share the same set of checks.

## 5. User Decisions Required

1. **Separate file or inline?** Should the structure be stored in a separate file (`structure/toc.v1.json`), or should the level field be added directly to `document.v1`? Recommendation: Separate file, for the reasons outlined in Section 2.
2. **Rules first or model first?** Should the rule-based system (D1 and D2) be implemented before the model is integrated? Recommendation: Rules first. When the majority of books have bookmarks or catalog pages, the rules are sufficient. Determine the optimal approach after evaluating the results in D0.
3. **Where do headers go?** Should headers be removed only from the structure and catalog, or should they also be skipped during translation? Recommendation: Only remove them from the structure. The current system is "headers are headers," and it's recommended not to change this for the translation process.
4. **Order of operations with the table agent?** The table G1 is complete and ready for integration. G2 (layout rules) is not expensive. Recommendation: Advance both tracks in parallel: first implement the catalog D0 and D1, then work on the table G2.

## 6. Current State (2026-11-25, verified by code)

- **Title Recognition:** MinerU `ocr/document_schema/provider_adapters/mineru/projection.py` (does not store the level in the `document.v1`); Paddle `paddle/legacy_projection.py`, `paddle/roles.py` (does not provide the level); GLM-OCR `glm_ocr/adapter.py` (removes "#"). There is no unified step to set the level for the entire book.
- **Bookmarks:** `render/document/metadata.py`'s `copy_toc` / `copy_toc_for_page_map`, `render/document/pikepdf_outline.py`. Bookmarks are copied directly during rendering without translation.
- **Catalog Pages:** Paddle/GLM mark the `content` as `table_of_contents`; `ocr/document_schema/toc.py` parses the entries; there is a dedicated prompt for translation; rendering uses indentation based on the level. Entries are not linked to the main text titles; `toc_entry` / `toc_target` are only available in the development tools. MinerU does not have a catalog page tag.
- **Title Translation:** The standard translation system has a title style prompt; the translation agent requires "exact match between catalog and main text titles," but the catalog page is translated first, leading to mismatches (6 out of 24).
- **Reading Page:** The catalog comes from `GET /jobs/{id}/reader/regions`'s `heading_level` (`retainpdf-jobs/src/reader/reader_regions/value_extract.rs`), and the frontend flattens it to levels 1-2.
- **Book Folder:** `retainpdf-library/src/book_export/render.rs` splits chapters based on the highest level that appears twice or more and only removes sub-types like page numbers, headers, and footers.
- **Layout:** Titles are rendered based on the title role and the original font size; if the role is recognized incorrectly (e.g., as regular text), the chapter name is rendered in a smaller font.
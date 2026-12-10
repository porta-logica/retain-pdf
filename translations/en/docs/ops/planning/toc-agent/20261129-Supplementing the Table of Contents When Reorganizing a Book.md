> English translation of [docs/ops/planning/toc-agent/20261129-重翻时补拆目录.md](../../../../../../docs/ops/planning/toc-agent/20261129-重翻时补拆目录.md). The Chinese original is authoritative.

# Retranslation and Directory Reconstruction (2026-11-29)

## User's Original Message

> Is there no merge? Why…? I re-layout it, but this layout is incorrect.

On the development stack, the "re-layout" option was selected for the old book, but the table of contents in the new job `20261129045915-03ea31` is rendered as a continuous stream of lines, rather than being replaced in place.

## Reason

There are two issues, one visible to the user and one discovered during investigation.

1. **The retranslation process reuses the old recognition results.** The `inputs.source_json` for the three stages (`translate`, `render-prepare`, `render`) of the new job all point to the original job's
`20261125022856-16ddda/ocr/normalized/document.v1.json`. This file was normalized on 11-25, and the table of contents is still a single block (`table_of_contents`) without individual entries (`toc_entry`).
The directory splitting process (`toc_pages.split_toc_blocks_with_text_layer`) only runs during normalization. Retranslation does not re-perform OCR or re-normalize, so the rendering log shows
`toc replace plan: {}`, indicating that the entire block is being re-rendered.
2. **In-place replacement is incompatible with translation entries (affects all books on the main platform).** When creating the rendering plan, the system uses the (page number, entry number) to find the entry's `toc_entry_title_lines` in `document.v1`.
The translation entry numbers are three digits (e.g., `p001-b012`), while the block numbers in `document.v1` are four digits (e.g., `p001-b0012`). Therefore, none of the entries match, and each page reports
`no_title_lines`, resulting in re-rendering. Newly uploaded and recognized books on the same day (e.g., `20261129050413-d657cc`, where all 62 entries have `toc_entry_title_lines`) also show rendering logs of
`reflow_pages=[0, 1, 2]`, indicating that all pages are being re-rendered. The translation entry numbers used for testing in R1 and for local regression testing happen to be equal to the block numbers (four digits), which is why this issue was not detected earlier.

## Solution

The user's request (11-29): "Automatically reconstruct the table of contents during retranslation." When retranslating, if the old recognition results contain a table of contents that hasn't been split, the new code will re-split the table of contents based on the original PDF and save a copy in the current job. Both the translation and the layout will use this reconstructed table of contents. This avoids re-performing OCR, saves costs, and does not modify the data in the original job stage, `translate/toc_upgrade_stage.py`)

The two translation entry points (`translate_only_pipeline.py`, `from_ocr_pipeline.py`) call `prepare_translation_document` before calling `translate_book_pipeline`:

- The source document, whether it's a full directory (an entire block) or a previously split one (refer to the section below), and the original PDF are located in other jobs. The process involves reading the document and re-splitting it (`ocr/document_schema/toc_upgrade.py`).
- After splitting, the corresponding files are written to this job (in a fixed order, with the tag written last):
- `ocr/normalized/document.v1.json`: `derived.toc_upgrade = {from, split, legacy_groups, legacy_resplit}`. The timestamp is not recorded: re-splitting the same original document will result in identical byte-level changes (the fingerprint for translation breakpoints includes the document's sha256).
- `ocr/normalized/document.v1.report.json`: The original report is refreshed and validated based on the re-split document (`finalize.refresh_report_for_final_document`), and includes the `toc_upgrade` information.
- `md/images/`: Hard links of the original job's OCR images (cross-disk copy). Rust searches for the image directory three levels above the normalized document's location (`resolve_ocr_markdown_images_dir`). After the document is moved to this job, it should be found here.
- `ocr/normalized/toc-upgrade.v1.json`: Contains the tag `{schema, from, from_sha256, document, split, …, at}` (`retainpdf_base.toc_upgrade`).
- Both the translation (directory agent, context recognition) processes read the re-split document. Context recognition (R2) only modifies documents within this job's directory. Now that the document is in this job, the model file can also be written back.
- Initially, `translate-only` points the `normalized document json:` and `normalization report json:` to the two re-split files. Rust updates the job record based on stdout, and the block positions for the reader (`reader/regions`), real-time translation, export, library, and merge are all matched to the translation based on block numbers. Re-splitting re-numbers the blocks on a page-by-page basis, and if the record still points to the original document, the table of contents pages will be incorrectly matched.
`pipeline_summary.json` includes an additional `toc_upgrade` field, and `source_json_used` refers to the re-split version.

In cases where the document is not re-split and the original document is used: The document is already in this job (initial translation, or a continuation within the same job); the OCR process is applied; there is no original PDF; no splitting has been performed (e.g., scanned documents);
The translation directory already has breakpoints for pages translated based on the original document (Rust imports from failed previous jobs, and re-splitting invalidates these breakpoints, requiring a full re-translation which incurs costs); and this job already contains a `ocr/normalized/document.v1.json` file that was not generated through re-splitting. If the same job is run again and the tags match (same original document, no change in sha256), the previously re-split version is used directly, without rewriting.
Any errors are logged, and the translation continues using the original document.

### Rendering follows the same process ( `render/workflow/prepare_stage.document_path_for_render` )

When the spec explicitly provides `source_json`, this job (the level above the translation directory) contains a tag, the tag's `from` field matches the explicit value, and the re-split document is available, then this job's version is used.
After the translation stage, Rust writes the rendering spec based on the new record. The `source_json` is already the version from this job, so it is used directly.

**Timing:** The rendering preparation and translation start simultaneously (the translation phase is initiated along with the Rust initialization). Before the translation process begins and before any markers are written, the rendering preparation receives the original document; subsequently, it receives the document after the decomposition.

Neither will use the wrong block ID:

- The cache fingerprint for obstacle scanning includes the document path, size, and modification time (`store.file_identity`). If the document is changed during rendering, it will not match, and it needs to be recalculated.
- The baseline sampling uses the number of entries per page as the fingerprint (`visual_sampling_signature`). If the number of entries on the table of contents page changes, it will not match, and it needs to be resampled. Other pages will match as usual.
- Page analysis and rendering do not look at the document for the baseline.
- Markers are written last, and the document is written atomically: when rendering preparation sees the markers, the document is guaranteed to be complete. Rewriting the document after understanding the context is also done atomically, and if the modification time changes, the obstacle scanning will be recalculated during rendering.
- Rendering only runs after the translation phase is complete, at which point the markers are definitely present, and the final document used will be the one after decomposition, ensuring that the block ID and translation match.

### Matching with translation entries (`render/output/toc_replace/plan.py`)

`canonical_block_id`: Block IDs are standardized to four digits for matching (following the same rule as the Rust reader `canonical_item_id`, preserving the original format if the value after `-b` is not entirely numeric).

### Books that were previously decomposed using the old method (11-25 to 11-28)

These books have `toc_entry` but no `toc_entry_title_lines`. They are re-merged into a single table of contents by grouping entries and page fragments based on `toc_split_parent_block_id` (the bounding box is defined by `toc_split_parent_bbox`; the old versions lack this, so the bounding box is created by combining the entry and page fragment, using the same method as when re-reading with context understanding). Then, they are re-decomposed according to the current rule. The number of entries in the re-decomposed groups is less than the original (the bounding box created during merge may have missed some content). The original entries are restored, and the remaining ones are retried from the beginning (the block IDs and entire pages are re-indexed; groups that were broken during decomposition cannot be individually reverted). The original pages that were replaced in place are still unusable and require rendering to be retried from the beginning. If in-place replacement is required, the file must be re-uploaded (re-identified). There are no such books on this machine (books uploaded between 11-25 and 11-28 that had a table of contents have been deleted), only unit tests.

### Job that only re-layout, without re-translation

If the translation phase is not run, there will be no decomposition, and there will be no markers. The rendering will still use the original document (the translation was based on the original block IDs). For previously decomposed jobs, re-layout can be performed in place: the markers are present, the rendering uses the document after decomposition, and it matches the translation.

## Verification

- Unit test `pipeline/devtools/tests/translation/test_toc_upgrade_stage.py` (merges "old job document + original PDF + new job table of contents"): The content is rewritten into the new job, the original job remains unchanged in terms of file size, reports, and images; the `document_path_for_render` uses the original document before rewriting, and the new document after rewriting; the spec directly points to the new document, and other documents remain unchanged; if nothing is rewritten, it is not written; if only reordering is done, no rewriting is performed; documents originally in this job remain unchanged; already rewritten content is not copied; the process is not affected by OCR; running the same job again reuses the existing content; a new job will have the exact same byte content; breakpoints in the original document are not rewritten; existing documents in this job are not overwritten; if the old method is used to rewrite, and the number of entries is reduced, the group is placed back; the translate-only worker reads the new document, and the stdout and `pipeline_summary.json` are updated. `test_toc_replace.py` adds a three-digit entry number along with a four-digit block number.
- Real device (no cost, the copy is in scratchpad, does not involve model, does not touch data/, does not involve the development stack): `03ea31` and the referenced `16ddda` have already been deleted (the book has been removed) during the hands-on process. Two books, `20261125011331-d4f8c4` and `20261102084544-02eb34`, which were recognized before November 25, are used instead. These books have a complete table of contents: copy the original job, create a new "re-translation" job directory, run the rewriting process, and generate fake Chinese translations based on the rewritten documents (small blocks of text with page numbers); the `source_json` in the rendering spec is intentionally left to point to the original job (to simulate rendering preparation); run a render-only process:

| Book | Table of Contents Page | Entry (with title_lines) | Small Text Block | Original Job File | Document used for rendering | In-place replacement |
|---|---|---|---|---|---|---|
| d4f8c4 | 7–8 | 19 (19) | 16 | Unchanged | Rewritten | placed 19, R1–R3 are all 0 |
| 02eb34 | 9–10 | 23 (23) | 23 | Unchanged | Rewritten | placed 23, R1–R3 are all 0, multiple lines are split according to the original text |

Before modifying `canonical_block_id`, the same copy was `no_title_lines`, and both pages were returned for reordering.

## Not included in this iteration:

- Rust: No changes. Job records are updated to the rewritten document; no new endpoints or fields are added.
- Frontend: No changes required.

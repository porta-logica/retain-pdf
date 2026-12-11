> English translation of [docs/ops/planning/toc-agent/20261129-重翻时补拆目录.md](../../../../../../docs/ops/planning/toc-agent/20261129-重翻时补拆目录.md). The Chinese original is authoritative.

# Re-translation and Automatic Table of Contents Generation (2026-11-29)

## User's Statement

> Is there no merge? Why...? I re-layout it, but this layout is incorrect.

On the development stack, clicking "re-layout" on an old book creates a new job (`20261129045915-03ea31`) where the table of contents page is rendered as a continuous stream of lines, instead of being replaced in place.

## Reason

There are two issues, one visible to the user and one discovered during investigation.

1. **Re-translation reuses old OCR results.** The `inputs.source_json` for the three stages (`translate`, `render-prepare`, `render`) of the new job all point to the original job's
`20261125022856-16ddda/ocr/normalized/document.v1.json`. This file was normalized on 11-25, and the table of contents is still a single block (`table_of_contents`) without individual entries (`toc_entry`).
The table of contents splitting process (`toc_pages.split_toc_blocks_with_text_layer`) only runs during normalization. Re-translation does not re-perform OCR or re-normalize, so the rendering log shows
`toc replace plan: {}`, which results in the entire block being re-formatted.
2. **In-place replacement does not match translation entries (affects all books on main).** During rendering plan generation, the system searches for the `toc_entry_title_lines` of each entry in `document.v1` based on (page number, entry number).
The translation entry numbers are three digits (translation package `json_extractor`: `p001-b012`), while the block numbers in `document.v1` are four digits (`p001-b0012`). This mismatch prevents a proper match for each entry, and each page reports
`no_title_lines`, leading to re-formatting. Newly uploaded and recognized books on the same day (`20261129050413-d657cc`, which has `toc_entry_title_lines` for all 62 entries in the document) also show rendering logs like
`reflow_pages=[0, 1, 2]`, indicating that all pages are being re-formatted. The translation entry numbers used for R1 testing and local regression are exactly equal to the block numbers (four digits), which is why this issue was not detected earlier.

## Solution

The user requested (11-29): "Automatically supplement and split the table of contents during re-translation." This means that when re-translating, if the system detects that the table of contents in the old OCR results has not been split, it will use the new code to re-split the table of contents based on the original PDF and save a new copy in the current job. Both the translation and layout will use this new copy. This avoids re-performing OCR, saves costs, and does not modify the data in the original job, only modifying the backend Python code.

### Supplementing and Splitting (at the beginning of the translation stage, `translate/toc_upgrade_stage.py`)

The two translation entry points (`translate_only_pipeline.py`, `from_ocr_pipeline.py`) call `prepare_translation_document` before calling
`translate_book_pipeline`:

- The source document's table of contents (either a single block or one split using the old method, see below) and the original PDF are located in other jobs. They are read in and re-split (using `ocr/document_schema/toc_upgrade.py`).
- After splitting the document, the corresponding files are written, with the writing order fixed and the final marker written last:
- `ocr/normalized/document.v1.json`: `derived.toc_upgrade = {from, split, legacy_groups, legacy_resplit}`. The timestamp is not recorded: re-splitting the same original document will result in identical byte-for-byte files (the fingerprint for translation breakpoints includes the document's sha256).
- `ocr/normalized/document.v1.report.json`: The original report is refreshed and validated based on the re-split document (`finalize.refresh_report_for_final_document`), and includes the `toc_upgrade` information.
- `md/images/`: Hard links of the original job's OCR images (cross-disk copy). Rust searches for the image directory three levels up from the normalized document's location (`resolve_ocr_markdown_images_dir`). After the document is moved to this job, it can be found here.
- `ocr/normalized/toc-upgrade.v1.json`: Contains the markers `{schema, from, from_sha256, document, split, …, at}` (`retainpdf_base.toc_upgrade`).
- This translation (for the table of contents agent and context recognition) uses the re-split document. Context recognition (R2) only modifies documents within this job's directory. Since the document is now in this job, the model can also be written back.
- Initially, `translate-only` points `normalized document json:` and `normalization report json:` to the two files that have been re-split. Rust updates the job record on stdout. The block positions for the reader (`reader/regions`), the real-time translation, the export, the library merge are all associated with the translation based on the block number. Re-splitting re-numbers the blocks on a page-by-page basis. If the record still points to the original document, the table of contents pages will be misaligned.
- `pipeline_summary.json` has an extra `toc_upgrade` field, and `source_json_used` refers to the re-split version.

If the document is *not* re-split and the original document is used: The document is already in this job (for the initial translation or a subsequent run within the same job). It is processed after OCR. The original PDF is not available. No splitting has been performed (e.g., for scanned documents).
- The translation's table of contents may already have breakpoints for pages translated using the original document (Rust imports these from previous, failed jobs. Re-splitting will invalidate these breakpoints and require a full re-translation, which is costly). This job already has a `ocr/normalized/document.v1.json` file that was *not* created by re-splitting.
- If the same job is run again and the markers match (same original document, sha256 has not changed), the previously re-split version is used directly, without re-writing.
- Any errors are logged, and the original document is still used for translation.

### Rendering uses this version (`render/workflow/prepare_stage.document_path_for_render`)

When the specification provides `source_json` (explicitly), this job (the level above the translation's table of contents) has a marker, the marker's `from` equals the explicit value, and the re-split document is available, then this job's version is used.
- After the translation stage, Rust writes the rendering specification based on the new record. The `source_json` is already the version from this job, so it is used directly.

**Timing**: Rendering preparation and translation start simultaneously (the translation phase is initiated along with the Rust rendering phase). The post-splitting process occurs at the beginning of the translation process, before writing any markers. The rendering preparation stage receives the original document; subsequently, it receives the document after post-splitting.

Neither will use the wrong block ID:

- The cached fingerprint for obstacle scanning includes the document's path, size, and modification time (`store.file_identity`). If the document changes during rendering, it will not match, and it needs to be re-calculated.
- The baseline sampling uses the number of entries per page as the fingerprint (`visual_sampling_signature`). If the number of entries on the table of contents page changes, it will not match and needs to be re-sampled; other pages will match normally.
- Page analysis and the rendering process do not look at the document.
- Markers are written last, and the document is written atomically: when the rendering preparation stage sees the markers, the document is definitely complete. Rewriting the document after understanding the context is also done atomically. If the modification time changes, the obstacle scanning will re-run during rendering.
- Rendering only runs after the translation phase is complete, at which point the markers are definitely present, and the final document used is the one after post-splitting. The block ID and translation will match.

### Matching with Translations ( `render/output/toc_replace/plan.py` )

`canonical_block_id`: Block IDs are standardized to four digits for matching (following the same rule as the Rust reader `canonical_item_id`, where `-b` is not always followed by only numbers).

### Books split using the old method (11-25 to 11-28)

These books have `toc_entry` but no `toc_entry_title_lines`. They are merged back into a table of contents by using `toc_split_parent_block_id` to combine a group of entries and page fragments (the bounding box is defined by `toc_split_parent_bbox`; the old version does not have this, so it uses the bounding box created by combining the entries and page numbers, which is the same method used when re-reading with context). Then, they are re-split according to the current rule. The re-split entries will be fewer than the original groups (the merged bounding box may miss some content). The missing groups are placed back into the old entries, and the remaining ones are retried from the beginning (block IDs and entire pages are re-assigned; broken groups cannot be individually reverted). The pages that were originally replaced in place are still unusable. If rendering fails, the entire process is re-run. There are no such books on this machine (books uploaded between 11-25 and 11-28, and which have a table of contents, have been deleted), only unit tests.

### Job to re-layout without re-translating

If the translation phase is not run, there is no post-splitting, no markers, and rendering still uses the original document (the translation was based on the original block IDs). For jobs that were previously post-split, re-layout in place: markers are present, rendering uses the post-split document, and the block ID matches the translation.

## Verification

- Unit test `pipeline/devtools/tests/translation/test_toc_upgrade_stage.py` (merges "old job document + original PDF + new job table of contents"): The content is rewritten into the new job, the original job's file size remains unchanged, including reports and images, as well as annotations. The `document_path_for_render` uses the original document before rewriting and the new document after rewriting; the specification points directly to the new document, and other documents remain unchanged. If no content is rewritten, nothing is written; if only the layout is changed, no rewriting is performed; documents originally within this job remain unchanged; already rewritten content is not copied; OCR processing remains unchanged; running the same job again reuses the data, and a new job has the same byte-for-byte content. Breakpoints in the original document are not rewritten; existing documents in this job are not overwritten; re-rewriting using the old method, and placing groups with fewer rewritten entries back. The translate-only worker reads the new document, and stdout and `pipeline_summary.json` are generated. `test_toc_replace.py` adds a three-digit entry number to the four-digit block number.
- Real device (no cost, the copy is in scratchpad, does not use the model, does not touch data/, does not use the development stack): `03ea31` and the referenced `16ddda` were deleted (the book was removed) during the process. We are now using two real books, versions 11-25, previously identified: `20261125011331-d4f8c4` and `20261102084544-02eb34`. Copy the original job, create a new "re-translation" job directory, run the rewriting process, and generate fake Chinese translations based on the rewritten documents (the small blocks of translation correspond to page numbers). The `source_json` in the rendering specification intentionally points to the original job (simulating the preparation for rendering) and runs a render-only process:

| Book | Table of Contents Page | Entry (with title_lines) | Page Block | Original Job File | Document Used for Rendering | In-place Replacement |
|---|---|---|---|---|---|---|
| d4f8c4 | 7–8 | 19 (19) | 16 | Unchanged | Rewritten | placed 19, R1–R3 are all 0 |
| 02eb34 | 9–10 | 23 (23) | 23 | Unchanged | Rewritten | placed 23, R1–R3 are all 0, multi-line is split according to the original text |

Before modifying `canonical_block_id`, the same copy was `no_title_lines`, and both pages were returned for re-layout.

## Not included in this iteration

- Rust: No changes. Job records are updated to the rewritten document; there are no new endpoints or new fields.
- Frontend: No changes required.

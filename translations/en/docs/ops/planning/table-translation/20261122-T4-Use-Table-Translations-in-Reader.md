> English translation of [docs/ops/planning/table-translation/20261122-T4阅读页用上表格译文.md](../../../../../../docs/ops/planning/table-translation/20261122-T4阅读页用上表格译文.md). The Chinese original is authoritative.

# Translation Task T4: Integrating Table Translations into the Reading Page

**Date:** 2026-11-22
**Code:** Task package `backend/packages/retainpdf-jobs/src/reader/reader_regions.rs`, `reader_regions/artifacts.rs`;
Output location: `retainpdf-core`, specifically the `resolve_table_translations` function (within `StoredFile::TableTranslations`).

## Why Now?

Task T3 (2026-11-14) translated the tables and wrote them into `translated/tables.v1.json`, but there was no interface to read them, so the frontend couldn't add the corresponding switch to the interface. User feedback on 2026-11-22 suggested, "First, integrate the table translations into the frontend." Task T4 defines this step: integrate the complete table translations into the reading page, and then, after the PDF is re-inserted (Task T5), further refinements can be made.

## What Was Done

- The `reader/regions` endpoint now reads `tables.v1.json`: For tables that have been fully translated (`result.status == "translated"`, and have a `translated_html` field), the corresponding block (identified by `block_id`, recognizing both three- and four-digit IDs) will have its `translated.text` and `markdown` fields replaced with the complete table translation in HTML format. The `status` field will be set to `translated`. The original content is preserved in its original location.
- Only the content is added; no new fields are introduced, and the contract structure is not modified: The reading page will treat `translated.text` as the translation. Since the table block is already in HTML format, the frontend is expected to be able to display it without modification.
- If `tables.v1.json` cannot be read or is not yet fully populated, it will be treated as if it doesn't exist (a warning will be logged). This ensures that the original text is still available, preventing entire blocks from being unreadable.
- Caching: The block fingerprint already relies on the size and modification time of each file in the translation directory.  After the tables are translated, the ETag will naturally change, so no additional caching logic is needed.
- The filename is defined in two places (Rust `TABLE_TRANSLATIONS_FILE_NAME` and Python `TABLES_FILE_NAME`), with the Python `test_tables_stage.py` script referencing the Python version.

## What Was Not Done

- Re-inserting the translated tables into the PDF (Task T5).
- Modifying individual cells within the table translations or re-translating tables:  The translation list does not include individual cells within tables (the reason for this is documented in Task T3). This will be determined later, after the reading page is implemented.
- Downloading the original Markdown (from `reader/markdown`): This provides the OCR-generated original text and does not involve translations. The frontend's Markdown packaging and download functionality uses `reader/regions`, which will include the table translations.
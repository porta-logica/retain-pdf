> English translation of [docs/ops/planning/api-reorg/20261019-书的元数据与建任务入口.md](../../../../../../docs/ops/planning/api-reorg/20261019-书的元数据与建任务入口.md). The Chinese original is authoritative.

# Metadata Recommendations and Entry Point Tasks for Books

> Date: 2026-10-19
> Branch: `fix/document-metadata-and-entries`
> Source: [Book Repository Interface Audit](./20261019-书库接口审计.md) Sections 2, 5, 6, 9 (Metadata section), Details C1, C2, C3, C4, C5, C7, C9, C10

## Changes Made

| Audit | Issue | Current State |
|---|---|---|
| C1 | Generating suggestions involved parsing the entire PDF in an asynchronous thread (only to retrieve the Info Title), and loading the entire normalized JSON (up to 256MB) into memory to create a `Value`. | The file reading part is now placed in a `spawn_blocking` function. The PDF is only parsed for the Info object, which is located in the object stream or written directly as a dictionary (otherwise, the entire PDF is parsed, but the stream content is not included; the Info Title is not retrieved for encrypted PDFs). The normalized document's hash is calculated while reading, and only the first 8 pages are considered, ensuring the hash matches the previous byte-by-byte comparison. |
| C9 | The suggestion was to generate the `<task directory>/ocr/normalized/document.v1.json` path if `stored_path` is not found. | Only the `stored_path` is used. If a normalized document task is not registered, it's treated as if it doesn't exist (this applies to OCR reuse and retries). An architecture check has been added: the strings `ocr/normalized` and `document.v1.json` are not allowed in string literals outside of the export module. |
| C2 | Automatically renaming a book fails if the filename is changed and resubmitted. | The logic that only checks `title_source == filename` and that the field is not locked only applies if the database layer guard and the `can_apply` view layer are both modified.  See below for details on handling legacy data. |
| C3 | The `apply` response lacks `source_pdf_url`, `cover_url`, and `thumbnail_url`. | This is now included using `with_document_media_urls`, similar to GET and PATCH requests. |
| C4, C10 | `/documents/:id/ocr` forcefully overrides the `workflow`, clears `artifact_job_id`/`source_url`; `/translate` clears `source_url`; Book entry points first check the status, then the request. | If a field contradicts the entry point, a 400 error is returned (with a message indicating the field name).  The request (including `runtime.job_id` and conflicting fields) is checked before the book, original document, or OCR reuse. The request body is processed like `POST /jobs`, first receiving JSON and then parsing it, with a unified error message: `invalid job payload: …`. |
| C5 | The metadata interface returns an empty `{}` in the `details` field for errors. `OCR_JOB_NOT_FOUND` has two different envelopes for the same code. There are two 422 errors. | All errors now include `error.details.reason`. The top-level `code` for "task not found" in metadata remains the same, but `error.code` is changed to `DOCUMENT_METADATA_JOB_NOT_FOUND`. The two 422 errors are changed to 409. |
| C7 | The request body for generating and applying suggestions does not reject unknown fields. | Both request bodies now have `deny_unknown_fields` enabled, resulting in a 400 error. |

## Trade-offs

- **How to handle legacy data (C2):** The `document_title_state` table, which stores the source of the book title, was introduced in v12. Books with manually edited titles before v12 have no source record and are read as `filename`. Simply changing the logic to only look at the source would cause these books to be automatically renamed. Therefore, a migration v28 has been added: When upgrading, if a book has no source record and the title is not equal to "filename without `.pdf`", a `user` and lock will be added to the record. This will only run once. After that, books without a source record and whose titles do not match the filename should be automatically renamed.
   Books that have already been renamed and resubmitted before the upgrade and manually edited books cannot be distinguished. These will be treated as manually edited books, similar to how they were treated before the upgrade: they will not be automatically renamed, and users can rename them manually.
- **Not changing the behavior of overwriting `source_filename` on resubmission:** This is related to correctness audit 2-#10 (resubmission overwrites page numbers and byte counts, and filename), and only the check for the filename is being removed.
- **Original PDF not found on disk still returns a regular 404:** If the original PDF was available when uploaded, it is considered lost if it is not found. It will not be "generated later," which is consistent with how the original of a book returns 404 if it has not yet been generated (see [returning 404 when not yet generated](./20261019-还没产出返回404实现记录.md)). The suggested 409 `artifacts_missing` is not implemented.
- **413 will not be changed:** `DOCUMENT_METADATA_SOURCE_TOO_LARGE` is a size issue, so the 413 error will remain, but a reason will be added.
- **422 → 409:** If the normalized document is corrupted or there is no available book title, it's considered "retry OCR / the request will succeed if OCR is performed again," which is classified as 409 according to the division of 400/409.
- **`OCR_JOB_NOT_FOUND`:** The top-level `code` may be visible to the frontend and older clients, so it will not be changed. The `error.code` is renamed to avoid it being interpreted as the error for reusing OCR when creating a task (which includes `can_fallback_to_ocr`).
- **`/ocr`'s `workflow`:** The default value is "book." It's important to distinguish between "not specified" and "specified as 'book'." The two book entry points are changed to first receive JSON (`DocumentJobRequest`).
   `POST /jobs` already works this way. Therefore, the unknown field message in the book entry points will be consistent with it (previously it was `unknown field … in the request body`), and field type errors will change from 422 to 400.
- **`source.upload_id` only recognizes the latest uploaded version of the book:** This behavior is not being relaxed (audit C4 mentioned relaxation to any version). Old `upload_id` values still return a 400 error - this is not a silent rewrite and is outside the scope of this change.
- **Metadata DB read/write is still in an asynchronous thread:** Only the file reading operation is moved to a blocking thread. SQLite operations such as reading a row by ID and inserting a row are the same as other book repository interfaces and will be unified in `fix/library-lookup-errors`.
- **Architecture check only adds two string literals:** The strings `ocr/normalized` and `document.v1.json` are no longer present in string literals outside the export module. `translation-manifest.json` (from `merge/build.rs`), `resolve_job_root`, and `resolve_ocr_markdown_images_dir` are related to audit B9 and will not be added in this change to avoid having to add files to the frozen list.

## For the Frontend

- No changes are required. The frontend sends `{workflow:"ocr", ocr:{…}}` for OCR and does not send `source.source_url`/`source.upload_id`/`runtime.job_id` for translation (see `features/library/domain/documents/submit-payloads.ts`, `book-detail/ui/use-book-detail-translate.ts`, and `ingest/domain/workflow/payload-assembly.ts`).
- The frontend sends `{job_id, fields:["title"], apply_if_default:true}` for automatic naming (see `document-auto-naming.ts`).  Errors are logged but do not trigger the 422 branch.
- Books that were previously not automatically renamed due to resubmission after renaming will still not be automatically renamed after the upgrade (see above). Books that are resubmitted after renaming will be automatically renamed.
- The `apply` response now includes three additional links (the frontend does not call the `apply` endpoint).
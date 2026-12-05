> English translation of [docs/ops/planning/api-reorg/20261017-返回链接换新地址清单.md](../../../../../../docs/ops/planning/api-reorg/20261017-返回链接换新地址清单.md). The Chinese original is authoritative.

# Link Replacement for New Address List

> Date: 2026-10-17
> Reason: Due to item 1 of the "[File Export Implementation Log](20261015-File%20Export%20Implementation%20Notes.md)" which stated "Not yet implemented"; the frontend team confirmed on 2026-10-17 that "we can replace the return links."
> (The frontend will no longer derive Word and side-by-side versions from `pdf_url`, and will recognize both old and new link formats). User consent obtained.
> New addresses can be found in sections 2 and 3 of the "[Task and File Interface Organization](20261015-Organize%20Job%20and%20File%20APIs.md)" document.

The links included in the JSON responses returned by the backend will be updated from the old addresses to the new addresses. **The old addresses will still work; we will not delete any of them:**
- Old links that are already stored (e.g., in frontend caches, image URLs in AI conversation logs) will continue to work.
- Removing old addresses will be done later, after analyzing access statistics.

The principle for the change:
- If the new and old addresses return the same content, they will be directly replaced.
- For downloads that previously defaulted to downloading from the old address and opening in the browser from the new address, the new link will include `?download=1` to maintain the original behavior.

## 1. Direct Replacement (Content is the Same)

`{id}` represents the task ID, and `{doc}` represents the book (document) ID. All prefixes are `/api/v1`.

| Field | Location | Old Address | New Address |
|---|---|---|---|
| `pdf_url`, `pdf.path`/`pdf.url`, `actions.download_pdf` | Task details, `artifacts` in lists, book details | `/jobs/{id}/pdf` | `/jobs/{id}/files/output/translated.pdf` |
| `markdown.raw_path`/`raw_url`, `actions.open_markdown_raw` | Same as above | `/jobs/{id}/markdown?raw=true` | `/jobs/{id}/files/output/ocr.md` |
| `markdown_images_base_url`, `markdown.images_base_path`/`images_base_url` | Same as above | `/jobs/{id}/markdown/images/` | `/jobs/{id}/files/output/ocr/images/` |
| `bundle_url`, `bundle.path`/`bundle.url`, `actions.download_bundle` | Same as above | `/jobs/{id}/download` (download) | `/jobs/{id}/files/output/all.zip?download=1` |
| `actions.cancel` | Same as above | `/jobs/{id}/cancel` | `/jobs/{id}/actions/cancel` |
| `links.events_path`/`events_url` | Return from task creation, `links` in task details | `/jobs/{id}/events` | `/jobs/{id}/progress/events` |
| `links.cancel_path`/`cancel_url` | Same as above | `/jobs/{id}/cancel` | `/jobs/{id}/actions/cancel` |
| `actions.rerun` | Same as above | `/jobs/{id}/rerun` | `/jobs/{id}/actions/rerun` |
| `action.url` for retry stage | `GET /jobs/{id}/actions` (formerly `/stage-actions`) | `/jobs/{id}/retry-stage` | `/jobs/{id}/actions/retry-stage` |
| `ocr_job.detail_path`/`detail_url` | Task details | `/ocr/jobs/{ocr_id}` | `/jobs/{ocr_id}` |
| `raw_path`/`raw_url`, `images_base_*`, `images[].url`, image URLs in `content_with_absolute_image_urls` in the Markdown view | `GET /jobs/{id}/reader/markdown`, formerly `/markdown` | Same as above for Markdown | Same as above for Markdown |
| `markdown_path`/`markdown_url` in the Markdown view | Same as above | `/jobs/{id}/markdown/document` | `/jobs/{id}/reader/markdown` |
| Image URLs in the reading section | `GET /jobs/{id}/reader/regions` | `/jobs/{id}/markdown/images/...` | `/jobs/{id}/files/output/ocr/images/...` |
| `cover_url`, `thumbnail_url` (when a book ID exists) | Book list, book details | `/documents/{doc}/cover`, `/thumbnail` | `/documents/{doc}/files/cover.jpg`, `thumbnail.jpg` |
| Document's `source_pdf_url`, `cover_url`, `thumbnail_url` | `GET /documents`, `/documents/{doc}` etc. | `/documents/{doc}/source.pdf` (download), `/cover`, `/thumbnail` | `/documents/{doc}/files/source.pdf?download=1`, `files/cover.jpg`, `files/thumbnail.jpg` |
| `resource_path`/`resource_url` for each item in the artifact list | `GET /jobs/{id}/artifacts-manifest` | See table below | See table below |

For `resource_path` in the artifact list: The old `/artifacts/<name>` defaults to download, so the new link includes `?download=1`:

| Artifact Name | Old Address | New Address |
|---|---|---|
| `translated_pdf` | `/jobs/{id}/pdf` | `/jobs/{id}/files/output/translated.pdf` |
| `markdown_raw` | `/jobs/{id}/markdown?raw=true` | `/jobs/{id}/files/output/ocr.md` |
| `markdown_images_dir` | `/jobs/{id}/markdown/images/` | `/jobs/{id}/files/output/ocr/images/` |
| `markdown_bundle_zip` | `/jobs/{id}/artifacts/markdown_bundle_zip` | `/jobs/{id}/files/output/ocr.zip?download=1` |
| `normalized_document_json` | `/jobs/{id}/normalized-document` | `/jobs/{id}/files/internal/normalized-document.json` |
| `normalization_report_json` | `/jobs/{id}/normalization-report` | `/jobs/{id}/files/internal/normalization-report.json` |
| Intermediate files with new filenames (e.g., `typst_source`, `pipeline_summary`...) | `/jobs/{id}/artifacts/<name>` | `/jobs/{id}/files/internal/<new_filename>?download=1`, where the new filename is according to the table in section 3.1 |

## 2. New Address, but with a Slight Difference

| Field | Old Address | New Address | Difference |
|---|---|---|---|
| `normalized_document_url`, `normalized_document.*`, `normalization_report_url`, `normalization_report.*` | `/jobs/{id}/normalized-document`, `/normalization-report` | `/jobs/{id}/files/internal/normalized-document.json`, `normalization-report.json` | Content is the same. In multi-user mode, `internal/` is only accessible to administrators, but old addresses are still accessible to website users. This difference is irrelevant in single-user mode. |
| `markdown_url`, `markdown.json_path`/`json_url`, `actions.open_markdown` | `/jobs/{id}/markdown` (`{code, data: {content, raw_url, ...}}`) | `/jobs/{id}/reader/markdown` | The new address returns the Markdown view, which includes more fields (e.g., `images`, `content_with_absolute_image_urls`), and there is no outer `{code, data}` layer. The frontend only displays it as a link and opens it in a new tab without parsing. This was also the default for book details. |

## 3. Not Changing These

| Field | Reason for Not Changing |
|---|---|
| `manifest_path`/`manifest_url` (`/artifacts-manifest`), `actions.open_artifacts` (`/artifacts`), `links.artifacts_*`, `links.artifacts_manifest_*` | The new `/jobs/{id}/files` returns a different structure. The frontend will implement this change in a future iteration. |
| `source_pdf`'s `resource_path` in the artifact list (`/artifacts/source_pdf`) | The original document is located under the book (`/documents/{doc}/files/source.pdf`), but the task list may not always have the book ID. This will be moved along with `/files` in a future iteration. |
| `cover_url` and `thumbnail_url` for books without a book ID (`/library/books/{id}/cover`) | The new address only supports books with a book ID. Old books without a book ID will continue to use the old address. |

## 4. Frontend Tasks

- Section 1: The frontend should automatically follow the new links returned, without modification.
- Section 2: Please review.
  - The fields in `normalized_document_url` are used in the developer panel.
  - `markdown.json_url` is only used for display and opening.
- Are there any fields where the frontend currently constructs the path (e.g., using `/pdf` to determine the type)? If so, please inform the backend, and we will not change these fields.

## 5. Frontend Confirmation (2026-10-17)

The frontend team reviewed how each field is used and confirmed that "yes, all fields can be replaced with the new addresses according to the list," and that there are no instances where the old path is explicitly parsed. They specifically noted two points that are met in the implementation:
- **Directory entries in the artifact list** (`job_root`, `translations_dir`, `provider_raw_dir`, etc.): The frontend skips these based on `artifact_kind` being `dir` or a path ending in `/`.
  These entries do not have new filenames, and the links are still the old `/artifacts/<name>`. `?download=1` is not added, and `artifact_kind` has not been modified.
- **The `raw_url` is always available when the Markdown is ready:** When downloading Markdown, the frontend follows this order: `raw_url` → `raw_path` → `markdown_url`.

## 6. Implementation

Branch: `refactor/api-new-links` (following `refactor/crate-library`).

- **New address construction function in `retain-core`:** A new file `models/view/file_paths.rs` was added. The task details, book details, Markdown view, and document list all use this function to avoid duplicated code.
- **`internal/` filename mapping moved:** The mapping between new filenames and artifact names was previously located in `files/downloads/catalog.rs` in the task bundle.
  The `resource_path` for the artifact list is constructed in `retain-core` and uses this table. Therefore, it was moved to `RETAIN_CORE_JOB_INTERNAL_FILES` in `retain-core`, and the file export still retrieves it from the same location.
- **Two fields were also changed:** `links.events_*` → `/progress/events`, `links.cancel_*` → `/actions/cancel`.
  - These fields are returned during task creation and in the `links` section of the task details.
  - They were initially omitted from the initial draft of the list.
  - The new and old addresses use the same handling function, and the frontend does not read these fields.
  - They have been added to section 1 of the list.
- **`file-responses.txt` snapshot regenerated:** 102 lines were changed, all related to link fields. Each new line represents a new address. The content, status code, and download filename have not changed.
- All hardcoded old links in the 12 tests were replaced with new links. Tests that intentionally request the old address to verify that it still works have not been modified.
- The return examples in `backend/api/docs/api-spec/`, `OCR_Service_API.md`, and `docs/api/` have been updated. The API documentation (which still refers to the old address) has not been modified.
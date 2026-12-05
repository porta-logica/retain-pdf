> English translation of [docs/api/07-产物下载/01-下载总览.md](../../../../../docs/api/07-产物下载/01-下载总览.md). The Chinese original is authoritative.

# Download Overview

All files are located at two address types: **job files** `/jobs/{job_id}/files/…` and **document files**
`/documents/{document_id}/files/…`. The filenames are always in the format "content.extension", making it easy to identify the file type.
All old file addresses were permanently removed on 2026-10-18 (returning a `404` error). This page includes a reference table for mapping old to new URLs to assist with updating existing code.

The rationale behind these changes and the complete mapping of old to new URLs can be found at
[Task and File Interface Reorganization](../../ops/planning/api-reorg/20261015-Organize%20Job%20and%20File%20APIs.md).
Status codes, content types, download filenames, and caching headers are documented in `backend/api/docs/file-responses.txt`.

File links returned in task details, book details, document lists, and Markdown views (e.g., `pdf_url`, `markdown.raw_url`, `bundle_url`,
`cover_url`, `source_pdf_url`, and resource URLs in product lists) have been updated to these new addresses as of 2026-10-17.
To initiate a default download (including a bundled archive, original PDF, and intermediate products), append `?download=1` to the URL.
Links in product lists and product manifests (e.g., `manifest_path`/`manifest_url`, `links.artifacts_*`, `links.artifacts_manifest_*`, `actions.open_artifacts`)
have also been changed to `/jobs/{id}/files` (see [Migrating Product Manifest Links to File Manifests](../../ops/planning/api-reorg/20261017-change-artifact-manifest-links-to-file-list.md).
When the book ID is known, the `source_pdf` entry in the product manifest will be `/documents/{doc}/files/source.pdf?download=1`.
If the book ID is not known, the following fields will be set to `null`: `cover_url` and `thumbnail_url`, the `source.url` field in `/files` will be an empty string, and `ready` will be `false`
(as of 2026-10-18; only tasks with original files will be registered as books, and this only occurs when the original file is missing from the task).
The field names have not changed; only the values have. The structure returned by `/files` is different from the now-deleted `/artifacts` and `/artifacts-manifest` endpoints, so code that parses these links must be updated to use the `/files` structure.
A detailed mapping of each field is available at [Mapping Old Links to New Addresses](../../ops/planning/api-reorg/20261017-replace-return-links-with-new-URL-list.md).

## General Conventions

- By default, files open in the browser (`Content-Disposition: inline`), and the filename is included so that the "Save As" name is correct.
  Appending `?download=1` forces a direct download (`attachment`).
- Only the `download`, `dpi` (for Word documents and page previews), `width` (for page previews), `watermark` (for translated/side-by-side PDFs and Word documents), and `version`
  (the original version of the document, used by the frontend when reading the original document; this is only for browser caching and is not checked by the backend) query parameters are recognized.
  All other parameters return a `400` error with the message ``unknown field `<name>`, expected one of ... in the query string`` (only the name is returned, not the value), and this applies to tasks, books, and their associated files. As of 2026-11-24, unknown parameters will be silently ignored.
- Files marked as "on-demand" are generated only on the first request, which may be slower. The file is only generated once even if multiple requests are made concurrently, and subsequent requests will use the cached version.
  The cache is based on the input recorded *before* generation starts (size, modification time, inode). If the input changes (e.g., due to re-rendering or a local re-run with a changed `translated.pdf`), the file is regenerated.
  If the input changes during generation, the result is based on the input at the time of the request, and the file will be regenerated on the next request (as of 2026-10-19).
- Generation has time limits: page previews, covers, and thumbnails have a 60-second limit, side-by-side PDFs have a 120-second limit, and Word documents have a 600-second limit. If the timeout is reached, the entire generation process is terminated,
  resulting in a `500` error with the message `<name> builder timed out` (page preview: `page-preview`, cover/thumbnail: `book-image`, side-by-side PDF: `side-by-side`, Word: `layout-docx`).
  The allocated generation resources are released, preventing them from blocking other file requests (page previews, covers, and thumbnails also have a time limit as of 2026-10-19).
- If a task does not exist, a standard `404` error is returned with an empty `error.details` object and the message `job not found: …`.
- If a filename is incorrect, or if a particular file does not exist, a standard `404` error is returned with the message `no such file: …` and an empty `details` object.
- If a task exists but the file has not yet been generated (e.g., the task is still running, or a particular step has not been completed), a `404` error is returned with `error.details.reason = "not_ready"`.
  The message consistently indicates that `<name> not ready`, where `<name>` is the missing file (as of 2026-10-19; previously, the wording varied, and the `reason` field was not present):

  | Request | Missing File | Message |
  |---|---|---|
  | `output/translated.pdf`, `pages/{page}.jpg` | Translated PDF | `translated.pdf not ready` |
  | `output/side-by-side.pdf` | Original/Translated PDF | `source.pdf not ready` / `translated.pdf not ready` |
  | `output/translated.docx` | Translated Word document; Task hasn't output directory / Original PDF | `translated.docx not ready` / `source.pdf not ready` |
  | `output/ocr.md`, `output/ocr.zip` | Original Markdown | `ocr.md not ready` (`ocr.zip not ready` if the zip archive hasn't been registered) |
  | `output/ocr/images/{path}` | Markdown image directory | `ocr/images not ready` (if the directory exists but the image is missing, a standard 404 error is returned) |
  | `output/all.zip` | Task has not succeeded (e.g., queued, running, failed, or canceled) | `all.zip not ready` |
  | `internal/{name}` | This intermediate product | `{name} not ready`, e.g., `typst/render.pdf not ready` |

  The `all.zip` archive is only provided for successful tasks. Previously, if the task failed, a `409 job is not finished successfully` error was returned. This has been changed to the above `404` + `not_ready` error, consistent with other files, as of 2026-10-19.
- During a "local re-run" (re-rendering or re-processing), the `translated.pdf` file will also have the `not_ready` status described above. If the re-run fails (e.g., due to a failure or cancellation), the previous PDF will be restored, and it will still be available for download.
- Clients only check the `error.details.reason` field to determine whether a "task is missing" or "not ready" without parsing the error message text. The rules are documented at
  [Error Conventions](../00-Conventions/02-Authentication%20and%20Errors.md#还没产出404).

## Job Files

```http
GET /api/v1/jobs/{job_id}/files
GET /api/v1/jobs/{job_id}/files/output/{name}
GET /api/v1/jobs/{job_id}/files/pages/{page}.jpg
GET /api/v1/jobs/{job_id}/files/internal/{name}
```

These are grouped based on "who they are for":

| Group | For | Multi-user mode |
|---|---|---|
| `output/` | Users: download, view in browser | Website account available (for own tasks) |
| `pages/` | Interface: preview images of translated pages | Website account available (for own tasks) |
| `internal/` | Debugging | **Only for administrators**; requests from website accounts return `403`, and this group is not listed in the manifest |

### `output/`: Finished Products

| Filename | Content | On-demand generation |
|---|---|---|
| `translated.pdf` | Translated PDF |  |
| `side-by-side.pdf` | Side-by-side PDF (original and translated) | Yes |
| `translated.docx` | Translated Word document; `?dpi=` selects background clarity (72-300) | Yes |
| `ocr.md` | Original Markdown (OCR result, **not the translation**) |  |
| `ocr.zip` | Original Markdown + images | Yes |
| `ocr/images/{path}` | Images referenced in the Markdown; tasks that reuse an OCR task retrieve images from the output of the OCR task (the `asset_urls` in `reader/regions` point to this location) |  |
| `all.zip` | Complete product archive (only for successful tasks) | Yes |

- `side-by-side.pdf`: Generated from the original PDF and the translated PDF, cached in the task's `artifacts/{job_id}-side-by-side.pdf`. The original text is on the left, and the translation is on the right, for each page.
  The page count takes the maximum of the two, and any missing pages are left blank. The download filename is `{job_id}-side-by-side.pdf`.
- `all.zip` includes the translated PDF, and if the Markdown is available, it also includes `markdown/full.md` and `markdown/images/**`.

**Watermark** (as of 2026-11-20): The `translated.pdf`, `side-by-side.pdf`, and `translated.docx` files include a "logo + RetainPDF" watermark in the bottom right corner of each page (light gray, semi-transparent; in PDF format, it is a vector graphic and does not include text, so it is not copied or searchable as "RetainPDF").
Use the `?watermark=0` (or `false` or `off`) parameter to request a version without a watermark.
The version with the watermark is a separate file generated on demand during download (cached in the task's `artifacts/`) and takes slightly longer to generate for the first request. The generated product itself and the `pages/` preview images do not include a watermark.
**The translated text is also loaded from `translated.pdf` when displayed in the reading view, and `?watermark=0` must be included** (otherwise, the bottom right corner of the page will have a watermark). The translated PDF included in the `all.zip` archive does not have a watermark.

### Range Downloads

`output/translated.pdf` and the book's `source.pdf` support HTTP Range requests, allowing PDF.js to load pages on demand using a URL pattern instead of fetching the entire PDF as an `ArrayBuffer`.
The machine must have `qpdf` installed to create a linearized `*.linearized.pdf` (120-second timeout) for the first download; otherwise, the original PDF is served.

```http
GET /api/v1/jobs/{job_id}/files/output/translated.pdf
X-API-Key: your-rust-api-key
Range: bytes=0-65535
```

```http
206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 0-65535/12345678
Content-Length: 65536
Content-Type: application/pdf
```

When making cross-origin requests (from sources listed in [Allowed Origins](../00-Conventions/05-Health%20Checks%20and%20CORS.md#单机模式的来源和主机)), all response headers are exposed, including `Accept-Ranges`,
`Content-Range`, `Content-Length`, `Content-Disposition`, `ETag`, and `X-Job-Id`.

The frontend can first request a preview image of the first page to enable fast loading, and then load the PDF.js library in the background.

### Chunked Markdown Downloads

`output/ocr.md` is served as `text/markdown; charset=utf-8` from a file stream (not read entirely into memory), and includes `Accept-Ranges: bytes` and an `ETag` calculated based on size and modification time.
A `Range: bytes=<start>-<end>` request returns a `206` status code and a `Content-Range: bytes <start>-<end>/<total>` header. The reading application uses this to page through the document: it requests the first chunk,
renders it, and then requests the next chunk when the user scrolls down. There is no separate cursor interface; the `Content-Range` header provides the total size.

The byte offset is independent of the text structure, and the client must handle the following two things:

- **Character Boundaries**: A chunk may end in the middle of a multi-byte UTF-8 character. Use `TextDecoder(..., { stream: true })` to continuously decode, carrying the incomplete character to the next chunk.
  Do not decode each chunk individually.
- **Line Boundaries**: A chunk may end in the middle of a line, potentially splitting a code block, table row, or formula. Keep the text after the last newline and append it to the beginning of the next chunk for rendering.

Compare the `ETag` for each chunk. The published Markdown is written once in a pipeline, and there is currently no path to modify it in place, so the offset is stable - but this is a characteristic of the task's lifecycle today.
If the `ETag` changes after reading a chunk, it means the offset belongs to a different version, and the process should start from 0. Otherwise, the two versions will be concatenated. `If-Range` can also be used.

### `pages/`: Previews

`pages/3.jpg` is the translated page 3 (page numbers start at 1). The parameters are `?width=` (240-2400, default 1200) and `?dpi=` (≤300).
When the translated PDF is re-rendered (e.g., during a local re-run or re-processing), the image at the same URL will change: the backend will detect that the translated PDF is different from the one used to generate the page image, and will re-render it.
The response includes `Cache-Control: private, max-age=0, must-revalidate`, and the browser asks for the image using the `ETag` or `Last-Modified` header each time; if the image has not changed, a `304` response is returned.
If the page number exceeds the total number of pages (the `page_count` in the `files` manifest), a 404 error is returned with the message `no such file: pages/N.jpg`, similar to `pages/0.jpg`, and the rendering process is not triggered.
The original page for a book is at `/documents/{document_id}/files/pages/{page}.jpg`. The original text of the book may change (in a single-machine environment, after submitting changes to the Agent document, the book will be updated to a new version), and the backend will re-render the page image if it detects that the original text is different from the one used to generate the image. The response headers are the same as for translated pages: `Cache-Control: private, max-age=0, must-revalidate` (previously, the value was `max-age=86400` for the original images, but the browser continued to use the old image).
A 404 error is also returned if the page number is out of range.

Preview images are cached in the task's `artifacts/` directory, and a nearby `<filename>.inputs.json` file records the size, modification time, and inode used for generation.

### `internal/`: Intermediate Products (Only for Administrators)

`normalized-document.json`, `normalization-report.json`, `render-config.json`,
`translation-manifest.json`, `translation-checkpoint.json`, `translation-requests.jsonl` (translation request log, including complete prompts and model responses), `translation-diagnostics.json`,
`translation-debug-index.json`, `pipeline-summary.json`, `events.jsonl`, `typst/source.typ`,
`typst/render.pdf`, `ocr-provider/result.json`, `ocr-provider/raw.zip`. When downloading, the forward slashes in the filename are replaced with hyphens.

### File Manifest

The `GET /jobs/{job_id}/files` endpoint returns the following JSON:

```json
{
  "job_id": "…",
  "attempt": 1,
  "source": {
    "name": "source.pdf",
    "url": "http://…/api/v1/documents/<document_id>/files/source.pdf",
    "content_type": "application/pdf",
    "ready": true,
    "on_demand": false,
    "size_bytes": 329,
    "updated_at": "2026-10-17T08:00:00Z",
    "stage": "upload"
  },
  "output": [
    {
      "name": "translated.pdf",
      "url": "http://…/api/v1/jobs/…/files/output/translated.pdf",
      "content_type": "application/pdf",
      "ready": true,
      "on_demand": false,
      "size_bytes": 329,
      "updated_at": "2026-10-17T08:05:00Z",
      "stage": "rendering"
    }
  ],
  "pages": { "url_template": "http://…/api/v1/jobs/…/files/pages/{page}.jpg", "page_count": 12 },
  "internal": [ "…this field is only available for administrators and in single-machine mode…" ]
}
```

- `ready`: Indicates whether the file is available; on-demand files indicate that all the necessary components for generation are available.
- `size_bytes`: Only available for files that are already on disk.
- `updated_at` and `stage`: The update time and generation stage of the product (added as of 2026-10-17).
- `attempt`: The number of times the job has been run (incremented for re-runs and retries; added as of 2026-10-17).
- `source`: The original PDF (added as of 2026-10-17). It is a file for a book, and if the book ID is known, it points to `/documents/{document_id}/files/source.pdf`.
  If the book ID is not known, the fields `url`, `ready`, are set to empty string and `false` respectively.
- The following items are intentionally excluded from the manifest compared to the previously deleted `/artifacts-manifest` endpoint:
  - `layout_json`: This is the same file as `internal/ocr-provider/result.json`.
  - Directories (e.g., `job_root`, `translations_dir`, `provider_raw_dir`, Markdown image directory): These are not downloadable; requests will return a `409` error with `error.details.reason = "artifact_is_directory"` (as of 2026-11-24).

## Book Files

```http
GET /api/v1/documents/{document_id}/files
GET /api/v1/documents/{document_id}/files/{name}
GET /api/v1/documents/{document_id}/files/pages/{page}.jpg
```

| Filename | Content | On-demand generation |
|---|---|---|
| `source.pdf` | Original PDF |  |
| `cover.jpg` | Cover image (front page, width 900) | Yes |
| `thumbnail.jpg` | Thumbnail image (front page, width 360) | Yes |
| `pages/3.jpg` | Original page 3 (parameters are the same as the preview images for jobs) | Yes |

The cover image, thumbnail, and original pages are based on the freshness of the original text: if the original text changes (e.g., after submitting changes to the Agent document), the images are re-rendered (previously, the old images were used if they already existed).
All three have `Cache-Control: private, max-age=0, must-revalidate` (previously, the value was `max-age=86400` for cover and thumbnail images), and the browser asks for the image using the `ETag` or `Last-Modified` header each time; if the image has not changed, a `304` response is returned.
If the page number exceeds the total number of pages (the `page_count` in the `files` manifest), a 404 error is returned with the message `no such file: pages/N.jpg`, similar to `pages/0.jpg`, and the rendering process is not triggered.
The original page for a book is located at `/documents/{document_id}/files/pages/{page}.jpg`. If the original text of the book changes (in a single-machine environment, after submitting changes to the Agent document), the backend will re-render the page image if it detects that the original text is different from the one used to generate the image. The response headers are the same as for translated pages: `Cache-Control: private, max-age=0, must-revalidate`.
A 404 error is also returned if the page number is out of range.

Preview images are cached in the task's `artifacts/` directory, and a nearby `<filename>.inputs.json` file records the size, modification time, and inode used for generation.

The book does not exist: a standard `404` error is returned with the message `document not found: …`.
The book record exists, but it cannot be read from the database: a `500` error is returned (the message does not indicate that the book does not exist).
The book exists, but the original PDF is not on disk (`source pdf missing on disk for document: …`): a standard `404` error is returned, but it **does not** include `not_ready`: the original PDF for a book should already be present on disk, so it will not be "generated later."

## Deprecated Old Addresses (2026-10-18)

The following old addresses have been permanently removed and will return a `404` error. This table is provided for reference when updating existing code.

| Old Address | New Address |
|---|---|
| `/jobs/{id}/pdf` | `/jobs/{id}/files/output/translated.pdf` |
| `/jobs/{id}/pdf/side-by-side` | `…/files/output/side-by-side.pdf` |
| `/jobs/{id}/docx` | `…/files/output/translated.docx` |
| `/jobs/{id}/markdown?raw=true` | `…/files/output/ocr.md` |
| `/jobs/{id}/markdown/images/{path}` | `…/files/output/ocr/images/{path}` |
| `/jobs/{id}/download` | `…/files/output/all.zip` |
| `/jobs/{id}/preview/pages/{page}?kind=translated` | `…/files/pages/{page}.jpg` |
| `/jobs/{id}/preview/pages/{page}?kind=source` | `/documents/{doc}/files/pages/{page}.jpg` |
| `/jobs/{id}/cover`、`/thumbnail`；`/library/books/{id}/cover`、`/thumbnail`；`/documents/{doc}/cover`、`/thumbnail` | `/documents/{doc}/files/cover.jpg`、`thumbnail.jpg` (The cover image URL and thumbnail URL for a task can be found in the details section under `cover_url` and `thumbnail_url` respectively.) |
| `/documents/{doc}/source.pdf` | `/documents/{doc}/files/source.pdf` |
| `/jobs/{id}/normalized-document`、`/normalization-report` | `…/files/internal/normalized-document.json`、`normalization-report.json` |
| `/jobs/{id}/artifacts`、`/artifacts-manifest` | `/jobs/{id}/files` |
| `/jobs/{id}/artifacts/{artifact_key}` | Determined by the group and filename as described above. |
| `/ocr/jobs/{id}/artifacts*`、`/normalized-document`、`/normalization-report` | `/jobs/{id}/files`、`…/files/internal/normalized-document.json`、`normalization-report.json` |

`/jobs/{id}/markdown` (without `raw`, returns JSON) and `/markdown/document` are not files; they belong to the "reading" category and are now located at `/jobs/{id}/reader/markdown`.
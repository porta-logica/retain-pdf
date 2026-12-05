> English translation of [docs/api/12-阅读/01-阅读接口.md](../../../../../docs/api/12-阅读/01-阅读接口.md). The Chinese original is authoritative.

# Reading Interface

This section describes the API endpoints used for reading pages (and other reading hosts). This content was merged from `backend/api/docs/api-spec/reader-read-model.md`, `artifacts.md`, and `docs/core/api/index.md` (sections 7 and 8) on 2026-11-24. The structure of the returned data conforms to the contract defined in [`contracts/reader-data.v1.schema.json`](../../../../../contracts/reader-data.v1.schema.json).

Reading hosts should only use the public API endpoints and the structured return format. **Do not** access task directories, relative paths to artifacts, checkpoints, raw results or credentials from the service provider; nor should you handle errors based on `message` text; instead, check `error.code`.

## Which Endpoint to Use

| What is Needed                      | Endpoint                                            | Return Type        | Description                                                                                                                                       |
|------------------------------------|------------------------------------------------------|--------------------|---------------------------------------------------------------------------------------------------------------------------------------------------|
| Current snapshot of a task          | `GET /api/v1/jobs/{job_id}`                          | Task details       | Specify the `job_id` to retrieve the snapshot of that specific task; do not use this endpoint to retrieve snapshots of tasks related to a different book. |
| Artifact links                     | Task details, `artifacts` field                     | `ArtifactLinksView` | See "Artifact Links" below. Use `ready` status and the returned links to determine availability, not filenames.                           |
| File list                           | `GET /api/v1/jobs/{job_id}/files`                      | `JobFilesView`     | See [Download Overview](../07-Artifact%20Downloads/01-Download%20Overview.md).                                                                                                 |
| Markdown (JSON)                   | `GET /api/v1/jobs/{job_id}/reader/markdown`          | `MarkdownDocumentView`| See below.                                                                                                                                     |
| Raw Markdown, read by paragraph   | `GET /api/v1/jobs/{job_id}/files/output/ocr.md`      | Raw text           | Supports `Range` and `ETag`. See [Download Overview](../07-Artifact%20Downloads/01-Download%20Overview.md#长-markdown-分段读).                                     |
| Corresponding regions of original and translated text | `GET /api/v1/jobs/{job_id}/reader/regions`        | `ReaderRegionsView` | See below.                                                                                                                                     |
| PDF page count and dimensions     | `GET /api/v1/jobs/{job_id}/reader/metadata`         | `ReaderMetadataView`| See below.                                                                                                                                     |
| Side-by-side reading                | `progress/layout`, `progress/pages/{page}`, `progress/stream` |                    | See [Side-by-side reading](../02-Progress%20Events/04-Live%20Translation.md).                                                                                         |

The book itself (original PDF, cover, original page previews) is located at `/documents/{document_id}/files/…`. See [Download Overview](../07-Artifact%20Downloads/01-Download%20Overview.md#书的文件).

## Identity and Coordinates

- `document_id` is the stable identifier for a book in the library; the task history is associated with it. `job_id` refers to a specific task snapshot.
- `item_id` is normalized by the backend: The same `item_id` refers to the same region in the region list, the layout in side-by-side reading, or a snapshot of a page in side-by-side reading.
- For `reader/regions`, `source.page` and `translated.page` **start from 1**. The bounding box is `[x0, y0, x1, y1]` in `pdf_point` units, with the origin at the `top_left` corner.
- For side-by-side reading, `page_idx` **starts from 0**, and the bounding box is also in PDF points, with the origin at the top-left corner. Only convert once at the UI boundary; do not mix these.
- For `reader/metadata`, the dimensions refer to the **visible page** (consistent with PDF.js `scale=1` viewport): the non-empty intersection of CropBox and MediaBox, including inherited page boxes, rotation, and the user unit of the current page. If the crop box is empty or invalid, use the MediaBox. Region coordinates are relative to the top-left corner of the visible page; do not subtract the CropBox offset again, nor scale based on the uncropped MediaBox.

## Regions: `reader/regions`

```json
{
  "items": [
    {
      "item_id": "p001-b0003",
      "source": { "page": 1, "bbox": [59, 176, 304, 445], "unit": "pdf_point", "origin": "top_left", "text": "…" },
      "translated": { "page": 1, "bbox": [59, 176, 304, 445], "unit": "pdf_point", "origin": "top_left", "text": "…" },
      "markdown": "…",
      "region_type": "text",
      "status": "translated",
      "asset_ids": [],
      "asset_urls": [],
      "reading_order": 3,
      "sub_type": "body"
    }
  ]
}
```

- The backend provides normalized original text blocks and published translations, so the reading page does not need to parse OCR or translation artifacts. The frontend uses `item_id` to map the translation to the original text block, and `text` / `markdown` is used directly for copying.
- `items` are sorted by `(source.page, reading_order)`, with only original text blocks interspersed.
- `sub_type`: Normalized document subtype (`body`, `heading`, `title`, `page_number`, `reference_entry`, `figure_caption`, `image_body`, `display_formula`, etc.; values depend on the OCR provider); `heading_level` (1-6) is only present for heading blocks.
- `continuation_group_id`: Used for segments that span blocks and pages during translation. In this case, `translated.text` is the entire segment, while `translated_block_text` is the portion assigned to this block.
- `asset_ids` / `asset_urls`: The image referenced by this block; `asset_urls` refers to `files/output/ocr/images/…`; tasks that reuse OCR are also linked under their own `job_id`.
- Tables (starting 2026-11-22): When a task is created, if `translation.tables` is selected as `translate`, the table agent translates the entire table. In this case, the `translated.text` and `markdown` for this block are the HTML of the entire translated table (`<table>…</table>`), `status` is `translated`; the position remains the same as the original (the `translated.bbox` is the same as `source.bbox`). For tables that have not been translated, or for original tables, or for tables with unreliable structure that were not sent, the value is still `source_only`. The reading endpoint uses the `tables.v1.json` file in the translation directory. The ETag changes after the table is translated.
- Caching (starting 2026-11-03): Responses include a weak ETag (`W/"…"`) and `Cache-Control: private, no-cache`. If you send the previous ETag (`If-None-Match`) and the normalized document, translated files, OCR images, and server version have not changed, you will receive a `304` (Not Modified) without any data. If the task is re-translated or re-identified, the ETag will change. Browsers typically perform this behavior by default with `fetch`. The backend keeps the results of the most recently calculated books in memory. Responses larger than 8KB are still gzipped (see [Response Format](../00-Conventions/01-Response%20Format.md#压缩)).
- `GET /api/v1/jobs/{job_id}/reader/regions/{item_id}` for retrieving a single region has been removed as of 2026-11-14. To retrieve a single region, use `reader/regions`.

To open the reading page and jump to a specific region: `reader.html?job_id={job_id}&page_idx={source.page - 1}&block_id={item_id}`.

## Page Metadata: `reader/metadata`

```json
{
  "source": { "page_count": 533, "pages": [{ "page": 1, "width": 595, "height": 842 }] },
  "translated": { "page_count": 533, "pages": [{ "page": 1, "width": 595, "height": 842 }] }
}
```

Each side can be `null` (if the PDF for that side is not yet available). This information is used only for the overlay layer and does not indicate whether the PDF is accessible.

Regions and metadata are optional overlays. If retrieval fails, the already opened original PDF should not also fail; display an error message and continue reading.

## Markdown JSON View: `reader/markdown`

Used for reading and preview. Returns the published Markdown, with local `images/...` links replaced with absolute URLs, along with a list of images:

```json
{
  "job_id": "20260327190500-ef3456",
  "ready": true,
  "content": "# title … (published Markdown as is, images are relative paths images/page-1/imgs/chart.png)",
  "content_with_absolute_image_urls": "# title\n\n![Image](http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456/files/output/ocr/images/page-1/imgs/chart.png)\n",
  "markdown_path": "/api/v1/jobs/20260327190500-ef3456/reader/markdown",
  "markdown_url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456/reader/markdown",
  "raw_path": "/api/v1/jobs/20260327190500-ef3456/files/output/ocr.md",
  "raw_url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456/files/output/ocr.md",
  "images_base_path": "/api/v1/jobs/20260327190500-ef3456/files/output/ocr/images/",
  "images_base_url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456/files/output/ocr/images/",
  "images": [
    {
      "path": "images/page-1/imgs/chart.png",
      "url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456/files/output/ocr/images/page-1/imgs/chart.png",
      "content_type": "image/png",
      "size_bytes": 12345
    }
  ]
}
```

If the Markdown is not yet published, you will receive a `404` error with `error.details.reason = "not_ready"` (`markdown not ready`); a standard `404` error is returned if the task does not exist. The original file is `files/output/ocr.md`, and images are located at `files/output/ocr/images/{path}`. The old `GET /jobs/{job_id}/markdown` and `/markdown/document` endpoints were removed on 2026-10-18.

## Artifact Links: Task Details `artifacts`

The `artifacts` field ( `ArtifactLinksView`) in the task details provides a structured link for the frontend, and does not expose local paths; the `render_config_json` key contains the snapshot of the rendering configuration. The standalone `GET /jobs/{job_id}/artifacts` endpoint was removed on 2026-10-18; use `GET /jobs/{job_id}/files` for the file list.

```json
{
  "pdf_ready": true,
  "markdown_ready": true,
  "bundle_ready": true,
  "pdf_url": "/api/v1/jobs/20260327190500-ef3456/files/output/translated.pdf",
  "markdown_url": "/api/v1/jobs/20260327190500-ef3456/reader/markdown",
  "markdown_images_base_url": "/api/v1/jobs/20260327190500-ef3456/files/output/ocr/images/",
  "bundle_url": "/api/v1/jobs/20260327190500-ef3456/files/output/all.zip?download=1",
  "actions": {
    "open_job": {"enabled": true, "method": "GET", "path": "/api/v1/jobs/20260327190500-ef3456", "url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456"},
    "open_artifacts": {"enabled": true, "method": "GET", "path": "/api/v1/jobs/20260327190500-ef3456/files", "url": "…"},
    "download_pdf": {"enabled": true, "method": "GET", "path": "/api/v1/jobs/20260327190500-ef3456/files/output/translated.pdf", "url": "…"}
  },
  "pdf": {
    "ready": true,
    "path": "/api/v1/jobs/20260327190500-ef3456/files/output/translated.pdf",
    "url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456/files/output/translated.pdf",
    "method": "GET",
    "content_type": "application/pdf",
    "file_name": "paper-translated.pdf",
    "size_bytes": 1048576
  },
  "markdown": {
    "ready": true,
    "json_path": "/api/v1/jobs/20260327190500-ef3456/reader/markdown",
    "raw_path": "/api/v1/jobs/20260327190500-ef3456/files/output/ocr.md",
    "images_base_path": "/api/v1/jobs/20260327190500-ef3456/files/output/ocr/images/",
    "file_name": "full.md",
    "size_bytes": 18234
  },
  "bundle": {
    "ready": true,
    "path": "/api/v1/jobs/20260327190500-ef3456/files/output/all.zip?download=1",
    "method": "GET",
    "content_type": "application/zip",
    "file_name": "20260327190500-ef3456.zip",
    "size_bytes": null
  }
}
```

`actions` also includes `cancel`, `open_markdown`, `open_markdown_raw`, and `download_bundle`; `markdown` and `bundle` also have corresponding `*_url` values, which are omitted above.
The frontend reads the button status from `actions.*.enabled`, `artifacts.*.ready`, `artifacts_display[].ready`, and the `ready` status of each item in `/files`.

## Deprecated

The reading question answering endpoints (`/api/v1/ai/ask`, sessions, and public document operations) were removed on 2026-11-03 along with RetainPDF's own AI service.
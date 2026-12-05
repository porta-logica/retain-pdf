> English translation of [docs/core/rust_api/03-产物与下载.md](../../../../../docs/core/rust_api/03-产物与下载.md). The Chinese original is authoritative.

# Products and Downloads

> File access endpoints have been unified to `/jobs/{job_id}/files/…` and `/documents/{document_id}/files/…`.  The old endpoints, such as `/artifacts`, `/artifacts-manifest`, and `/pdf`, have been removed (returning a 404 error) as of 2026-10-18. This document has been updated to reflect the new endpoints.  See the "Download Overview" [../../api/07-产物下载/01-下载总览.md] for a comparison of the old and new endpoints.  A complete list of endpoints can be found in the "API Directory" [../../api/00-接口目录.md].

This document explains how to discover and download task products.

## File Listing

Main Endpoint:

- `GET /api/v1/jobs/{job_id}/files`

This is the official programmatic entry point (replacing the deprecated `/artifacts-manifest`, which has a different structure).  It lists files grouped into `output`, `pages`, and `internal`.

Common Fields:

- `name`
- `url`
- `content_type`
- `ready`
- `on_demand`
- `size_bytes`
- `updated_at`
- `stage`

Additionally, there are `source` (the original PDF, for books) and `pages.url_template`.  See the "Download Overview" [../../api/07-产物下载/01-下载总览.md] for details on these fields.

Recommended Workflow:

1. Query the `/files` endpoint.
2. Find the `name` of the target file.
3. Confirm that `ready=true`.
4. Use the `url` to download the file.

## Common Artifacts

- `source_pdf`
- `translated_pdf`
- `typst_source`
- `typst_render_pdf`
- `markdown_raw`
- `markdown_bundle_zip`
- `markdown_images_dir`
- `normalized_document_json`
- `normalization_report_json`
- `translation_manifest_json`
- `provider_result_json`
- `provider_bundle_zip`
- `pipeline_summary`
- `events_jsonl`

## Download Endpoints

Common download endpoints (`output/` group contains final products, `internal/` group contains intermediate products, accessible only to administrators for multiple users):

- `/files/output/translated.pdf`
- `/files/output/ocr.md`
- `/files/output/ocr.zip`
- `/files/output/all.zip`
- `/files/internal/normalized-document.json`
- `/files/internal/normalization-report.json`
- `/files/pages/{page}.jpg` (Preview image for translated pages; original pages are located at `/documents/{document_id}/files/pages/{page}.jpg`)

Markdown-Related Notes:

- `reader/markdown` returns a JSON wrapper.
- `files/output/ocr.md` returns the raw Markdown.
- `ocr.zip` (Markdown + images) is the most suitable package for direct download by the frontend.

Page-level preview images are used for the reader's initial loading:

- Returns `image/jpeg`.
- Translated pages, original pages (for books): `Cache-Control: private, max-age=0, must-revalidate` (Translated content is re-rendered, and original content changes when a new version is released.  Content is validated using `ETag` / `Last-Modified`).
  The cover and thumbnails of books also have this header, freshness is determined based on the original content (`retainpdf-files`'s `derived_artifacts/freshness.rs`).
- Returns 404 ("no such file: pages/N.jpg") if the page number exceeds the total number of pages.
- Returns an `ETag`.
- Cached in the `artifacts/` directory under the job.

## Four Layers

From a backend perspective, there are four layers:

- `provider raw`
- `normalized`
- `published artifact`
- `download API`

Do not treat the directory structure as a public contract.

## Troubleshooting

If a button is disabled, check the following:

- `actions.*.enabled`
- `artifacts.*.ready`
- The `ready` status for each item in `GET /jobs/{job_id}/files`.

If a download fails, check the following:

- `failure`
- `runtime`
- `log_tail`
- `progress/events`
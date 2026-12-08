> English translation of [docs/core/rust_api/03-产物与下载.md](../../../../../docs/core/rust_api/03-产物与下载.md). The Chinese original is authoritative.

# Artifacts and Downloads

> File endpoints have been unified under `/jobs/{job_id}/files/…` and `/documents/{document_id}/files/…`; the old addresses `/artifacts`, `/artifacts-manifest`, `/pdf` and so on were deleted on 2026-10-18 (they return 404), and this document has been changed to the new addresses. For a mapping of old to new, see [Download overview](../../api/07-Artifact%20Downloads/01-Download%20Overview.md); for all endpoints, see [Endpoint catalog](../../api/00-API%20Index.md).

This document covers how job artifacts are discovered and downloaded.

## File list

Main endpoint:

- `GET /api/v1/jobs/{job_id}/files`

It is the official machine discovery entry point (it replaces the deleted `/artifacts-manifest`, with a different response structure). It lists files in three groups: `output`, `pages`, `internal`.

Common fields of each item:

- `name`
- `url`
- `content_type`
- `ready`
- `on_demand`
- `size_bytes`
- `updated_at`
- `stage`

There are also `source` (the original PDF, the book's file) and `pages.url_template`. For field details, see [Download overview](../../api/07-Artifact%20Downloads/01-Download%20Overview.md).

Recommended flow:

1. First query `/files`
2. Find the target file's `name`
3. Confirm `ready=true`
4. Then use `url`

## Common artifacts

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

## Download entry points

Common download endpoints (the `output/` group is finished products, the `internal/` group is intermediate artifacts, available only to admins in multi-user mode):

- `/files/output/translated.pdf`
- `/files/output/ocr.md`
- `/files/output/ocr.zip`
- `/files/output/all.zip`
- `/files/internal/normalized-document.json`
- `/files/internal/normalization-report.json`
- `/files/pages/{page}.jpg` (translated page preview image; original pages are at `/documents/{document_id}/files/pages/{page}.jpg`)

Notes on Markdown:

- `reader/markdown` returns a JSON wrapper
- `files/output/ocr.md` returns raw Markdown
- `ocr.zip` (Markdown + images) is the package best suited for direct download by the frontend

Page-level preview images serve as the reader's first-screen fallback:

- Returns `image/jpeg`
- Translated pages and original pages (book): `Cache-Control: private, max-age=0, must-revalidate` (the content changes after the translation is re-rendered or the original is replaced with a new version, so it relies on `ETag` / `Last-Modified` validation);
  book covers and thumbnails use this header too, with freshness judged by the original's stamp (`derived_artifacts/freshness.rs` in `retainpdf-files`)
- A page number beyond the total page count returns 404 `no such file: pages/N.jpg`
- Returns `ETag`
- Cached per job under `artifacts/`

## Four-layer boundary

Externally, the backend is seen as four layers:

- `provider raw`
- `normalized`
- `published artifact`
- `download API`

Do not treat the directory structure as a public contract.

## Troubleshooting entry points

If a button is not clickable, first check:

- `actions.*.enabled`
- `artifacts.*.ready`
- `ready` of each item in `GET /jobs/{job_id}/files`

If a download fails, check first:

- `failure`
- `runtime`
- `log_tail`
- `progress/events`

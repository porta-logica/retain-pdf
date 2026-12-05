> English translation of [docs/core/rust_api/06-产物清单与下载.md](../../../../../docs/core/rust_api/06-产物清单与下载.md). The Chinese original is authoritative.

# Product List and Download

> File interfaces have been unified to `/jobs/{job_id}/files/…` and `/documents/{document_id}/files/…`; the old addresses such as `/artifacts`, `/artifacts-manifest`, and `/pdf` were removed on 2026-10-18 (returning 404). This document has been updated to reflect the new addresses. See the [Download Overview](../../api/07-Artifact%20Downloads/01-Download%20Overview.md) for a comparison of the old and new addresses. The complete list of interfaces is available in the [Interface Directory](../../api/00-API%20Index.md).

Let's start with the boundaries:

- `provider raw`
- `normalized`
- `published artifact`
- `download API`

This document primarily focuses on the last two:

- `published artifact`
- `download API`

The responsibilities of the Rust side for the first two are described in:

- [10-Rust Side Artifact Boundary.md](10-Rust%20Artifact%20Boundary.md)

## 1. Why a Product List is Necessary

The task directory is an internal implementation detail of the backend and may be subject to change in the future.

Therefore, the frontend or external clients should not rely on:

- The existence of anything under `rendered/`
- The existence of anything under `md/`
- The stability of `ocr/unpacked/`

Currently, the official and stable source of truth is the stable product registration table in the database, which is exposed through the `/files` product list.

## 2. Main Interface

`GET /api/v1/jobs/{job_id}/files`

The old `/artifacts-manifest` (including the `/ocr/jobs/{job_id}/artifacts-manifest` for OCR subtasks) has been removed. The structure returned by `/files` is different.

## 3. What Does It Return?

It lists the files for this task in three groups: `output`, `pages`, and `internal`. Each entry includes:

- `name`
- `url`
- `content_type`
- `ready`
- `on_demand`
- `size_bytes`
- `updated_at`
- `stage`

It also includes `source` (the original PDF, for document files), `attempt`, and `pages.url_template`. See the [Download Overview](../../api/07-Artifact%20Downloads/01-Download%20Overview.md) for details on the fields.

The frontend should primarily use:

- `name`
- `ready`
- `url`

The `artifacts` section in the details interface is suitable for quickly determining the button state. The `/files` interface should be used for complete machine-readable access.

## 4. Common `artifact_key` Values

Common values currently include:

- `source_pdf`
  - If the request includes `ocr.page_ranges` and uses local upload, this points to the subset PDF generated within the task.
- `translated_pdf`
- `typst_source`
- `typst_render_pdf`
- `markdown_raw`
- `markdown_images_dir`
- `markdown_bundle_zip`
- `normalized_document_json`
- `normalization_report_json`
- `layout_json`
- `translation_manifest_json`
- `provider_bundle_zip`
- `provider_result_json`
- `pipeline_summary`
- `events_jsonl`
  - This is an export of the event stream logged during the task execution and is suitable for debugging (located at `files/internal/events.jsonl`).

It's important to distinguish the semantics:

- `provider_result_json` / `provider_bundle_zip`
  belong to `provider raw`
- `normalized_document_json` / `normalization_report_json`
  belong to `normalized`
- `markdown_raw` / `markdown_bundle_zip` / `translated_pdf`
  belong to `published artifact`

And the interfaces `/files/output/…` and `/files/internal/…` belong to the `download API`. The mapping between the filename under `internal/` and the `artifact_key` is defined in `JOB_INTERNAL_FILES` (`backend/packages/retainpdf-files/src/links.rs`).

For creating PDFs, the frontend should not perform local synthesis. Instead, it should directly call:

- `GET /api/v1/jobs/{job_id}/files/output/side-by-side.pdf`
- Returns `application/pdf`
- The backend reads the original PDF and the final translated PDF, generates, and caches
  `jobs/{job_id}/artifacts/{job_id}-side-by-side.pdf`
- Each page shows the original text on the left and the translation on the right. If the number of pages is different on both sides, the output will have the maximum number of pages, with the missing side left blank.
- If the original PDF or the translated PDF is not ready, it returns a `404`.

## 5. Recommended Reading Method

The frontend or scripts should not guess the file location based on the directory structure. Instead, they should:

1. Request `/files`
2. Find the `name` of the target file
3. Check `ready`
4. Use the `url`

`output/ocr.zip` is the most suitable Markdown package for direct download by the frontend:

- It only contains `markdown/full.md`
- It only contains `markdown/images/**`
- It does not contain the original PDF
- It does not contain the translated PDF
- It does not contain the provider bundle
- It does not contain other debugging JSON files

The old variant with the task number directory, such as `/artifacts/markdown_bundle_zip?include_job_dir=true`, has been removed along with `/artifacts/{artifact_key}`; the root directory of `files/output/ocr.zip` is fixed as `markdown/`.

If you want to download the original event stream for a task, you can retrieve:

- `files/internal/events.jsonl` (only available to administrators in multi-user environments)

Its meaning is:

- A stable debugging artifact
- The content comes from the `events.jsonl` file in the task log directory
- Suitable for debugging, exporting, and archiving

However, note that:

- The "Event Stream" tab on the main frontend interface should still prioritize reading from the `progress/events` interface.
- It is not recommended that the frontend use `events.jsonl` as the primary display source.

## 6. Relationship to Old Interfaces

The old `/pdf`, `/markdown`, `/normalized-document`, and `/artifacts*` interfaces were removed on 2026-10-18. They have been replaced with `/jobs/{job_id}/files/…`. See the [Download Overview](../../api/07-Artifact%20Downloads/01-Download%20Overview.md) for a comparison of the old and new addresses.

The current relationship is:

- `/files/output/…` and `/files/internal/…` are stable download entry points.
- `/files` is a stable discovery entry point.
- The `artifacts.pdf` / `artifacts.markdown` / `artifacts.bundle` sections in the details interface are recommended for determining button states.
- The corresponding `pdf_url` / `markdown_url` / `bundle_url` fields in the details interface are old aliases (the field names have not changed, but the values are now the new addresses) and should not be used in new code.

However, there is one important distinction:

- The "stable entry points" here refer to the stable resource entry points in the current API.
- It does not refer to compatibility with the old task directory layout.

If the task originates from an old layout (e.g., `originPDF/jsonPDF/transPDF/typstPDF`) or if the artifact still has an absolute path, these download entry points will directly reject the request, and the task must be re-run.

## 7. Why This Approach is More Stable

Because even if the backend changes the file location from:

- `rendered/...`

to:

- `outputs/render/...`

As long as the backend updates the database registration logic, the external interface does not need to change.

This is the purpose of this refactoring: to decouple the "directory structure" from the public contract.
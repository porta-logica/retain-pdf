> English translation of [docs/core/paddle_ocr_api/06_job_artifact_boundary.md](../../../../../docs/core/paddle_ocr_api/06_job_artifact_boundary.md). The Chinese original is authoritative.

# 06 Mapping and Boundaries Between Paddle Markdown and Job Artifacts

This document addresses one key question:

- What are the boundaries of the Paddle provider output, the `normalized_document`, the job artifact export, and the download interface?

The core conclusion is stated upfront:

1. `provider raw` is the proprietary output of the OCR provider, used only for tracing, debugging, and adapter input, and is not the primary contract for downstream components.
2. `normalized_document` is the formal output from the OCR stage for translation/rendering, and the main pipeline should rely on it for stability.
3. `job artifact` is the layer for registering and exporting job products, responsible for exposing files as unified artifact keys without redefining provider semantics.
4. The download interface is the HTTP exposure layer, which only guarantees "downloading by artifact or by stable resource," and does not guarantee that downstream components understand the structure of the provider raw data.

## A Diagram of Boundaries

```text
Paddle API JSONL / result.json
  -> provider raw boundary
  -> document_schema adapter
  -> ocr/normalized/document.v1.json
  -> normalized_document boundary
  -> translation / rendering
  -> job artifacts registry / virtual bundle
  -> artifact export boundary
  -> /api/v1/jobs/* download routes
  -> download API boundary
```

## 1. Provider Raw Boundary

The raw result files from the Paddle provider in the provider-backed process are:

- `ocr/result.json`

Source code:

- `backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/provider_pipeline.py`
  `run_paddle_to_job_dir()` saves the aggregated results of `download_jsonl_result()` to `job_dirs.ocr_dir / "result.json"`
- `backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_api.py`
  `download_jsonl_result()` aggregates the JSONL data into:
  - `layoutParsingResults`
  - `dataInfo`
  - `_meta`

The responsibilities of this layer are:

- To preserve the original structure of Paddle.
- To provide input to the `document_schema` adapter.
- To provide a basis for debugging and provider reconciliation.

This layer should **not** be responsible for:

- Being directly used as input for translation.
- Being directly used as input for rendering.
- Requiring the Rust API or frontend to understand the details of the fields in `layoutParsingResults`.
- Being wrapped as a "unified document semantics" by the download interface.

In other words:

- `result.json` is a snapshot of the provider raw data.
- It can change.
- However, as long as the adapter can stably map it to `document.v1`, downstream components should not be forced to change.

## 2. Normalized Document Boundary

The formal output after the Paddle raw data enters the unified contract is:

- `ocr/normalized/document.v1.json`
- `ocr/normalized/document.v1.report.json`

Source code:

- `backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/provider_pipeline.py`
  `_save_normalized_document_for_paddle()`
- `backend/pipeline/retainpdf_pipeline/ocr/document_schema/README.md`

This layer is the stable handover point between the current OCR stage and the translation/rendering main pipeline.

Responsibilities:

- To isolate Paddle-specific fields within the adapter.
- To output a unified `normalized_document_v1`.
- To allow translation/rendering to work with a stable structure.

The main pipeline should depend on:

- `document.v1.json`

The main pipeline should **not** depend on:

- `result.json`
- `layoutParsingResults[*].prunedResult.*`
- Paddle's `markdown.images`
- Paddle's `group_id/global_group_id`

The purpose of `document.v1.report.json` should also be clear:

- It is a normalization report and a validation summary.
- It is used for debugging, default value analysis, and compatibility checks.
- It is not the main input for translation or rendering.

## 3. Where Does Paddle Markdown Fit in?

The Markdown in the current download layer is not a formal field of the Paddle raw API, but rather a downloadable artifact within the job directory.

The location where the Rust side parses Markdown is:

- `backend/packages/retainpdf-core/src/storage_paths.rs`
  - `resolve_markdown_path()`
  - `resolve_markdown_images_dir()`

The current parsing order is:

1. First, read `job_root/md/full.md`.
2. First, read `job_root/md/images/`.
3. Only when compatibility with the old layout is required, fall back to `provider_raw_dir/full.md` and `provider_raw_dir/images/`.

This means:

- `md/full.md` and `md/images/` belong to the job output structure.
- They are the "downloadable Markdown artifacts."
- They are not the Paddle raw provider contract itself.

Therefore, avoid confusion between:

- `markdown.text` / `markdown.images` in the Paddle raw data.
- `md/full.md` / `md/images/` in the job.

The former belongs to the provider raw trace.
The latter belongs to the job artifact/export scope.

The main pipeline has already been designed with this boundary in mind:

- The Paddle provider pipeline explicitly performs a Markdown materialization.
- It publishes `layoutParsingResults[*].markdown.text/images` to `job_root/md/full.md` and `job_root/md/images/`.
- The Rust download layer only reads this published artifact and does not trace back to `provider_raw_dir`.

There is a very important implementation constraint:

- The relative paths of images in Markdown cannot be generated by us based on arbitrary decisions.
- They must be based on the Paddle `markdown.images` key.
- We currently only allow a stable packaging layer: publish the images under `md/images/` and add a `page-N/` scope prefix for each page to avoid naming conflicts between images in multi-page PDFs.

In other words, if the original Markdown in Paddle returns:

```html
<img src="imgs/img_in_image_box_320_138_932_438.jpg" ... />
```

Then the published Markdown should be:

```html
<img src="images/page-6/imgs/img_in_image_box_320_138_932_438.jpg" ... />
```

Where:

- The relative path `imgs/img_in_image_box_320_138_932_438.jpg` comes from the original provider return.
- `page-6/` is the page scope we added for multi-page publishing.
- `images/` corresponds to the job artifact directory `md/images/`.

Do not oversimplify it to:

- Fixed `imgs/...`
- Fixed `assets/...`
- Fixed a certain image naming template
- Fixed a certain Markdown image syntax

Because the original text in Paddle can be either Markdown `![](...)` or HTML `<img src="...">`, and the relative path fragments must completely follow the provider's return values.

## 4. Job Artifact Export Boundary

The job artifact's responsibility is to map files and virtual products within the job directory to unified artifact keys.

Key code:

- `backend/packages/retainpdf-core/src/storage_paths.rs`
- `backend/packages/retainpdf-files/src/artifacts/mod.rs`

The most important thing here is not "where to put the files," but "how to expose them as what artifact key."

### Artifact Keys Directly Related to Paddle/Normalize/Markdown

| artifact key | Meaning | Boundary |
| --- | --- | --- |
| `provider_result_json` | Provider raw data snapshot | provider raw |
| `provider_raw_dir` | Provider raw directory | provider raw |
| `layout_json` | Historical/compatibility layout results entry | provider raw or compatibility layer |
| `normalized_document_json` | Unified document contract | normalized_document |
| `normalization_report_json` | Normalization report | normalized_document helper |
| `markdown_raw` | Markdown file exported from the job | artifact export |
| `markdown_images_dir` | Markdown image directory exported from the job | artifact export |
| `markdown_bundle_zip` | Markdown bundle dynamically packaged by the API | artifact export |

### Boundary Rules Here

`backend/packages/retainpdf-files/src/artifacts/` is only responsible for:

- Finding the artifact from the registry or fallback.
- Generating a stable resource path for the artifact.
- Building a zip bundle as needed.

It is **not** responsible for:

- Interpreting Paddle raw JSON.
- Defining the semantics of `document.v1`.
- Determining whether a block is part of the main text.

In other words, the artifact layer deals with:

- Whether the file exists.
- Which group the file belongs to.
- Which artifact key to expose it with.
- Whether it is allowed to be downloaded directly.

The artifact layer should not be reversed into the provider semantics layer.

## 5. Download Interface Boundary

The download interface is the outermost HTTP exposure and should not leak internal path structures as new business contracts.

Key code:

- `backend/packages/retainpdf-jobs/src/files/downloads.rs`
- `backend/packages/retainpdf-files/src/artifacts/mod.rs`

### Stable Resource Interface

These interfaces expose "stable resources," not proprietary provider fields. The old addresses (`/normalized-document`, `/markdown`, `/artifacts/{artifact_key}`, etc.) have been removed since 2026-10-18. The current addresses are as follows (see [Download Overview](../../api/07-Artifact%20Downloads/01-Download%20Overview.md) for details):

| Interface | Corresponding Resource | Description |
| --- | --- | --- |
| `/api/v1/jobs/{job_id}/files/internal/normalized-document.json` | `normalized_document_json` | Formal handover from OCR to downstream components |
| `/api/v1/jobs/{job_id}/files/internal/normalization-report.json` | `normalization_report_json` | Normalization report |
| `/api/v1/jobs/{job_id}/files/output/ocr.md` | `markdown_raw` (original file) | Raw Markdown |
| `/api/v1/jobs/{job_id}/reader/markdown` | Structured view of `markdown_raw` + `markdown_images_dir` | Returns Markdown content, Markdown with absolute image links, and a list of image links |
| `/api/v1/jobs/{job_id}/files/output/ocr/images/{path}` | File under `markdown_images_dir` | Image direct link |
| `/api/v1/jobs/{job_id}/files/internal/{name}` | Artifact registry item | Downloads intermediate products, the name corresponds to the `JOB_INTERNAL_FILES` table |

### Bundle Interface

`bundle_response()` dynamically packages a zip based on the current products of the job.

The current bundle content includes:

- `translated_pdf`
- `markdown/full.md`
- `markdown/images/*`

This indicates that the bundle is a "combination of exported components" and not a new schema.

## 6. Why These Four Layers Must Be Decoupled

If these four layers are not separated, refactoring will be repeated.

Typical ways of incorrect coupling:

1. Making the translation chain directly read the `layoutParsingResults` of Paddle raw data.
2. Making the artifact export logic understand `block_label/group_id`.
3. Making the download interface directly promise the original field structure of the provider.
4. Treating `markdown.text` as the downstream unified contract, instead of treating `document.v1` as the main input.

The correct approach is:

1. The provider raw is responsible for "fidelity."
2. The normalized document is responsible for "unification."
3. The artifact export is responsible for "registration and export."
4. The download API is responsible for "exposing stable resources."

This way, changes in each layer only affect that layer:

- If the Paddle API changes: prioritize modifying the provider adapter.
- If `document.v1` is enhanced: modify the normalize component and downstream consumers.
- If the download method changes: modify the artifact/export and route/facade.

Instead of refactoring the entire chain.

## 7. Rules for Judging in Actual Development

When you encounter a field or file, ask yourself which layer it belongs to:

### Belongs to the Provider Raw

Typical examples:

- `result.json`
- `layoutParsingResults`
- `dataInfo`
- `markdown.images`
- `group_id`

Processing rules:

- It can be preserved.
- It can be used for debugging.
- It should not be a formal contract for the main pipeline.

Add a rule for judging Markdown image paths:

- The key in `markdown.images` is part of the provider raw semantics.
- The published artifact layer cannot rename the relative path structure inside.
- It is allowed to "package the job Markdown image directory + page scope isolation," such as the `images/page-6/` prefix.
- It is not allowed to rewrite the internal structure of the relative path returned by the provider into a custom warehouse naming convention.

### Belongs to the Normalized Document

Typical examples:

- `document.v1.json`
- `document.v1.report.json`

Processing rules:

- This is the stable handover layer from OCR to translation/rendering.
- Semantic enhancements should be prioritized in the adapter/schema.

### Belongs to the Artifact Export

Typical examples:

- `markdown_raw`
- `markdown_images_dir`
- `markdown_bundle_zip`
- `provider_result_json`
- `normalized_document_json`

Processing rules:

- Focus on artifact key, ready state, relative path, group, and content type.
- Do not invent new provider semantics here.

### Belongs to the Download API

Typical examples:

- `/files/internal/normalized-document.json`
- `/files/internal/normalization-report.json`
- `/files/output/ocr.md`
- `/files/internal/{name}`

Processing rules:

- Focus on the form of resource exposure, authentication, headers, and streaming.
- Do not explain the business meaning of Paddle raw here.

## 8. Main Points of This Document

In the future, when discussing this area, use the following terminology:

- `provider raw`: Paddle original output and original directory.
- `normalized_document`: Unified document contract, the formal input for translation/rendering.
- `artifact export`: Job product registration, packaging, and export.
- `download API`: The external HTTP resource exposure.

Avoid using the following terms, as they will re-couple the layers:

- "Markdown is the Paddle output."
- "Artifact is a schema."
- "The download interface equals the provider contract."
- "If you can download it, it can be the main pipeline input."

These terms will re-couple the layers.
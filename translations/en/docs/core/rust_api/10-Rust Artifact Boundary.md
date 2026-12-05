> English translation of [docs/core/rust_api/10-Rust 侧 Artifact Boundary.md](../../../../../docs/core/rust_api/10-Rust%20侧%20Artifact%20Boundary.md). The Chinese original is authoritative.

# Rust-Side Artifact Boundary

This document answers only one question:

How the Rust API currently views the four-layer boundary of `provider raw / normalized / published artifact / download API`.

## 1. The Four-Layer Boundary

```text
provider raw
  -> normalized
  -> published artifact
  -> download API
```

The responsibilities of the four layers must stay stably separated.

## 2. Provider Raw

This layer is the provider's own raw result or raw directory snapshot.

The Rust side treats it only as a provider artifact that is "registrable, downloadable, and useful for troubleshooting", not as the unified document contract.

Current typical keys:

- `provider_result_json`
- `provider_bundle_zip`
- `provider_raw_dir`
- `layout_json`

This layer may:

- keep the provider's raw structure
- serve as a basis for troubleshooting and tracing back
- serve as the input source before normalize

This layer may not:

- make the download API promise the semantics of provider-private fields
- make the artifact registry understand provider fields such as `layoutParsingResults`
- let downstream translation/rendering depend stably and directly on the provider raw structure

## 3. Normalized

This layer is the OCR stage's formal handoff to downstream.

Current formal files:

- `normalized_document_json`
- `normalization_report_json`

The Rust side should view it as:

- the stable structural boundary from OCR to translation/rendering
- a formal document resource downloadable externally

The Rust side should not mix provider raw and normalized into one concept.

In particular:

- the `files/internal/normalized-document.json` download endpoint corresponds only to `normalized_document_json`
- the `files/internal/normalization-report.json` download endpoint corresponds only to `normalization_report_json`

## 4. Published Artifact

This layer is the Rust API's artifact registry / published artifact view.

Its responsibilities are:

- assigning stable `artifact_key`s to the files in the job directory
- generating a unified manifest
- providing unified resource paths
- handling export combinations such as bundles

It is not responsible for:

- understanding the internal fields of provider raw
- defining normalize semantics
- inferring document semantics such as body text, structure, or formulas

In other words:

- `provider raw` is the "raw input snapshot"
- `normalized` is the "unified document contract"
- `published artifact` is "the registration layer Rust uses when publishing these files externally"

The three are not one layer.

## 5. Download API

The download API is the outermost HTTP exposure layer.

It promises only two kinds of things:

- stable resource downloads
- unified artifact downloads by `artifact_key`

It does not promise:

- the structure of provider-private fields
- the physical layout of the job directory
- the internal JSON semantics of provider raw

Therefore:

- `files/internal/normalized-document.json` exposes the normalized boundary
- `files/internal/normalization-report.json` exposes a normalized auxiliary
- `files/output/…` exposes the published artifact boundary
- provider raw is exposed only when `files/internal/ocr-provider/result.json` or `ocr-provider/raw.zip` is downloaded explicitly, and then as a "raw file", not as a "unified semantic API"

## 6. Where This Lands on the Rust Side Today

The Rust-side files most directly related to these four layers are:

- `backend/packages/retainpdf-core/src/storage_paths.rs`
- `backend/packages/retainpdf-files/src/artifacts/mod.rs`
- `backend/api/src/routes/jobs/files.rs`

The boundary conventions for these three are:

- `storage_paths.rs`
  responsible for path conventions, artifact keys, file resolution, and published artifact discovery
- `src/artifacts/*` of the files package `retainpdf-files`
  responsible for the artifact registry, bundle building, and resource path mapping
- `routes/jobs/files.rs`
  responsible for adapting the HTTP download entry points

None of them should start understanding the internal fields of provider raw.

## 7. One-Sentence Rule of Thumb

If a change requires the Rust download layer to understand the field names of provider raw JSON, it has usually already crossed the boundary.

The right direction is usually:

- provider changes: change the adapter / normalize
- published artifact changes: change `storage_paths.rs` / the files package's `src/artifacts/*`
- HTTP exposure changes: change the download route / facade

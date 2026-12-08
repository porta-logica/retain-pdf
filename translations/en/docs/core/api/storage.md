> English translation of [docs/core/api/storage.md](../../../../../docs/core/api/storage.md). The Chinese original is authoritative.

# Storage Structure

The root directory for runtime data is determined by the `RUST_API_DATA_ROOT` environment variable.  In the following sections, this directory will be referred to as `DATA_ROOT`.

## Main Paths

- `DATA_ROOT/uploads/`:  Uploaded files.  Each upload creates a directory named `uploads/<upload_id>/`.
  - `uploads/.incoming/`:  This directory holds uploads that are currently being received.  Data is written to files named `<random>.part` within this directory (starting October 24, 2026).  Once the upload is complete and validated, the file is renamed and moved to the `uploads/<upload_id>/` directory.  If a request is interrupted, exceeds limits, or fails validation, the file is immediately deleted.  Files left behind due to a process crash are deleted one hour after the process is terminated.
  - `uploads/<upload_id>/`:  The directory for a specific upload. If a PDF is uploaded again (with the same content and owner, as determined by a sha256 hash of the raw bytes and within the same owner scope, and if the original file still exists), instead of creating a new upload directory, a **hard link** is created from the new upload directory to the existing file.  This ensures that two upload records can point to the same file, saving disk space.  If a hard link cannot be created (e.g., due to cross-disk or filesystem limitations), a separate copy of the file is created.  Files within the upload directory are only replaced entirely (e.g., during a fix for a corrupted PDF) and are not overwritten in place.
- `DATA_ROOT/jobs/{job_id}/`:  The working directory for a specific job.
- `DATA_ROOT/downloads/`:  A cache for downloads (zipped archives).  A new zip file is generated for each request.  Files older than one hour are deleted periodically.
- `DATA_ROOT/db/jobs.db`:  A SQLite database.
- `DATA_ROOT/pricing/model-prices.v1.json`:  Historical model pricing data (starting November 19, 2026).  This file is used to estimate costs based on usage.  The server synchronizes this file from `models.dev` once per day.  Updates are appended to the file; existing data is not overwritten.  If the file is deleted, it will be recreated during the next synchronization.  If no synchronization has occurred, the program uses a snapshot embedded within its code.  The `RETAINPDF_MODEL_PRICES_URL` environment variable can be used to change the synchronization URL, and setting it to an empty string disables synchronization (useful in offline environments). See [Model Usage](../../api/11-Usage/01-Model%20Usage.md#估算花费) for more information.
- `DATA_ROOT/db/jobs.db.runtime-owner.lock`:  An exclusive lock file used during runtime. This lock is acquired when the `rust_api` or `retain-jobsd` processes start in a persistent mode, and it is automatically released when the process exits. The lock file itself is harmless and should not be committed to version control.

## Job Directory Structure

The standard directory structure for a job is as follows:

```text
jobs/{job_id}/
├── source/
├── ocr/
├── translated/
├── rendered/
├── artifacts/
└── logs/
```

In addition to the standard directories, there are also several shared caches (starting with `_`) located alongside the job directory. These caches expire based on their modification time, and are cleared once by the process that uses them:

| Directory | Contents | Expiration (Environment Variable, `0` means never expire) |
|---|---|---|
| `_translation_unit_cache/` | Translated text units | 90 days (`RETAIN_TRANSLATION_UNIT_CACHE_TTL_DAYS`) |
| `_agent_request_cache/` | Requests to translation engine agents | 90 days (`RETAIN_AGENT_REQUEST_CACHE_TTL_DAYS`, starting November 2, 2026) |
| `_domain_context_cache/` | Document domain contexts | 90 days (`RETAIN_DOMAIN_CONTEXT_CACHE_TTL_DAYS`, starting November 2, 2026) |
| `_glm_ocr_chunk_cache/` | Raw results from GLM-OCR chunks (no charge for retries) | 365 days (`RETAIN_GLM_OCR_CHUNK_CACHE_TTL_DAYS`, starting November 2, 2026) |

Common artifacts:

- `ocr/`:  Raw results from the provider, unpacked results, and standardized input. After a job is successfully completed (and before the next periodic cleanup, and at startup), the original compressed archive (`<vendor>_bundle.zip`) is deleted, and the `provider_zip` entry in the database is cleared.  For MinerU, only the files referenced in the database within the `ocr/unpacked/` directory are preserved (the layout is defined by `layout.json`), along with a copy of the original PDF, Markdown and images (in the `md/` directory), and intermediate JSON files (which are deleted only if `md/full.md` exists).  When OCR results are published incrementally, the `ocr/stream/document.v1.json` file is finalized and replaced with a hard link to the `ocr/normalized/document.v1.json` file (only on Unix systems). The manifest for `ocr/stream/` is preserved for re-running translations (starting November 2, 2026).
  When a retranslation reuses another job's OCR, this job's `ocr/` is usually empty. Starting November 29, 2026, if the table of contents in the old recognition result was not split according to the current rules, the translation worker splits it again and
  stores a copy in this job's `ocr/normalized/` (`document.v1.json`, `document.v1.report.json`, and the marker `toc-upgrade.v1.json`), hard-links the original job's
  `md/images/` over, and the job record's `normalized_document_json` then points to this job's copy; the original job is left untouched (see the section "重翻时补拆目录" (splitting the TOC on retranslation) in
  [Translation stage spec](../../api/04-Translation/05-translate-stage-spec.md)).
- `translated/`:  Intermediate translation artifacts and the `translation-manifest.json` file.  Each translated page is stored in a file named `page-001.json` (older jobs use the name `page-001-deepseek.json`, which is still readable). The file path is determined by the manifest.
- `rendered/`: Rendering output. When re-rendering a job (e.g., for fine-tuning), the previous PDF translation is renamed to `<name>.previous.pdf` in the same directory (`artifacts.previous_output_pdf` points to it). If the re-rendering fails, `output_pdf` points to the previous version. If the re-rendering succeeds, the previous version is deleted during the next periodic cleanup, and both `artifacts.previous_output_pdf` and `output_pdf` are cleared.  Before October 28, 2026, a zipped archive of the job (`<job_name>.zip`) was also copied to this directory (for offline access), but this is no longer done.  The working directory for the `rpr_fit` engine (`rendered/typst/rpr-fit-engine/`) contains engine inputs, layout JSON, font subsets, and overlays. This directory is only read by the rendering engine, is cleared and rebuilt before each rendering, and is deleted after the job is successfully completed (starting November 2, 2026).
- `artifacts/`:  Stable artifacts, diagnostic files, and indexes for public distribution. Derived caches (e.g., `<job_name>-side-by-side.pdf`, `<job_name>-layout-*.docx`, `*.linearized.pdf`, `preview-*.jpg`, and their corresponding `.inputs.json` files) are generated on demand during download and are stored here. Page previews are stored in `documents/<document>/pages/`.  Artifacts older than `RUST_API_DERIVED_CACHE_RETENTION_DAYS` (default 14, 0 means never expire) are deleted based on their name (only these types of files are deleted).  The "render prepare" cache (`artifacts/render_prepare/`) and the "prewarm" cache (`artifacts/render_prewarm/`) are also deleted based on this retention period (the prewarm manifest `render_source_prewarm_manifest.json` is preserved).  Anything written to `artifacts/` by the pipeline, other than the listed files, is not touched.  Job directories that are referenced by queued or running jobs (e.g., for reusing OCR results or translations) are not cleared during the cleanup process.
- `logs/pipeline_events.jsonl`:  The main log file for current events.

Backward Compatibility:

- Older jobs may only have `logs/events.jsonl`.
- The current logic will prioritize reading `pipeline_events.jsonl` and fall back to the older filename if necessary.

## SQLite Database

The SQLite database is used to store the following information:

- `uploads`: Source filenames, storage paths, PDF sizes, page counts, and upload timestamps.
- `jobs`: Job status, stages, progress, request/runtime status, failure information, and log snippets.  Running jobs also store the worker's `pid` and `worker_identity` (`<pid>@<start_timestamp>`), which are used for auditing and process verification (to ensure the PID hasn't been reused by another process before the process is terminated).
- `artifacts`:  Artifact index JSON for each job.
- `job_artifact_entries`:  A normalized artifact manifest used for downloads and listing.
- `events`:  A stream of structured events.
- `glossaries`:  Resources for named terminology.
- `pipeline_attempts`, `pipeline_stages`, `pipeline_units`, `pipeline_dispatches`:  Persistent execution state with retry barriers and acknowledgments from external service providers (`pipeline_attempts.auto_resume_count` / `auto_resume_progress`), migrated in version 27.  This limits the number of automatic retries for jobs that are not making progress (see [Job Internals](jobs-internals.md)).
- Book library projections (books, collections, tags, full-text index `blocks_fts`, etc.), see [Library Internals](library-internals.md).
- Tables and collections used for AI conversations, AI calculations, and agent document operations (migrated and removed in version 31 on November 20, 2026, with zero rows in the active database at the time of removal).

In addition, credentials are stored in a protected directory at `DATA_ROOT/secrets/`, and database backups are stored at `DATA_ROOT/backups/db/` (filenames are in the format `<kind>-<UTC timestamp>-v<schema>.db.gz`, with permissions `0600`).  Before October 22, 2026, the WebDAV password was removed from the snapshot before compression. When restoring, the current `sync_state` is preserved.  The `DATA_ROOT/operations/<operation_id>/` directory was previously used for agent document operations, but is no longer used for new operations (starting November 3, 2026).

Jobs that use absolute paths or the `originPDF/jsonPDF/transPDF/typstPDF` prefixes to store artifacts are no longer supported for download or re-running; they must be re-processed.

The API returns relative paths whenever possible, and the actual file paths are resolved at runtime. This prevents exposing machine-specific paths to the frontend. During resolution (in `retainpdf-core`'s `resolve_data_path`), relative paths are not allowed to contain ".." (parent directory).  Absolute paths in older records must be located within `DATA_ROOT` (after resolving symlinks), otherwise they are treated as non-existent files (starting October 24, 2026; previously, absolute paths were returned as is).

## Boundaries

- The Rust component is responsible for allocating job directories and registering artifacts.
- Python workers only consume paths passed to them by Rust.
- The frontend and external callers should not rely on the internal structure of job directories.
- The entry point for accessing finalized artifacts is `GET /api/v1/jobs/{job_id}/files` (the old `/artifacts-manifest` endpoint was removed on October 18, 2026).
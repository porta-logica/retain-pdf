> English translation of [docs/core/api/runtime.md](../../../../../docs/core/api/runtime.md). The Chinese original is authoritative.

# Runtime and Implementation Notes

**For external API usage, see [docs/api/](../../api/README.md)**. This document details the internal workings, configuration, and design decisions within the `rust_api`.
2026-11-24: This document consolidates information from the following files located in `backend/api/docs/api-spec/`: `runtime-and-events.md`, `jobs-submission.md` (upload handling), `storage-and-errors.md` (implementation notes), `live-translation.md` (requirements from the client), `reader-read-model.md` (handoff), `artifacts.md` (download endpoint). The externally facing portions have been incorporated into the corresponding sections in `docs/api`.

Related: [Storage Structure](storage.md), [Local Development and Configuration](local-dev.md), [Event Cursor v2](event-feed-v2.md),
[Current API Map](../../../backend/api/CURRENT_API_MAP.md), [Rust API Architecture Boundaries](../rust_api/README.md),
[Stage Execution Contract](../../../backend/api/STAGE_EXECUTION_CONTRACT.md).

## Division of Labor between Rust and Python

- **Rust (rust_api / retain-jobsd):** Handles external HTTP interfaces, authentication, queuing, SQLite task status (persisted in `jobs`, `artifacts`, and `events` sections), communication with OCR providers (submission, upload, polling, and compressed package download), task orchestration, and exposing resources. Rust does *not* parse or modify PDF content internally.
- **Python worker:** Normalizes OCR output into `document.v1.json` format, performs translation, Typst rendering, PDF merging, and post-processing. It's the sole executor, driven by stage specification files.
- Rust starts the Python worker using `python -m retainpdf_pipeline.<stage>`. The arguments are always `--spec <job_root>/specs/*.spec.json`.  Long command-line arguments are no longer used. For manual execution, use `retainpdf-pipeline normalize-ocr` / `translate-only` / `render-only`. The specification and standard output contracts are identical for both manual and production runs. `retainpdf-pipeline provider-case` is only for local manual execution, not for production orchestration. Regression scripts in `backend/pipeline/devtools/` are not part of the runtime contract.
- The Python worker will eventually be refactored into independent services. The external API is stable; changes will focus on how Rust invokes the worker.

Stage Contracts:

1. `normalize.stage.v1`: OCR raw output → `ocr/normalized/document.v1.json`
2. `translate.stage.v1`: `document.v1.json` → `translated/`
3. `render.stage.v1`: Translated text + original PDF → `rendered/*.pdf`. The `params.refine` section always includes these fields:
   `{"mode": "off|review_only|review_and_fix", "trigger": "auto|manual", "start_page": null|int, "end_page": null|int, "max_items": int, "max_tokens": int, "reviewer_model": str, "reviewer_base_url": str, "reviewer_credential_ref": "" | "env:RETAIN_REVIEWER_API_KEY"}`.
   When `mode` is not "off", the worker performs a refinement of the submitted translation before rendering. The mode is determined by Rust: `retry-stage stage=refine` (with an override from `specs/refine-override.json`) sets the value and `trigger=manual`; rendering that follows translation (for books, or a "Translate" stage with `render_after_translation`), including subsequent runs, sets the `translation.refine` property and `trigger=auto`; all other renderings (re-renders, re-runs) have `mode=off`. Page numbers start at 1 and are inclusive of both ends.
   The translation model uses the same `params.model/base_url/credential_ref`. API keys are only passed through environment variables (`RETAIN_TRANSLATION_API_KEY`, `RETAIN_REVIEWER_API_KEY`).

Downstream workers read the following fields from `document.v1`: `geometry`, `content`, `layout_role`, `semantic_role`, `structure_role`, `policy`, `provenance`.  Fields like `type/sub_type/bbox/text/lines/segments` might still be present, but are no longer the primary contract between normalization, translation, and rendering.

The Python worker publishes structured `artifact_published` records to stdout, which serves as the internal contract between Rust and Python. The shape and content of these records are the same as the `event_type` and `payload.artifact_key` / `payload.path` found in `pipeline_events.jsonl`.

## Module Boundaries

- `routes/*`: Only handles HTTP request and response adaptation.
- `services/jobs/*` (logical path, code is in `backend/packages/retainpdf-jobs/src`): Responsible for task querying, display, task orchestration creation, and control.
- `services/jobs/lifecycle/snapshot_factory`: Creates task snapshots. `worker_command` constructs the command and specification for the Python worker.
- `backend/packages/retainpdf-runner/src/job_runner/*`: Responsible for runtime execution, process lifecycle, OCR sub-task chaining, and cancellation.
- `AppState`: Only exists in route entry points and runtime coordination layers. Functions that primarily assemble data prefer `&Db`, narrow configuration projections, and explicit arguments.
- Downloads are handled by `JobDownloads::open` (for task files) or `library::open_document_file` (for book files). The returned status codes, types, file names, and cache headers are documented in `backend/api/docs/file-responses.txt`.

To-do: Callbacks/webhooks, product signature links, generic task status SSE push (the current `progress/events` is paginated JSON history; the SSE implementation is a preliminary version).

## Configuration

Priority (lowest to highest): Default values in code → Local configuration file → Environment variables → Command-line / process startup parameters → Business parameters within the request (whitelist only).
Requests can only override business parameters; the path, listening address, data directory, and runtime storage location cannot be changed through requests. API endpoint addresses, stage names, product keys, schema versions, and stdout tags are protocol constants and are not intended to be configurable via environment variables. `DATA_ROOT` (`RUST_API_DATA_ROOT`) is the single root directory for uploads, tasks, downloads, and SQLite.

API keys: If `RUST_API_KEYS` is set, it will be used (an error is returned if the value is empty). Otherwise, `auth.local.json` is read (see [Local Development and Configuration](local-dev.md#authentication)). The old documentation stating "If `auth.local.json` exists, it overrides environment variables" is no longer accurate.

Default values are located in `backend/packages/retainpdf-core/src/config/*`:

| File | Configuration Item |
|---|---|
| `paths.rs` | Project, data, script, task, upload, download directories |
| `auth.rs` | `auth.local.json`, API keys, task concurrency, secondary port |
| `server.rs` | Listening address, API port, Python interpreter |
| `upload.rs` | Global upload size, page limit |
| `provider.rs` | MinerU / Paddle / DeepSeek runtime parameters and provider limits |
| `job_runner.rs` | Queue polling, worker termination, failure diagnosis, synchronous waiting |
| `config.rs` | External `AppConfig` facade |

Task Execution:

- `RUST_API_MAX_RUNNING_JOBS`: Maximum number of concurrent tasks, default `4`; `RUST_API_QUEUE_POLL_INTERVAL_MS`: Queue polling interval, default `250`.
- `RUST_API_WORKER_TERMINATE_GRACE_SECS`: Time to wait before sending SIGKILL after receiving SIGTERM, default `3`; `RUST_API_WORKER_TERMINATE_POLL_MS`: Polling interval for worker termination, default `100`.
- `RETAIN_TRANSLATION_SHUTDOWN_DRAIN_SECONDS` (read by the Python worker): If the Python worker receives SIGTERM during translation, it waits for this many seconds (default `2`, range 0–30) for in-flight model requests to complete before exiting. This should be less than `RUST_API_WORKER_TERMINATE_GRACE_SECS` to avoid being truncated by SIGKILL. See the "In-flight requests during shutdown" section in [Task Internal Design](jobs-internals.md).
- `RUST_API_WORKER_OUTPUT_DRAIN_SECS`: Time for the reading side to abandon if no new lines are received from the worker's stdout after it exits, default `30` (stderr has a total time limit). The stdout will continue to wait for pending data; it will wait up to 20 times this value. This prevents workers from silently hanging due to a `setsid()` child process escaping process group termination and continuously writing to the pipe (2026-11-04). If this happens, the remaining output will be lost, but the task will still complete. This limit exists because a worker might leave a backlog of data if it exits abruptly, and the last line might be the publication of the `output_pdf`.  Normally, this completes instantly. The limit prevents a silent hang where a child process escapes the process group and continuously writes to the pipe.  The runner would then hang on that task.  The remaining output would be lost, but the task would still complete.
- `RUST_API_FAILURE_AI_DIAGNOSIS_TIMEOUT_SECS`: Timeout for the failure diagnosis subprocess, default `60`.
- `RUST_API_SYNC_BUNDLE_WAIT_INTERVAL_MS`: Polling interval for waiting for the task to reach its final state during bundling, default `1500`.

OCR Providers:

- Upload limits: `RUST_API_MINERU_MAX_BYTES` (`209715200`), `RUST_API_MINERU_MAX_PAGES` (`600`), `RUST_API_PADDLE_MAX_BYTES` (`104857600`), `RUST_API_PADDLE_MAX_PAGES` (`999`). External descriptions are in [Limits](../../api/00-Conventions/04-Limits.md).
- MinerU: `RUST_API_MINERU_BASE_URL` (`https://mineru.net`), `…_REQUEST_TIMEOUT_SECS`, `…_UPLOAD_TIMEOUT_SECS`, `…_DOWNLOAD_TIMEOUT_SECS`, `…_POLL_RETRY_LIMIT`, `…_POLL_RETRY_BASE_DELAY_SECS`, `…_POLL_RETRY_MAX_DELAY_SECS`, `…_BUNDLE_DOWNLOAD_RETRY_LIMIT`, `…_BUNDLE_DOWNLOAD_BASE_DELAY_SECS`, `…_BUNDLE_READY_RETRY_LIMIT`, `…_BUNDLE_READY_BASE_DELAY_SECS`, `…_BUNDLE_READY_TIMEOUT_CAP_SECS`, `…_BUNDLE_RETRY_MAX_DELAY_SECS`, `…_WAITING_FILE_GRACE_SECS`.
- Paddle: `RUST_API_PADDLE_BASE_URL` (`https://paddleocr.aistudio-app.com`), `…_REQUEST_TIMEOUT_SECS`, `…_DOWNLOAD_TIMEOUT_SECS`, `…_REQUEST_RETRY_ATTEMPTS`, `…_REQUEST_RETRY_BASE_DELAY_MILLIS`, `…_MAX_INPUT_IMAGES`. `RETAIN_PADDLE_DEFAULT_MODEL` is a shared default model override for both Rust and Python. `RUST_API_PADDLE_DEFAULT_MODEL` is a compatibility alias for the former.
- Provider list: `RETAIN_OCR_PROVIDER_CONFIG` (shared by Rust and Python, default `backend/config/ocr_providers.json`); `RUST_API_OCR_PROVIDER_CONFIG` is a compatibility alias if the former is not set.
- DeepSeek: `RUST_API_DEEPSEEK_BASE_URL` (`https://api.deepseek.com/v1`), `RUST_API_DEEPSEEK_BALANCE_URL` (`https://api.deepseek.com/user/balance`).
- Key verification: `RUST_API_PROVIDER_PROBE_TIMEOUT_SECS` (`20`, formerly `RUST_API_DEEPSEEK_PROBE_TIMEOUT_SECS`), `RUST_API_ALLOW_PRIVATE_PROVIDER_URLS`. External description is in [Provider Verification](../../api/08-Debugging%20and%20Diagnostics/05-Provider%20Validation.md).

Logging flags `RUST_LOG_FORMAT` and `RUST_API_ACCESS_LOG` are read by `rust_api` itself (not in the `retainpdf-core` configuration), see [Local Development and Configuration](local-dev.md).

## Upload Handling

External behavior (fields, returns, status codes) are described in [Create Task](../../api/01-Jobs/01-Create%20a%20Job.md#上传). Internally:

- PDF parsing, hashing, file storage, and database writes run on a blocking thread, not occupying the async execution thread.
- Parsing and Python-based repair have separate capacity limits, managed by a single application-level `UploadService`. This service shares its resources with the main port, the secondary port, separate upload endpoints, and OCR submission endpoints. The repair process (including repairing and then parsing) does not consume a normal parsing quota. The waiting time for both the parsing and repair processes shares a bounded queue; each stage has a time limit. If the queue is full or the timeout is reached, a 503 error is returned.
- The parsing process is terminated if a client disconnects before parsing starts, releasing the queue and input budget. If the client disconnects after the parsing process starts, the process will complete, and the quota will be consumed. Disconnecting does not necessarily mean the upload is rejected.
- The original PDF byte data is released before the repair process starts. There's also an input budget based on MiB, which limits the buffer space available to the processing layer: if the total usage exceeds the budget, a 503 error is returned. This is not the total RSS limit: multipart buffers are checked before admission, and decoded parsing memory is counted separately.
- The Python repair process has a 60-second timeout, after which the child process is killed and the resources are released. If the repair tools are unavailable or the page limit is exceeded, a 503 error is returned. The stdout/stderr from the Python repair process is not returned to the client.
- Failed uploads only clean up the directories created by the upload process. Upload records and document records are committed in a single SQLite transaction; duplicates are removed based on the content hash, and the original input hash remains unchanged.
- Synchronous PDF parsing is isolated and has a limited degree of concurrency, but it will not be forcibly terminated by a clock-based timeout. Process crashes and cleanup failures may still leave orphaned files on disk; this is not a distributed transaction in the file system and database.

Configuration (set before process startup, restart required if changed; read once when building `AppConfig` and passed explicitly to the service, not re-read during idle time or subsequent requests). Capacity is not registered globally by directory: each independent `build_state` has its own capacity, even if the upload directories are the same. To share capacity, explicitly use the same service instance. This is a process-level limit and does not cross API process boundaries.

| Environment Variable | Default | Range |
|---|---|---|
| `RUST_API_UPLOAD_PARSE_WORKERS` | CPU core count, max 4 | 1–32 |
| `RUST_API_UPLOAD_REPAIR_WORKERS` | 2 | 1–8 |
| `RUST_API_UPLOAD_QUEUE_CAPACITY` | 8 shared wait slots | 0–64 (0 means no waiting) |
| `RUST_API_UPLOAD_QUEUE_WAIT_MS` | 5000ms per stage | 1–60000 |
| `RUST_API_UPLOAD_BUFFER_MIB` | 512 | 1–16384 |

Values outside the range are clamped. The default values are conservative starting points, not optimal throughput. The total number of slots = parsing quota + repair quota + queue capacity (including publishing). The buffer may be rejected earlier due to pressure. To upload PDFs larger than 512 MiB, adjust both the input budget and the single upload limit. The entire file is read into memory once, and the content (images, page content, fonts) is parsed and discarded. Performance testing should include the RSS of the parser and the traffic of other APIs, not just the upload throughput.

## Internal Interface of the Model Executor

The translation worker invokes the upstream model through the Rust executor:

- `POST /api/v1/internal/model/jobs/:job_id/requests`
- `GET /api/v1/internal/model/jobs/:job_id/requests/:operation_id`
- `POST /api/v1/internal/model/jobs/:job_id/requests/:operation_id/cancel`

These endpoints, in addition to the `X-API-Key` header, require an `Authorization: Bearer <capability token>`. The token is 64 hexadecimal characters long, bound to a specific job, and issued by the job runtime when the worker starts. The API key of the application is never used as a capability token. There is no interface for issuing tokens: `POST /api/v1/internal/model/jobs/:job_id/capability` is not called and is deprecated. This endpoint is closed to external users.

The token is checked before parsing the request body. If an invalid token is provided, a `401` error is returned without revealing any information about the request body. When a valid token is provided, errors in the request body are handled according to the standard parsing rules (see [Response Format](../../api/00-Conventions/01-Response%20Format.md#request-body-parsing)). The response is a raw JSON object (`ModelOperation`), and errors return a standard error format. Timeouts are described in [Limits](../../api/00-Conventions/04-Limits.md#timeouts).

Messages can include images (starting 2026-11-25): The `content` field can still be a string; when including images, it's a list of OpenAI Chat fragments: `{"type":"text","text":…}` and `{"type":"image_url","image_url":{"url":"data:image/png;base64,…","detail"?:"auto|low|high"}}`. The executor only calls `/chat/completions` and forwards the data.  The rules are: images can only be in the `user` message; only data URLs (png / jpeg / webp / gif, not URLs) are accepted; a maximum of 4 images are allowed per request, with a maximum size of 4 MB per image; the total text size is still limited to 512 KB. The request body limit for this endpoint is `large_body` (24 MB), while the other endpoints have a 2 MB limit. The serialized request for text-only requests is the same as before, and the fingerprint of the request is already stored. Only the fingerprint of the request is stored in the database, not the message content (including images). The Python side's `request_chat_content` checks this before passing it to the executor (`model_wire.executor_accepts_images`), rejects image URLs, system images, and requests with more than 4 images, and returns an error.

## Metrics Counting

The counters in `/metrics` and the data in `<data_root>/diagnostics/route_usage.json` (`app/route_usage.rs`) are the same: the data starts from the `since` timestamp and is not lost on restart. The file includes `route_stats` (for each key: `status`, `latency_ms` with buckets `le_50`/`le_200`/`le_1000`/`le_5000`/`gt_5000`, `latency_us_sum`, `streaming`), and the `routes` section remains unchanged. The external description is in [Metrics](../../api/08-Debugging%20and%20Diagnostics/04-Operational%20Metrics.md).

## Client Requirements (in Progress)

The external view is in [In Progress](../../api/02-Progress%20Events/04-Live%20Translation.md).

- **Page Snapshot Interface:** This interface first selects the most recently submitted `translate` pipeline unit for the current page, and then reads the immutable snapshot with the original SHA-256 value equal to the `page_hash` from the `.translation-checkpoints/generation-*` directory. Failing to read this snapshot will result in the translation page file being overwritten.
- **Order Matters:** The order is intentional: first, write the page snapshot atomically; then, submit the pipeline unit and event; next, send an SSE notification; finally, the client reads the authoritative page. This prevents clients from seeing translations that appear briefly and then disappear due to disconnections or service restarts.
- **Page Visibility:** Every page must have a corresponding, submitted `translate` unit that includes the exact snapshot hash for that page to be visible to the reading layer. Reporting only the old, global `last_committed_unit` checkpoint cannot authorize dirty pages, even if the file exists on disk. Attempts to read such pages will intentionally return a `LIVE_TRANSLATION_PAGE_NOT_COMMITTED` error.
- **Multi-Page Updates:** When updating multiple pages at once, the worker includes an optional `committed_pages` array in `pipeline_checkpoint_v1`. Each element in this array contains `unit_key`, `unit_order`, `page_index`, `page_hash`, and `changed_item_ids`. Even pages where only the content has changed (e.g., adding `translation_diagnostics`, re-saving each page) should be reported. In this case, `changed_item_ids` should be empty, so that the submitted `page_hash` matches the unique snapshot. The Rust code populates the `changed_item_ids` in the event with the `unit_key` for the page, but the client ignores this field.
- **Atomic Operations:** Rust validates and submits the entire array within a single SQLite transaction and an authoritative commit sequence.  It then generates a persistent refresh event for each page. Older top-level unit fields can still be used by legacy workers, but they should not be mixed with `committed_pages` in a single observation. If any page is invalid, the entire batch becomes invisible. `unit_order` represents a stable document order, not the completion order. Concurrent workers may submit pages out of order, but this will not cause the highest committed cursor for the stage to regress. The authoritative change order comes from the fenced commit sequence.
- **Layout Projection:**  This process reads page dimensions, block `item_id`, `bbox`, original text, and type from the normalized OCR document. When a valid layout plan is available, the block's `bbox` uses the background box from the plan. `padding_*` represents the difference between the background box and the content box, and is persisted. `typography` reads structured rendering preheating lists, and font information reads rendering settings that are persisted with the task.

## Reading Host Port Handover

The frontend host can achieve reader runtime without parsing the raw data:

```ts
ReaderDataPort.loadArtifacts(jobId)
ReaderDataPort.loadArtifactManifest(jobId)
ReaderDataPort.loadMarkdownDocument(jobId)
ReaderDataPort.loadRegions(jobId)
ReaderDataPort.loadMetadata(jobId)
ReaderLiveTranslationPort.loadLayout(jobId)
ReaderLiveTranslationPort.loadPage(jobId, pageIdx)
ReaderLiveTranslationPort.streamEvents(jobId, cursor)
```

The host is responsible for authentication, HTTP/SSE transport, mocking, and converting the online contract into the reader's own DTO. Reusable reader packages should not depend on the API client, should not read the RetainPDF product agreements, and should not branch on the backend's message text.  See the [Reading Interface](../../api/12-Reading/01-Reading%20API.md) for details.

## Backup, Restore, and Synchronization

- **Background Tasks:** Database recovery, manual/automatic backups, and a single synchronization cycle are all performed in `tokio::spawn` tasks that run independently of requests. These tasks hold the service lock, the "synchronization pause" guard, and the `running` flag (the drop guard resets the flag). HTTP handler functions only wait for the results, so client disconnections will not release the lock while the background task is still running (2026-10-22).
- **Restore Process:** The restore process first checks for backups, then creates a "before-restore" safety backup. It prepares a copy for unpacking within a single transaction (upgrading the schema, resetting synchronization accounting, clearing expired PIDs), then checks `restore_blockers` again, and finally uses a single SQLite online backup to bring the copy online. If any of these steps fail, the active library is not touched. The result of the last restore is kept in memory, which is available at `GET /backups` as `last_restore`.
- **Synchronization APIs:** `GET /backups` and `GET`/`PUT /sync` read and write to SQLite in blocking threads. `PUT /sync` first validates the entire input and then writes it in a single transaction. `POST /sync/test` uses a lightweight WebDAV client (10-second request timeout, no retries, uses a regular PUT for probing files), with an overall 60-second timeout. See [Database Backup](../../api/10-Backups/01-Database%20Backups.md) and [Multi-Device Synchronization](../../api/09-Sync/01-Multi-Device%20Sync.md) for more information.

## Protocol Name

`workflow = "book"` is the name of the complete process within the protocol. This is kept for API stability and does not represent the user-facing entry point, which should expose the service provider's name.
> English translation of [backend/api/RUST_API_ARCHITECTURE.md](../../../../backend/api/RUST_API_ARCHITECTURE.md). The Chinese original is authoritative.

## Rust API Architecture

This document answers one question:

**What are the team collaboration boundaries for `rust_api` now, and where is it appropriate to make changes?**

This document does not cover history or compatibility migrations. It focuses solely on the current main codebase.

Related documentation:

- Main entry point:
  [`README.md`](README.md)
- Directory map:
  [`RUST_API_DIRECTORY_MAP.md`](RUST_API_DIRECTORY_MAP.md)
- Current running main branch:
  [`CURRENT_API_MAP.md`](CURRENT_API_MAP.md)
- OCR provider boundary:
  [`OCR_PROVIDER_CONTRACT.md`](OCR_PROVIDER_CONTRACT.md)
- Stage runtime contract:
  [`STAGE_EXECUTION_CONTRACT.md`](STAGE_EXECUTION_CONTRACT.md)
- Rust-side artifact boundary:
  [`../../docs/core/rust_api/10-Rust %E4%BE%A7 Artifact Boundary.md`](../../../../docs/core/rust_api/10-Rust 侧 Artifact Boundary.md)
- External API specifications:
  [`API_SPEC.md`](API_SPEC.md)

## 1. Overall Layering

The current `rust_api` is divided into 6 layers:

1. `app`
2. `routes`
3. Application entry point within `services`
4. Internal implementation within `services`
5. `job_runner`
6. `ocr_provider`

Dependencies must flow in one direction only:

```text
app -> routes -> application services -> internal services -> job_runner / ocr_provider
```

Backwards dependencies are prohibited.

For example:

- `routes` should not know how to construct Python worker commands.
- `job_runner` should not know about HTTP headers or JSON envelopes.
- `ocr_provider` should not know about the structure returned by the routing layer.

## 1.1 Allowed Locations for `AppState`

`AppState` is not a general-purpose dependency injection container. It is currently only allowed in the following locations:

- `app/*`
  Responsible for assembling and holding global resources.
- `axum` route entry functions
  Specifically, the layer that unwraps `State(AppState)`.
- A small number of boundary assembly points
  Used to compress `AppState` into narrower `deps` structures.
- Test helper code.

Directly passing `AppState` downwards is prohibited:

- To the business implementation main branch within `services`.
- To the runtime main branch within `job_runner`.
- To `ocr_provider`.
- To the presentation/view assembly layer.

If a module requires resources, the correct approach is:

1. Extract the required fields from `AppState` in the boundary layer.
2. Assemble them into an explicit `deps` struct.
3. The business module should only receive this narrower `deps`.

The following are currently established patterns:

- `routes/common.rs`
  Responsible for lightweight `deps` builders on the route side, `request_base_url(...)`, and `ok_json(...)`.
  - `build_jobs_route_deps` → `JobsFacade`
  - `build_library_route_deps` → `LibraryDeps` + `JobsFacade` (for library-initiated translation and similar scenarios)
  - `build_glossary_route_deps` / `build_upload_route_deps` / `build_health_route_deps`
- `routes/download_response.rs` / `routes/download_response/**`
  Responsible for the response boundary for file downloads, Markdown, previews, covers, and thumbnails.
- The `provider_api.rs` file in the `retainpdf-providers` package
  Responsible for the application facade for provider credentials; the route only interacts with the narrowed `ProviderApiDeps` and public DTOs, not directly with provider client/probe implementations.
- The `provider_probe.rs` / `provider_probe/*` files in the `retainpdf-providers` package
  Represent the internal boundary within the package, separated into `types / url_policy / ocr / deepseek`. New providers should not re-bundle URL policies, HTTP classifications, and public DTOs into a single file.
- The `fonts/api.rs` / `fonts/service.rs` files in the `retainpdf-platform` package
  Responsible for the font application facade and internal scanning/persistence, respectively. `routes/fonts.rs`
  only handles bounded multipart consumption and HTTP envelopes, and does not execute fontconfig or file-related business logic.
- The `health_api.rs` file in the `retainpdf-platform` package
  Responsible for liveness/readiness projection and supervisor state aggregation. The public health route
  only maps HTTP status codes and does not directly read the database or supervisor global state.
- `routes/common/response.rs`
  Responsible for the unified packaging of JSON responses (`ok_json`, wrapping in `ApiResponse`).
- `app/jobs.rs::build_process_runtime_deps(...)`
  Responsible for runner assembly.

The following rules are fixed for the runner side:

- `job_runner` only exposes `ProcessRuntimeDeps::new(...)`.
- The assembly responsibility for `AppState -> ProcessRuntimeDeps` remains in the `app/*` boundary layer.
- `ProcessRuntimeDeps`
  Only used by the orchestrator-level entry point.
- `JobPersistDeps`
  Responsible for the persistent/event resources of the group `db + data_root + output_root`. Leaf helpers should use this instead of the entire runtime `deps` package.
  - `ocr_flow/bundle_events`, `render_flow_artifacts`, and `translation_flow_artifacts`
    are fixed as persistence-only boundaries; the caller passes `&deps.persist`. These modules should not receive `ProcessRuntimeDeps`, global configuration, or execution control resources. The rule still applies after splitting into sub-modules.
- `app/state.rs`
  Only responsible for assembling `AppState`. The recovery of running tasks during startup has been moved to the `job_runner/startup_recovery.rs` file in the runner package.
- `job_runner/lifecycle.rs`
  Only retains the top-level orchestration of the runner. "Queued persistence/short-circuit cancellation" and "execution dispatch by workflow" should remain as small helpers, not re-introduced into a large function.

Do not directly introduce `AppState` into `job_runner`.

Avoid repeatedly writing a local `route_deps(...)` in each route file.

## 1.2 Internal vs. External Contracts

This boundary must be clearly defined:

- `CreateJobInput` / `ResolvedJobSpec` / `JobSnapshot`
  are **internal runtime contracts**.
- `JobDetailView` / `JobEventListView` / `TranslationDiagnosticsView`
  are **external API contracts**.

Internal contracts are allowed to hold real credentials:

- `translation.api_key`
- `ocr.mineru_token`
- `ocr.paddle_token`

However, these fields can only exist in:

- Runtime memory
- SQLite job record
- Worker environment variables
- `credential_ref` in the stage spec

The following are prohibited:

- HTTP JSON responses
- External diagnostics/replay/debug payloads
- Events API payloads

The current security adaptation layers are divided into two categories:

1. `public_request_payload(...)`
   Projects the internal `ResolvedJobSpec` into a request payload that can be returned externally.
2. `models/redaction.rs`
   Responsible for uniformly redacting any string/JSON payload.

Team collaboration rules:

- If a new external view is added, first determine whether it consumes an internal or external contract.
- Any change that directly serializes an internal object into HTTP is considered an error by default.
- When adding a new secret field, it must be updated in the redaction module, not patched locally in the route.

## 1.3 Configuration Boundary

`../packages/retainpdf-core/src/config.rs` is the configuration facade. The API crate re-exports it using `crate::config` to maintain compatibility for callers. The actual configuration groupings are located in `../packages/retainpdf-core/src/config/*`:

- `paths.rs`
  Only handles paths for `root/data/scripts/jobs/uploads/downloads` and runtime directory creation.
- `auth.rs`
  Only handles `auth.local.json`, API keys, concurrency, and simple ports.
- `server.rs`
  Only handles bind host, API port, and Python binary.
- `upload.rs`
  Only handles global upload size/page limits.
- `provider.rs`
  Only handles MinerU/Paddle/DeepSeek provider runtime, HTTP timeout, retry, and provider upload thresholds.
- `job_runner.rs`
  Only handles queue polling, worker termination, AI failure diagnosis, and synchronous waiting for runner parameters.
- `env_vars.rs`
  Contains env variable reading helpers.

When adding new deployable parameters, first determine which sub-module they belong to, and do not re-introduce env parsing into `config.rs`. `config.rs` is only responsible for:

1. Parsing environment sources using `from_env()`.
2. Parsing desktop sources using `from_desktop()`.
3. Assembling a compatible `AppConfig` using internal `AppConfigParts`.

The following should not be configured:

- API paths
- Stage names
- Artifact keys / artifact groups
- Schema versions
- Stdout labels
- External JSON field names

These are protocol constants, not deployment parameters. Making them environment variables would destabilize the frontend, Python workers, tests, and historical job interpreters.

## 1.4 Architectural Gatekeeping

This boundary is enforced not only by documentation but also by automated checks:

- Local command:
  `python3 backend/api/scripts/check_architecture.py`
- CI workflow:
  `.github/workflows/rust-api-architecture.yml`

The gatekeeping currently covers at least:

- `AppState` cannot flow back into the `services/job_runner/ocr_provider` main branch.
- `routes` cannot directly depend on `job_runner`.
- `routes` cannot use full-qualified calls like `crate::services::*` to bypass the application facade allowlist.
- `routes/jobs/*` cannot repeatedly define local `route_deps(...)`.
- Business routes cannot directly use Axum `Json` / `Query` / `Path` / `Multipart` input extractors; they must be wrapped using `routes/common/extractors.rs` to ensure that rejections also return a unified JSON error contract.
- Multipart files and text fields must be consumed using the bounded streaming helpers in `routes/common/extractors.rs`; direct calls to `field.bytes()` / `field.text()` are prohibited to avoid allocating the entire field into memory before business-size validation.
- The artifact/download boundary layer is not allowed to start understanding provider raw internal fields.
- Published Markdown artifacts are not allowed to re-derive from `provider_raw_dir/full.md` or `provider_raw_dir/images`.

If the allowlist needs to be adjusted, it must be updated in both the script and this document, not just one of them.

## 1.4 Artifact Boundary

The Rust-side artifact boundary is fixed in four layers:

1. `provider raw`
2. `normalized`
3. `published artifact`
4. `download API`

Dependencies and responsibilities must flow in one direction only:

```text
provider raw -> normalized -> published artifact -> download API
```

The minimum definition for each layer is:

- `provider raw`
  A snapshot of the provider's original result, used for fidelity, traceability, debugging, and normalization input.
- `normalized`
  A unified document contract for OCR to translation/rendering.
- `published artifact`
  The Rust-side registration, discovery, and export layer for job artifacts.
- `download API`
  The outermost HTTP download exposure layer.

Key Rust-side points:

- [../packages/retainpdf-core/src/storage_paths.rs](../../../../backend/packages/retainpdf-core/src/storage_paths.rs)
  Facade; now split into `constants / job_paths / path_ops / resolvers / registry`.
- [../packages/retainpdf-files/src/artifacts/mod.rs](../../../../backend/packages/retainpdf-files/src/artifacts/mod.rs)
  Artifact facade (the file package has been separated into the `retainpdf-files` package); now split into `registry / bundle / response`.
- [src/routes/download_response.rs](../../../../backend/api/src/routes/download_response.rs)
  Responsible for the HTTP response boundary for file downloads, Markdown, previews, covers, and thumbnails.
- [src/routes/common/response.rs](../../../../backend/api/src/routes/common/response.rs)
  Responsible for the unified packaging of JSON responses (`ok_json`).

Boundary rules:

- `storage_paths.rs` and the `src/artifacts/*` files in the file package
  Only handle files, artifact keys, and stable resources; they do not interpret the internal JSON structure of the provider raw data.
- `storage_paths::resolve_*` is only called by exported modules: the download entry point for tasks, the original Markdown, the document files, the artifact list for file packages, and the derivative products.
  Task packages and library packages that need to read persisted artifacts should call the task package's
  `stored_path(task, data_root, StoredFile::...)`
  and only specify which artifact is needed, not how it is stored (starting 2026-10-17, `check_artifact_path_ownership` is responsible;
  starting 2026-10-19, any string literals in modules other than the exported modules that contain artifact storage locations such as `ocr/normalized` and `document.v1.json` will also be considered self-defined).
- `db.rs`
  Now only retains the `Db` facade; row decoding and schema checking have been moved to
  `../../database/retainpdf-db/src/db/rows.rs` and `../../database/retainpdf-db/src/db/schema/`, respectively.
- `routes/jobs/files.rs`
  Only exposes the stable download entry point and does not promise the semantics of provider-specific fields.
- `normalized-document` / `normalization-report`
  Belong to the normalized boundary, not the provider raw boundary.
- `provider_result_json` / `provider_raw_dir`
  Belong to the provider raw boundary and can only be downloaded as explicit artifacts, not as a unified document interface.
- Published Markdown materialization
  Must preserve the relative path semantics of the provider's image. It is allowed to add a page scope prefix, but not to rewrite the internal path structure into a custom directory rule.

Quick check:

- If a change requires the download layer to understand provider fields like `layoutParsingResults` or `prunedResult`, it means the boundary has been violated.
- If a change only adds an artifact key, adjusts resource paths, or adjusts the stable download entry point, it should typically be in the published artifact or download API layer.

## 1.4 Published Markdown Artifact Boundary

This is a boundary that has recently been tightened:

- `provider_result_json`
- `provider_raw_dir`

Belong to the provider raw.

- `ocr/normalized/document.v1.json`

Belongs to the unified contract after normalization.

- `md/full.md`
- `md/images/`
- `markdown_bundle_zip`

Belong to the published job artifact.

Rules:

1. `provider_raw_dir` can preserve the provider's original response and debugging materials.
2. `provider_raw_dir` should not be used as a fallback source for published Markdown artifacts.
3. External resource resolution functions such as `resolve_markdown_path()` and `resolve_markdown_images_dir()` can only resolve published paths such as `job_root/md/*`.
4. If a provider wants to expose Markdown in the future, it should explicitly add a publish/materialize step instead of letting the download layer or storage layer guess the provider raw layout.

Additional constraints:

- The publish/materialize process can perform "conflict resolution packaging," such as adding a `page-N/` prefix to image paths for multi-page tasks.
- Image paths in Markdown must point to published directories such as `md/images/`.
- However, it is not allowed to rewrite the provider's internal relative path structure.
- For example, if Paddle returns `<img src="imgs/foo.jpg">`, after publishing, it can be `images/page-6/imgs/foo.jpg`.
- It cannot be transformed into a custom directory rule such as `assets/foo.jpg` or other repository-private naming conventions.

The reason is simple:

- The `provider raw` changes frequently.
- The `published artifact` is the external stable download path.
- If the two are mixed, `markdown_ready` will become distorted, and the download interface will couple with the provider's private structure.

## 2. Module Responsibilities

### 2.1 `app/`

Files:

- [src/app/mod.rs](../../../../backend/api/src/app/mod.rs)
- [src/app/state.rs](../../../../backend/api/src/app/state.rs)
- [src/app/router.rs](../../../../backend/api/src/app/router.rs)
- [src/app/endpoints.rs](../../../../backend/api/src/app/endpoints.rs) (Definition of the API registry; routes are registered in the tables in `app/router/**`)
- [src/app/server.rs](../../../../backend/api/src/app/server.rs)

Responsibilities:

- Assembling `AppState`.
- Starting the HTTP server.
- Mounting routes.
- Recovering running jobs during startup.

What it should not do:

- It should not write business validations.
- It should not create job views.
- It should not determine worker workflows.

### 2.2 `routes/`

Directory:

- [src/routes](../../../../backend/api/src/routes)

Responsibilities:

- HTTP request parsing.
- Header/Query/Multipart extraction.
- Passing the request to the service.
- Returning a unified JSON/file response.

What it should not do:

- It should not directly access SQLite details.
- It should not directly read artifact files.
- It should not directly construct Python commands.

The routes have now been unified to the application facade:

- jobs → [packages/retainpdf-jobs/src/facade.rs](../../../../backend/packages/retainpdf-jobs/src/facade.rs)
- library → [packages/retainpdf-library/src/api.rs](../../../../backend/packages/retainpdf-library/src/api.rs)
- glossaries → [../packages/retainpdf-glossaries/src/api.rs](../../../../backend/packages/retainpdf-glossaries/src/api.rs)
  → `retainpdf-glossaries` package containing `{records,entries,csv}.rs`
- uploads → [../packages/retainpdf-ingest/src/uploads/api.rs](../../../../backend/packages/retainpdf-ingest/src/uploads/api.rs) (entry point has been split into a separate package `retainpdf-ingest`)

(AI agent, agent document operations, and runtime sessions were removed along with RetainPDF's own AI services on 2026-11-03, leaving only the AI in Studio.)

In other words:

- `routes/jobs/*` only calls `JobsFacade` through the response boundary.
- `routes/library.rs` / `library_data.rs` / `collections.rs`
  only calls the `src/api.rs` of the `retainpdf-library` package (through `build_library_route_deps`).
- `routes/common.rs`
  serves as a stable export entry point; `routes/common/**` preserves deps builders,
  base URL, unified HTTP envelope, and secure input extractor within their respective domains.
- `routes/download_response/**`
  only provides the file response endpoint.
- `routes/common/response.rs`
  only contains JSON response wrappers (`ok_json`).
- `routes/glossaries.rs`
  only calls the facade of the glossary package (`retainpdf-glossaries`).
- `routes/uploads.rs`
  only calls the facade of the ingest package (`retainpdf-ingest`).

**Library route file responsibilities (HTTP boundary, business logic not within route):**

| Route file | HTTP boundary |
|------------|---------|
| `library.rs` | book lists/details/deletion, book cover/thumbnail |
| `library_data.rs` | document CRUD/media/translation, search |
| `collections.rs` | collection CRUD and document members |

Quick check:

- To modify HTTP input/output, look at `routes/*`.
- To modify use case orchestration, look at the application service.
- To modify provider/worker/stage behavior, do *not* start by modifying the route.

### 2.3 `services/` application entry points

Directory:

- [src/services](../../../../backend/api/src/services) (only `mod.rs` remains, which bundles the 8 domain packages into `crate::services::<domain>`; the code is in `../packages/retainpdf-<domain>/src`)

Responsibilities:

- Provides stable entry points for routes.
- Responsible for use case orchestration and returning external views.
- Abstracts away resource assembly details such as `db/config/data_root/storage`.

Currently established application entry points:

- [packages/retainpdf-jobs/src/facade.rs](../../../../backend/packages/retainpdf-jobs/src/facade.rs)
- [packages/retainpdf-library/src/api.rs](../../../../backend/packages/retainpdf-library/src/api.rs)
- [../packages/retainpdf-glossaries/src/api.rs](../../../../backend/packages/retainpdf-glossaries/src/api.rs)
- [../packages/retainpdf-ingest/src/uploads/api.rs](../../../../backend/packages/retainpdf-ingest/src/uploads/api.rs)

The glossary application entry point uses `GlossaryApiDeps` to hide `Db`; HTTP routes can only hold this narrow dependency.
The internal implementation is divided by responsibility into `records.rs` (persistence CRUD), `entries.rs` (task merging and normalization),
and `csv.rs` (import parsing) to avoid re-combining these into a single file within the route.

Rules:

- Routes should only depend on these entry points.
- Do not let routes directly assemble `db + config + helper + artifact service`.
- If the application service continues to grow, prioritize splitting it into facade submodules or deps sub-structures, rather than reverting to a single entry point file with a single set of dependencies.
- Request and response types for library domain operations (document lists, searches, folders, bookshelves) are in the `src/views.rs` of the library package.
  Records stored in the library (`DocumentRecord`, etc.) remain in the core package, and `db/*` should be used. Routes still import from `rust_api`'s
  `models::api` (`src/models.rs`) without needing to know which package the type is in.

#### Library package `retainpdf-library` (`api.rs` + other modules)

Modular monolith for the library domain ( **not** a microservice split):

```text
routes/library*.rs, collections.rs
  → library/api.rs (view-level API)
      → library package internal modules
           books | documents | media | translate
           search | collections
      → JobsFacade   (only creates jobs for translate-from-library)
      → derived_artifacts (only used internally by media for cover/thumbnail)
```

- [packages/retainpdf-library/src/api.rs](../../../../backend/packages/retainpdf-library/src/api.rs)
  The only allowed library service import for routes.
- [packages/retainpdf-library/src/](../../../../backend/packages/retainpdf-library/src)
  Internal implementation; `LibraryDeps` holds `db + data_root + output_root + downloads_dir + scripts_dir + python_bin`.
- Translation initiated from the library: `library/translate.rs` only calls
  `JobsFacade::create_submission` after a document upload, avoiding the job creation pipeline; passes
  `source.artifact_job_id` which is validated by `ocr_artifact_reuse.rs` for document ownership,
  successful OCR stage, required artifacts, provider compatibility, and page coverage.  If it fails, it does not
  silently fail but triggers a retry of OCR.
- File stream responses remain in the route: `stream_file` / download response; the service only returns the path or bytes.

Other cross-domain correctness boundaries:

- Live translation is handled by `services/jobs/progress/live_translation.rs` by selecting an immutable checkpoint from submitted
  `pipeline_units`; SSE is only a refresh hint, and the route
  should not directly treat worker mutable files as authoritative translations.  Multi-page flushes are submitted in batches within a single SQLite transaction and
  authority generation using `pipeline_checkpoint_v1.committed_pages`, and no page should be visible if any page is invalid.
- The unified error shape is generated by the `AppError` and the secure extractor boundary; the route should not
  expose Serde/Axum parsing details, secrets, signed URLs, or absolute file paths.

### 2.4 Internal implementation in `services/`

Current key responsibilities:

- [packages/retainpdf-jobs/src/lifecycle/snapshot_factory.rs](../../../../backend/packages/retainpdf-jobs/src/lifecycle/snapshot_factory.rs)
  Responsible for job snapshot/command assembly.
- [packages/retainpdf-jobs/src/lifecycle/launcher.rs](../../../../backend/packages/retainpdf-jobs/src/lifecycle/launcher.rs)
  Responsible for job persistence and execution launch.
- [packages/retainpdf-jobs/src/runtime_gateway.rs](../../../../backend/packages/retainpdf-jobs/src/runtime_gateway.rs)
  Responsible for consolidating runtime capabilities from the services side.
- [packages/retainpdf-jobs/src](../../../../backend/packages/retainpdf-jobs/src)
  Responsible for job-related business logic.
- [packages/retainpdf-library/src](../../../../backend/packages/retainpdf-library/src)
  Responsible for library domain business logic (see 2.3).
- [../packages/retainpdf-files/src/artifacts/presentation.rs](../../../../backend/packages/retainpdf-files/src/artifacts/presentation.rs)
  Only converts `ArtifactLinksView` to public artifact display data, and provides this through the files package facade (`services::files`)
  for use in task projection; it does not read the DB, task status, or file system, and cannot call back to task or library business modules.
  (The bookshelf projection `book_projection` was removed along with `/library/books` on 2026-10-22).
- [../packages/retainpdf-files/src/derived_artifacts](../../../../backend/packages/retainpdf-files/src/derived_artifacts)
  Responsible for derived artifacts such as covers/thumbnails/page previews (called by library media/jobs downloads, but **not** directly by routes).

The following `services/<domain>/...` are **logical paths**: the 8 domains are independent packages, and the actual code is in
`backend/packages/retainpdf-<domain>/src/...` (`services/mod.rs` only bundles the packages into `crate::services::<domain>`).

The `services/jobs` directory and the `routes/jobs/` and `app/router/jobs/` directories are divided into 8 categories (9 categories defined on 2026-10-16, 2026-11-03 removed `ai/`;
see `docs/ops/planning/api-reorg/20261016-任务接口分类实现记录.md`).

| Directory | Category | Main Content |
|---|---|---|
| `lifecycle/` | Task | `creation/` (only entry point `submit_job`), `validation`, `snapshot_factory`, `launcher`, lists and details, `/jobs` entry point |
| `actions/` | Action | Cancel, full rerun, retry stage, continue plan, stage plan, OCR ambiguity handling |
| `progress/` | Progress | `event_feed/`, `live_stage`, `live_translation`, `stage_view` |
| `files/` | File | `downloads/` (only download entry point `JobDownloads::open`), file lists, readiness status |
| `reports/` | Report | Failure reasons, translation diagnosis and quality checks, pagination/scaling, fine-grained edits |
| `reader/` | Reader | `reader_regions/`, original Markdown |
| `translations/` | Translation | View by entry, manual edit, edit history, re-translate |
| `data/` | Data | Generic data retrieval based on registration form |

The root directory contains shared components: `facade.rs`, `deps/`, `presentation/`, `query.rs`, `runtime_gateway.rs`,
`summary_loaders/`, `support.rs`.

#### `services/jobs/facade.rs`

File:

- [packages/retainpdf-jobs/src/facade.rs](../../../../backend/packages/retainpdf-jobs/src/facade.rs)

Responsibilities:

- Provides a unified entry point for the route layer: `JobsFacade`.
- Shields against underlying details such as `db/config/data_root`.
- `facade.rs` only contains structs; the `impl JobsFacade` for each use case is written in the directory of its class
  (e.g., `lifecycle/submission.rs`, `actions/rerun.rs`, `translations/edits.rs`).
- The entry points for read-only queries are in `query.rs`'s `JobQueries`, with query methods for each class written in the `queries.rs` of their respective directories.
- Command-side and query-side dependencies are separated to avoid a single, large set of dependencies that includes create/query/debug/download.

Rules:

- When adding new job route capabilities, determine which of the 8 categories it belongs to and add it to the corresponding directory, and then the route calls it.
- Resources that need to be created or canceled should be added to `CommandJobsDeps`.
- Resources that need to be queried or downloaded/debugged should be added to `QueryJobsDeps`.

#### `services/jobs/lifecycle/creation`

Directory:

- [packages/retainpdf-jobs/src/lifecycle/creation](../../../../backend/packages/retainpdf-jobs/src/lifecycle/creation)

Responsibilities:

- `submit.rs`
  The only entry point for creating new tasks: `submit_job`, and for re-running existing tasks in place: `relaunch_in_place`.
- `job_builders.rs`
  Only responsible for parsing the input into a `JobSnapshot`.
- `prepare.rs`
  Validates the input according to the workflow, finds uploads, and checks if existing OCR artifacts can be reused.
- `ocr_credentials.rs`
  Imports credentials into the credentials library and uses a lock.
- `dev_defaults.rs`
  Default values for the development stack.

Rules:

- To create a new task, call `submit_job`; `check_architecture.py`'s `check_job_entry_ownership` will prevent other calls.
- Do not re-assemble upload storage details in the facade or route.

#### `services/jobs/presentation`

Directory:

- [packages/retainpdf-jobs/src/presentation](../../../../backend/packages/retainpdf-jobs/src/presentation)

Responsibilities:

- `views.rs`
  Responsible for assembling API views.
- `mod.rs`
  Responsible for the presentation's external boundary.

Summary information is read from manifest/report/summary files in the root directory of the task package (shared components, not in
`presentation/`).

Rules:

- To modify JSON return structures, modify `views.rs`.
- To modify summary fields read from disk, modify `summary_loaders/`.
- Do not re-insert file reading logic into view assembly functions.

### 2.5 `job_runner/`

Directory:

- [../packages/retainpdf-runner/src/job_runner](../../../../backend/packages/retainpdf-runner/src/job_runner)

Responsibilities:

- Job runtime scheduling
- Python worker startup
- stdout/stderr parsing
- Cancellation, timeouts, and failure attribution
- Execution link for OCR child jobs, translations, and rendering.

Current split:

- `lifecycle`
  Task queuing, execution slot scheduling, and distribution according to workflow.
- `cancel_registry`
  Cancellation request registry.
- `execution_queue`
  Concurrent slot waiting.
- `worker_command`
  Unified factory for stage command / stage spec / worker entry command; this is a neutral contract layer shared by `services` and `job_runner`.
- `worker_process`
  Process startup, environment injection, and process tree termination.
- `process_runner`
  Actual worker execution orchestrator.
- `process_runner/completion.rs`
  Classification and feedback of completion states for cancel/success/shutdown/failure.
- `process_runner/timeout_support.rs`
  Timeout text and timeout failure states.
- `process_runner/failure_ai_diagnosis.rs`
  Failure AI diagnosis request/response and event recording.
- `process_runner/io_support.rs`
  stdout/stderr consumption and stream reading policy during cancel; currently only uses `JobPersistDeps + canceled_jobs`.
- `runtime_state`
  Runtime state snapshot changes.
- `translation_flow`
  Translate / book related orchestrator; only responsible for chaining OCR child -> translate -> optional render.
- `translation_flow_child.rs`
  Upload source reading, parent task entering `ocr_submitting`, OCR child construction and `ocr_child_created` event.
- `translation_flow_stage.rs`
  Translate stage command preparation, `ocr_child_finished` event, and render stage preparation after translation.
- `translation_flow_support.rs`
  OCR completion determination, translation input extraction, and other pure rule support.
- `render_flow`
  Render-only link.
- `ocr_flow`
  OCR provider execution link.
- `ocr_flow/support.rs`
  OCR job saving, parent OCR state mirroring, transport/source-pdf failure handling, and `sync_parent_with_ocr_child(...)`.
- `ocr_flow/workspace.rs`
  Only responsible for OCR workspace path and directory preparation; currently only uses `output_root`.
- `ocr_flow/polling.rs`
  Only responsible for polling and cancel checks; `should_stop_polling(...)` currently only uses the cancel handle.
- `stdout_parser`
  stdout parsing facade.
- `stdout_parser/labels.rs` / `state.rs` / `stage_rules.rs` / `artifact_rules.rs` / `failure.rs`
  stdout line labels, shared parsing state, stage/artifact/failure rules.

#### `worker_command`

Directory:

- [../packages/retainpdf-data/src/worker_command](../../../../backend/packages/retainpdf-data/src/worker_command)

Responsibilities:

- `stage_specs.rs`
  Writes spec files for `provider/normalize/translate/render`.
- `entrypoints.rs`
  Selects Python script entry points and assembles entry parameters.
- `command_builder.rs`
  Only does command line construction details.
- [../packages/retainpdf-data/src/worker_command.rs](../../../../backend/packages/retainpdf-data/src/worker_command.rs)
  Only retains the external `build_*` facade.

Rules:

- To modify spec fields, modify `stage_specs.rs`.
- To modify worker entry scripts, modify `entrypoints.rs`.
- Do not rewrite JSON in the facade layer.

#### `job_runner/process_runner`

File:

- [../packages/retainpdf-runner/src/job_runner/process_runner.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner.rs)
- [../packages/retainpdf-runner/src/job_runner/process_runner/startup.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/startup.rs)
- [../packages/retainpdf-runner/src/job_runner/process_runner/execution.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/execution.rs)
- [../packages/retainpdf-runner/src/job_runner/process_runner/completion.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/completion.rs)
- [../packages/retainpdf-runner/src/job_runner/process_runner/timeout_support.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/timeout_support.rs)
- [../packages/retainpdf-runner/src/job_runner/process_runner/failure_ai_diagnosis.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/failure_ai_diagnosis.rs)
- [../packages/retainpdf-runner/src/job_runner/process_runner/io_support.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/process_runner/io_support.rs)

Responsibilities:

- `process_runner.rs`: Only contains the orchestrator logic for the worker process.
- `startup.rs`: Handles worker startup, PID persistence, and short-circuiting after startup. It only receives `JobPersistDeps + canceled_jobs + WorkerProcessRuntimeConfig`.
- `execution.rs`: Handles stdout/stderr tasks, process waiting, and timeout handling. It only receives `JobPersistDeps + canceled_jobs + WorkerProcessRuntimeConfig`.
- `completion.rs`: Handles completion state classification (excluding timeouts), successful shutdown noise detection, and failure reporting.
- `timeout_support.rs`: Handles timeout failure scenarios. It only receives `JobPersistDeps + project_root`.
- `failure_ai_diagnosis.rs`: Handles AI-assisted failure diagnosis.
- `io_support.rs`: Handles stdout/stderr consumption and special cancellation handling. Leaf helpers should not receive the entire `ProcessRuntimeDeps`.

Rules:

- Do not introduce new command construction logic here.
- Do not maintain the cancellation registry here.
- Do not decide on execution slot strategies here.
- For `execute_process_job(...)`, while the entire `ProcessRuntimeDeps` can be used, it must be converted into `persist`, cancellation handles, or narrow config projections before being passed down to leaf helpers.
- For functions like `spawn_worker_process(...)`, `spawn_started_process(...)`, `collect_process_execution(...)`, and `read_stdout(...)`, leaf helpers should only receive the config, persistence, and cancellation dependencies they actually need.

#### `job_runner` Stop Line

This is where decoupling efforts should stop:

- The orchestrator-level entry point continues to receive `ProcessRuntimeDeps`.
- Leaf helpers should only receive `JobPersistDeps`, `&Db`, narrow config projections, or cancellation handles.
- Avoid further breaking down the orchestrator into more cross-file small functions.
- Avoid introducing traits, wrappers, or facades solely to reduce the number of fields passed by 1-2.

#### `job_runner/translation_flow_*`

Files:

- [../packages/retainpdf-runner/src/job_runner/translation_flow.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/translation_flow.rs)
- [../packages/retainpdf-runner/src/job_runner/translation_flow_child.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/translation_flow_child.rs)
- [../packages/retainpdf-runner/src/job_runner/translation_flow_stage.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/translation_flow_stage.rs)
- [../packages/retainpdf-runner/src/job_runner/translation_flow_support.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/translation_flow_support.rs)

Responsibilities:

- `translation_flow.rs`: Contains the orchestrator for the parent translation job.
- `translation_flow_child.rs`: Responsible for uploading the source, transitioning the parent to `ocr_submitting`, creating the OCR child job, and emitting the `ocr_child_created` event.
- `translation_flow_stage.rs`: Responsible for OCR child completion events, preparing the translate stage command, and preparing the render stage after translation.
- `translation_flow_support.rs`: Responsible for pure rule-based helpers like `finalize_parent_after_ocr(...)` and `translation_inputs_from_artifacts(...)`.

Rules:

- Avoid duplicating OCR child construction details in the orchestrator.
- Avoid making persistence entry point selections in support helpers.
- Command preparation for translation and rendering should be centralized in the stage helper.

#### `job_runner/ocr_flow/*`

Files:

- [../packages/retainpdf-runner/src/job_runner/ocr_flow/mod.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/ocr_flow/mod.rs)
- [../packages/retainpdf-runner/src/job_runner/ocr_flow/support.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/ocr_flow/support.rs)
- And `transport / polling / mineru / paddle / artifacts / provider_result / workspace / markdown_bundle / bundle_download / status / page_subset / mineru_retry / mineru_polling / paddle_markdown`

Responsibilities:

- `ocr_flow/mod.rs`: Contains the OCR orchestrator, chaining transport -> normalize -> process runner.
- `ocr_flow/support.rs`: Responsible for saving OCR jobs, mirroring the parent OCR state, handling transport/source-pdf failures, and `sync_parent_with_ocr_child(...)`.
- Other sub-files: Handle provider transport, polling, downloading, raw result writing, markdown materialization, workspace, and status updates.

#### `job_runner/stdout_parser/*`

Files:

- [../packages/retainpdf-runner/src/job_runner/stdout_parser/mod.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/stdout_parser/mod.rs)
- [../packages/retainpdf-runner/src/job_runner/stdout_parser/labels.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/stdout_parser/labels.rs)
- [../packages/retainpdf-runner/src/job_runner/stdout_parser/state.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/stdout_parser/state.rs)
- [../packages/retainpdf-runner/src/job_runner/stdout_parser/stage_rules.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/stdout_parser/stage_rules.rs)
- [../packages/retainpdf-runner/src/job_runner/stdout_parser/artifact_rules.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/stdout_parser/artifact_rules.rs)
- [../packages/retainpdf-runner/src/job_runner/stdout_parser/failure.rs](../../../../backend/packages/retainpdf-runner/src/job_runner/stdout_parser/failure.rs)

Responsibilities:

- `mod.rs`: Facade; calls artifact/stage rules on a line-by-line basis.
- `labels.rs`: stdout contract label constants.
- `state.rs`: Shared parsing state for artifact/provider diagnostics.
- `stage_rules.rs`: Stage/progress-related rules.
- `artifact_rules.rs`: Artifact/metric-related rules.
- `failure.rs`: Provider failure attribution and detail extraction.

### 2.5 `ocr_provider/`

Directory:

- [../packages/retainpdf-data/src/ocr_provider](../packages/retainpdf-data/src/ocr_provider)

Responsibilities:

- Provider transport abstraction.
- Client for MinerU / Paddle, state mapping, and error classification.

Rules:

- Only handle provider communication and provider semantics here.
- Do not handle job view assembly, translation strategies, or HTTP response structures.

## 3. Current Main Call Chain

Main chain:

1. `POST /api/v1/jobs`
2. `routes/jobs/lifecycle.rs`
3. `services/jobs/facade.rs`, `services/jobs/lifecycle/submission.rs`
4. `services/jobs/lifecycle/creation/submit.rs` (`submit_job`)
5. `services/jobs/lifecycle/snapshot_factory.rs`
6. `services/jobs/lifecycle/launcher.rs`
7. `job_runner/lifecycle.rs`
8. `worker_command.rs`
9. `job_runner/process_runner.rs`
10. Python worker

In other words:

- The route only enters the facade.
- The facade only enters the service.
- The service only enters the runner.

## 4. Team Collaboration Guidelines

The following are hard constraints:

### Guideline 1

`routes/*` should not directly access:

- `Db`
- `job_paths`
- Manifest/report JSON files
- Python worker command details

### Guideline 2

`job_runner/*` should not depend on:

- `axum`
- `HeaderMap`
- HTTP response model

### Guideline 3

`ocr_provider/*` should not handle:

- Job view assembly
- Translation strategies
- Rendering strategies

### Guideline 4

If a change requires modifications to:

- The route
- The service
- The runner

Pause and ask if the boundaries are misaligned.

### Guideline 5

For new logic related to reading job summaries, prioritize placing it in:

- `services/jobs/summary_loaders/` (root directory of the job package)

Avoid scattering it across:

- The route
- The facade
- `views.rs`

## 5. Modification Guide

### Scenario 1: Adding a new job query interface

Modification order:

1. Determine which of the 8 categories it belongs to: `app/router/jobs/<category>.rs` and `routes/jobs/<category>.rs`.
2. `services/jobs/<category>/queries.rs` (`JobQueries` methods).
3. If assembling a view is required, modify `services/jobs/presentation/*`.

Avoid directly accessing the underlying components from the route, bypassing the facade.

### Scenario 2: Adding a new worker stage spec field

Modification order:

1. `worker_command/stage_specs.rs`
2. The corresponding Python `stage_specs` loader.
3. The worker consumption logic.

Avoid adding temporary parameters in the route or service layer.

### Scenario 3: Adding a new provider

Modification order:

1. `ocr_provider/<provider>/`
2. `job_runner/ocr_flow/*`
3. The Python provider pipeline.

Avoid scattering provider logic in the route or facade.

### Scenario 4: Adjusting job detail return fields

Modification order:

1. `services/jobs/presentation/views.rs`
2. If the field comes from a disk summary, modify `summary_loaders/`.

## 6. Current Recommendations

If further refactoring is needed, the priorities are:

1. Add more explicit request/response DTO boundaries for `services/jobs`.
2. Create documentation for the stage execution contract for `job_runner`.
3. Define a unified trait/capability contract for `ocr_provider`.

However, the current version is sufficient to support parallel development by multiple team members, provided that the dependency direction and guidelines are followed.

Related supplementary documentation:

- [`STAGE_EXECUTION_CONTRACT.md`](STAGE_EXECUTION_CONTRACT.md)
- [`OCR_PROVIDER_CONTRACT.md`](OCR_PROVIDER_CONTRACT.md)
> English translation of [backend/api/RUST_API_DIRECTORY_MAP.md](../../../../backend/api/RUST_API_DIRECTORY_MAP.md). The Chinese original is authoritative.

# Rust API Directory Map

This document answers one question:

**When modifying `rust_api`, which directory should you enter first?**

## Most Common Entry Points

- To modify HTTP interfaces:
  [`src/routes`](../../../../backend/api/src/routes)
- To modify job orchestration:
  [`packages/retainpdf-jobs/src`](../../../../backend/packages/retainpdf-jobs/src)
- To modify the library domain (documents/collections/search/assets/sessions/bundles):
  [`packages/retainpdf-library/src/api.rs`](../../../../backend/packages/retainpdf-library/src/api.rs) +
  [`packages/retainpdf-library/src`](../../../../backend/packages/retainpdf-library/src)
- To modify the worker execution pipeline:
  [`../packages/retainpdf-runner/src/job_runner`](../../../../backend/packages/retainpdf-runner/src/job_runner)
- To modify OCR provider distribution and adaptation:
  [`../packages/retainpdf-data/src/ocr_provider`](../packages/retainpdf-data/src/ocr_provider)
- To modify backend runtime parameters, provider timeouts/retries, paths, and authentication configuration:
  [`../packages/retainpdf-core/src/config`](../../../../backend/packages/retainpdf-core/src/config)
- To modify Python worker entry commands or stage specs:
  [`../packages/retainpdf-data/src/worker_command`](../../../../backend/packages/retainpdf-data/src/worker_command)

## Directory Map

### `src/runtime`

- `jobsd_supervisor.rs`: Subprocess startup, liveness checks, automatic restarts, and shutdown handling (the `ai_supervisor.rs` for the AI service, which was deleted along with the AI service on 2026-11-03).
- `app/server.rs`: Holds the shutdown channel and waits for supervised tasks to complete.
- The `health_api.rs` within the `retainpdf-platform` package exposes HTTP health status (the supervisor status is read and passed in by `routes/common/health.rs`); task control interfaces (the `runtime_gateway.rs` in the `retainpdf-jobs` package) are *not* part of the process supervisor and will not be moved along with directory names.
- The current state is still held by process-level atomic variables; this batch will not change the default startup method or in-process/remote semantics.

### `src/app`

Job dependencies are assembled by `app/jobs.rs`; dependencies are defined in the `deps/` directory of the job package (logical path `services/jobs/deps/`):
`command.rs` handles submission, snapshots, and control; `query.rs` handles queries/downloads and owned snapshots;
`replay.rs` handles the paths and commands required for replay. The query module does not depend on the internal context of `creation`.
The stable facade is located at `services/jobs/facade.rs` (only contains structs), and each use case is written in its own directory under `services/jobs/<use_case>/`, with the same name as the corresponding `routes/jobs/<use_case>.rs` file.

- Purpose:
  Application startup, `AppState` assembly, router mounting, service startup.
- Entry conditions:
  Only enter this directory when modifying global resources, startup logic, or router mounting.
- Key files:
  - [`src/app/state.rs`](../../../../backend/api/src/app/state.rs)
    `AppState` and global resource initialization.
  - [`src/app/router.rs`](../../../../backend/api/src/app/router.rs)
    The main mounting point for axum routes; each `src/app/router/<domain>.rs` and `router/jobs/<use_case>.rs` is a registration table for interfaces.
  - [`src/app/endpoints.rs`](../../../../backend/api/src/app/endpoints.rs)
    Definition of the interface registration table (`crate::endpoints!`); each interface definition includes the method, address, handling function, user permissions, and a one-sentence description.
    Route registration, interface manifest snapshots, and the interface directory (`docs/api/00-接口目录.md`) are all generated from this table.
  - [`src/app/jobs.rs`](../../../../backend/api/src/app/jobs.rs)
    Root for the jobs facade. This is responsible for assembling the `AppState` into a `JobsFacade`, and routes no longer directly interact with the `job_runner`.

### `../packages/retainpdf-core/src/config.rs` + `config/*`

- Purpose:
  Entry point for runtime configuration. The API crate re-exports `crate::config` to maintain compatibility, but the actual configuration groups are located in `retainpdf-core`.
- Entry conditions:
  Enter this directory when modifying environment variables, deployment parameters, provider timeouts/retries, paths, authentication, upload limits, or worker runtime parameters.
- Current sub-modules:
  - `config.rs`
    `AppConfig` compatibility layer; `from_env()` / `from_desktop()` only parse the source and unify assembly through the internal `AppConfigParts`. Avoid adding more specific environment variable parsing here.
  - `config/env_vars.rs`
    Environment variable reading helpers; unify handling of empty strings and positive integer fallbacks.
  - `config/paths.rs`
    Project root, `rust_api` root, data root, scripts, jobs/uploads/downloads paths, and runtime directory creation.
  - `config/auth.rs`
    `auth.local.json`, `RUST_API_KEYS`, `RUST_API_AGENT_KEYS` (environment variable for AI-specific keys; the key the backend issues itself is in `agent_key.rs`, stored at `<数据目录>/auth/agent-key` (`<data directory>/auth/agent-key`)), `RUST_API_MAX_RUNNING_JOBS`, `RUST_API_SIMPLE_PORT`.
  - `config/server.rs`
    `PYTHON_BIN`, `RUST_API_BIND_HOST`, `RUST_API_PORT`.
  - `config/upload.rs`
    `RUST_API_UPLOAD_MAX_BYTES`, `RUST_API_UPLOAD_MAX_PAGES`.
  - `config/provider.rs`
    Base URLs for MinerU, Paddle, and DeepSeek, HTTP timeouts, retries, provider upload thresholds, and Paddle input image limits.
  - `config/job_runner.rs`
    Queue polling, worker termination grace period, AI failure diagnosis timeout, synchronous bundle waiting interval.
- Rules:
  When adding new deployable parameters, prioritize placing them in the above sub-modules; only expose fields in `AppConfig` when maintaining compatibility with existing callers.
  Protocol constants such as stage names, artifact keys, API paths, schema versions, and stdout labels should not be configurable.

### `src/routes`

- Purpose:
  HTTP parameter extraction, request forwarding, unified response encapsulation.
- Things to avoid:
  Do not directly interact with the `job_runner`, do not build the underlying business logic yourself, do not access `state.db` or internal services; models should only be accessed through `models::api`, `domain`, or `request`.

#### `src/routes/jobs`

- `lifecycle.rs` / `actions.rs` / `progress.rs` / `files.rs` / `reports.rs` / `reader.rs` /
  `translations.rs` / `data.rs`
  These are the actual axum route entry points, divided into 8 files based on `/jobs`, and only call the `JobsFacade` / `JobQueries` and encapsulate the `ApiResponse` (from `routes/common/response.rs` as `ok_json`).

#### `src/routes` library side

- `library.rs`
  Books projection API; only calls the `api.rs` of the library package; covers/thumbnails use `download_response`.
- `library_data.rs`
  Documents/media/translate-from-library/search; only calls the `api.rs` of the library package.
- `collections.rs`
  Collection CRUD and membership relationships; only calls the `api.rs` of the library package.
- Dependencies: `routes/common.rs::build_library_route_deps` (`LibraryDeps` + `JobsFacade`).

#### `src/routes` AI / Agent side (已删除)

This section was deleted along with the RetainPDF's own AI service on 2026-11-03; only the Studio AI is kept in the product.

#### `src/routes/download_response`

- Purpose:
  The entry point for file downloads, markdown, previews, covers, and thumbnails.
- Usage:
  Both `routes/jobs/*` and `routes/library.rs` can call this; route modules should not reuse private helpers.

### `src/services`

- Purpose:
  Application service entry points and internal business implementations, divided into 8 independent packages based on 8 domains (`accounts`, `providers`, `ingest`,
  `files`, `jobs`, `library`, `glossaries`, `platform`; the packages are in `../packages/retainpdf-<domain>`).
  Only `mod.rs` remains in `src/services/`, which packages the packages into `crate::services::<domain>`; the following sections and the `services/<domain>/...` below are logical paths, and the actual code is in the `src/` directory of the corresponding package.
- Each domain package has a `lib.rs` as its public interface: sub-modules are private, and only routes, assembly, and other domains use only the exported members of the facade
  (see `BOUNDARIES.md` for "Domain Facades").

#### The `uploads` in the entry package

- The route calls the `uploads` facade in `services::ingest` (implemented in `uploads/api.rs`);
  assembly and cross-business calls only use the exported capabilities of the facade, and do not access private implementation files.
- The `uploads` has `service/capacity/staging/pdf/error` for flow, capacity handling,
  file publishing and cleanup, PDF handling, and business errors; independent upload, OCR, and Bundle shared service instances.
- Migration status and subsequent batches are in
  [Business Directory and Boundary Unified Migration Plan](../../docs/ops/planning/api-boundary-migration.md).

#### `src/services/jobs`

> The jobs have been split into a separate package `retainpdf-jobs`, the code is in [`../packages/retainpdf-jobs/src`](../../../../backend/packages/retainpdf-jobs/src),
> `lib.rs` is the facade; the `src/services/jobs/...` below are logical paths, even though `crate::services::jobs::…` is still written in `rust_api`. The `src/api_tests/jobs_creation` and `src/api_tests/jobs_query_service` test the entire `AppState`.

- Purpose:
  The business logic for jobs, divided into 8 directories, with the same names as the corresponding `routes/jobs/<use_case>.rs` files:
  `lifecycle` (creating jobs, validation, emission, listing and details, job deletion `deletion.rs`), `actions` (cancellation, re-running, retrying stages, continuing plans),
  `progress` (event stream, current stage, step-by-step viewing), `files` (listing, downloading, readiness status),
  `reports` (failure reasons, translation diagnostics, formatting, polishing), `reader` (blocks, metadata, Markdown),
  `translations` (viewing each line, manual editing, re-translation), `data` (general data retrieval).
- The root directory only contains shared elements: `facade.rs` (`JobsFacade` struct), `query.rs` (`JobQueries` struct and job retrieval),
  `deps/`, `presentation/`, `runtime_gateway.rs`, `summary_loaders/`.
- Rules:
  Write the `impl JobsFacade` / `impl JobQueries` for each use case in the directory of the corresponding use case (read-only in `<use_case>/queries.rs`),
  do not put them in `facade.rs` or `query.rs`.

#### `src/services/library/api.rs` + `src/services/library/*`

> The library has been split into a separate package `retainpdf-library`, the code is in [`../packages/retainpdf-library/src`](../../../../backend/packages/retainpdf-library/src),
> `lib.rs` is the facade; the `src/services/library/...` below are logical paths, even though `crate::services::library::…` is still written in `rust_api`.

- Purpose:
  Provides a unified **Library** entry point for the route (at the same level as `JobsFacade` and `glossaries::api`).
- Entry conditions:
  Enter this directory when modifying document, library translation entry, collection, full-text search, asset, or bundle functionality;
  **Do not** put the logic back into `routes/library_*`.
- Sub-modules:
  - (Book shelves `books.rs`, book list projection `book_projection/` deleted on 2026-10-22 along with `/library/books`; job deletion uses the `JobDeletion` in the job package)
  - `book_export/`: Exports the book to the `<data directory>/books/` directory as Markdown for AI to read (`POST /book-folder/export`).
  - `collection_workspace.rs`: The directory of the collection on disk, only used to clear the directory when deleting a collection (the agent workspace that was previously materialized for the AI service was deleted on 2026-11-03).
  - `library_refresh.rs`: Background reconciliation for the library: rebuild the full-text index based on the database timestamp (based on the selected translation version), and refresh the book folder (API process, `RUST_API_LIBRARY_REFRESH_SECS`).
  - `documents.rs` / `media.rs`: Document CRUD and source.pdf/cover/thumbnail.
  - `translate.rs`: Binds the `JobsFacade::create_submission` call after a document is uploaded.
  - `search.rs`: Blocks full-text search.
  - `collections.rs`: Collections.
- Rules:
  The route only uses the view functions exported by `api.rs` (through the `services::library` facade); `derived_artifacts` can only be used within the service.

#### `src/services/jobs/lifecycle/creation`

- `submit.rs`
  The only entry point for creating new jobs, and for relaunching existing jobs in place (`relaunch_in_place`).
- `prepare.rs`
  Input parsing, existence checks, and pre-validation, only produces `Prepared*` inputs, and does not generate `JobSnapshot`.
- `job_builders.rs`
  Workflow-level snapshot orchestration; only consumes `Prepared*` inputs and calls the snapshot factory, and does not perform pre-validation itself.
- The entrance to the package (`retainpdf-ingest`) responsible for persistent uploads; existing upload record input queries are in `prepare.rs`.

#### `src/services/jobs/presentation`

- Purpose:
  External view assembly, summary reading, and response projection.
- Entry conditions:
  Enter this directory when modifying API return structures, summary fields, or de-sensitization display.

#### Other service entry points

- [`../packages/retainpdf-ingest/src/uploads/api.rs`](../../../../backend/packages/retainpdf-ingest/src/uploads/api.rs) (the entry point has been split into a separate package)
  Upload interface entry point.
- [`../packages/retainpdf-glossaries/src/api.rs`](../../../../backend/packages/retainpdf-glossaries/src/api.rs) (the glossary has been split into a separate package)
  Glossary interface entry point.
- [`../packages/retainpdf-platform/src/fonts/api.rs`](../../../../backend/packages/retainpdf-platform/src/fonts/api.rs) (the platform has been split into a separate package)
  Font query entry point; the specific discovery logic is located in the private `service.rs`.
- [`../packages/retainpdf-providers/src/credentials/api.rs`](../../../../backend/packages/retainpdf-providers/src/credentials/api.rs) (the provider has been split into a separate package)
  HTTP credential entry point; job-required credentials use locking capabilities explicitly exported from the module root, and do not go through the HTTP entry point.
- [`packages/retainpdf-library/src/api.rs`](../../../../backend/packages/retainpdf-library/src/api.rs)
  Library interface entry point (see above).
- [`packages/retainpdf-jobs/src/lifecycle/snapshot_factory.rs`](../../../../backend/packages/retainpdf-jobs/src/lifecycle/snapshot_factory.rs)
  Job snapshot/command construction boundary.
- [`packages/retainpdf-jobs/src/lifecycle/launcher.rs`](../../../../backend/packages/retainpdf-jobs/src/lifecycle/launcher.rs)
  Job persistence and startup boundary.
- [`packages/retainpdf-jobs/src/runtime_gateway.rs`](../../../../backend/packages/retainpdf-jobs/src/runtime_gateway.rs)
  Entry layer for services to access runtime capabilities.

### `../packages/retainpdf-data/src/worker_command.rs` + `worker_command/*`

- Purpose:
  Python worker commands, worker entry scripts, and stage spec file construction.
- Entry conditions:
  Enter this directory when modifying `normalize/translate/render/provider` spec fields, Python entry points, or command-line parameters.
- Boundaries:
  This is a neutral contract layer shared by `services` and `job_runner`, and does not belong to `services` to avoid `job_runner -> services` reverse dependencies.
- Current sub-modules:
  - `worker_command.rs`
    External `build_ocr_command` / `build_translate_only_command` / `build_render_only_command` / `build_normalize_ocr_command` facade.
  - `worker_command/stage_specs.rs`
    Writing stage spec JSON.
  - `worker_command/entrypoints.rs`
    Selecting Python script entry points and assembling entry parameters.
  - `worker_command/command_builder.rs`
    Command-line assembly details.

### `../packages/retainpdf-runner/src/job_runner`

- **Functions:**
  Task queuing, worker startup, stdout/stderr consumption, failure attribution, cancellation, timeouts.
- **Quick Checks:**
  Use this section when modifying the execution order of stages, concurrency slots, process control, or runtime synchronization.
- **Detailed Boundaries:**
  [`../../docs/core/rust_api/12-job_runner Boundaries.md`](../../docs/core/rust_api/12-job_runner%20Boundary.md)
- **Current Directory Map:**
  - `mod.rs`
    Runner facade, common dependencies, external exports.  `ProcessRuntimeDeps` is used only by the orchestrator, and `JobPersistDeps` defines the persistence resource boundaries for leaf helpers.
  - `lifecycle.rs`
    Task queuing, execution slots, workflow distribution.
  - `process_runner.rs` + `process_runner/*`
    The actual worker executor. `process_runner.rs` contains only the orchestrator and passes down dependencies through a narrow accessor of `ProcessRuntimeDeps`. `startup.rs` is responsible for worker startup and PID persistence, `execution.rs` handles process waiting and timeout routing, `completion.rs` handles completion state classification and shutdown noise detection, `timeout_support.rs` handles timeout state transitions, `failure_ai_diagnosis.rs` handles failure AI diagnosis, and `io_support.rs` handles stdout/stderr consumption. Leaf helpers only use narrow dependencies like `JobPersistDeps`, cancellation handles, or `WorkerProcessRuntimeConfig`.
  - `translation_flow.rs` + `translation_flow_*.rs`
    Parent task orchestration for OCR post-processing translation/rendering. `translation_flow.rs` contains the orchestrator, `translation_flow_child.rs` handles source upload reading, parent task entry into `ocr_submitting`, OCR child creation, `translation_flow_stage.rs` handles translate/render stage preparation and the `ocr_child_finished` event, and `translation_flow_support.rs` handles OCR final state determination and translation input extraction.
  - `ocr_flow/*`
    OCR child job execution chain, provider polling/download/markdown materialization. `ocr_flow/mod.rs` is the orchestrator, `ocr_flow/support.rs` handles OCR job saving, parent OCR state mirroring, transport/source-pdf failure handling, and `sync_parent_with_ocr_child(...)`, `workspace.rs` only handles paths and directories, and `polling.rs` only handles polling and cancellation checks.
  - `stdout_parser/*`
    Stdout line-level rule parsing. `mod.rs` is the facade, `labels.rs` manages stdout label constants, `state.rs` manages parsing shared state, `stage_rules.rs` / `artifact_rules.rs` manage line-level rules, and `failure.rs` handles provider failure attribution.
  - `runtime_state.rs`
    Unified update tool for runtime snapshots, failures, and artifacts.
  - `worker_process.rs`
    Subprocess startup, environment injection, process tree termination. Now only uses `WorkerProcessRuntimeConfig + job` and no longer depends on the entire runtime dependency package.

### `../packages/retainpdf-data/src/ocr_provider`

- **Functions:**
  OCR provider distribution, provider-specific protocol conversion, provider output handling.
- **Quick Checks:**
  Use this section when modifying MinerU/Paddle integration details.

### `../packages/retainpdf-core/src/storage_paths.rs` + `storage_paths/*`

- **Functions:**
  Artifact key, path normalization, path resolution, artifact registry collection.
- **Current Sub-Boundaries:**
  - `constants.rs`
    Artifact key/group/kind constants.
  - `job_paths.rs`
    `JobPaths` and task directory creation.
  - `path_ops.rs`
    Relative path normalization, storage normalization, legacy detection.
  - `resolvers.rs`
    Resolution of various published artifact paths. Used only by the exported module; task packages and library packages read artifacts through the task package's `stored_path` (`files/downloads/stored.rs`).
  - `registry.rs`
    Projects task files into a list of artifact entries.

### `../../database/retainpdf-db/src/db.rs` + `db/*`

- **Functions:**
  SQLite persistence entry point.
- **Current Sub-Boundaries:**
  - `rows.rs`
    SQLite row -> domain model decoding.
  - `schema/`
    Schema migration executor (`mod.rs`) + one `.sql` file per migration (`migrations/`).
  - `db.rs`
    Main `Db` facade and specific read/write use cases.

## Three Quick Checks

- "Is this a change to HTTP behavior?"
  Check `src/routes` first.
- "Is this a change to job use case orchestration?"
  Check `src/services/jobs/<category>/` first (for task creation, check `src/services/jobs/lifecycle/creation`).
- "Is this a change to worker/Python execution?"
  Check `../packages/retainpdf-runner/src/job_runner` first.

## A More Intuitive Directory Map

The following is the recommended way to understand the backend:

1. `src/routes`
   HTTP adaptation layer, only extracts parameters and encapsulates responses.
2. `src/services/jobs`
   Job use case entry points (`JobsFacade` / `JobQueries`), divided into 8 categories. Routes only interact with these.
3. `src/services/jobs/lifecycle/creation` / `src/services/jobs/presentation`
   The former handles creation and submission, while the latter handles the external projection of details, lists, and events.
4. `../packages/retainpdf-runner/src/job_runner`
   Runtime orchestration, subprocesses, OCR flow, and translation/rendering flow.
5. `../packages/retainpdf-data/src/ocr_provider`
   Provider protocol and provider output normalization.

If you're new and want to quickly locate the entry point for modifications, ask yourself:

- Are you modifying the HTTP adaptation?
- Are you modifying the use case orchestration?
- Are you modifying the presentation projection?
- Are you modifying the runtime execution?
- Are you modifying the provider protocol?

Then, go to the corresponding directory instead of trying to modify multiple layers simultaneously, such as from `routes` to `services` to `job_runner`.

## Reading Order for Newcomers

If you're new to this backend, the recommended reading order is:

1. [`src/app/router.rs`](../../../../backend/api/src/app/router.rs)
   First, understand the available HTTP entry points (interface registration table for each domain; a complete list of interfaces is available in `docs/api/00-接口目录.md`).
2. [`src/app/jobs.rs`](../../../../backend/api/src/app/jobs.rs)
   Next, see how the job-related dependencies are assembled.
3. [`src/routes/jobs`](../../../../backend/api/src/routes/jobs)
   See how the route simply forwards requests.
4. [`packages/retainpdf-jobs/src`](../../../../backend/packages/retainpdf-jobs/src)
   See the entry points for the 8 use case categories (the classification table is in `mod.rs`).
5. [`packages/retainpdf-jobs/src/lifecycle/creation`](../../../../backend/packages/retainpdf-jobs/src/lifecycle/creation)
   See the preparation, snapshotting, and submission process for creation.
6. [`../packages/retainpdf-runner/src/job_runner`](../../../../backend/packages/retainpdf-runner/src/job_runner)
   Finally, go to the runtime execution layer.
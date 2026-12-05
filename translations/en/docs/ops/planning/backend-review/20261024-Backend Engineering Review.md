> English translation of [docs/ops/planning/backend-review/20261024-服务端工程审查.md](../../../../../../docs/ops/planning/backend-review/20261024-服务端工程审查.md). The Chinese original is authoritative.

# Retain PDF Backend (Rust) Code Review

> Review Date: 2026-10-24, Object: main (43a51a3ac), Read-only, No compilation, No tests run, No network access, No modifications to `data/` or `.env*`.
> Approach: A Sonnet agent played the role of a senior backend engineer, conducting a horizontal review from a common engineering perspective. The main session reviewed evidence from H1, M1, M2, M9, M10, and M12, which aligned with the code. The original report is included below, and progress is tracked in the following files.
> Scope: `backend/api`, `backend/jobs`, `backend/cli`, `backend/packages/retainpdf-*`, `database/retainpdf-db`, plus relevant sections of `ops/deployment` and `.github/workflows`. The Python pipeline was only examined to understand how it is orchestrated by Rust.
> Items previously documented in previous audits (4 audits and their details under `docs/ops/planning/api-reorg/`) are marked as "already documented" and indicate whether they still exist in the current code.

## 1. Overall Assessment

This is a backend with strong discipline, but "over-engineered" for a single-user product.

**Key Strengths:**
* **Remarkable correctness awareness:** Task status uses CAS and a run generation counter to prevent older drivers from overriding new states. Subprocesses are spawned as separate process groups, and the process is terminated after verifying `<pid>@<start signature>`. Timeouts are defined in terms of "total duration" and "no output." Reading stdout has limits to prevent child processes from blocking pipes. Credentials are stored with 0600 permissions, written atomically, and reject symbolic links. Error reasons are logged, and only an `error_id` is returned to the client. Backups use `VACUUM INTO`, WebDAV passwords are removed, and an integrity check is performed before switching databases. `unwrap` is almost absent in non-test code (out of 214 instances, only `expect` for regular constants and mutex poisoning remain on the production path after removing test modules embedded in files). Most high-priority issues identified in previous audits have been addressed and have corresponding regression tests.

**Major Concerns:**
1. **Default Configuration Security Boundaries:** The Docker template submitted a public placeholder API key, and the backend only rejects the literal string `"dev-local-key"`. This key can open a "run commands on the server" helper terminal in single-user mode. If a user changes `HOST_BIND_ADDRESS` to `0.0.0.0` without changing the key, it becomes a remote command execution vulnerability.
2. **Synchronous Blocking in Asynchronous Runtime:** `spawn_blocking` is used in only 39 places, while there are over 200 `async fn` functions. The runner's critical path (a full SQLite transaction + disk stat for each stdout line) also runs directly on the Tokio worker thread. The database creates a new connection for each operation. This is likely unnoticeable under a single-user load, but it will cause the entire API to slow down under heavy load, such as during backups, synchronization, or queued tasks.
3. **Missing Resource Lifecycle Closure:** There is no disk space check, and task directories and derived caches are not recycled. Uploads are read entirely into memory before validation. Graceful shutdown will be blocked by long-lived SSE connections.

In terms of code health: the largest non-test file is only ~1000 lines, there are no accumulated `TODO` items, and dead code is marked in only 10 places. The documentation is generally up-to-date. The main "smells" are remnants of the migration (chained re-exports, the "data" package as a dumping ground) and governance overhead (a 1931-line Python architecture check script, and ~5% of the code is still dedicated to multi-user features).

## 2. Findings

### High

**H1. Public placeholder API key combined with a "command execution" helper terminal, default configuration validation is too narrow.**
- Category: Security Baseline / Default Configuration
- Evidence:
  - `backend/packages/retainpdf-core/src/config/auth.rs:43-48`: Only rejects `dev-local-key` within the `api_keys` list when not listening on a non-loopback address. The call site is `backend/packages/retainpdf-core/src/config.rs:279`. There is no minimum length check, nor placeholder recognition.
  - `ops/deployment/docker/delivery/docker/auth.local.json` is committed to the repository, and the key is a 29-character placeholder string (only the format was confirmed, not the content). `docker/app.env:18` sets the container's `RUST_API_BIND_HOST` to `0.0.0.0`, so the "non-loopback" branch is taken, and the placeholder string passes validation.
  - `backend/api/src/routes/ai_terminal.rs`: The `/api/v1/ai/terminal` route proxies to the helper terminal in single-user mode. The README and route comments state "execute commands on the server." It also accepts a key in the query parameters for authentication (`terminal_key_is_valid`).
  - Mitigation: `docker-compose.yml` defaults to `HOST_BIND_ADDRESS=127.0.0.1`, and the README (lines 183-184) also provides a reminder.
- Scenario: A user wants to allow other machines on the local network to access it and changes `HOST_BIND_ADDRESS` to `0.0.0.0` without reading the "change the key" step. The publicly exposed placeholder key becomes a universal key, allowing direct access to the shell, reading all credentials (`GET /credentials/:ref`), and downloading backups. The web container's Nginx will automatically inject the backend key for requests without a key (`nginx.conf.template`'s `$retainpdf_backend_api_key`), so even without knowing the key, access is possible if port 40001 is reachable.
- Recommendation: When listening on a non-loopback address, validate the key for a minimum length (e.g., 24) and reject known placeholders and `dev-local-key`. Alternatively, generate a random key on first boot and write it to the vault. Also, consider disabling the terminal by default in single-user mode and enabling it explicitly via an environment variable.
- Previous Audit: `20261022-Setting and Platform Interface Audit.md`, Section 3, item 6, mentioned "CORS + public key amplification," which was addressed by origin and host validation (`config/origin_policy.rs`), but it did not cover "placeholder keys" or the "exposed attack surface of Docker."

**H2. Synchronous SQLite and file I/O operations are heavily used on the Tokio worker thread, and a new connection is opened for each database operation.**
- Category: Asynchronous Concurrency / Database
- Evidence:
  - `spawn_blocking` is used in only 39 places throughout the backend (`rg -n spawn_blocking`), and it is concentrated in `backend/api/src/routes/`, specifically in `library_data.rs`, `accounts.rs`, `glossaries.rs`, `collections.rs`, and `credentials.rs`. There are very few functions that are wrapped to prevent blocking operations: `routes/jobs/actions.rs` (8 `async fn`), `jobs/translations.rs` (7), `public_document_operations.rs` (8), `document_operations.rs` (5), `library_extras.rs` (7), `agent_calculations.rs` (6), `providers.rs` (5), and `health.rs`.
  - Specific examples: `routes/jobs/lifecycle.rs:23` synchronously calls `create_submission` (reading uploads, writing to the database, calculating the path, and potentially `fsync`). `routes/jobs/translations.rs:20` directly `read_to_string` and parses the translation list in a function. `routes/health.rs`'s `/ready` endpoint pings the database (`db.ping()`) with a new connection each time.
  - The runner is even more problematic: `retainpdf-runner/.../process_runner/io_support.rs:103` directly calls the synchronous `cas_persist_job_with_resources` in the loop that reads stdout. `execution_queue.rs:14-42` calls `db.get_job` for each queued task every 250ms.
  - `database/retainpdf-db/src/db.rs:182`: `Db::connect()` always calls `Connection::open`, and it also acquires a `schema_ready` mutex. There is no connection pool, and `PRAGMA synchronous` is not set (which defaults to FULL in WAL mode, causing a fsync on each commit).
  - A good practice: `retainpdf-jobs/src/query_execution.rs` uses a bounded execution engine (2 slots, 128 keys, merged keys), indicating that the team is aware of this issue, but it has only been partially implemented.
- Scenario: When disk writes are slow (mechanical drives, antivirus scanning, network drives, or synchronization/backups), 4 concurrent tasks writing stdout + several queued tasks polling can saturate the Tokio worker thread (which defaults to the number of cores). This will slow down the `/health` endpoint, downloads, and SSE connections. The `busy_timeout` is 5 seconds by default, and a blocked thread can be blocked for up to 5 seconds.
- Recommendation: Use a unified `run_blocking(state, |db, root| …)` helper function to wrap all functions in `routes/` that directly access the database and files (an existing example is in `routes/common/credentials.rs`). In the runner, change the line-by-line writing to stdout to a "separate write thread + channel" approach. Consider adding connection pooling to `Db` or at least setting `synchronous=NORMAL`.
- Previous Audit: `20261022-Setting and Platform Interface Audit.md`, Section 1, items 11 (A6/B9/C6), and `20261019-Book Library Read Errors and Blocking Threads.md`. The book library, credentials, and glossary have been modified, but the tasks, translations, document operations, providers, and health check areas have not been changed.

### Medium

**M1. Each line of stdout triggers a full rewrite and re-registration of the product, resulting in significant write amplification.**
- Category: Database / Resources (actual stdout line count needs confirmation)
- Evidence: `io_support.rs:103-110` calls `cas_persist_job_with_resources` for each line of stdout → `backend/packages/retainpdf-data/src/job_events.rs:125-139` (first reads the entire line for diff) → `database/retainpdf-db/src/db/job_writes.rs:229-333`: Serializes and rewrites all columns (`request_json`, `command_json`, `log_tail_json`, `result_json`), `stat` for each product (`collect_job_artifact_entries`, `job_writes.rs:239`), deletes `job_artifact_entries`, and then re-inserts each item (

**M9. The local loopback HTTP client does not time out and does not bypass the system proxy.**
- Aspect: Asynchronicity and Concurrency / Timeout (to be confirmed)
- Evidence: `retainpdf-jobs/src/runtime_gateway.rs:51` uses `reqwest::Client::new()` (without connection and request timeouts) for `JobsClient::new`; `retainpdf-ai/src/gateway.rs:30` only sets `connect_timeout` for `AiGateway` and does not use `.no_proxy()`. In contrast, `paddle/client.rs:378`, `provider_probe/ocr.rs:87`, `model_executor/mod.rs:262`, and `paddle_markdown.rs:422` explicitly use `.no_proxy()`.
- Scenario: When a user's machine has `HTTP_PROXY/ALL_PROXY` (common in China) set but does not include `127.0.0.1` in `NO_PROXY`, `reqwest` will, by default, send requests to the proxy for loopback jobsd and AI services. When `jobsd` hangs, canceling, forcefully deleting, or sending requests will result in infinite waiting, and the processing function will also hang.
- Recommendation: Use a constructor with `.no_proxy()` and a 5-10 second timeout for all loopback clients.

**M10. Synchronous (WebDAV) incoming rows are not validated column by column (to be confirmed).**
- Aspect: Security Baseline (Trust Boundary)
- Evidence:
  - `database/retainpdf-db/src/db/sync.rs:86-107`: The `job` entity synchronizes the entire `jobs` row (including `command_json`, `request_json`), `artifacts`, `job_artifact_entries`, and `uploads.stored_path`. `retainpdf-data/src/sync/engine.rs:269-285` only clears the `pid` and replaces the data directory prefix with a token; `is_valid_key` (`engine.rs:158-165`) only validates the entity key.
  - `retainpdf-core/src/storage_paths/path_ops.rs:81`: `resolve_data_path` returns absolute paths as-is without checking "must be in the data directory" (the `to_relative_data_path` function for writing rejects this, but the reading function does not).
- Scenario: With WebDAV, when a third-party or shared account writes a complete task, the product path column can point to any absolute path, and the download interface will send the local file. The command rebuilding stage ( `build_worker_stage_command`, `process_contract.rs`'s `WorkerContract::from_command`) reduces the risk of direct execution of `command_json`, but I haven't found a direct path, so this is marked as "to be confirmed."
- Recommendation: Implement a whitelist for path columns during entity synchronization (must be the `DATA_ROOT` token or a relative path, not containing `..`); also require that the result of `resolve_data_path` (when reading) must be within the data directory.

**M11. Observability is weak: missing request IDs, access logs, and metrics; the database package bypasses logging.**
- Aspect: Observability and Operations
- Evidence:
  - `rg request_id` only matches in the upstream request ID of the model executor, not the HTTP layer; `TraceLayer::new_for_http()` (`router.rs`) only outputs request logs in DEBUG mode, and the default filter is `info` (`main.rs:19-25`) → no access logs; no metrics (`Cargo.toml` lacks Prometheus or similar dependencies).
  - Approximately 180 `tracing::` calls in about 100k lines of Rust code (excluding tests). Logs are plain text and do not have unified spans by job ID.
  - The database package clearly depends on `tracing`, but uses `eprintln!` in critical sections: backup failures (`backup.rs:210`), warnings after recovery (`backup.rs:415`), and library initialization (`documents/backfill.rs:56,78`). These may not be collected in the desktop and Docker environments.
  - `/ready` only checks the DB and monitored sub-services (`health_api.rs:98-150`), not the disk, data directory writeability, or Python pipeline availability.
- Scenario: Users report "a request is slow/failed," but it's impossible to correlate client, Nginx, and backend logs. Backup failures are silent.
- Recommendation: Add `tower_http::request_id` and include it in the `TraceLayer` span; replace all `eprintln!` calls with `tracing`; add a `job_id` field to runner logs; add disk and pipeline self-checks to `/ready`.

**M12. Environment variable parsing silently falls back to default values when encountering invalid values.**
- Aspect: Configuration Management
- Evidence: `retainpdf-core/src/config/env_vars.rs:30` (`env_u16`), `:46` (`env_bool`), etc.: `RUST_API_PORT=abc` defaults to 41000, `RUST_API_UPLOAD_MAX_BYTES=200MB` defaults to 0 (then 512 MiB), and any unrecognized values in `env_bool` are treated as `false`. The same applies to `app/cleanup.rs`'s `env_u64_allow_zero`. There are also 124 different `RUST_API_*`/`RETAIN_*` variables, and some bypass the configuration structure and are read directly (e.g., `jobs/lifecycle/creation/submit.rs` reads `RETAIN_MODEL_EXECUTOR_ENABLED`, `app/state.rs`, `runner/.../startup.rs` reads `RETAIN_MODEL_EXECUTOR_URL`, and `dev_defaults.rs` reads `RETAIN_TEST_*`).
- Scenario: Users enter upper limits with units, and the service starts normally but the limits silently become different values; boolean switches are misinterpreted when misspelled.
- Recommendation: When the service starts, directly report an error for variables that are set but parse incorrectly (`from_env` already returns `Result`); also consolidate all `std::env::var` calls into `AppConfig`.

**M13. Authentication baseline: a single static key, no failure rate limiting.**
- Aspect: Security Baseline
- Evidence: `backend/api/src/auth.rs:15-23` uses `HashSet::contains` to compare keys (not constant time); no failure count limits; `jobsd`'s `authorized` (`backend/jobs/src/main.rs:73-81`) returns `true` when the key set is empty (configuration loading guarantees non-emptiness, so it's currently unreachable, but this is a fail-open approach); the terminal handshake accepts keys from query parameters (`ai_terminal.rs`); when `RUST_LOG=debug` is enabled, the `TraceLayer` span will write the URI (including the key) to the log.
- Scenario: Similar to H1, the same attack surface: an attacker within the local network can try keys an unlimited number of times.
- Recommendation: Implement simple rate limiting based on the source IP address for key validation failures; change `jobsd`'s empty set behavior to reject; change the terminal key to a "one-time, short-lived token" exchange.

### Low

**L1. Input validation lacks upper bounds.**
`retainpdf-jobs/src/lifecycle/validation.rs:248-300`: `translation.workers`, `render.compile_workers`, and `runtime.timeout_seconds` only check for "non-negative/positive" values and lack upper limits. A request can specify `workers=100000`, which is passed to the Python thread pool and upstream model. This has a small impact on single-machine use but acts as an amplifier when exposed externally.

**L2. Dependency hygiene.**
- `backend/api/Cargo.toml` has 8 dependencies that are not found in `src/` or `tests/`: `thiserror`, `once_cell`, `mime_guess`, `walkdir`, `hmac`, `getrandom`, `argon2`, and `serde_urlencoded` (leftovers from unpacking);
- Duplicate versions: `tower-http` 0.5 (`api/Cargo.toml:33`) and 0.6 (via `reqwest`); `tokio-tungstenite` 0.21 (`api/Cargo.toml:57`, manual frame type conversion for the terminal proxy) and 0.24 (via `axum`'s `ws`).
- Each package has its own version; there is no `[workspace.dependencies]`; `tokio` uses `features=["full"]` everywhere; the root `Cargo.toml` only has `[profile.dev.package."*"]` and lacks `[profile.release]` (LTO/codegen-units/strip). Docker arm64 builds take almost an hour on QEMU (`build-docker-images.yml` has a comment); `target/` is currently 28 GB.
- There are 314 transitive dependencies, which is not a large scale; `cargo tree -d` shows duplicate entries mainly from `digest/rand/windows-sys`, which do not need to be addressed.

**L3. CI lacks Rust static analysis and dependency auditing.**
The Rust section in `.github/workflows/tests.yml` only includes `cargo test --locked --workspace` and architecture scripts; it lacks `clippy`, `cargo audit`/`cargo deny`; the toolchain uses the floating `dtolnay/rust-toolchain@stable` (`tests.yml:51` etc. in multiple places), which can break the main branch on the day a new stable version is released; most third-party actions use tags instead of SHAs, except for `setup-uv`; running `rustfmt` is a defined convention of the repository, and I won't consider it an issue.

**L4. Signs of fragile tests.**
There are 1675 tests, including 57 with `sleep()`, 5 with `#[ignore]`, and 20 with `set_var/remove_var` (global mutex in `config/env_vars.rs` and the "sub-process isolation" bypass in `config/auth.rs`); there have been three commits in the past week to fix timing-related tests (`fix/preview-hung-render-test-timing`, `fix/proc-identity-test-tick`, and widening the timeout for parallel execution in `model_executor`, see "local environment pitfalls" in `CLAUDE.md`); pipeline tests pollute the repository's `data/` directory. Weaknesses: there is no load or concurrency testing for the "hot path" described in H2/M1; there is only one integration test file under `backend/api/tests/`.

**L5. Traces of module boundary migration.**
- `retainpdf-runner/src/lib.rs` and `retainpdf-data/src/lib.rs` use chained `pub use retainpdf_core::{config, models, …}`, with comments stating that the purpose is to "preserve the original path to `crate::models`"; calling code cannot distinguish which package a type belongs to.
- `retainpdf-data` contains the database, WebDAV synchronization engine, OCR vendor clients (MinerU/Paddle), worker commands, and credential file reading, making it a "dumping ground"; the directory structure of `retainpdf-jobs` intentionally mirrors the HTTP nine categories in `routes/jobs/` (`CLAUDE.md` requires three places to be the same), and the business layer is led by the transport layer's classification.
- In `database/retainpdf-db/src/db/job_writes.rs`, entire `INSERT … ON CONFLICT` blocks are duplicated in `persist_prepared_job` and `cas_save_job` (approximately 60 lines of duplication).
- Other examples: `retainpdf-runner/.../paddle_markdown.rs:197-274` creates a new `Regex::new` on each call; `retainpdf-data/src/sync/webdav.rs:196-444` uses `lock().expect("… poisoned")`, which will make the entire synchronization loop permanently unavailable if a panic occurs; the `AppError` file is 893 lines long and has `unreachable!("handled above")` branches.

**L6. Development code and statistics code remain in production paths.**
- `retainpdf-jobs/src/lifecycle/creation/dev_defaults.rs:64`: The production binary reads variables like `RETAIN_TEST_TRANSLATION_API_KEY` and injects them when a request does not have credentials; this is a "test switch in production" scenario, but it doesn't apply in the desktop and deployed environments.
- The `record` middleware in `backend/api/src/app/route_usage.rs` takes a global mutex for each request to count (to "measure before deleting endpoints"); this should be deprecated after the interface cleanup.

**L7. Governance and maintenance costs.**
`backend/api/scripts/check_architecture.py` is 1931 lines of code plus 1049 lines for tests; there have been 1129 commits since October (approximately 47 per day); approximately 5.3k lines of frozen multi-user code (`retainpdf-accounts`, account/invite/quota/admin routes and tables) are still compiled and tested; API documentation is scattered in `docs/api/`, `docs/core/api/`, `backend/api/docs/api-spec/`, and `backend/api/*.md` (the root directory of `backend/api` has about 4000 lines of md), which poses a high risk of drift.

**L8. Redundant process management implementations; missing process groups on Windows.**
`retainpdf-files/src/derived_artifacts/side_by_side.rs:217` and `preview.rs:352-359` directly use `libc::kill` instead of reusing `retainpdf-proc` (the reason for the existence of this package is to centrally manage the process tree); `retainpdf-proc/src/lib.rs`'s `configure_child_process` is an empty function on Windows and uses `taskkill`, and the desktop Windows version lacks Job Objects, so child processes may be forcibly terminated and leave remnants.

**L9. Credential persistence and backup scope.**
Credentials are stored in plain text JSON (0600 + rejects symlinks, `retainpdf-data/src/credentials.rs`), and the `#[cfg(unix)]` permission checks do not apply on Windows; the DB backup only includes SQLite and does not include `secrets/credentials.json`, uploads, task products, or the `documents/` directory, so after restoring the database, files and libraries may not match (this needs to be stated clearly in the settings page and documentation: "backup ≠ full backup").

## 4. Recommended Priority (Do 5 things)

1. **H1: Forcefully validate API keys (length plus placeholder) when not listening on the loopback interface, and automatically generate random keys during the first Docker startup.** This minimizes changes and maximizes benefits: it directly closes the path where changing a port binding becomes a remote execution, and it does not affect existing users.
2. **M2 plus M1: Fix the error handling for stdout reading tasks, and change the row-by-row update to "update only a few columns with a merged window."** This is the most critical hot path (paid translation) that affects both correctness (M2) and overall machine responsiveness (M1), and it modifies the same code.
3. **H2: Wrap the remaining direct-to-database and file-access functions in `routes/` with `run_blocking`, and move the database writing in the runner to a separate thread.** Start with task creation, translation, document operations, and health checks, as the pattern is already established.
4. **M4: Add disk space self-checks (`/ready`, before uploads and task creation) and configurable retention periods for completed task directories.** Disk exhaustion is the most common "mysterious hang" for single-machine products, and there is currently no warning.
5. **M3 plus M8: Add timeouts for shutdown, change SSE to subscription notifications instead of polling the database, and add request timeouts to JSON routes.** This makes shutdowns and restarts more predictable and reduces SSE's load on 2-core executors.

## 5. Areas Not Covered

- Not compiled, not tested, not load tested: the "severity" of H2, M1, M7, M8 dependencies can only be confirmed through real-world load; M3 (shutdown hangs) requires testing the actual behavior of axum 0.7's wait for SSE responses.
- Not individually reviewed all 214 async handling functions; the estimate for H2 is based on the distribution of `spawn_blocking` at the file level plus sampling. Also, no systematic check for "std mutex across await."
- Not deeply read: `retainpdf-ai` (AI subsystem, users mentioned postponing this), `retainpdf-library`'s search and merge, `retainpdf-accounts` (multi-user is frozen), and `retainpdf-providers`' probe and SSRF details (covered in the previous audit, A13 noted "only look at literal addresses for private network interception").
- Not reviewed: Python pipelines, `frontend/`, `contracts/`; not checked how the desktop (Electron) application starts the backend and passes environment variables (M9's proxy issue depends on the actual environment variables in the desktop application).
- Not inspected: `data/`, `.env*`, `runtime-config.local.js`; only checked the length and placeholder for `auth.local.json`.
- Not networked to verify whether dependencies have known vulnerabilities (the suggestion for L3 is to use `cargo audit`).
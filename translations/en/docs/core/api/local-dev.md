> English translation of [docs/core/api/local-dev.md](../../../../../docs/core/api/local-dev.md). The Chinese original is authoritative.

# Local Setup and Configuration

## Backend

To start the backend from the root of the repository:

```bash
python3 ops/development/dev_stack.py
```

This script sets up the necessary Python environment and Rust binaries. It also manages the `jobsd` service (AI service, discontinued on 2026-11-03).

By default, it only listens on the loopback interface. To allow access from the local network, set a strong, random value for `RUST_API_KEYS` and then pass the `--host 0.0.0.0` flag. Both the starter script and the Rust application reject non-loopback listening when using the default development key.

By default, the backend listens on:

- Full API: `http://127.0.0.1:41000`
- Second port (only `/health` and `/ready` endpoints): `http://127.0.0.1:42000`

## Frontend

```bash
cd /path/to/retain-pdf/frontend
python3 -m http.server 40001 --bind 0.0.0.0
```

Frontend API base URL rules:

- It prioritizes reading `window.__FRONT_RUNTIME_CONFIG__.apiBase`.
- If not configured, it falls back to `41000` on the current host.
- In Docker deployments, `FRONT_API_BASE` is typically left blank, and Nginx acts as a reverse proxy, forwarding requests to `/api/` to the backend.

## Authentication

In addition to `GET /health` and `GET /ready`, login/registration (`/api/v1/auth/session`, `login`, `register`), and internal model executor endpoints (`/api/v1/internal/model/jobs/{job_id}/requests…`, requiring a task's capability token), all other API endpoints require:

```http
X-API-Key: your-rust-api-key
```

`X-API-Key` is the backend's whitelist key for accessing the Rust API, and it's not the model or OCR key for DeepSeek / MinerU / Paddle.

Local key sources:

- The environment variable `RUST_API_KEYS` takes precedence. An empty value will result in an error.
- If the environment variable is not set, it reads from `backend/api/auth.local.json` (which can be changed with `RUST_API_ROOT`).
- The development starter script explicitly sets the key. If `RUST_API_KEYS` is not provided, it uses a default key for loopback connections.

The AI-specific key `RUST_API_AGENT_KEYS` (comma-separated, optional) is read only from environment variables and not from `auth.local.json`. In addition, in single-machine mode the backend issues one key itself at startup, stored in `<data directory>/auth/agent-key` (2026-12-01, `agent_key` in `retainpdf-core`). Keys from either source can only call endpoints listed in the registry with the `agent` tag (see [Authentication and Errors](../../api/00-Conventions/02-Authentication%20and%20Errors.md#ai-专用密钥2026-11-25)).

`RUST_API_SIMPLE_PORT` and `RUST_API_MAX_RUNNING_JOBS` also take precedence from environment variables and are not overridden by local files.  Corrupted local files will still prevent startup, and configuration errors are not silently ignored.

In Docker, the `api_keys` in `ops/deployment/docker/delivery/docker/auth.local.json` must match the `RETAINPDF_PROXY_API_KEY` in `ops/deployment/docker/delivery/docker/web.env`. If both are the placeholder key `replace-with-your-backend-key`, the application container generates a random key during its first startup (see the "Backend Key" section in the delivery package README).

When listening on a non-loopback interface (e.g., `0.0.0.0` in a container), the backend rejects keys shorter than 16 characters and the `dev-local-key`. It also issues a warning if the placeholder key is still in use (this is necessary to ensure the application can start, especially in legacy Compose setups).

## Common Environment Variables

For numeric and boolean variables, the backend will **not start** if they are set but cannot be parsed.  These variables and their values are listed individually (e.g., `RUST_API_PORT="abc"`, `RUST_API_UPLOAD_MAX_BYTES="200MB"`, `RUST_API_JOBS_SUPERVISE="enabled"`). Previously, these would silently revert to default values.  Unset or blank values are treated the same as the default values. Most numeric values that default to `0` are also treated as default values, except where noted below. Boolean values recognize `1/true/yes/on` and `0/false/no/off`, case-insensitively. `RUST_API_JOBS_MODE` only accepts `remote` and `in_process`.  Values for variables read after startup (e.g., backup and synchronization intervals, default translation concurrency) are not checked for validity during startup; instead, a single error message is displayed on stderr, and the default values are used.

- `RUST_API_ROOT`: The root directory for the Rust API.
- `RUST_API_PROJECT_ROOT`: The root directory of the project.
- `RUST_API_BIND_HOST`: The IP address to listen on, defaulting to `127.0.0.1`. When listening on the loopback address, it validates the `Host` header (see the next two entries).
- `RUST_API_ALLOWED_ORIGINS`:  Extra origins allowed in single-machine mode, comma-separated.  Specify the full `scheme://host[:port]` (e.g., `https://pdf.example.com,http://10.0.0.2:8080`). Wildcards are not supported; `null` and `file://` are ignored.  Loopback pages and pages on the same host but with a different port do not need to be listed.  This is only required when the page and API are on different hosts; it controls CORS. In multi-user mode, `RETAIN_ALLOWED_ORIGINS` is used instead, and the two are independent.
- `RUST_API_ALLOWED_HOSTS`: Extra hosts allowed in single-machine mode, comma-separated (hostnames without ports are also allowed). `localhost` and IP addresses are always allowed. When the backend is listening on the loopback address and a reverse proxy is forwarding the `Host` header (e.g., Nginx using `proxy_set_header Host $host` to `127.0.0.1:41000`), this must be configured.  It is only validated when listening on a non-loopback address. See [API Root 1.1](index.md#11-单机模式的来源和主机) for rules.
- `RUST_API_PORT`: The port for the full API, defaulting to `41000`.
- `RUST_API_SIMPLE_PORT`: The port for the second endpoint (only `/health` and `/ready`), defaulting to `42000`.
- `RUST_API_DATA_ROOT`: The root directory for runtime data.
- `RUST_API_DATA_DIR`: An alias for `RUST_API_DATA_ROOT`, used only when `RUST_API_DATA_ROOT` is not set.
- `RUST_API_SCRIPTS_DIR`: The root directory for pipeline packages, used for configuring runtime paths and helper tools.
- `RUST_API_PYTHON_ENTRYPOINT_MODE`: Deprecated; worker mode is no longer available. The development starter script no longer passes this variable.
- `RUST_API_PIPELINE_COMMAND`: The path to the `retainpdf-pipeline` command used for helper tasks (e.g., failure diagnosis `diagnose-failure`, Word / comparison PDF generation). OCR, translation, and rendering stages always use `PYTHON_BIN -m retainpdf_pipeline.ocr|translate|render --spec ...` and do not revert to the old script.
- `PYTHON_BIN`: The path to the Python executable.
- `RUST_API_UPLOAD_MAX_BYTES`: The maximum allowed upload size in bytes (only numeric values allowed). If not set or set to `0`, the default of 512 MiB is used.
- `RUST_API_UPLOAD_MAX_PAGES`: The maximum number of pages allowed in an upload. A value of `0` means no limit.
- `RUST_API_SHUTDOWN_GRACE_SECS`: The maximum number of seconds to wait for in-flight requests to complete after receiving a shutdown signal (Ctrl-C, SIGTERM) (default `3`, `0` means no waiting). This affects long-running connections like progress streams. The desktop shell and `docker stop` allow 10 seconds, while the in-process mode allows approximately 7.5 seconds, and the remote mode (jobsd) allows approximately 7 seconds (see `config/server.rs`). Adjusting this value requires careful consideration.
- `RUST_API_MIN_FREE_DISK_MB`: The minimum amount of free space (in MiB) that must be available on the disk containing the data directory before a new upload or task can be accepted (default `1024`, `0` disables the check). If the minimum is not met, a 503 `insufficient_storage` error is returned.
- `RUST_API_LIBRARY_REFRESH_SECS`: The interval (in seconds) for background reconciliation of the library (default `60` seconds, `0` disables). This rebuilds the full-text index for translations, switches translation versions, and synchronizes changes. It also refreshes the folder if a book folder has been exported (see `docs/api/13-书库/05-书文件夹.md`).
- Periodic cleanup ( `RUST_API_CLEANUP_INTERVAL_SECS`, default `21600` seconds, runs once at startup) includes the following, with each item set to `0` to disable:
  - `RUST_API_EVENTS_RETENTION_DAYS`: The number of days to retain completed task events (default `30`). The cutoff point is the beginning of the day in UTC: moving the cutoff point requires a full rebuild of the event stream for completed tasks on that day. Reboots and cleanup runs do not move the cutoff point, so the maximum delay is less than one day.
  - `RUST_API_ORPHAN_UPLOAD_RETENTION_HOURS`: The number of hours to retain uploads that are not associated with a task or book (default `48`).
  - `RUST_API_DERIVED_CACHE_RETENTION_DAYS`: The number of days to retain derived caches for completed tasks and books (Word, comparison PDF, linearized PDF, page previews, and, since 2026-10-28, render preparation and prewarm caches in `artifacts/render_prepare/` and `artifacts/render_prewarm/`) (default `14`, `0` disables; default was `0` before 2026-11-02). This includes deleting the Word document, the original translation, the translated PDF, the cover, and the thumbnail. The entire book's Word document takes several minutes to regenerate.
  - The following are also cleaned up during each run (since 2026-10-28): duplicate files in the completed task directory (OCR original compressed packages, files in the MinerU unpacking directory that are not layout, packaged copies next to the translated file, the previous version of the translated file after a successful re-render; since 2026-11-02, also the working directory of the rpr-fit engine `rendered/typst/rpr-fit-engine/`), and packaged zip files in the `downloads/` directory older than one hour. Task directories that are in a queue or running are not touched. The cleanup interval is `RUST_API_CLEANUP_INTERVAL_SECS` (default 21600 seconds), and a cleanup run occurs at startup.
- `RUST_API_DB_REQUIRE_UPGRADE_BACKUP`: The backend will not start if a backup cannot be created before a database schema upgrade (default disabled: logs an error but continues with the upgrade).
- `RUST_API_MAX_RUNNING_JOBS`: The maximum number of concurrent tasks. Queued tasks are started in the order they are received (since 2026-10-24).
- `RUST_API_MAX_QUEUED_JOBS`: The maximum number of tasks that can be in the queue (waiting to be started) (default `1000`, `0` means unlimited). If the limit is reached, creating a new task or restarting an existing one will result in a 429 `queue_full` error.
- `RUST_API_LOG_FORMAT`: The log format. `json` produces a JSON object for each line (suitable for log collectors); any other value (including blank) produces plain text (default). Other values will result in a single error message on stderr and the default text format will be used.  This setting does not affect the log level, which is controlled by `RUST_LOG`.
- `RUST_API_ACCESS_LOG`: A boolean switch to enable access logging for each request (method, route template, status code, duration, request ID, target `retainpdf_api::access`). Disabled by default (polling from the frontend will flood the logs). Read only once on the first request; an invalid value results in an error message on stderr, and the switch is turned off. The application will not start if this is not set correctly.

## Docker Configuration Locations

In Compose, the following files are actually read:

- `ops/deployment/docker/delivery/docker/app.env`
- `ops/deployment/docker/delivery/docker/web.env`
- `ops/deployment/docker/delivery/docker/auth.local.json`

Not the `docker/*.env` files in the repository root.

## OpenCode Go compatibility

Select **OpenCode Go** in the API provider menu, or configure
`translation.provider = "opencode"` in the shared config. The preset supplies
the API URL, `deepseek-v4.1-flash`, the OpenAI protocol and 5 workers. Credentials
and model overrides are stored in a separate OpenCode profile.

For an OpenAI-compatible OpenCode Go connection, use the provider API model ID
(e.g. `deepseek-v4.1-flash`) rather than the OpenCode CLI's
`opencode-go/` provider prefix. The base URL excludes `/chat/completions`,
for example `https://opencode.ai/inference/go/v1`.

The API probe, translation transports and reading assistant identify themselves
with a RetainPDF User-Agent and send `x-opencode-session` on requests to the exact
`opencode.ai` host. Translation requests reuse the session within a task, including
concurrent requests and retries; assistant tool rounds reuse it within an ask.
Other provider hosts receive no OpenCode-specific headers. No credential is used
as a session identifier. Follow the provider's current usage terms:
https://opencode.ai/docs/go/#where-can-i-use-it.
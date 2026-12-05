> English translation of [docs/api/00-约定/05-健康检查与跨域.md](../../../../../docs/api/00-约定/05-健康检查与跨域.md). The Chinese original is authoritative.

# Health Checks, Ports, and Cross-Origin Resource Sharing (CORS)

2026-11-24: This section has been merged from `docs/core/api/index.md` (sections 1, 1.1, 13) and `backend/api/docs/api-spec/runtime-and-events.md` ("Health and Readiness").

## Ports

- The default port for the full API is `41000`, with the base path `/api/v1`.
- A second port defaults to `42000` (`RUST_API_SIMPLE_PORT`): It only serves `GET /health` and `GET /ready`. All other requests will return `404`.
  Previously, `POST /api/v1/translate/bundle` (which uploaded multipart fields in a single request to create a translation task) was available on this port, but it has been removed as of 2026-10-19.  To upload files, you should now use `POST /api/v1/uploads` to obtain an `upload_id`, and then use `POST /api/v1/jobs` to create a translation task.
- The monitoring metrics endpoint `GET /metrics` is only available on the full API port and requires the `X-API-Key` header. See [Monitoring Metrics](../08-Debugging%20and%20Diagnostics/04-Operational%20Metrics.md).

## Health and Readiness

Both endpoints do not require the `X-API-Key` header and are available on the second port.

### `GET /health` (Process is Alive)

Always returns `200` with the following `data`:

| Field | Description |
|---|---|
| `status` | `up`; `degraded` if the task library cannot be reached. |
| `db` | `ok` or `error`, indicating the status of the database connection. |
| `queue_depth`, `running_jobs` | The number of jobs in the queue and the number of jobs currently running. If these values cannot be retrieved, they will be `null` (previously, they were `0`, which appeared as if the system was idle). |
| `provider_backends` | The list of supported OCR service providers in this version. |
| `jobsd` | The status of the jobs supervisor: `starting`, `healthy`, `unhealthy`, or `unsupervised`. |
| `ai_service` | Fixed as `disabled`: RetainPDF's own AI service was removed on 2026-11-03, but the key remains (previously, this was also a supervisor status). |
| `disk` | The disk where the data directory is located (starting 2026-10-24): `free_bytes` (remaining available bytes; `null` if unavailable, e.g., on Windows), `min_free_bytes` (the lower limit; checked only if `RUST_API_MIN_FREE_DISK_MB` is not set to `0`), and `low` (indicates whether the available space is below the lower limit). If below the lower limit, new uploads and new tasks will return `503 insufficient_storage` (see [Authentication and Errors](02-Authentication%20and%20Errors.md#磁盘快满了503-insufficient_storage)). The `status` and `/ready` endpoints will not change based on disk space (it should still be possible to open the page and delete tasks even if the disk is full). |
| `time` | The server time (in ISO 8601 format). |
| `version` | The application version (starting 2026-11-24): This is the value of the `RETAIN_PDF_VERSION` environment variable injected at build time, and it is the same as the `APP_VERSION` used by the frontend. If not injected, it will be `0.0.0+unknown`.  The `X-RetainPDF-Version` header in each response will also contain this value. |
| `build` | The build commit hash (starting 2026-11-24; `RETAIN_PDF_BUILD`): If not injected, it will be `null`. |

The version and commit hash are first read from the runtime environment variables `RETAIN_PDF_VERSION` and `RETAIN_PDF_BUILD`. If these are not set, the value is taken from the same named variables injected at compile time (used in the Rust build steps for desktop packages, written to `GITHUB_ENV` before the Rust build). See `backend/packages/retainpdf-platform/src/version.rs`. The Rust package's own version (`0.1.0`) is not the application version.

### `GET /ready` (Ready to Accept Requests)

Returns `200` if ready, `503` if not ready. **Check the HTTP status code** (use `curl -f` in Docker, and similar for other development environments).  `data`:

| Field | Description |
|---|---|
| `status` | `ready` or `not_ready`. |
| `components` | `db`, `jobsd`, and `ai_service`. Each component has a `{required, status}` pair. `db` is always required; `jobsd` is only required if this process is supervising it; otherwise, its `status` is `not_required`. `ai_service` is fixed as `{required: false, status: "not_required"}` starting 2026-11-03. |
| `reasons` | The reasons for not being ready: `db_unavailable`, `jobsd_not_healthy`. If ready, this is an empty array (the `ai_service_not_healthy` reason will no longer appear). |
| `time` | The server time. |

When not ready, the response body is `code: 50300`, `message: "not ready"`, and includes an `error` object (`SERVICE_UNAVAILABLE`), with `details.reasons` and `data.reasons` being the same.  Before 2026-10-22, a 503 response had `code: 0` and `message: "ok"`.

```json
{
  "code": 50300,
  "message": "not ready",
  "error": {
    "code": "SERVICE_UNAVAILABLE",
    "http_status": 503,
    "details": { "reasons": ["jobsd_not_healthy"] }
  },
  "data": { "status": "not_ready", "components": { "...": "..." }, "reasons": ["jobsd_not_healthy"], "time": "..." }
}
```

## Single-Machine Mode: Origin and Host

Starting 2026-10-22, single-machine mode no longer returns CORS headers for all origins (previously, it used `CorsLayer::permissive()`). See [Single-Machine Origin and Host Validation](../../ops/planning/api-reorg/20261022-single-machine-origin-and-host-validation.md) for details.

- **CORS is only returned for three types of origins:**
    - Loopback origins (`localhost`, `127.0.0.0/8`, `[::1]`, regardless of port or protocol (HTTP/HTTPS)).
    - Origins where the hostname in the URL matches the `Host` header (or the `X-Forwarded-Host` header if written by a reverse proxy) and the port is different (e.g., using a local or public IP address and domain name to access the development environment on different ports).
    - Origins listed in the `RUST_API_ALLOWED_ORIGINS` environment variable.
    - `null` and `file://` origins are not allowed.
    - If the origin is not on the list, **no CORS headers are returned**, but the request is still processed (the page's `Origin` will be forwarded by cross-origin resource sharing).
    - Preflight requests (using `OPTIONS`) will still receive the expected response headers (including `X-API-Key`, `Content-Type`, `Range`, etc.). All response headers are exposed (`Access-Control-Expose-Headers: *`, including `Accept-Ranges`, `Content-Range`, `Content-Length`, `Content-Disposition`, `ETag`, and `X-Job-Id` which are needed for segmented PDF downloads). The `Access-Control-Allow-Credentials` header is not returned.
- **Host Validation (to prevent DNS rebinding attacks):** When the backend is listening on a loopback address, the `Host` header must be `localhost`, an IP literal, or a hostname listed in the `RUST_API_ALLOWED_HOSTS` environment variable. Otherwise, a `403` error is returned for all endpoints (including `/health` and the second port) with the message "request host is not allowed". This check is only performed when listening on non-loopback addresses and if `RUST_API_ALLOWED_HOSTS` is configured. Requests without a `Host` header (e.g., HTTP/1.0 direct connections) are not checked.
- **Docker Web Container (`40001`) has its own rule (starting 2026-11-24):**  Inside the container, the backend listens on `0.0.0.0`. The previous rule is disabled by default, but NGINX adds the backend's key to requests that don't have one. This combination creates a vulnerability where DNS rebinding can grant full access. Therefore, NGINX uses the `Host` header to determine whether to add a key: Only `localhost`, IP literals, and hostnames listed in `RETAINPDF_ALLOWED_HOSTS` (`web.env`) will have a key added. Requests to `/api/` from other hostnames without a key will receive a `403` error (the `error.details.reason` will be `host_not_allowed`), while requests with their own `X-API-Key` will be forwarded normally. See `ops/deployment/docker/nginx.conf.template` and the delivery package README.
- The browser's CORS preflight request (`OPTIONS`) does not include the `X-API-Key` header. The middleware allows these requests.

Multi-user mode is not affected by these rules: Cross-origin requests are only recognized based on `RETAIN_ALLOWED_ORIGINS` and require credentials, and the `Host` header is not checked.
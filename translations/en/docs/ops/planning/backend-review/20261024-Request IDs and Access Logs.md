> English translation of [docs/ops/planning/backend-review/20261024-请求编号和访问日志.md](../../../../../../docs/ops/planning/backend-review/20261024-请求编号和访问日志.md). The Chinese original is authoritative.

# Request IDs and Access Logs

M11 (Remaining tasks: Replace `eprintln!` in the database package with `tracing`, see [Migrate old data correction at startup](20261024-Migrate%20Startup%20Fixups%20for%20Legacy%20Data.md); Do not log query strings in request logs, see [Key comparison and request logs](20261024-Key%20Comparison%20and%20Request%20Logs.md)).  Review the original text at [Backend engineering review](20261024-Backend%20Engineering%20Review.md) M11.

## Before

- The HTTP layer did not have request IDs, making it impossible to correlate logs between the client, Nginx, and the backend.
- The request span in `TraceLayer` was at the debug level, which was filtered out by the default info level, making it unclear which request the logs belonged to.  There were no access logs by default.
- The runner's logs relied on concatenating `job {id}` within messages, without a unified field.

## Now (`backend/api/src/app/request_log.rs`)

- Each response now includes an `X-Request-ID`.  If the request includes a valid ID (1-64 alphanumeric characters or `-_.:`), it is used. Otherwise, a 16-character hexadecimal ID is generated.
- The ID middleware is placed outside of `TraceLayer`, so the ID is written to the request header when the span is created.  Both ports of the application have this.  In single-machine mode, all response headers are exposed, so cross-domain pages can also read them.
- The request span has been changed to the info level: `request{method, path, request_id}`. The path does not include the query string (as before).  All logs within the request now include this information.
- The access log target is `retainpdf_api::access`.  If the response header takes more than 1 second, it's logged as `slow request` (with `status` and `latency_ms`).  Otherwise, it's logged at the debug level, which is not visible by default.  To see it, you need to add `retainpdf_api::access=debug` to the `RUST_LOG` environment variable.  Logging every request at the info level would quickly fill up the logs in the desktop frontend.  5xx errors are still logged as errors by `tower_http`.
- The runner's driver runs within a `job{job_id}` span (with `parent: None`, not attached to the request that initiated it).

## Not Done

- Metrics (e.g., Prometheus):  The desktop version does not have a collection agent. The `/health` endpoint already provides runtime, disk, and sub-service status.  Consider this for server deployments.
- `/ready` endpoint: Add disk and pipeline self-checks. Disk checks are not included in `/ready` (as decided in M4, because a full disk should still allow the page to be accessed so that tasks can be deleted).  Pipeline self-checks require starting Python, which is not suitable for frequent readiness checks.
- Include the request ID in the envelope of error responses: The response header already includes the ID, so the envelope does not need to be changed.

## Testing

- `app::request_log`: The client ID is only preserved if it consists of 1-64 allowed characters. Empty strings, strings with spaces or newlines, non-ASCII characters, strings that are too long, and strings containing `/` or `=` are replaced.  If a valid ID is not provided, a 16-character hexadecimal ID is generated and is also valid.
- `rust_api api_tests::request_log`: When no ID is provided, a new ID is generated each time.  If a valid ID is provided, it is returned unchanged.  Strings that are too long are replaced.  A 404 error for unregistered addresses, and the `/ready` endpoint on the second port, also include the ID.  The original "do not log query strings in request logs" rule remains in effect.
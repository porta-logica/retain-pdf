> English translation of [docs/core/api/troubleshooting.md](../../../../../docs/core/api/troubleshooting.md). The Chinese original is authoritative.

# Troubleshooting

For more detailed task information, event streams, failure details, and stage timelines, please refer to the [Rust API Documentation](../rust_api/README.md).

## What to Check First

When a task fails, troubleshoot in the following order:

1. `GET /api/v1/jobs/{job_id}`
2. `failure`
3. `failure_diagnostic`
4. `log_tail`
5. `GET /api/v1/jobs/{job_id}/progress/events`
6. `runtime.stage_history`

The `failure` field provides structured failure information. The `failure_diagnostic` field is a compatibility view for older frontends and simplified display.

## Common Commands

```bash
curl http://127.0.0.1:41000/health

curl -H "X-API-Key: your-key" \
  http://127.0.0.1:41000/api/v1/jobs/{job_id}

curl -H "X-API-Key: your-key" \
  "http://127.0.0.1:41000/api/v1/jobs/{job_id}/progress/events?limit=200"

curl -H "X-API-Key: your-key" \
  http://127.0.0.1:41000/api/v1/jobs/{job_id}/files
```

## Task Directory

Pay close attention to:

- `DATA_ROOT/jobs/{job_id}/logs/pipeline_events.jsonl`
- `DATA_ROOT/jobs/{job_id}/ocr/`
- `DATA_ROOT/jobs/{job_id}/translated/`
- `DATA_ROOT/jobs/{job_id}/rendered/`
- `DATA_ROOT/jobs/{job_id}/artifacts/`

Older tasks may use `logs/events.jsonl`.

## Backend Exits Immediately: "Another task is using the task library"

Only one task can run concurrently within the same task library (by default, `DATA_ROOT/db/jobs.db`). This applies to both the in-process Rust API and the retain-jobsd service.
The second process will exit immediately if it cannot acquire the `jobs.db.runtime-owner.lock` lock. It will not attempt to reconcile the state, which could prematurely terminate the worker process of the first running task.
A common cause is that another worktree or a development backend running on a different port points to the same `data/` directory. Stop the other process or change the `RUST_API_DATA_ROOT` for this instance.
The lock is automatically released when the process exits, so you do not need to manually delete the lock file.

## Backend Logs for a Specific Request

Starting on 2026-10-24, each response includes an `X-Request-ID` (visible in the browser developer tools network panel). Each line in the backend logs during the request includes `request{method=… path=… request_id=…}`. You can search for the request by its ID; the path does not include query parameters.
Task execution logs include `job{job_id=…}`.

- Requests that take longer than 1 second to respond are logged as an "info" message: `slow request` (including `status` and `latency_ms`). The log target is `retainpdf_api::access`.
- A complete access log is recorded for each request by default. To enable this, set `RUST_API_ACCESS_LOG=1` (starting on 2026-11-24). This logs a single "info" message for each request, including the method, route template (e.g., `/api/v1/jobs/:job_id` - `-` indicates no match), status code, `latency_ms`, and `streaming` (for event streams and WebSockets), and `request_id`.
  The older method can still be used: add `,retainpdf_api::access=debug` to the default `RUST_LOG` (see `backend/api/src/main.rs` for `DEFAULT_LOG_FILTER`). This logs `request finished` (status code and latency only).
- To send logs to a log collector, set `RUST_LOG_FORMAT=json`: each log entry is a JSON object with `timestamp`, `level`, `target`, and `fields`. The current span is in `span`, and the outer spans are in `spans` (the request ID is in the `request_id` of the `request` span). By default, the logs are still in text format.
- 5xx errors are logged as errors by `tower_http`.
- Error rates and P95 latency can be viewed using `GET /metrics` (starting on 2026-11-24, requires authentication, in Prometheus text format, grouped by route template). See [Operational Metrics](../../api/08-Debugging%20and%20Diagnostics/04-Operational%20Metrics.md) for details on how to access them.
  To view offline, use the `ops/development/route_usage_report.py` script (which reads the same counters and lists interfaces with 5xx errors or latencies exceeding 1 second).
- `GET /health` provides the status of the runtime, disk, and sub-services.

## HTTP_PROXY / ALL_PROXY Environment Variables

The backend does not route connections to several internal services through the system proxy: the emission, cancellation, and termination of tasks from the rust_api to retain-jobsd, the check for whether jobsd is alive, and the connection from the `retainpdf` command-line interface to the backend. Therefore, setting `HTTP_PROXY` or `ALL_PROXY` and not including `127.0.0.1` in `NO_PROXY` does not affect these connections.

The connection to jobsd has a maximum timeout of 2 seconds for the connection and 10 seconds for the entire request (including terminating the process tree, plus `RUST_API_WORKER_TERMINATE_GRACE_SECS`).
If jobsd hangs, cancellation or forced deletion will result in errors or warnings after this timeout, but the process will not remain indefinitely hung. The final status of the task will still be based on the data in the library.

## Download Button Not Available

Do not only check the `status`. Also check:

- `actions.download_pdf.enabled`
- `actions.open_markdown.enabled`
- `actions.open_markdown_raw.enabled`
- `actions.download_bundle.enabled`
- `artifacts.pdf.ready`
- `artifacts.markdown.ready`
- `artifacts.bundle.ready`
- The `ready` field for each entry in `GET /jobs/{job_id}/files`

If `ready` is `false` or `enabled` is `false`, do not attempt to construct a download link and access the resource directly.

## Provider Errors

Common causes:

- Missing or invalid `mineru_token`, `paddle_token`, or `api_key`.
- PDF exceeds the limits imposed by the upstream provider.
- Backend host DNS, proxy, or network issues.
- Transient outages of upstream services.

Check the following:

- `provider_trace_id`
- `failure.provider`
- `failure.root_cause`
- `failure.suggestion`
- The `CAUSE[n]` entries in `log_tail`

## Translation Debugging

When translation fails, check:

- `GET /api/v1/jobs/{job_id}/reports/translation`
- `GET /api/v1/jobs/{job_id}/translations`
- `GET /api/v1/jobs/{job_id}/translations/{item_id}`
- `POST /api/v1/jobs/{job_id}/translations/{item_id}/replay`

These endpoints are intended for development and troubleshooting and should not be used as dependencies in the normal user workflow.

## Common Error Codes

- `40000`: Request error, such as missing fields or a JSON structure that does not conform to the contract.
- `40100`: Missing or invalid `X-API-Key`.
- `40400`: Task, artifact, or resource not found.
- `40900`: Task state conflict.
- `50000`: Backend internal error. The response only contains the error code (`error.details.error_id`). Search for `error_id=<code>` in the backend logs to find the complete reason.
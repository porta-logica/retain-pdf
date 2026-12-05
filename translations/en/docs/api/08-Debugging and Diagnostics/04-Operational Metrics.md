> English translation of [docs/api/08-调试诊断/04-运维指标.md](../../../../../docs/api/08-调试诊断/04-运维指标.md). The Chinese original is authoritative.

# Monitoring Metrics (Prometheus)

(Added 2026-11-24) The `GET /metrics` endpoint returns metrics in Prometheus text format (`Content-Type: text/plain; version=0.0.4; charset=utf-8`):
These metrics include request counts per interface, status code classifications, request duration histograms, and the runtime counts already available in `GET /health`. This data is intended for monitoring systems like Prometheus and Grafana to track error rates and P95 request durations.  The frontend does not use these metrics directly.

```http
GET /metrics
X-API-Key: <key>
```

- The endpoint is located at the root (like `/health`, without the `/api/v1` prefix) and is only available on the full API port. It is not available on the secondary port (42000).
- Requires the `X-API-Key` header. A 401 error is returned if the header is missing. In multi-user mode, only administrators (`admin`) are authorized.
- The response is not in JSON format and does not include a `{code, message, data}` wrapper.

## Metrics Table

| Metric | Type | Labels | Description |
|---|---|---|---|
| `retainpdf_http_requests_total` | counter | `method`, `route`, `status` | Total number of requests. `route` refers to the route template in the interface registration table (e.g., `/api/v1/jobs/:job_id`), not the specific URL. `status` represents HTTP status codes (`1xx`...`5xx`).  `unknown` indicates status codes that were only counted for request volume before 2026-11-24. |
| `retainpdf_http_request_duration_seconds` | histogram | `method`, `route` | Request duration in seconds, including the time to send the response headers (excluding the time to transmit the request body.  The duration for file downloads only includes the time to start the transmission). Buckets are defined as 0.05, 0.2, 1, 5 seconds, and +Inf. |
| `retainpdf_http_streaming_requests_total` | counter | `method`, `route` | Number of requests using event streams (`text/event-stream`) and WebSockets (long-lived connections). These requests are not included in the request duration histogram to avoid them being classified as slow or fast requests. |
| `retainpdf_db_up` | gauge |  | Indicates whether the task database is accessible (1 for up, 0 for down). |
| `retainpdf_jobs_queued` | gauge |  | Number of tasks in the queue (this metric is not returned if the database cannot be accessed). |
| `retainpdf_jobs_running` | gauge |  | Number of tasks currently running (same limitation as `retainpdf_jobs_queued`). |
| `retainpdf_jobsd_status` | gauge | `status` |  Always 1. The actual status is provided in the `status` label: `starting`, `healthy`, `unhealthy`, `unsupervised` (same as `jobsd` in `/health`). |
| `retainpdf_disk_free_bytes` | gauge |  | Remaining disk space in the data directory (this metric is not returned if the value cannot be determined). |
| `retainpdf_disk_min_free_bytes` | gauge |  | Minimum allowed free disk space (`RUST_API_MIN_FREE_DISK_MB`). This metric is not returned if the value is 0. |
| `retainpdf_disk_low` | gauge |  | Indicates whether the remaining disk space is below the minimum threshold (1 if below, 0 if above). If below, new uploads and new tasks will result in a 503 error. |

- Only interfaces that have received requests are listed. Requests that do not match any route (resulting in a 404 error) are not counted.
- The request counts and interface usage data are synchronized with a file (`<data_root>/diagnostics/route-usage.json`, see `ops/development/route_usage_report.py`):
  The counts are cumulative from the `since` timestamp in the file. On a restart, the counts are read from the file and continued. Therefore, the counts do not reset after a restart. Clearing the file (using `route_usage_report.py --reset`) will reset the counts to zero, and Prometheus's `rate()` function should treat this as a counter reset.

```text
retainpdf_http_requests_total{method="GET",route="/api/v1/jobs/:job_id",status="2xx"} 1834
retainpdf_http_requests_total{method="GET",route="/api/v1/jobs/:job_id",status="4xx"} 12
retainpdf_http_request_duration_seconds_bucket{method="GET",route="/api/v1/jobs/:job_id",le="0.05"} 1790
retainpdf_http_request_duration_seconds_bucket{method="GET",route="/api/v1/jobs/:job_id",le="0.2"} 1840
...
retainpdf_http_request_duration_seconds_bucket{method="GET",route="/api/v1/jobs/:job_id",le="+Inf"} 1846
retainpdf_http_request_duration_seconds_sum{method="GET",route="/api/v1/jobs/:job_id"} 31.42
retainpdf_http_request_duration_seconds_count{method="GET",route="/api/v1/jobs/:job_id"} 1846
retainpdf_jobs_queued 0
retainpdf_jobs_running 1
```

## Integrating with Prometheus

Add a scrape job to your `prometheus.yml` file. The backend only recognizes the `X-API-Key` header (not `Authorization: Bearer`). Include the `http_headers` configuration in the scrape configuration (this is available in newer versions of Prometheus; if not available, add the `X-API-Key` header to the `/metrics` endpoint in the reverse proxy):

```yaml
scrape_configs:
  - job_name: retainpdf
    scrape_interval: 30s
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:41000"]
    http_headers:
      X-API-Key:
        files: ["/etc/prometheus/retainpdf-api-key"]   # Only put the key in the file, not in the configuration
```

Common queries:

```promql
# 5-minute 5xx error rate for each interface
sum by (route) (rate(retainpdf_http_requests_total{status="5xx"}[5m]))
  / sum by (route) (rate(retainpdf_http_requests_total[5m]))

# P95 request duration (in seconds) for each interface
histogram_quantile(0.95, sum by (route, le) (rate(retainpdf_http_request_duration_seconds_bucket[5m])))
```

When the backend is listening on a loopback address, and Prometheus and the backend are not on the same machine, you either need a reverse proxy (the proxy must be listed in `RUST_API_ALLOWED_HOSTS`, see [Local Development Configuration](../../core/api/local-dev.md) or a scrape proxy on the local machine.  There are only 5 buckets defined, so the P95 value is an interpolated value within those buckets, with a precision limited to the bucket ranges.

## Logging-Related Switches

To view logs for a specific request (see [Troubleshooting](../../core/api/troubleshooting.md#logging-for-a-specific-request)):
`RUST_LOG_FORMAT=json` formats the logs as a single JSON object per line. `RUST_API_ACCESS_LOG=1` logs each request as an info-level access log.
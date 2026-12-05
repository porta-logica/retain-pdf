> English translation of [docs/api/00-接口目录/23-运维指标.md](../../../../../docs/api/00-接口目录/23-运维指标.md). The Chinese original is authoritative.

# Operations and Maintenance Metrics (Prometheus)

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

1 API endpoint.  Belongs to the [API Directory](../00-API%20Index.md); see there for the possible values for "Who can use", "Responsible party", and "Currently in use". The address prefix `/api/v1` is omitted.

| Method | Address | Who can use | Responsible party | Currently in use | Description | Old Address | Handling function |
|---|---|---|---|---|---|---|---|
| GET | `/metrics` | admin | platform | ops | Prometheus metrics in text format:  Request counts per API endpoint, status code classification, latency histograms, number of tasks in the queue, number of tasks in progress, etc. |  | `metrics::metrics` |
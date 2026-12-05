> English translation of [ops/reports/api-endpoint-audit.md](../../../../ops/reports/api-endpoint-audit.md). The Chinese original is authoritative.

# Backend API Inventory Report

> Note: This is a historical inventory report as of 2026-09-11. The old URLs mentioned in the report (e.g., `/ocr/jobs`) were all removed on 2026-10-18. Please refer to the [API Directory](../../docs/api/00-API%20Index.md) for the current APIs.

> Generated on 2026-09-11. See the "Limitations of this report" section at the end of the document for the methodology and limitations.
> Step 1: Investigation only, no code changes. Step 2: Proposal for removal.

## Summary

- Total endpoints: **113**, with a significant uneven distribution: the `jobs` module accounts for 35 (30%).
- **4 endpoints with no known consumers:** (Listed below with details).
- **Two areas of structural redundancy:** 7 OCR mirror endpoints, and some overlap between product download and generic endpoints.
- **59 endpoints that could not be reliably assessed using static analysis:** (The path segments are generic terms that `grep` cannot distinguish).

The feeling of being "microservices" doesn't come from service decomposition, but from **multiple ways of accessing the same resource**.

## I. Endpoint Distribution

| Module             | Number of Endpoints |
|--------------------|---------------------|
| `jobs`             | 35                  |
| `ai`               | 18                  |
| `documents`        | 15                  |
| `ingestion`        | 10                  |
| `internal_agent`   | 10                  |
| `library`          | 6                   |
| `providers`        | 5                   |
| `glossaries`       | 5                   |
| `collections`      | 4                   |
| `credentials`      | 2                   |
| `fonts`            | 2                   |
| `simple`           | 1                   |
| **Total**          | **113**             |

## II. Endpoints with No Known Consumers (4)

Consumers covered: Frontend source code, `frontend/packages`, desktop client, smoke scripts, ops, CI,
**AI services (`backend/ai`)**, and backend internal calls. These four endpoints have zero references across all covered areas.

| Endpoint                                   | Situation                                                                                                | Recommendation                     |
|--------------------------------------------|----------------------------------------------------------------------------------------------------------|------------------------------------|
| `POST /api/v1/providers/mineru/validate-token` | The frontend `providers.ts` only includes integrations for paddle and deepseek, **but excludes mineru**. | Either: 1) Add mineru to frontend integration, or 2) Remove the endpoint. Recommendation: Add.  Other providers are supported. |
| `POST /api/v1/library/books/delete` (Batch delete) | The frontend only uses single delete: `DELETE /library/books/:job_id`                                   | Delete; if batch delete is truly needed, the frontend can loop through single deletes. |
| `POST /api/v1/glossaries/import`           | The frontend uses `parse-csv` + individual creation.                                                    | Delete after confirming no external scripts are using it. |
| `GET /api/v1/documents/:id/agent-versions`    | Agent version history, not yet implemented in the frontend.                                             | Keep if the Agent feature is still in planning, otherwise delete.  |

## III. Structural Redundancy

### 3.1 OCR Mirror Endpoints (7)

The paths `/api/v1/ocr/jobs/:job_id/*` and `/api/v1/jobs/:job_id/*` are a direct word-for-word match:

```
/ocr/jobs/:job_id/artifacts
/ocr/jobs/:job_id/artifacts-manifest
/ocr/jobs/:job_id/artifacts/:artifact_key
/ocr/jobs/:job_id/cancel
/ocr/jobs/:job_id/events
/ocr/jobs/:job_id/normalization-report
/ocr/jobs/:job_id/normalized-document
```

**They share the same handlers.** The only difference is a `ocr_only: bool` parameter,
which is used to verify that the job is indeed an OCR type, otherwise it returns a 404 (`load_supported_job_snapshot`,
`services/jobs/facade/query/listing.rs:93`).

In other words, these 7 endpoints don't offer new functionality, but rather a **type assertion** - and the job type is already available in `/jobs/:id/events` for OCR jobs.

The cost is not just the number of endpoints: adding an endpoint for OCR requires considering "Should we also add an OCR version?".

### 3.2 Product Download and Generic Endpoint Overlap

`GET /jobs/:id/artifacts/:artifact_key` is a generic product download endpoint, with 21 keys registered.
At least four other endpoints are dedicated:

| Dedicated Endpoint                     | Equivalent artifact key       | Frontend Reference |
|----------------------------------------|-------------------------------|--------------------|
| `/normalized-document`                | `normalized_document_json`   | 0                  |
| `/normalization-report`               | `normalization_report_json`  | 1                  |
| `/pdf`                               | `translated_pdf`             | Multiple (Retain)  |
| `/markdown?raw=true`                  | `markdown_raw`               | Multiple (Recently added Range, Retain) |

The first two could be merged into the generic endpoint. The latter two are also duplicates, but they are established entry points and are widely used,
so the benefits of merging do not outweigh the cost of disruption.

## IV. Limitations of this report

**Static `grep` cannot reliably identify dead endpoints** because the frontend URLs are constructed dynamically:

```js
fetch(`${buildApiEndpoint(apiPrefix, "library/books")}?${params}`)
```

The path segments appear as fragments and not as complete URL literals. During the investigation, this caused two false positives:

1. Using the feature `api/v1/glossaries` (with prefix) → 4 core endpoints were misidentified as dead.
2. Using the feature `/library/books` (with a leading slash) → another misidentification, as the frontend uses `library/books` without the slash.

Therefore, conclusions were only drawn for **54 endpoints with sufficiently unique path segments** (≥2 segments, or containing hyphens).
For the remaining 59 endpoints, the path segments are generic terms like `/events`, `/cancel`, and `/assets`,
which would match a large amount of irrelevant text. This report **does not provide conclusions for these endpoints.**

There is also an uncertainty: `grep` does not cover the old versions of the desktop client, user-defined scripts, or external integrations.

### Recommended Next Steps

**Measure before deleting.** Add access counters (or reuse existing tracing) to endpoints. Run this for one to two weeks in a production environment,
and then decide based on the actual traffic. Static analysis can only provide a candidate list, not a basis for deletion - especially
the example of `internal/agent/operations`: it has no references in the frontend, making it look like a dead endpoint, but the consumer is
the AI service (`backend/ai/retainpdf_ai/rust_client.py:95`), which could have led to a misjudgment.
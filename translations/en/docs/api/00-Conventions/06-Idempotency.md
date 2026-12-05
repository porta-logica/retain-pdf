> English translation of [docs/api/00-约定/06-防重复提交.md](../../../../../docs/api/00-约定/06-防重复提交.md). The Chinese original is authoritative.

# Preventing Duplicate Submissions

Starting November 24, 2026. Creating jobs, resuming execution, and retrying operations will all create chargeable tasks (involving OCR and translation models). Double-clicking a button or resending a request after a network timeout will not create a second task.

The backend has two layers of protection. See [Preventing Duplicate Submissions](../../ops/planning/api-reorg/20261124-prevent-duplicate-submissions.md) for details on the approaches and trade-offs.

## 1. Duplicate Detection for Resumes and Retries (No Changes Required for Calling Code)

For resuming ( `POST /jobs/{job_id}/actions/resume` ), retrying a stage ( `POST /jobs/{job_id}/actions/retry-stage` ), and resolving OCR ambiguities ( `POST /jobs/{job_id}/actions/resolve-ocr-ambiguity` ) when a **new task is created**: If the source task already has a resume/retry operation that has created a new task that is either queued or running, a `409` error will be returned with `error.details.reason = "derived_job_active"` and `error.details.active_job_id` containing the ID of the active task.  You can resume or retry the operation after the existing task has completed (successfully, failed, or canceled).

- The check for running derived tasks and the database write occur within the same database transaction, ensuring that two simultaneous requests only create one task.
- The check only looks at tasks derived from the **specific source task**. Tasks from other source tasks and tasks created with `POST /jobs` are not considered.
- In-place operations (re-rendering during resume and in-place rendering/refinement during `retry-stage`) are not subject to this check: The source task is the task being operated on, and during queueing/running, it is marked as `job_active`. Even if two requests attempt to read the same state, the request arriving later will also see `job_active` (this is the original concurrency check).
- This check is only performed during submission and is not reflected in the `disabled_code` in `GET /jobs/{job_id}/actions` or the `reason_code` in `GET .../actions/resume`.
- Derived tasks created before November 24, 2026, are not tracked, and those that were running at the time of the upgrade cannot be detected.

## 2. `Idempotency-Key` Request Header (Only Effective if Provided by the Calling Code)

The semantics follow the IETF draft [draft-ietf-httpapi-idempotency-key-header](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/).

### Which Endpoints Accept It

The endpoints that accept this header are marked with `[idempotent]` at the end of the line in the API registration table (in `backend/api/src/app/router/`). Currently, these are the 7 endpoints listed below.  Sending this header to other endpoints will be ignored.

| Endpoint | Description |
|---|---|
| `POST /jobs` | Create a job |
| `POST /documents/{document_id}/translate` | Translate a document |
| `POST /documents/{document_id}/ocr` | Perform OCR on a document |
| `POST /jobs/{job_id}/actions/resume` | Resume a job |
| `POST /jobs/{job_id}/actions/retry-stage` | Retry a stage of a job |
| `POST /jobs/{job_id}/actions/resolve-ocr-ambiguity` | Resolve OCR ambiguities (creates a recovery task upon success) |

### How to Use It

Each time the user clicks "translate," "resume," or "retry," a new key (a UUID is sufficient) is generated and placed in the request header.  **Network retries after a timeout should reuse the same key.** The next click should generate a new key.

```http
POST /api/v1/jobs/20261124093000-a1b2c3/actions/resume HTTP/1.1
X-API-Key: ...
Idempotency-Key: 8e03978e-40d5-43e8-bc93-6894a57f9324
```

- The key should be 1-255 visible ASCII characters (`0x21`–`0x7E`, no spaces). It also accepts the structured field format from the draft, such as `"8e03…"`, where the quotes are removed, resulting in the same key.
- An invalid key or using the same key twice will result in a `400` error.
- If the header is not included, the behavior is the same as before.

### Semantics

The key is used to identify (user, method + route template, key).  The same key used on different endpoints is considered unrelated. In a multi-user environment, the keys of different users are also unrelated (in single-user mode, the key belongs to the local user).
Each record includes a request fingerprint: method, actual path (including query string), and the SHA256 hash of the request body.

| Scenario | Response |
|---|---|
| First time seeing this key | Process as usual. If successful (2xx), store the status code and response body; if unsuccessful (4xx, 5xx), do not store anything and delete the record. You can retry with the same key. |
| Same key, same request, already processed | **Do not execute**. Return the stored status code and response body as is, and add the `Idempotent-Replayed: true` header. |
| Same key, previous request still in progress | `409`, `error.details.reason = "idempotency_key_in_flight"`: Try again with the same key later. |
| Same key, but the request is different (method, path, or request body changed) | `409`, `error.details.reason = "idempotency_key_reused"`: Use a new key. |
| Key is older than 24 hours | Delete (records are also deleted during periodic cleanup and when a new request with an expired key is received). |

- Only successful requests are remembered. If the first attempt results in a `429 queue_full` or `409 derived_job_active` error, retrying with the same key will actually execute the operation again.
- The response body returned during replay is the same as the original response, including any links (`links`, `actions`), which were generated based on the addresses available at the time of the original request.
- Even if the client disconnects (a typical scenario for network retries), the backend will still complete the processing and store the result, which will be returned during the retry.
- Invalid keys result in a `400` error. `idempotency_key_reused` returns `409` instead of the `422` suggested in the draft: starting November 25, 2026, `422` errors will no longer be used system-wide; only `400` and `409` will be used.

### Relationship to Resume Duplicate Detection

The two mechanisms are complementary. `Idempotency-Key` handles "resending the same click" (replays the result of the first request without error). Duplicate detection for resumes handles "clicking resume/retry after one is already running" (returns a `409 derived_job_active` error, including the ID of the running task). Retrying with the same key when resuming will return the original `200` response, not a `409`.

## Implementation Location

- Resume duplicate detection: `backend/packages/retainpdf-jobs/src/lifecycle/creation/submit.rs` (`NewJob::derived_run_of`), the derived relationship table `job_derivations` (`database/retainpdf-db/src/db/job_derivations.rs`, migration v38).
- `Idempotency-Key`: Middleware layer `backend/api/src/app/idempotency.rs`, the `idempotency_keys` table (`database/retainpdf-db/src/db/idempotency_keys.rs`, migration v38), and the expiration cleanup task in `backend/api/src/app/cleanup.rs`.
- CORS: In single-user mode, the preflight response will echo the request headers, and all response headers are exposed (`Idempotent-Replayed` is readable). In multi-user mode (deprecated), no response headers are exposed.
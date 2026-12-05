> English translation of [docs/ops/planning/api-reorg/20261124-防重复提交.md](../../../../../../docs/ops/planning/api-reorg/20261124-防重复提交.md). The Chinese original is authoritative.

# Preventing Duplicate Submissions

> Date: 2026-11-24
> Branch: `feat/job-idempotency`
> Cause: Creating tasks, resuming, and retrying do not prevent duplicate submissions. Double-clicking a button or resending after a network timeout can create two tasks that cost money (each triggering an OCR and translation model).
> Users want two features: resume with duplicate detection (backend handles this, no frontend changes needed) and an `Idempotency-Key` request header (only effective when included by the frontend).

## Problem

- `POST /jobs`, book `/translate`, `/ocr`: Each request creates a new task; client timeouts and double-clicks create duplicates.
- Resuming and retrying also create new tasks (`actions/resume`, `retry-stage`, `resolve-ocr-ambiguity`): The original task is in a failed state.
- Both requests pass the "task is running" check (because the new task is a derivative of the original, not the original itself).
- Retries within the resume process (re-rendering, `retry-stage` rendering/refinement) **are already protected** against duplicates: The data is stored using CAS (`relaunch_in_place` + `RunFence`, `cas_save_job_as_new_run` checks state and run count within a `BEGIN IMMEDIATE` block). Only the first request that reaches the final state can write to the database; subsequent requests receive a 409 error (`job_active` or `stale_resolution`). Existing tests `rerender_keeps_pdf.rs` and `retry_refine.rs` cover this. This won't be modified.

## Solution 1: Duplicate Detection for Resuming and Retrying (`derived_job_active`)

- New table `job_derivations(job_id → jobs ON DELETE CASCADE, source_job_id, created_at)` (migration v38): Records a new row for each task created during resuming, retrying, and OCR ambiguity resolution, indicating which original task it's derived from.
- Why not use `request_json.source.artifact_job_id` directly: OCR retries only include `upload_id`, not `artifact_job_id`. Conversely, book libraries might "only process a portion of a page," and new tasks that reuse OCR from existing jobs through `POST /jobs` also include `artifact_job_id`, but those are not resume operations. A separate table is the most accurate solution.
- In `submit_job`, use `NewJob::derived_run_of(original_task)`:
  1. First, check if a similar task is already running (`Db::active_derived_job`): If so, return a 409 error without creating a new task or logging credentials; there are no side effects.
  2. When saving, `Db::save_derived_job_as_new_run` checks again within the same `BEGIN IMMEDIATE` transaction, writes the task row, and records the derivation relationship. Even if two requests pass step 1 simultaneously, only one will be able to write to the database; the other will receive a 409 error (with page count deduction). The transaction for OCR ambiguity resolution (`create_ocr_recovery_job_state`) also records a row, which is already protected against duplicates by the CAS mechanism.
- "Running" means the derived task has a status of `queued` or `running`. It can be resumed once it has finished (successfully, failed, or canceled).
- The `error.details` of a 409 error includes the `active_job_id`: Use `AppError::Reasoned` with an `extra` field (added to `details` and alongside `reason`) and construct it using `AppError::conflict_because_with`. Previous errors with a `reason` are not affected (the `extra` field was `Null`).
- Do not backfill derived tasks from before the upgrade: A few might be running at the time of the upgrade and cannot be found, but this will have a minimal impact.
- Do not add to `GET /actions`'s `disabled_code` or `GET .../actions/resume`'s `reason_code`: Those are pure functions that only look at the task itself and require database access. Buttons can still be clicked, and a 409 error with an ID will be returned; the frontend can then redirect. This can be added later if needed (add without modifying).

## Solution 2: `Idempotency-Key` Request Header

Follow the IETF draft `draft-ietf-httpapi-idempotency-key-header`.

- Which endpoints: The 7 endpoints that create paid tasks: `POST /jobs`, `POST /documents/:id/translate`, `/ocr`, `POST /jobs/:id/actions/resume`, the old name `rerun`, `retry-stage`, `resolve-ocr-ambiguity` (verified with `git grep submit_job`; these are the only ones that call `submit_job`). OCR ambiguity resolution already prevents duplicates through `resolution_revision`, but a second retry after a network error will result in a 409 `stale_resolution`. Including an idempotency key allows retrieving the result from the first request.
- Add a `[idempotent]` marker to the row in the endpoint registry (new option for the `endpoints!` macro). The middleware will check the registry and handle the request accordingly. Tests will cover these 7 endpoints.
- Location: Middleware in `backend/api/src/app/idempotency.rs`, integrated into authentication and access control (`route_layer`); stored in `retainpdf-db`'s `idempotency_keys.rs` (new table `idempotency_keys`, migration v38). This is a protocol-level concern and should not be included in the 8 business domain packages.
- Key: 1-255 visible ASCII characters. Also accepts the structured field format from the draft (`"…"`, without the quotes, are considered the same). Invalid or duplicate: 400.
- Records are based on (`owner_user_id`, method + route template, key) and store the request fingerprint (method, actual path including query string, request body sha256):
  - First request: Check for existence within a `BEGIN IMMEDIATE` block. If not found, create a "pending" placeholder. Once processed, store the status code, `Content-Type`, and response body. If not a 2xx response, delete the placeholder.
  - If the key and fingerprint match an existing completed request: Do not execute, return the original response, and add `Idempotent-Replayed: true`.
  - If the key is already in flight: 409 `idempotency_key_in_flight`. If the key and fingerprint do not match: 409 `idempotency_key_reused`.
  - Retain for 24 hours: After the retention period, the expired record will be deleted before processing a new request with the same key. Regularly clean up ( `app/cleanup.rs`, every 6 hours) to delete all expired records.
- The processing function runs in a separate Tokio task: This allows the task to complete and record the result even if the client disconnects (a common scenario with network retries). Otherwise, a "pending" placeholder would remain indefinitely, and subsequent retries would always receive a 409 error.
- If the result cannot be stored (due to a database error), return a successful response and leave the placeholder in the "pending" state until it expires: It's better to have retries receive a 409 error than to create a new task.
- Placeholders left in the "pending" state due to process crashes should also expire after 24 hours. Frontend clicks using a new key will not be affected.

### Why not use 422 for 409

The draft suggests returning a 422 error when the key and request are the same but the request is not idempotent. The project is standardizing 422 errors to 400/409 ("400 for request errors, 409 for state conflicts" - see [Authentication and Errors](../../../api/00-Conventions/02-Authentication%20and%20Errors.md#400-和-409-的分工)). A conflict, such as "this key has already been used by another request," is a server-side state conflict with the current request and should return a 409 error, using the `reason` field to distinguish it. The draft recommends returning a 409 error for requests that are already in flight.

## Relationship between the two solutions

The `Idempotency-Key` protects against duplicate clicks (replays the first request, no error). The resume duplicate detection protects against clicking resume multiple times when one is already running (409, includes the ID of the running task).
Clicking resume with the same key will result in the replay of the first request (a 200 response), not a 409 error (covered by tests).

## For the frontend

Add without modifying. Resume duplicate detection works automatically (new 409 reason). The frontend needs to generate a UUID for each click and include it in the `Idempotency-Key` header (see [Backend Changes Handover](../../../core/frontend/backend-changes-handoff.md)). Add `derived_job_active` to the `ActionBlockReason` in the `job-actions.v1` contract. CORS: In single-user mode, the request header is echoed, and all response headers are exposed. Nginx and desktop local network forwarding do not block this header, so no changes are needed.
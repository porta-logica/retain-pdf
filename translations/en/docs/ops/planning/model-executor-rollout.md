> English translation of [docs/ops/planning/model-executor-rollout.md](../../../../../docs/ops/planning/model-executor-rollout.md). The Chinese original is authoritative.

# Lightweight Model Executor Migration

Update: 2026-09-05. Status: **Phase 2 has integrated with optional worker links, but it's still disabled by default; the entire migration is not yet complete.**

## Goals and Scope

Reuse existing Rust APIs and SQLite; avoid installing third-party gateways, adding new listening services, or modifying the database.
Python will retain the translation business logic. Rust will ultimately be responsible for model credentials, vendor parameters, request execution, rate limiting, and request logging.
This phase does not involve changes to the Docker, AI question answering service, or Windows deployment processes. Billing model testing will also be deferred.

## Current Implementation

- `backend/api/src/services/model_executor/`: Connection pooling, parameter validation, connection snapshots, concurrency limits for cross-task/configuration version sharing.
- Transmission of chat-completions for Qwen, DeepSeek, and OpenAI-compatible models; the default for known vendors is SSE (Server-Sent Events), while custom configurations default to non-streaming.
- For Qwen3.8-flash, the Qwen policy has "thinking" disabled by default, and the strategy is not guessed based on the hostname. DeepSeek currently only supports "auto"; explicit "on/off" is temporarily rejected, and custom connections do not inject the "thinking" field.
- The HTTP client disables environment proxies, redirects, and automatic retries. Target IPs are parsed and fixed; private/reserved addresses require explicit allowance; URLs containing credentials, query strings, and fragments are rejected.
- Only explicit HTTP 429 errors are retried once, respecting the `Retry-After` header and the remaining total deadline. The default queue/connect/idle/total times are 30/10/60/180 seconds.
- New SQLite v13 migration: Task capability tokens are stored only as hashes. Operations are deduplicated by job/operation, and content conflicts are detected. Operations retain the request hash but do not store prompts, API keys, or the inference content.
- Status: queued, running, succeeded, failed, ambiguous, canceled. The request is sent only after the status is "running". A restart transitions "running" to "ambiguous," and "queued" is canceled; automatic resending is not allowed.
- If a response is paused, the new operation is canceled, but other in-flight operations can complete. A proactively canceled operation is also treated as "ambiguous," and it's impossible to prove that the upstream has not been charged.
- A unit can have at most one primary and one repair instance. The repair must be submitted only after the primary has successfully returned content. Network failures cannot be bypassed using the repair mechanism to avoid budget constraints.
- SSE content and usage are aggregated, and `reasoning_content` is not stored. Empty content, truncation, abnormal termination, and missing "DONE" indicators are not considered successful. `connect` timing and the first token timing for non-streaming are set to `null` when they cannot be observed.
- The `rust_executor.py` script has been integrated into the production Python request entry point. The new mode only accepts the local API address, task capabilities, a stable operation ID, and messages, without model keys, vendor URLs, or direct fallback mechanisms.
- The task submission contract includes the complete `execution_connection`. The launcher validates the snapshot, and the worker automatically acquires short-term capabilities. Upon exit, the worker revokes the capabilities and isolates unfinished requests. The OCR credential channel remains unchanged.
- The new Python mode disables network tail retries. Error locking prevents old fallbacks from masquerading as successful responses. Batch processing is completed before saving other successful results. Content repair is attempted a maximum of one time after validation failure, and network failures do not trigger content repair.
- The Rust request status has been integrated with the task details and diagnostic recovery views. Database statistics do not expose content or credentials. Missing old Python logs are no longer considered evidence that the new mode can be safely retried.
- The old `rerun/resume`, translation, and entire OCR retry entry points are temporarily disabled in the new mode, and repeating a charge is not bypassed, even if explicitly accepted. Only re-rendering is allowed. Recovery will be re-enabled after cross-task success confirmation and risk auditing. Currently, `supported_retry_policies` only provides "block."
- If a capability expires or is suspended during queuing, the operation falls into the "cancelled/dispatch_fenced" state and no longer remains in the "queued" state indefinitely. Token rotation does not unlock the suspension.
- The Rust mode uses a single, bounded shared thread pool and dispatches based on the starting page and reading order. Threads are no longer fixedly allocated for batch/single processing. Ordinary transmissions are split into page boundaries, and semantic cross-page units remain complete. Page-by-page completion barriers are not set, so the order of concurrent completion may still vary. The old transport's pooling strategy remains compatible. Diagnostics use `scheduler=shared_page_order` and `shared_workers`. The old exclusive pool count is zero. The cache identity includes the scheduling version.

## Internal Interface (Disabled by Default)

The executor is initialized only if the API startup configuration explicitly sets `RETAIN_MODEL_EXECUTOR_ENABLED=1`.
Enabling it does not switch existing tasks. Experimental tasks must also submit a complete `translation.execution_connection`, the API must have `RETAIN_MODEL_WORKER_ENABLED=1` set, and the actual worker must be started by an API/jobsd with `RETAIN_MODEL_EXECUTOR_URL=http://127.0.0.1:<API port>`. If any of these conditions are not met, the execution will be rejected, and there will be no fallback to direct connection. Old tasks without a snapshot will use the old path.
Only one API executor owner is allowed per data directory. jobsd does not instantiate the executor.

- `POST /api/v1/internal/model/jobs/:job_id/capability`: Requires an API key, and the target job must exist and be active. The request connection must be identical to the complete snapshot submitted at the time of submission; only token rotation is allowed, not changes to the snapshot. The capability validity period is one hour. The worker automatically issues capabilities with a task timeout limit of 1-24 hours; automatic renewal is not yet implemented.
- `POST /api/v1/internal/model/jobs/:job_id/requests`: Accepts only the capability associated with that task. After submission, a persistent operation is returned, but the upstream completion is not waited for. Vendor URLs, models, or API keys cannot be passed.
- `GET /api/v1/internal/model/jobs/:job_id/requests/:operation_id`: Reads the status/result using the same task capability.
- `POST /api/v1/internal/model/jobs/:job_id/requests/:operation_id/cancel`: Idempotent cancellation.

The operation ID is stably provided by the caller. The same ID and content can be safely read or submitted again without generating a new request.
New repair operations use a new ID, but the unit ID remains the same. Do not guess the unit identity from unstable request log tags.

## Prerequisites for Production Switchover

- [x] The connection configuration is included in the task submission contract, and the complete profile is frozen at the time of submission.
- [x] jobsd/the in-process launcher automatically issues task capabilities; the worker no longer receives the translation API key (the OCR credential channel remains unchanged); capabilities are revoked upon exit. Automatic renewal will be implemented later.
- [ ] All model call points in Python must pass the stable unit/operation identity, including domain, cross-page processing, batch/single, protocol repair. It should not be just wrapping the old HTTP functions.
- [x] The new mode bypasses Python network retries and disables network tail compensation. Executor errors propagate to the scheduling layer. Old fallbacks cannot be considered successful simply because they preserved the original content.
- [ ] The executor's paused state must be connected to existing durable attempt/stage/checkpoint mechanisms: stop new units, save completed results, drain in-flight operations; task cancellation synchronously closes the executor operation.
- [ ] Manual API/UI recovery: clearly display repeated charge warnings, record risk confirmations, new attempt/op identities, reuse successful units; there is currently no interface to unlock the paused state, and you cannot manually unlock it in SQLite.
- [ ] Complete the configuration interface for adding, editing, copying, deleting, and setting the default for multiple connections; local browser storage, existing desktop persistence/vault, lossless migration of old configurations, and repopulation when reopened.
- [ ] Connect the explicit connection test (which may incur charges); refine the vendor error classification, as the current HTTP 400 returns a generic `provider_rejected_request` and does not yet precisely distinguish between insufficient funds and parameter errors.
- [ ] End-to-end tests for client/capability expiration recovery, real job cancellation, API restart, and Windows local startup/persistence validation.
- [ ] Finally, run a small number of real Qwen requests and test1.pdf. Mock responses or two "thinking" mode probes cannot be considered a performance conclusion for the entire PDF.

Remaining boundaries: The explicit scope of domain, classification, continuation, batch/single, and agent has been covered, but a unified audit is still needed for the global unit budget for cross-stage repairs and group splits. Submitting different content with the same scope will result in a conflict and be stopped, and a new request will not be automatically generated. Currently, errors will cause the task to fail and leave the executor in a paused state; it is not yet a user-operated durable pause/resume. Do not enable by default before the complete race condition verification of capability expiration, cancellation, and restart.

## Non-Billing Validation

Security hardening verification: 361 API items and 98 retain-data items passed; 8 contracts and the build passed. New coverage includes risk confirmation that cannot bypass the old retry blocking, recovery statistics do not leak content, successful confirmation is preserved, token rotation does not unlock the state, and the final state of queuing expiration. No real vendor requests were executed in this phase.

This phase: 621 items in the Rust core/data/jobs/API passed, including real Python processes to local Rust APIs to mock upstream. The contracts passed 8 tests and built successfully. 733 Python translation and speed regression tests passed, with 1 existing failure: the extremely short mock translation in `test_sentence_fallback_chunks_long_group_when_no_sentence_split_exists` triggered a truncation check. The check was not relaxed to make the test pass, and no real Qwen/PDF performance tests were executed.

Repository root:

```bash
PYTHONPATH=backend/pipeline .venv/bin/python -m pytest \
  backend/pipeline/devtools/tests/translation/test_rust_executor_client.py \
  backend/pipeline/devtools/tests/translation/test_executor_context.py \
  tests/performance/pipeline/tests/test_run.py -q
```

In `backend/api`:

```bash
cargo test -p retain-data --lib --offline
cargo test -p rust_api --lib services::model_executor --offline
PATH="$(pwd)/../.venv/bin:$PATH" cargo test -p rust_api --lib --offline
```

The last complete API test requires the installed `retainpdf-pipeline` command in the PATH, otherwise the three document-operation use cases will report an "executor profile unavailable"; this is unrelated to the model vendor connection.
> English translation of [docs/api/06-阶段操作/03-续跑取消与OCR歧义.md](../../../../../docs/api/06-阶段操作/03-续跑取消与OCR歧义.md). The Chinese original is authoritative.

# Resuming, Canceling, and Handling OCR Ambiguity

Contracts: [`job-actions.v1`](../../../contracts/job-actions.v1.schema.json) (Resume plan `JobResumePlanView`, resume request `ResumeJobInput`,
cancel and resume return `JobSubmissionView`, OCR ambiguity resolution `OcrAmbiguityResolutionRequest` / `OcrAmbiguityResolutionView`);
`reports/failure`'s `ocr_ambiguity` is located in [`job-reports.v1`](../../../contracts/job-reports.v1.schema.json).
For 409 errors, refer to [Error Conventions](../00-conventions/02-authentication-and-errors.md#reasons-for-job-operation-409-errors) for the possible values of `error.details.reason`.

```http
GET  /api/v1/jobs/{job_id}/actions/resume
POST /api/v1/jobs/{job_id}/actions/resume
POST /api/v1/jobs/{job_id}/actions/cancel
POST /api/v1/jobs/{job_id}/actions/resolve-ocr-ambiguity
```

The old endpoints `/resume-plan`, `/resume`, `/rerun`, `/cancel`, and `/ocr/resolve-ambiguity` were removed on 2026-10-18. See
[Job Interface Classification](../01-jobs/04-job-interface-classification.md) for a mapping. The old name `actions/rerun` for `actions/resume` was also removed on 2026-11-25 (404).

## Resuming

### Resume Plan

`GET /api/v1/jobs/{job_id}/actions/resume` is read-only and informs the frontend about "where to resume from, which artifacts to reuse, and which stages to rerun":

```json
{
  "can_resume": true,
  "job_id": "20260519010101-abcd12",
  "from_stage": "render",
  "resume_workflow": "render",
  "reuses_artifacts": ["source_pdf", "translations_dir", "normalized_document_json"],
  "reruns_stages": ["rendering"],
  "reason": null,
  "reason_code": null
}
```

- If resuming is not possible, `can_resume=false`.  `reason` is a human-readable explanation, and `reason_code` is a machine-readable version (null if resuming is possible):
  `job_active`, `model_executor_unsupported`, `ambiguous_translation_request`, `request_journal_corrupt`, `artifacts_missing`.

### Executing a Resume

`POST /api/v1/jobs/{job_id}/actions/resume` executes the plan chosen by the backend and returns a `JobSubmissionView` (similar to the return value when creating a job: `job_id`, `status`,
`workflow`, `ocr_reused`, `source_artifact_job_id`, `stages`, `links`, `actions`). The old name `actions/rerun` was removed on 2026-11-25; the `actions.resume` link in the job view reads from this endpoint (the old `actions.rerun` field was also removed on the same day).

The request body can be empty (equivalent to `{}`). The only thing you can include is a model key override:

```json
{
  "overrides": {
    "translation": {
      "credential_ref": "cred_0123456789abcdef",
      "reviewer_credential_ref": ""
    }
  }
}
```

- Only the `translation` section is supported in `overrides`, and it only accepts `api_key`, `credential_ref`, `reviewer_api_key`, and `reviewer_credential_ref`. Other sections and fields will result in a 400 error.
- Both `api_key` and `credential_ref` cannot be empty, and the same applies to `reviewer_api_key` and `reviewer_credential_ref` (400). Plaintext keys are imported into the credential store according to the rules for creating a job.
- When resuming, the new credentials replace the old credentials of the original job.

The backend determines:

- If existing translation artifacts (`translations_dir` + `source_pdf`) exist: Rerender **in place** using the same `job_id`, replacing the rendering artifacts. See
  [In-Place Rerunning](02-retry-stage.md#in-place-rerunning-how-to-handle-old-pdfs) for details on handling the old PDF.
- If only reusable OCR artifacts (`normalized_document_json` + `source_pdf`) exist: A new `book` task is created to resume the process. If the original task has translation checkpoints and fails/is canceled, a copy of those checkpoints is included in the new task, and reuse is only possible if the translation input fingerprints match.

Rejections (all 409):

- `job_active`: Task is queued or running.
- `artifacts_missing`: No usable artifacts are available (not 400).
- `ambiguous_ocr_dispatch` / `ambiguous_translation_request`: The result of the OCR dispatch or translation request is uncertain (request journal corruption is `request_journal_corrupt`). Universal resume attempts are blocked in these cases. Use the [OCR Ambiguity Resolution](#ocr-handling-uncertain-request-results) endpoint or the
  [retry-stage](02-retry-stage.md) endpoint to explicitly accept the risk of duplicates.
- `model_executor_unsupported`: The task is bound to a Rust model executor.
- `stale_resolution`: The task was already rerendered.
- `glossary_missing` / `glossary_disabled`: When creating a new task, the original task's glossary is missing or disabled.
- `derived_job_active`: When creating a new task, the original task has already been resumed or retried, resulting in a new task that is either queued or running (2026-11-24). The `error.details.active_job_id` field contains the ID of that task, which should be waited for or canceled before proceeding. The system checks the database again within the same transaction to ensure that only one task is created from multiple requests.

The resume endpoint also accepts the `Idempotency-Key` request header: Duplicate requests with the same key will return the result of the first request. Use `Idempotent-Replayed: true` as described in [Preventing Duplicate Submissions](../00-conventions/06-preventing-duplicate-submissions.md).

Use the [retry-stage](02-retry-stage.md) endpoint to select a stage, modify parameters, or accept the risk of duplicate translation requests.

## Canceling

`POST /api/v1/jobs/{job_id}/actions/cancel` takes no request body and returns a `JobSubmissionView`.

- Only queued or running tasks can be canceled; other states result in a 409 error with `error.details.reason = "job_not_active"`.
- Canceling always terminates the worker process. There is no option to "let this stage complete before stopping" (tasks that only perform OCR no longer have this exemption).
- Tasks that only perform OCR ( `workflow=ocr`) are directly set to `canceled` by the cancellation endpoint only when they are in the `queued` state. If the task has already started, the process is terminated, and the runner marks the task as finished after detecting the termination, so polling immediately after canceling might still return a `running` status.
- The `status` in the response is the status in the database after cancellation, not a fixed `canceled` value (starting 2026-10-19): It is generally `canceled`, but for OCR tasks that have started, it might be `running`. If the task completes before the cancellation is processed, it will have its original final status (e.g., `succeeded`).

```json
{
  "job_id": "20260327190500-ef3456",
  "status": "canceled",
  "workflow": "book",
  "ocr_reused": false,
  "source_artifact_job_id": null,
  "stages": {},
  "links": {},
  "actions": {}
}
```

(The `stages`, `links`, and `actions` fields are the same as in the job details and are omitted here.)

## Handling Uncertain OCR Request Results

When the result of a request submitted to an OCR service provider is unclear (e.g., whether the provider accepted the request, a retry might submit it again, leading to duplicate charges), this is recorded as "uncertain":

- The intent was recorded, but the call failed in a way that makes the outcome unclear: timeouts, connection resets, 5xx errors, inability to read the response, or the upload was canceled mid-way.
- During a runtime restart, the intent has not yet received a response.

If it can be proven that the request was not sent or was rejected by the service provider (e.g., connection problems, request failure, 4xx errors, authentication/quota issues), the intent is discarded, and regular retries are still allowed. Tasks that were canceled during the upload process are also marked as uncertain and should be retried using `retry-stage` with `ambiguous_request_policy=accept_duplicate_risk`.

The `{job_id}` in the endpoint refers to the job ID visible to the user. OCR for books and translation tasks is performed in child tasks `{job_id}-ocr`, which the backend finds (first looking for `{job_id}-ocr` and then `{job_id}`). OCR failures for book tasks are reported and handled on the book task.

### Reading `ocr_ambiguity` in `reports/failure`

When a task fails or is canceled, and the last OCR submission is still in an uncertain state, the `ocr_ambiguity` field is returned in [`GET /jobs/{job_id}/reports/failure`](../08-debugging-and-diagnostics/01-failure-structure.md#job-diagnostics), otherwise it is `null`:

```json
{
  "ocr_ambiguity": {
    "status": "ambiguous",
    "provider": "mineru",
    "operation": "apply_upload_url",
    "resolution_revision": 3,
    "allowed_resolutions": ["bind_existing_receipt", "accept_duplicate_risk"],
    "receipt_fields": [
      {"name": "batch_id", "label": "…", "required": true, "secret": false},
      {"name": "upload_url", "label": "…", "required": true, "secret": true},
      {"name": "trace_id", "label": "…", "required": false, "secret": false}
    ]
  }
}
```

Available receipts to bind:

| Provider / Operation | Required | Optional |
|---|---|---|
| Paddle `submit_local_file` / `submit_remote_url` | `task_id` | `trace_id` |
| MinerU `create_extract_task` | `task_id` | `trace_id` |
| MinerU `apply_upload_url` | `batch_id`, `upload_url` (secret) | `trace_id` |

### Resolving `POST …/actions/resolve-ocr-ambiguity`

```json
{
  "resolution": "bind_existing_receipt",
  "resolution_revision": 3,
  "batch_id": "provider-batch-id",
  "upload_url": "<secret-upload-target>",
  "trace_id": "optional-provider-trace"
}
```

- `resolution`:
  - `bind_existing_receipt`: Only accepts receipt fields declared in the diagnosis. After binding, the process continues by polling the service provider and will not submit again.
  - `accept_duplicate_risk`: Does not accept receipt fields, creates a new OCR retry, and explicitly accepts the risk of duplicate submissions.
- `resolution_revision` must match the value provided in the diagnosis. Unknown fields result in a 400 error. Fields that do not match the provider/operation will also result in a 400 error.
- 409 errors: `job_active` (queued, running), `no_ocr_dispatch` (the task is neither failed nor canceled, or there is no uncertain dispatch), `stale_resolution` (revision mismatch or already processed by another request), `ocr_dispatch_unsupported` (the provider/operation does not support binding receipts),
  `glossary_missing` / `glossary_disabled` (a new task that binds receipts must re-parse the glossary according to the current glossary, which is missing or disabled).
- The response only includes `resolution`, `provider`, `operation`, and the new retry `submission` (same as the return value from `retry-stage`) and **does not expose the receipt values**.
The diagnosis and processing results will not return `upload_url`, request hashes, existing receipt JSON, provider credentials, or the original request. Audit events only record which fields were bound, not their values.

## Automatic Resuming After Restart

Tasks that are interrupted during runtime and paused will automatically resume. However, they will not resume in two cases: if the translation request log contains an uncertain request (recorded as `translation_request_ambiguous`), or if the task has not made progress after three consecutive automatic resume attempts (recorded as `auto_resume_limit_exceeded`). The failure fields and handling methods for both cases can be found in
[Failure Structure](../08-debugging-and-diagnostics/01-failure-structure.md#automatic-resuming-after-restart-and-translation_request_ambiguous).
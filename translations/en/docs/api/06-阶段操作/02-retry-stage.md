> English translation of [docs/api/06-阶段操作/02-retry-stage.md](../../../../../docs/api/06-阶段操作/02-retry-stage.md). The Chinese original is authoritative.

# retry-stage

> The endpoint address has been reorganized into 8 categories (new address: `/jobs/{job_id}/actions/retry-stage`). The corresponding old addresses will be removed on 2026-10-18 (returning 404). See the old-to-new mapping in [Task Interface Classification](../01-Tasks/04-Task-Interface-Classification.md).

Contract: [`job-actions.v1`](../../../contracts/job-actions.v1.schema.json) (Request body: `RetryStageRequest`, Response: `RetryStageSubmissionView`, Frontend types imported from `@retainpdf/contracts/job-actions`).

## Endpoint

```http
POST /api/v1/jobs/{job_id}/actions/retry-stage
```

This endpoint allows users to trigger the subsequent workflow from a specific stage.

## Request Example

```json
{
  "stage": "translation",
  "mode": "from_stage",
  "create_new_job": true,
  "ambiguous_request_policy": "block",
  "overrides": {
    "translation": {
      "model": "deepseek-flash",
      "glossary_id": "glossary-xxx",
      "workers": 100
    },
    "render": {
      "compile_workers": 8
    }
  }
}
```

## Request Fields

- `stage`: `ocr`, `translation`, `render`, `refine`.
- `mode`: Optional. Currently only supports `from_stage`.
- `create_new_job`: Optional. If omitted, `refine` defaults to `false` (runs in place only), while all others default to `true`. `ocr` and `translation` cannot be `false`, and `refine` cannot be `true` (both return 400).
- `ambiguous_request_policy`: `block` (default) or `accept_duplicate_risk`. When the translation request log contains requests with uncertain results, the translation retry must explicitly include `accept_duplicate_risk` to be allowed; otherwise, it returns 409 `ambiguous_translation_request`. The same applies to OCR retries for uncertain OCR dispatch results (`ambiguous_ocr_dispatch`). You can also first use [OCR Ambiguity Handling](03-Resume-and-OCR-Ambiguity.md#ocr-uncertain-request-results).
- `refine`: Can only be used with `stage=refine`, see the "Stage Semantics" section below.
- `overrides`: Optional. Allows modification of specific fields for each stage, which are then merged into the original job's settings. Stage names can only be `ocr`, `translation`, `render`, or `runtime` (otherwise returns 400). The fields for each stage are the same as those defined when creating the job (unknown fields return 400, invalid enum values for `render.engine` return 400). The `runtime.job_id` will be cleared.
  - `overrides.ocr.credential_ref` can replace the original inline OCR token. The inline token can also temporarily replace the original credential reference. The backend removes the replaced token and does not store both.
  - Only server-defined options (`command`, `raw_provider`, options with `env` in the configuration) are allowed in `overrides.ocr.options` (returns 400 if other options are used, similar to job creation).
  - `overrides.translation.glossary_id` can be used to specify a glossary or a placeholder string (returns 409 `glossary_missing` / `glossary_disabled` if the source glossary is deleted or disabled in the original task).

## Stage Semantics

- `ocr`: Reuses the original upload or `source_url`, re-runs OCR -> translation -> render, creating a new `book` job.
- `translation`: Reuses the source PDF + OCR result, re-runs translation -> render, creating a new `book` job.
  In the case of a failed book translation using GLM-OCR (where OCR was performed inline), the OCR output was not merged back into the parent task before 2026-11-03, and the log did not contain the source PDF and normalized documents. This situation is reported as `artifacts_missing`. Now, `GET .../actions` retrieves the missing artifacts from the successful OCR sub-task (`{job_id}-ocr`) before making the determination. When resubmitting, the artifacts are added and written back to the parent task (only already failed or canceled tasks are written back).
- `render`: Reuses the source PDF + OCR result + translation result, and only re-runs the render process (without refinement, even if `translation.refine` was enabled when the job was created). By default, a new `render` job is created; if `create_new_job=false`, the rendering is performed in place (the job number remains the same, see "In-Place Re-run" below).
- `refine`: Reuses all artifacts and performs an in-place re-run (can only be used with `create_new_job=false`, defaults to `false` if omitted), first refining the already submitted translation and then rendering it again.
  It can include `{"refine": {"mode": "review_only" | "review_and_fix" | "editorial", "start_page": 3, "end_page": 5, "max_items": 0, "max_tokens": 0}}`. Page numbers are 1-based and inclusive; if omitted, they default to the entire book and `review_and_fix`. Returns 400 for unrecognized keys within the `refine` object.
  `max_items` / `max_tokens` specify the upper limit for this refinement session (0 = unlimited); if omitted, it's unlimited (review the entire book). **Does not use** the `refine_max_items` / `refine_max_tokens` values stored in the job. If the refinement was interrupted midway, the `review.next_page` in the report will indicate the first unreviewed page, which can be used as the starting point for the refinement.
  The refinement parameters for this session are temporary and will not be written to the job's `translation.refine`. See the report in [Refinement Report](../08-Debugging-and-Diagnostics/06-Translation-Report.md#refinement-report).
  Refinement runs before the rendering stage (picks up errors, `review_and_fix` then makes targeted corrections), and then rendering is performed once. Accepted changes are added to the translation revision history (`source=refine`), and the original translation can be retrieved. After the process is complete (success, failure, or cancellation), the modified pages are recorded in the side-by-side viewing system. Refinement requires a model, so the task must still have `translation.credential_ref` / `reviewer_credential_ref` (inline keys are not accepted in the `overrides`). If these were cleared during a previous full re-render, they must be provided in `overrides.translation` along with `model`, `base_url`, and `credential_ref` (otherwise, returns 400). Jobs that are queued or running return 409.

## In-Place Re-run: Handling Old PDFs

For `render` with `create_new_job=false`, `refine`, and `resume` when selecting an in-place re-run, the job number remains the same, and the process is re-run on the original job:

- **CAS is used for storage**: Only the final state after the operation and the specific run are stored as `queued` to start the process. If two requests arrive simultaneously, only one will start; the other returns `409`: If the first request is still queued/running, it returns `job_active`; if the first request has already completed, it returns `stale_resolution`. The already running operation is not reverted to `queued`.
- **No changes are made if rejected** (`409`, `503` model executor not running, insufficient quota, storage failure): The previous translation PDF, and the `<id>-ocr` sub-task are preserved as is. The job remains in its original state, and `files/output/translated.pdf` can still be downloaded. Previously, the `rendered/` and `-ocr` sub-tasks were deleted before the validation step, so if rejected, the PDF will return 404.
- **After starting**: The previous PDF is moved to the same directory as `<name>.previous.pdf` (the rendering process needs the original name to be available, so the old file is not truncated), and the book's combined view continues to use it. Other files in `rendered/` are not deleted, and the rendering overwrites them. The `-ocr` sub-task, which was left over from the previous run, is deleted after the in-place re-run starts.
- **If not completed** (`failed` / `canceled`): `artifacts.output_pdf` points to the previous PDF, and `translated.pdf`, page previews, and Word exports continue to use it. A new PDF is created only when the process is successful. Only during the queued and running phases is `translated.pdf` unavailable (`404 ... not ready`).

## Request Rules

- You can include an `Idempotency-Key` header in the request: A network retry of the same click will reuse the same key, creating only one task, and the second will replay the result of the first (response header: `Idempotent-Replayed: true`), see [Duplicate Submission Prevention](../00-Conventions/06-Duplicate-Submission-Prevention.md).

- If the request body contains unrecognized fields, a `400` error is returned (e.g., misspelling `create_new_job` as `createNewJob`). Allowed fields: `stage`, `mode`, `create_new_job`, `overrides`, `ambiguous_request_policy`, `refine`.
- A `400` error is returned if the request itself is incorrect: `mode` is not `from_stage`, `refine` object is used in a non-`refine` stage, `create_new_job=false` is used with `ocr` / `translation`, `create_new_job=true` is used with `refine`, or `overrides` is invalid. These errors are independent of the current state of the task.
- If the request is valid but the task or artifacts are currently unavailable, a `409` error is returned. The `error.details.reason` field explains the reason: `job_active` (the task is running, or another in-place re-run is starting), `stale_resolution` (in-place re-run: the task has been read and then run again, retry after refreshing), `artifacts_missing` (required artifacts or sources are missing), `translations_not_owned` (refinement task is rendering a translation from another task), `ambiguous_translation_request` (translation request has uncertain results, must include `ambiguous_request_policy=accept_duplicate_risk`), `ambiguous_ocr_dispatch` (OCR dispatch results are uncertain, OCR retry requires `accept_duplicate_risk` or first use `resolve-ocr-ambiguity`), `glossary_missing` / `glossary_disabled` (the glossary of the original task has been deleted/disabled when creating a new task), `request_journal_corrupt` (translation request log is corrupted), `model_executor_unsupported` (using a bound Rust model executor), `derived_job_active` (when creating a new task: this task has already triggered a new task that is queued or running; wait for it to complete or cancel it first; starting 2026-11-24).
  A complete table of error codes is available in [Error Conventions](../00-Conventions/02-Authentication-and-Errors.md#task-operation-409-reasons). Previously, these situations would return 400 (task is running or artifact is missing); now, they consistently return 409.

## Response Example

```json
{
  "job_id": "20260519010202-ef3456",
  "source_job_id": "20260519010101-abcd12",
  "status": "queued",
  "workflow": "book",
  "rerun_from_stage": "translation",
  "reused_artifacts": ["source_pdf", "ocr_result"],
  "rerun_stages": ["translation", "render"],
  "ambiguous_request_policy": "block",
  "links": {},
  "actions": {}
}
```

The `links` and `actions` fields are the same as in the job details (omitted in the example). When performing an in-place re-run (`render` with `create_new_job=false` or `refine`), the `job_id` is the ID of the original task. After receiving the `job_id`, the client can directly enter the normal polling process (`GET /jobs/{job_id}`, `GET /jobs/{job_id}/progress/events`).

## Difference from Resume

- `resume` ( [Resume](03-Resume-and-OCR-Ambiguity.md#resume) ) is more for recovering from failures and the point from which to resume is determined by the backend.
- `retry-stage` is used to explicitly re-run a workflow from a specific stage. It can be used for successful tasks, when you want to select a stage, modify parameters, or explicitly accept the risk of duplicated translation requests.
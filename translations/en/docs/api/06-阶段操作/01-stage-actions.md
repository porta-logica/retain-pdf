> English translation of [docs/api/06-阶段操作/01-stage-actions.md](../../../../../docs/api/06-阶段操作/01-stage-actions.md). The Chinese original is authoritative.

# Stage Actions List

> The endpoint has been reorganized into 8 categories (new endpoint: `/jobs/{job_id}/actions`). The old endpoints have been removed on 2026-10-18 (returning 404). See the mapping between old and new endpoints in the [Task Interface Classification](../01-Tasks/04-Task-Interface-Classification.md) document.

Contract: [`job-actions.v1`](../../../contracts/job-actions.v1.schema.json) (The frontend type is imported from `@retainpdf/contracts/job-actions` and returns a `StageActionsView`; this contract also includes resuming a job, retrying, canceling, and handling OCR ambiguities). The `error.details.reason` values for 409 errors are defined in the `ActionBlockReason` section of the contract.

When resuming a job with `POST /jobs/{job_id}/actions/resume`, if a new job has already been resumed/retried, the API returns `409 derived_job_active`. The `error.details.active_job_id` field indicates the ID of that running job. You must either wait for it to complete or cancel it (starting on 2026-11-24). Resuming, retrying, and handling OCR ambiguities all accept the `Idempotency-Key` request header. See [Preventing Duplicate Submissions](../00-Conventions/06-Preventing-Duplicate-Submissions.md) for more information.

## Endpoint

```http
GET /api/v1/jobs/{job_id}/actions
```

This endpoint is used to query whether each stage can be retried and which artifacts will be reused and rerun during the retry process.

## Response Example

```json
{
  "job_id": "20260519010101-abcd12",
  "stages": [
    {
      "stage": "translation",
      "label": "Retry Translation",
      "can_retry": true,
      "reason": "",
      "disabled_reason": "",
      "disabled_code": null,
      "will_reuse": ["source_pdf", "ocr_result"],
      "will_rerun": ["translation", "render"],
      "danger": false,
      "action": {
        "method": "POST",
        "url": "http://127.0.0.1:41000/api/v1/jobs/20260519010101-abcd12/actions/retry-stage",
        "body": {"stage": "translation", "ambiguous_request_policy": "block"}
      }
    },
    {
      "stage": "refine",
      "label": "Refine Translation",
      "can_retry": true,
      "reason": "",
      "disabled_reason": "",
      "disabled_code": null,
      "will_reuse": ["source_pdf", "ocr_result", "translation_result"],
      "will_rerun": ["refine", "render"],
      "danger": false,
      "action": {
        "method": "POST",
        "url": "http://127.0.0.1:41000/api/v1/jobs/20260519010101-abcd12/actions/retry-stage",
        "body": {"stage": "refine", "create_new_job": false, "ambiguous_request_policy": "block", "refine": {"mode": "review_and_fix"}}
      },
      "last_refine": {
        "status": "stopped",
        "generated_at": "2026-11-20T08:00:00Z",
        "finding_count": 12,
        "applied": 9,
        "reviewed_item_count": 180,
        "candidate_item_count": 400,
        "unreviewed_item_count": 220,
        "next_page": 31,
        "stopped_reason": "max_items",
        "mode": "review_and_fix",
        "escalated_count": 0,
        "escalated": []
      }
    }
  ]
}
```

The `stages` array includes the following: `ocr` ("Retry OCR"), `translation` ("Retry Translation"), `render` ("Rerun Rendering"), and `refine` ("Refine Translation").

- `action`: When available, this field provides the request that can be sent (the `url` is an absolute address, and the `body` can be directly POSTed to the [retry-stage](02-retry-stage.md) endpoint). If `can_retry` is `false`, this field is `null`.
  For refinement, the `body` contains the entire book and uses the `review_and_fix` mode. For all other stages, it only includes the `stage` and `ambiguous_request_policy: "block"`.
- `reason`: This field is deprecated and has the same value as `disabled_reason`.
- `last_refine`: This field is only present for the `refine` stage and only when refinement has been performed. It provides a summary of the last refinement process, including: `status` (`completed`, `stopped`, or `failed`), `generated_at`, `finding_count`, `applied`, `reviewed_item_count` / `candidate_item_count` (number of items reviewed / total number of items), `unreviewed_item_count`, and `next_page` (number of unreviewed items and the page number of the first unreviewed item, starting at 1; 0 or `null` indicates all items have been reviewed), `stopped_reason` (`max_items`, `max_tokens`, `llm_unavailable`, `llm_error`, or `error` - `null` if the process was not stopped), `mode` (`review_only`, `review_and_fix`, or `editorial` - an empty string in older reports), `escalated_count`, and `escalated` (items flagged for editor review, up to 50 items, each with `item_id`, `page_number`, and `reason`). If the refinement process was stopped midway, the `refine.start_page` can be set to the value of `next_page` to continue the refinement process.

## When Can a Stage Be Retried?

- If the task is queued or running: All stages are disabled (`disabled_code=job_active`). You must cancel the task first.
- `ocr`: Requires the original `upload_id` or `source_url` to be available. If only the `source_pdf` artifact exists, the OCR stage may be disabled.
- `translation`: Requires `source_pdf` and `normalized_document_json`.
- `render`: Requires `source_pdf` and `translations_dir`.
- `refine`: Requires `source_pdf` and the submitted `translations_dir`, and the translation directory must be the task's own `<job_root>/translated` (refinement results must be written back to this directory; if a new job is derived using `create_new_job=true`, the rendering task of the new job must refine the source task, otherwise, a `translations_not_owned` error will occur). Tasks bound to a Rust model executor (`execution_connection`) cannot be refined (`model_executor_unsupported`). The progress of refinement is displayed as `stage=rendering`, `substage=refining` (`display_stage=render`), measured in steps.

## Reasons for Not Being Able to Retry

The `disabled_reason` field provides a human-readable explanation, while the `disabled_code` field provides a machine-readable version (which is `null` if `disabled_reason` is empty). The values are consistent with the `error.details.reason` values returned when a retry is rejected in the `retry-stage` endpoint (see [Error Conventions](../00-Conventions/02-Authentication-and-Errors.md#409-reasons-for-task-operations]): `job_active`, `artifacts_missing`, `translations_not_owned`, `model_executor_unsupported`, `request_journal_corrupt`, and `ambiguous_translation_request`.

An exception: For the translation stage, `can_retry` remains `true` even when the request result is uncertain (it can be retried with `ambiguous_request_policy=accept_duplicate_risk`). In this case, `disabled_code` is `ambiguous_translation_request`, and `danger` is `true`.

## Frontend Rules

- Determine whether the button is enabled based on the `can_retry` value returned by the backend. Distinguish between the reasons (e.g., "task is running" vs. "artifact is missing") by reading the `disabled_code` instead of parsing `disabled_reason`.
- The `action.body` can be directly POSTed to the `retry-stage` endpoint. The `retry-stage` endpoint does not recognize other fields in the request body (returning 400).
- Do not attempt to guess which artifacts can be reused on the frontend.
- `will_reuse` and `will_rerun` are only used for display and confirmation.
- The actual execution is governed by the `action` field and the [retry-stage](02-retry-stage.md) endpoint.
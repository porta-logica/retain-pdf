> English translation of [docs/core/rust_api/02-任务详情与时间线.md](../../../../../docs/core/rust_api/02-任务详情与时间线.md). The Chinese original is authoritative.

# Task Details and Timeline

## 1. Main Endpoint

The main endpoint for task details is:

`GET /api/v1/jobs/{job_id}`

Most of the core information on the details page should be retrieved from this endpoint:

- Current status
- Current stage
- Current stage description
- Runtime timeline
- Failure reasons
- Download button status
- OCR subtask summary
- Summary of the execution protocol for the current task
- Normalization summary and glossary summary

## 2. Key Fields of Interest for the Frontend

The most important fields are located within the `data` section:

- `request_payload`
- `status`
- `stage`
- `stage_detail`
- `runtime`
- `failure`
- `actions`
- `artifacts`
- `timestamps`
- `log_tail`
- `normalization_summary`
- `glossary_summary`
- `invocation`

Specifically:

- `request_payload` contains a snapshot of the request parameters that the backend actually saved for the task.
- When debugging, if you need to verify whether a particular parameter was actually sent to the backend, check this field first.
- For example, to read the OCR page range, use: `data.request_payload.ocr.page_ranges`.
- To read the formula translation mode, use: `data.request_payload.translation.math_mode`.
- `invocation` is used to determine "whether this task was executed using the old path or the current stage spec path."
- `normalization_summary` is used to answer questions like "Is the normalization result based on the current `schema_version=1.1`? Has default value handling been applied?"
- `glossary_summary` is used to answer questions like "Is the glossary enabled? What is the hit/miss ratio?"

## 3. How to Interpret the Execution Protocol for New Tasks

For new tasks, you should see:

```json
{
  "invocation": {
    "stage": "provider",
    "input_protocol": "stage_spec",
    "stage_spec_schema_version": "provider.stage.v1"
  }
}
```

When debugging, the following principles apply:

- `input_protocol=stage_spec` indicates that the task is running using the current spec-only worker.
- `stage_spec_schema_version` specifies the version of the stage spec.
- If this information is not available, it may not necessarily indicate a problem with the API, but it could be that the historical task did not have this summary information saved.

## 4. The True Source of the Timeline

The "Overview -> Process Timeline" must be based on `runtime.stage_history`.

Do not attempt to reconstruct the main timeline from `progress/events`. The reason is straightforward:

- `runtime.stage_history` is already a pre-processed sequence of stages by the backend.
- Each stage has its start and end times.
- Each stage can directly include terminal status information.
- The frontend does not need to perform any merging, de-duplication, or inference.

## 5. Key Fields within `runtime`

The following are the key fields:

- `current_stage`
- `stage_started_at`
- `last_stage_transition_at`
- `total_elapsed_ms`
- `active_stage_elapsed_ms`
- `retry_count`
- `last_retry_at`
- `terminal_reason`
- `final_failure_category`
- `final_failure_summary`
- `stage_history`

## 6. Fixed Structure of `stage_history`

Each item is a stage time segment:

```json
{
  "stage": "translating",
  "detail": "Translating, batch 12/22",
  "enter_at": "2026-04-04T15:31:02Z",
  "exit_at": null,
  "duration_ms": null,
  "terminal_status": null
}
```

Field meanings:

- `stage`: Stage name
- `detail`: Main description when entering this stage
- `enter_at`: Time when entering this stage
- `exit_at`: Time when exiting this stage; typically null for the currently active stage
- `duration_ms`: Stable only when the stage is completed; typically null for the currently active stage
- `terminal_status`: If this stage is the last stage before completion, it can be marked as `succeeded / failed / canceled`

## 7. Reading a Task That Is Currently Running

If the task is still running:

- The current active stage will also appear in `stage_history`.
- This item typically has `exit_at = null`.
- This item typically has `duration_ms = null`.
- The real-time duration of the current stage should be read from `runtime.active_stage_elapsed_ms`.

In other words, the frontend should not calculate the displayed value by simply subtracting "current time - enter_at," unless it is only for local frame interpolation. The true source for the duration should still be `active_stage_elapsed_ms`.

## 8. Reading a Task That Has Completed

If the task has completed:

- `status` will be `succeeded / failed / canceled`.
- `runtime.terminal_reason` will explain the reason for the terminal state.
- `runtime.total_elapsed_ms` is the total duration of the entire process.
- The last item in `runtime.stage_history` will typically have the `terminal_status`.

## 9. Understanding `normalization_summary`

The `normalization_summary` in the task details is a lightweight summary, not a complete report.

Key fields:

- `provider`
- `detected_provider`
- `schema`
- `schema_version`
- `document_defaults`
- `page_defaults`
- `block_defaults`
- `page_count`
- `block_count`

Recommended frontend usage:

- Only display this summary on the page.
- If you need to investigate adapter/defaults/validation details, download `artifacts.normalization_report`.

Note:

- The main chain only supports `schema_version=1.1`.
- The `*_defaults` here refers to the number of default value adjustments, and it is no longer called `compat_*`.

## 10. Why Historical Tasks May Not Have a Timeline

This is a common source of misinterpretation.

Older historical tasks may show:

```json
{
  "runtime": null
}
```

This does not mean:

- The frontend is reading the data incorrectly.
- The backend is currently down.
- The task write failed.

It only means:

- When this task was created and executed, the backend had not yet persisted the runtime timeline to the database.

Therefore, the frontend should treat these tasks as having "missing historical data."

## 11. "Missing Fields in Historical Tasks" vs. "Old Tasks Being Rejected"

These are two different concepts that are often confused during debugging:

- `runtime = null`: This indicates missing historical data. The task itself may still be viewable, and its event stream may be accessible.
- The details/download API directly indicates that the old task is not supported: This means that the task is still in the old directory structure or old artifact storage format. The backend will not perform compatibility migrations for these tasks; they can only be re-run.

## 12. Scope of Guarantee

The scope of the guarantee for this document is:

- The task was created by a new backend.
- The task was executed end-to-end by the same new backend.

Only within this scope is `runtime.stage_history` guaranteed to be a complete and accurate representation of the entire process, and not just the last stage.

## 13. Recommended Reading Order for Frontend Use

1. Read `status` first.
2. Then read `runtime.current_stage`.
3. Read the timeline directly from `runtime.stage_history`.
4. Read the duration of the current stage from `runtime.active_stage_elapsed_ms`.
5. Read the total duration from `runtime.total_elapsed_ms`.
6. For failed tasks, prioritize reading `failure.summary` and `failure.category`.
7. Read the execution protocol from `invocation`.
8. Read the normalization summary from `normalization_summary`.
9. Read the glossary summary from `glossary_summary`.

## 14. Understanding `translation.math_mode`

The translation pipeline currently supports two values:

- `placeholder`: The default value. It continues to use the old formula protection / placeholder / recovery mechanism.
- `direct_typst`: An experimental mode. It does not use formula placeholders and allows the model to directly output the text and math within `$...$` tags.

The frontend only needs to display or pass this value as a string and does not need to infer anything.
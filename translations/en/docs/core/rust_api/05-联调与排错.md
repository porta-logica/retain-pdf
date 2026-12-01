> English translation of [docs/core/rust_api/05-联调与排错.md](../../../../../docs/core/rust_api/05-联调与排错.md). The Chinese original is authoritative.

# Debugging and Troubleshooting

## 1. Common Misinterpretations

### 1.1 Backend vs. Frontend Issues

First, directly check the raw response using `curl` before making assumptions.

Example:

```bash
curl -s http://127.0.0.1:41000/api/v1/jobs/<job_id> \
  -H 'X-API-Key: your-key'
```

And:

```bash
curl -s 'http://127.0.0.1:41000/api/v1/jobs/<job_id>/progress/events?start=tail&limit=50' \
  -H 'X-API-Key: your-key'
```

If the raw response contains data, but the webpage doesn't, investigate the frontend parsing logic.

### 1.2 "Backend Did Not Return runtime.stage_history"

This statement has two distinct meanings:

1.  **The task is an older, historical task:**
    *   `runtime = null`
    *   This indicates that the backend hadn't yet persisted the runtime timeline.

2.  **The task is new, but the backend didn't write the data:**
    *   This is the anomaly that needs to be investigated.

Avoid conflating these two scenarios.

### 1.3 "Details or Download Report 'Old Task Not Supported'"

This is another type of issue, and it should not be confused with `runtime = null`.

If the task still uses:

*   The old directory layout (`originPDF/jsonPDF/transPDF/typstPDF`)
*   The old absolute path artifact storage

Then the backend will directly reject requests for details/downloads and require the task to be re-run.

This is not a temporary glitch or a frontend parsing issue; it's a consequence of the main chain no longer being compatible with the old task layout.

### 1.4 "Event Stream is Empty"

First, check:

1.  If the HTTP status code is `200`.
2.  If `data.items` is not empty.
3.  If the frontend is incorrectly reading the top-level `items`.
4.  If an old `offset` parameter is still being sent; the current protocol only supports `start` or `cursor`.
5.  If a `410 EVENT_CURSOR_EXPIRED` error has been received; in this case, re-fetch the head/tail and do not retry the old cursor.

## 2. Recommended Data Points for the Task Details Page

*   **Current Status:** `data.status`
*   **Current Stage:** `data.stage_snapshot.display_stage`
*   **Stage Description:** `data.stage_snapshot.stage_detail`
*   **Current Stage Progress:** `data.stage_snapshot.progress`
*   **Stage Panel Status:** `data.stages`
*   **Process Timeline:** `data.runtime.stage_history`
*   **Current Stage Duration:** `data.runtime.active_stage_elapsed_ms`
*   **Total Duration:** `data.runtime.total_elapsed_ms`
*   **Failure Summary:** `data.failure.summary`
*   **Failure Category:** `data.failure.category`
*   **Math Mode:** `data.request_payload.translation.math_mode`
*   **Invocation:** `data.invocation`
*   **Normalization Summary:** `data.normalization_summary`
*   **Glossary Summary:** `data.glossary_summary`
*   **Download Button:** `data.actions.*.enabled`

## 3. Recommended Data Points for the Event Stream Tab

*   **Event Array:** `data.items`
*   **Pagination Limit:** `data.limit`
*   **Pagination Offset:** `data.offset`

Focus on displaying the following for each item:

*   `seq`
*   `ts`
*   `level`
*   `stage`
*   `event`
*   `message`

The `payload` should be displayed as an expandable section, not by default.

## 4. Checking Files on Disk

The task's root directory is typically located at:

`DATA_ROOT/jobs/{job_id}/`

Common locations to investigate:

*   `specs/`
*   `logs/events.jsonl`
*   `artifacts/pipeline_summary.json`
*   `ocr/`
*   `translated/`
*   `rendered/`

If the task failed and more detailed diagnostics are needed, check these additional locations:

*   `logs/failure-ai-diagnosis.request.json`
*   `logs/failure-ai-diagnosis.response.json`

Note:

*   These files only appear when the main failure category is still `unknown` and the backend successfully triggers AI-powered diagnostics.
*   The absence of these files does not necessarily mean that the failure categorization is broken; many tasks can be classified directly through rules.
*   The `specs/` directory contains the stage spec, which is the actual input protocol executed by the worker. If this file is missing, but you believe it's a new task, first check if the task is actually an old artifact or a partially completed directory.

## 5. A Real-World Example

Task `20260404150516-75857c`:

*   The details endpoint shows `runtime = null`.
*   Therefore, the "process timeline" cannot be displayed.
*   However, the `progress/events` endpoint contains data.
*   The file `logs/events.jsonl` exists on disk.

This indicates:

*   The task is a historical task from before the runtime timeline persistence feature was implemented.
*   The event stream is not broken.
*   The frontend timeline tab itself did not fail to render.

## 6. Conclusion for Frontend Development

If the frontend only needs to display stable information:

*   Only use `runtime.stage_history` for the timeline.
*   Only use `progress/events` for the event stream.
*   Only use `invocation` for the execution protocol.
*   Only use `normalization_summary` for the normalization overview.
*   Avoid cross-referencing, mixing data sources, or inferring the main timeline from the event stream.

## 7. How to Interpret Failure Reasons

When a task fails, check the following in this order:

1.  `data.failure.summary`
2.  `data.failure.root_cause`
3.  `data.failure.suggestion`
4.  `data.failure.raw_diagnostic`
5.  `data.failure.ai_diagnostic`

The principle is:

*   `failure` is the primary source of truth.
*   `failure.raw_diagnostic` answers "what was the original exception?".
*   `failure.ai_diagnostic` answers "if the rules didn't identify it, what does the AI think it likely is?".
*   `failure_diagnostic` is a legacy field and should not be considered the primary source of truth.

The current backend failure diagnosis chain:

1.  The Python entry point first outputs a structured failure JSON.
2.  Rust prioritizes parsing this structured failure and categorizing it.
3.  If the category is still `unknown`, it attempts to add AI-powered diagnostics.
4.  The final result is persisted in the task details and event stream.

## 8. Key Events Related to Failure in the Event Stream

Pay attention to these events:

*   `failure_classified`
*   `failure_ai_diagnosed`
*   `job_terminal`

Meanings:

*   `failure_classified`: The backend has determined a structured failure category.
*   `failure_ai_diagnosed`: This only appears for `unknown` failures and indicates that AI diagnostics have been added.
*   `job_terminal`: The task has reached its final state, making it suitable for reading the final summary.

## 9. OCR Page Range Debugging

If you want to restrict the OCR page range in `POST /api/v1/jobs`, the field is:

```json
{
  "ocr": {
    "page_ranges": "1-5"
  }
}
```

Current backend behavior:

*   `ocr.page_ranges` is included in the task's persisted `request_payload`.
*   For the `provider=mineru`:
    *   The `source.upload_id` (PDF path) will first be used to create a subset PDF, which is then uploaded.
    *   The `source.source_url` (remote URL path) is also passed through.
*   For `source.source_url` (remote URL path - MinerU and Paddle): The page range is passed to the OCR service. After receiving the full document (Paddle downloads the entire PDF from the URL, while MinerU returns a `*_origin.pdf`), the document is cropped to the selected pages. A log entry `cut remote source pdf to the selected pages` is recorded in the task logs. (Starting October 29, 2026, only the selected pages are included; previously, the full document and the OCR of the selected pages were stored in different locations, starting from page 1).
*   An empty string indicates no page range restrictions.

If `ocr.page_ranges` is working (both uploads and remote URLs should behave the same), then the task directory's `source_pdf`, the subsequent translation pages, and the final rendered PDF should only cover this subset and should not show results like "only part of the full PDF was translated".

If you suspect that the page range is not working, first check these three layers before assuming a frontend issue:

1.  Check if `request_payload.ocr.page_ranges` is not empty in the request details.
2.  Check if `$.ocr.page_ranges` is not empty in the database `jobs.request_json`.
3.  Then, check the provider's execution logs instead of immediately suspecting the frontend.

## 11. Debugging `math_mode`

If you are troubleshooting "why the formula block is slow" or "why there is no placeholder":

1.  Check `request_payload.translation.math_mode`.
2.  `placeholder` indicates that the task is still using the old formula protection chain.
3.  `direct_typst` indicates that the task is using the experimental direct formula output branch.

The principle is:

*   With `placeholder`, expect placeholder validation, formula segmentation, and windowed formulas.
*   With `direct_typst`, the focus should be on the quality of the direct output, English remnants, and rendering compatibility, not on placeholder stability.

## 10. Handling Rejected Old Tasks

If the details or download endpoint returns "Old task not supported, requires re-run", confirm the following in this order:

1.  Check if the task directory still uses `originPDF/jsonPDF/transPDF/typstPDF`.
2.  Check if the database artifact storage still uses absolute paths.
3.  Check if the task is older than the switch to `spec-only` and the new artifact layout.

Conclusion:

*   These tasks are not automatically migrated.
*   Avoid writing temporary compatibility code for them.
*   The correct approach is to re-run the task.
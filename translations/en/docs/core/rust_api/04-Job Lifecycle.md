> English translation of [docs/core/rust_api/04-任务生命周期.md](../../../../../docs/core/rust_api/04-任务生命周期.md). The Chinese original is authoritative.

# Task Lifecycle

## 1. Supported Workflows

The Rust API currently supports four types of workflows:

1. `book`:
   The complete main pipeline: OCR -> Normalize -> Translate -> Render
2. `ocr`:
   Only runs OCR/Normalize and outputs `document.v1.json`.
3. `translate`:
   OCR -> Normalize -> Translate, stops at the translation output and does not proceed to rendering.
4. `render`:
   Reuses existing job artifacts and only re-runs the rendering process.

## 2. Main Pipeline

### 2.1 `book`

Here, `book` is the workflow identifier in the API protocol, representing the "complete main pipeline."
This is a stable enumeration, and the frontend or local entry points should not expose the provider name to the user.

1. Upload PDF.
2. Create a main task.
3. The main task creates an OCR sub-task.
4. The OCR provider uploads, polls, and downloads the results.
5. Normalizes to `document.v1`.
6. Translates.
7. Renders.
8. Outputs PDF / ZIP / other artifacts.

### 2.2 `translate`

1. Upload PDF.
2. Create a translation task.
3. The translation task creates an OCR sub-task.
4. The OCR provider uploads, polls, and downloads the results.
5. Normalizes to `document.v1`.
6. Translates.
7. Outputs the translation payload, `translation-manifest.json`, and diagnostic information.

Additional notes:

- When `translation.math_mode=placeholder`, the translation stage uses the old formula protection chain.
- When `translation.math_mode=direct_typst`, the translation stage uses an experimental "direct formula output" branch.
- Neither of these changes the task interface or rendering entry point, but only affects the formula processing strategy in the translation stage.

### 2.3 `render`

1. Create a rendering task.
2. The request uses `source.artifact_job_id` to point to an existing job.
3. The backend reuses `source_pdf` and `translations_dir` from that job.
4. Only executes the rendering process.
5. Outputs a new PDF / Typst / rendered artifact.

## 3. Why are there OCR Sub-tasks?

The `book` and `translate` main tasks do not directly combine everything into a single process. Instead, they create an OCR sub-task, which is typically:

`{job_id}-ocr`

This has two benefits:

- The OCR processing and the main translation/rendering pipeline can be observed separately.
- The OCR provider's diagnostics can be displayed separately in the details.

## 4. Common Stage Names

The stage names change as the pipeline progresses. Common stages include:

- `queued`
- `ocr_submitting`
- `ocr_upload`
- `mineru_upload`
- `mineru_processing`
- `translation_prepare`
- `normalizing`
- `translating`
- `domain_inference`
- `page_policies`
- `rendering`
- `finished`
- `failed`

Additional notes:

- `translate` typically stops at `translating -> finished`.
- `render` typically goes directly to `rendering`.
- `ocr` does not go to `translating` or `rendering`.

Not every task goes through the exact same stages, but the overall process is consistent.

## 5. How to Distinguish on the Request Side

The two most important factors are:

1. `workflow`:
   Determines whether it's a complete task, OCR-only, Translate-only, or Render-only.
2. `source`:
   - `upload_id`: Used for `book` / `translate` / `ocr`.
   - `artifact_job_id`: Used for `render`.

Current convention:

- `workflow=translate` still creates an OCR sub-task, but does not proceed to rendering.
- `workflow=render` does not run OCR or translation; it reuses existing job artifacts.
- `workflow=ocr` behaves the same as other tasks: use `POST /api/v1/jobs`, first `POST /api/v1/uploads` to get the `upload_id`, then submit a JSON payload (the original separate entry point `/api/v1/ocr/jobs` was removed on 2026-10-18).
- The JSON request body for `/api/v1/jobs` is the official contract, organized under the groups `source / ocr / translation / render / runtime`.
- Historical flattened fields are only available in a few multipart helper entry points and are no longer advertised as the main JSON contract.

## 6. How the Frontend Should Understand Stages

It's recommended to distinguish three levels:

- `status`: Whether the task is complete.
- `stage`: The current stage.
- `stage_detail`: A human-readable description of the current stage.

For example:

- `status = running`
- `stage = translating`
- `stage_detail = 已完成第 18/55 批翻译` (Completed 18 out of 55 translation batches)

This indicates:

- The task is not finished.
- The current stage is translation.
- The progress in the current batch is 18/55.

## 7. When is the Download Button Available?

The frontend should not create its own rules but should directly look at the details endpoint for:

- `actions.*.enabled`
- `artifacts.*.ready`

For example:

- The PDF download button: `actions.download_pdf.enabled`
- The ZIP download button: `actions.download_bundle.enabled`

Additional notes:

- For `translate` tasks, after successful completion, only the translation directory and bundle are typically ready, but the PDF might not be.
- For `render` tasks, the PDF should be ready after successful completion, but OCR-related artifacts might not be available.

## 8. What to Look at When Failing

When a task fails, prioritize looking at:

- `failure.category`
- `failure.summary`
- `failure.root_cause`
- `failure.retryable`
- `failure.suggestion`

If that's not enough, also check:

- `runtime.final_failure_category`
- `runtime.final_failure_summary`
- `log_tail`
- `progress/events`

## 9. Responsibilities of the Timeline and Event Stream

This division of responsibilities is crucial:

- `runtime.stage_history` answers: "How long did each stage take throughout the entire process?"
- `progress/events` answers: "What specific events occurred during the process?"
- `failure` answers: "How is this failure classified, is it retriable, and what is the suggested action?"
- `failure_diagnostic` is a simplified view for compatibility with older frontends.

The former is suitable for an overview, while the latter is suitable for troubleshooting.
> English translation of [docs/ops/planning/api-reorg/20261016-任务问答方法实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-任务问答方法实现记录.md). The Chinese original is authoritative.

# Implementation Record for Task Questioning Method

> Date: 2026-10-16
> Branch: `refactor/job-questions`
> Plan: Section 5, item 4 and Section 6, step 6 of [Modular Monolith Decomposition Plan](20261015-modular-monolith-package-splitting-plan.md): "Implement the 'question' method for task structure," and add checks to prevent regressions.

## Previous State

The complete request payload (`job.request_payload`) for submitting a task was verbose and deeply nested, requiring navigating through multiple levels to access specific fields:

- `job.request_payload.source.artifact_job_id.trim().is_empty()`: Checks if the task reuses OCR from another task.
- `job.request_payload.translation.execution_connection.is_some()`: Checks if the translation uses the Rust model executor.

In the non-test code of `rust_api`, this pattern appeared **29 times in 101 locations** across various modules, including accounting, libraries, files, and service providers.

Previously, each package needed to know the internal structure of the request, and changes to a single field could have widespread implications.

## Current State

**Questioning Method:** The `models/job/questions.rs` file has been added to `retain-core`, providing a "question" method for the `JobRecord`.
The `JobSnapshot` can also directly call these methods because it automatically converts to a `JobRecord`.

| Method | Response |
|---|---|
| `source_job_id()` | The ID of the source task (if reusing OCR or re-rendering), or `None` if it's a new task. |
| `source_upload_id()`、`source_url()` | Upload ID and the original URL (as is). |
| `has_stored_source()` | Indicates whether the original source is stored as an upload or URL, allowing for a full re-run. |
| `requested_workflow()` | The workflow requested during submission. |
| `ocr_language()`、`ocr_page_ranges()`、`ocr_options()` | OCR language, requested page ranges, and overall OCR settings. |
| `translation_model()`、`translation_page_window()`、`translation_page_list()` | Model name, local page window, and list of pages to be translated. |
| `inline_translation_api_key()`、`translation_credential_ref()`、`credential_refs()` | Directly provided API key, translation credentials, and all credential IDs. |
| `model_connection()`、`uses_model_executor()`、`matches_frozen_translation()` | Connection to the Rust model executor, whether the executor is used, and whether the connection matches the frozen settings. |
| `render_options()`、`typst_font_family()`、`renders_after_translation()` | Rendering settings, font family, and whether rendering occurs after translation. |

- In 23 files, 43 instances of direct field access have been replaced with calls to these methods.
- The `rust_api` code has been reduced by approximately 60 lines, for example:
  - Collecting credential IDs when deleting credentials, which previously took 12 lines, is now a single line: `job.credential_refs()`.
  - Checking if the connection and frozen settings are consistent, which previously required 4 conditional statements, is now: `job.matches_frozen_translation(&profile)`.
- 4 unit tests have been added to cover these methods.

**Only 6 modules still directly access fields:** These modules are involved in generating or modifying requests:
- Credential handling during task creation: `lifecycle/creation/ocr_credentials.rs`.
- Task re-runs: `actions/rerun.rs`.
- Retry stages: `actions/stage_retry*.rs` (3 files).
- Merged virtual tasks: `job_loading/merged.rs`.

**Preventing Regressions:** A new `check_request_payload_access` check has been added to `check_architecture.py`, with 4 unit tests. The architecture check suite now has a total of 62 unit tests.
- In the non-test code of `rust_api`, any occurrence of `request_payload.<field>` will result in an error, including code written on multiple lines.
- The list of allowed writers (`KNOWN_REQUEST_PAYLOAD_WRITERS`) can only be reduced, not added to. If a file no longer directly accesses fields but remains on the list, it will also result in an error.
- Passing the entire request payload to another function without modification is not allowed. Examples include: `sensitive_values(&job.request_payload)` (for sanitization) and `public_request_payload(...)` (for external projection). These are exceptions because they don't rely on specific fields.
- Test code is exempt: Tests are responsible for constructing their own request payloads.
- A direct field access has been intentionally added to the production code to trigger the check, which will then report the error.

## Differences from the Previous State

In the following 3 cases, the original source task ID was previously accessed directly. Now, the `source_job_id()` method is used, which removes leading/trailing whitespace and treats empty strings as `None`:
- Deducting the number of pages.
- In translation record entries, the `source_job_id`.
- When launching, finding a book.

**No Change in Result:** The `ResolvedJobSpec::from_input` already removes leading/trailing whitespace from the task ID during task creation. The task ID used for re-runs is also set without leading/trailing whitespace. The snapshots remain unchanged.

## Items Not Addressed

- **Workarounds using aliases:** For example, `let request = &mut job.request_payload; request.workflow`. The check does not recognize these.
  - Currently, this only exists in one place: `apply_platform_models` in `lifecycle/launcher.rs` (when switching platform models). This code already modifies the request.
  - Aliases used for reading only have been converted to method calls: page number deduction, model connection verification, and page number merging for merged reading.
- **Packages outside of `rust_api`:**
  - The job runner (`retain-jobs`) constructs pipeline commands based on the request and must read all fields.
  - Database operations (`retain-db`) and the external projection of `retain-core` are at the same or lower levels as the request definition.
  - These are not within the scope of the decomposition and have not been modified.
- **Modules that generate or modify requests:** For example, clearing secrets or changing credentials. These patterns remain in the 6 files mentioned above.
  - These patterns can be refactored into "modification" methods (e.g., `strip_inline_secrets()`) in the future. The list of allowed writers is frozen and will not be expanded.

## Next Steps

Step 6.5 of the decomposition plan: Rename the existing packages to `retain-pdf-*` in a separate commit.
Then, move `AppError` and `job_loading` down, and pilot the decomposition with the glossary, starting with the `files` package.
The glossary pilot was scheduled for 2026-10-16 and agreed upon with the user; the original plan started with the `files` package.
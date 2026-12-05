> English translation of [docs/ops/planning/api-reorg/20261016-任务接口分类实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-任务接口分类实现记录.md). The Chinese original is authoritative.

# Implementation Log for Task Interface Categorization

> Date: 2026-10-16
> Branch: `refactor/api-categories`
> Plan: Section 2 (9 categories) and Section 6 (code organization) of [Task and File Interface Organization](20261015-Organize%20Job%20and%20File%20APIs.md)

## Why this step is necessary

In the table of steps in the [Module Decoupling Plan](20261015-modular-monolith-package-splitting-plan.md), only the "files" category was listed in step 3.
The other 8 categories (actions, progress, reports, reading, translations, AI; tasks and data were already categorized) were not included in the list.
On 2026-10-16, a user inquired about this, and it was added as step 4.5.

## What was done

**New Endpoints:** A total of 29 endpoints (27 paths) were created. The list is in [Task Interface Categories](../../../api/01-Jobs/04-Job%20Endpoint%20Categories.md).
- Each new endpoint points to the same processing function as its old endpoint, returning the same result.
- The old endpoints were not removed.
- The interface list snapshot `routes.txt` increased by 29 lines: `166 paths, 194 endpoints` → `193 paths, 223 endpoints`.

**Routing Files Categorized by 9 Classes:**
- `app/router/jobs.rs` was split into `app/router/jobs/{lifecycle,actions,progress,files,reports,reader,translations,data,ai}.rs`.
  Each new endpoint is followed by its old endpoint, with the comment `// 旧地址` (old address) at the end of the line.
- The `/usage` endpoint for individual tasks, previously registered in a backup routing file, was moved to the `reports` directory.

**Processing Functions Categorized by 9 Classes:** The file names in `routes/jobs/` correspond to the categories:

| Now | Previously |
|---|---|
| `lifecycle.rs` | `create.rs` + lists and details from `query/read.rs` |
| `actions.rs` | `control.rs` + `query/actions.rs` + `json_response/actions.rs` + `query/diagnostics.rs` (resume plan) |
| `progress.rs` | `query/live_translation.rs` + events from `query/read.rs` |
| `files.rs` | `files.rs` + `download.rs` + item lists from `query/read.rs` |
| `reports.rs` | `routes/quality.rs` + `translation_debug.rs` (reports) + failure reasons from `query/diagnostics.rs` + task usage from `token_usage.rs` |
| `reader.rs` | `query/reader.rs` + Markdown documents from `download.rs` |
| `translations.rs` | entries from `translation_debug.rs` + `json_response/translation_debug.rs` |
| `data.rs` | `routes/job_data.rs` |
| `ai.rs` | reading paths, concept maps, and whiteboards from `download.rs` |

The intermediate directories `json_response/` and `query/` were removed. The function bodies were not changed; only the file locations were modified.

**Business Logic Categorized into 9 Directories:** The same 9 directory names are used in `services/jobs/`, with one directory per category.
- On 2026-10-16, a user asked "Why not create separate folders for each?" This was implemented on the same branch.
  The initial reasoning was "intertwined with step 5, decoupling dependencies," which was incorrect. Decoupling dependencies is only necessary when breaking a package into independent components; moving directories within the same package does not affect this.

| Directory | Previously |
|---|---|
| `lifecycle/` | `creation/`, `validation`, `snapshot_factory`, `launcher`, `ocr_artifact_reuse`, `managed_credential_gc`; `facade/command/creation.rs` → `submission.rs`; lists and details from `JobQueries` → `queries.rs` |
| `actions/` | `control.rs` → `cancel.rs`, `stage_plan`, `translation_request_recovery`; cancellation, re-running, retries, OCR ambiguity from `facade/command/`; resume plan from `query/diagnostics.rs` → `resume_plan.rs` |
| `progress/` | `event_feed/`, `live_stage`, `live_translation`, `stage_view`; `facade/query/live_translation.rs`; events from `JobQueries` → `queries.rs` |
| `files/` | `downloads` (without Markdown and AI), `readiness`; file lists and product lists from `JobQueries` → `queries.rs` |
| `reports/` | `debug/diagnostics.rs` → `translation_reports.rs`; failure reasons from `query/diagnostics.rs` → `failure.rs`; 4 reports from `query/translation_debug.rs` → `queries.rs` |
| `reader/` | `reader_regions`, `downloads/markdown.rs`; `query/reader_regions.rs` → `queries.rs` |
| `translations/` | the remaining files from `debug/`; `facade/command/translation_debug.rs` → `edits.rs`; entries from `query/translation_debug.rs` → `queries.rs` |
| `data/` | `services/job_data/` |
| `ai/` | `downloads/` (ai_board, ai_carryover, documents) |

Only the shared components are kept in the root directory: `facade.rs` (the `JobsFacade` struct, formerly `facade/mod.rs`), `query.rs` (the `JobQueries` struct and functions for retrieving tasks), `deps/`, `presentation/`, `runtime_gateway.rs`, `summary_loaders/`, and `support.rs`.
- The `impl JobsFacade` and `impl JobQueries` implementations are located in the directory corresponding to their category, with read-only implementations in `<category>/queries.rs`.
- The changes were made in three separate commits: first, cross-module `super::` references were replaced with paths starting from the crate root (this changed the directory structure after moving directories); second, entire modules were moved; and third, the facade, query, download, and debugging modules, which contained elements from multiple categories, were refactored.
- Only the code was moved, and only the paths and visibility ( `pub(super)` was rewritten as `pub(in crate::services::jobs)`) were changed. The function bodies remained the same.
The interface list, file downloads, and task entry points remained unchanged.

**Tests for Identical Results from New and Old Endpoints:** `api_tests/job_categories.rs`.
- For the same task, both the new and old endpoints are requested once, and the status code, content type, and response body are compared.
- POST requests only send requests that are guaranteed to be rejected and will not change the task state.
- If a new endpoint is not registered, points to the wrong processing function, or if the path parameters are not categorized or are blocked by middleware, this test will fail.

**Checks and Tests Were Updated:**
- `check_architecture.py` was updated to reflect the new file names and paths in `services/jobs/`.
  - Previously, the entire `query/` and `downloads/` directories were subject to the "read-only modules cannot have write dependencies" constraint. The `reports/failure.rs`, `actions/resume_plan.rs`, `reader/markdown.rs`, `ai/`, and category `queries.rs` files that were moved now also have this constraint.
  - The export path for product files was updated to include `reader/markdown.rs`. It was previously in the export directory `downloads/`, but has been moved. The frozen list has not been updated.
  - Attempts to write code that violates the rules in the moved files still result in errors from the linter.
- The AI service test `test_fx_workspace.py` directly reads the source code of `ai_board.rs` and the path was updated accordingly.
- The rule "read-only interfaces can only have read dependencies" was changed to be applied by category:
  - Read-only categories: `files`, `reports`, `reader`, `data`, `ai`.
  - Categories with read/write operations: `lifecycle`, `actions`, `progress`, `translations`. These categories only have access to the full task facade for the listed write operations.
- The interface list snapshot and path parameter categorization tests directly read the routing source code. Previously, only `app/router/` was read, but now `test_support::routes::router_source_files()` is used to read the entire directory structure, including subdirectories.

**Backend Callers Were Updated to Use New Endpoints:**
- The `retainpdf-agent` command-line tool for the AI assistant uses the following new endpoints: `reports/translation-qa`, `reports/refine`, `reports/layout-fit`, `translations/:item_id`, and `actions/retry-stage`.
- The AI assistant's permission table `services/agent_capabilities.rs` recognizes both the old and new endpoints, with the same permission level. The old command-line tool still works.
- The permissions `/reports/usage`, `/reports/failure`, `/actions/cancel`, and `/translations/:id/replay` are still rejected, and tests were added to verify this.
- The `devtools/translation_debug_api.py` script and the documentation for translation and promptfoo were updated.

## Differences from the Plan

- The path parameter for translation entries is `:item_id`, not `:item` as written in the plan. This is consistent with the old endpoint and avoids the need for additional categorization in multi-user mode.
- The endpoint for viewing a single page in the translation workflow is `/progress/pages/:page`. The processing function still retrieves the parameter by position, and the meaning is the same as the old endpoint `:page_idx`.

## Items That Were Not Modified

- The `links` and `actions` fields in the task details and action lists still use the old endpoints, and no fields were changed.
- The old aliases `/ocr/jobs/…` were preserved.
- The documentation in the contract files (`contracts/*.schema.json`) still refers to the old endpoints. The `rust_view` field in the `job-data` contract still points to `services/job_data` (this was not checked, and the other entries are already outdated). The contract version was not changed.
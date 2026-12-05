> English translation of [docs/ops/planning/api-reorg/20261018-任务接口审计.md](../../../../../../docs/ops/planning/api-reorg/20261018-任务接口审计.md). The Chinese original is authoritative.

# Task API Audit

> Date: 2026-10-18
> Branch: `docs/jobs-api-audit` (Documentation only, no code changes)
> Scope: 40 endpoints under `/jobs`, plus `POST /uploads`, `POST /translate/bundle`, and `GET /documents/:id/jobs`
> Details (for each item, including location, current status, suggestion, and impact on frontend): [A: Task Creation and Management](20261018-task-interface-audit-details/A-task-creation-and-task-itself.md), [B: Operations and Progress](20261018-task-interface-audit-details/B-operations-and-progress.md), [C: Files, Reading, Data, and AI Content](20261018-task-interface-audit-details/C-file-reading-data-AI.md), [D: Reports and Translations](20261018-task-interface-audit-details/D-reports-and-translations.md)

## How to Proceed

- Divide into four groups, with one sub-agent per group, for read-only auditing:
  - A: Task creation and management
  - B: Operations and progress
  - C: Files, reading, data, and AI content
  - D: Reports and translations
- Each endpoint will be checked against the same checklist:
  - Address and naming
  - Response structure
  - Error handling
  - Contracts
  - Documentation
  - Callers and usage
- Usage counts start from 2026-10-18 08:06. Write operations and debug pages have not been accessed, so "0 today" does not necessarily mean "unused." Each item has been checked against the calling code.
- Sub-agents only read the code and existing snapshots; no tests are run. The following items marked "Reviewed" have been checked against the code; those marked "Requires test writing first" cannot be definitively assessed without writing a test.

Total: 57 items: 2 high priority, 30 medium priority, 25 low priority. The following list is categorized by "How to handle" and not by group.

## I. Confirmed Issues, Direct Fix (No Frontend Impact)

| # | Issue | Location | Review Status |
|---|---|---|---|
| 1 | When creating a task, the client can specify `runtime.job_id`: no duplicate checks are performed.  A `upsert` operation saves the data, which overwrites the existing task if a task with the same ID already exists. The ID can contain `..`, which creates directories outside the intended output directory. The frontend does not send this field. | A1 | Reviewed |
| 2 | The preview image for translation pages (`/files/pages/N.jpg`) only checks if the file exists; it doesn't re-render, so it shows the old image. The response header is `public, max-age=31536000, immutable`, meaning the browser won't ask again for a year.  The modification time was compared for PDF and Word files, but not for the page image. | C1 | Reviewed |
| 3 | The cancellation interface always returns the status as `canceled`. If a task completes successfully just before being canceled, the database shows `succeeded`; if it's an OCR task and passes the queuing stage, the database still shows `running`. | B2 | Reviewed |
| 4 | After manually editing or refining a translation, the `GET /translations` list still shows the old translation: the list reads an index that was written only once when the translation was finished.  The single item and PATCH responses show the new translation. | D3 | Reviewed |
| 5 | Replaying (re-running) a translation: no check is performed for the item number, there is no timeout, and the process continues running even after the client disconnects. If the item does not exist, it returns 500, but the frontend displays a 404 message, which is never reached. | D4 | Reviewed |
| 6 | There are two implementations for local re-rendering: `actions/rerun` clears old OCR sub-tasks and the `rendered/` directory, while `actions/retry-stage` (with `stage=render`, but not creating a new task) does not. It's necessary to write a test to determine if old PDFs will be considered new results. | B14 | Requires test writing first |
| 7 | When the page number exceeds the total number of pages, `files/pages/9999.jpg` starts a Python process and returns 500, which should be 404. The same applies to the page image interface for books. | C2 |  |
| 8 | There are three places where task loading doesn't use `load_supported_job`: `/data`, `reports/quality`, and `reports/usage`.  Merged readings of virtual tasks are not loaded, and tasks with old directory formats do not return a 409 error. | C6, D5 |  |
| 9 | Database read errors (e.g., database lock, decoding error) are always reported as 404 `job not found`. The same error is displayed in the list, details, and book task list. | A7 |  |
| 10 | `ai/board` is a GET request with side effects: it can copy up to 64 MB of the workspace, and it synchronously reads and writes to the disk in an asynchronous thread. The frontend polls every 4 seconds. | C5 |  |

## II. Establish a Rule, Then Standardize

For these issues, the same situation is handled differently for each endpoint. First, define the rule and write it in `docs/api/00-约定/`, then modify each endpoint accordingly. The suggested rule is listed after each item.

1. **400 and 409** (B1): For "task is running," `cancel` and `retry-stage` return 409; `rerun` and `resume`, as well as the other stages of `retry-stage`, return 400. The AI service only recognizes 409, and users only see "no submission" when re-rendering a task while it's running.
   Suggestion: Do not allow 409 for status codes; return 400 for requests with incorrect input.
2. **"Not yet generated"** (D2, C3): There are six different ways to represent this:
   - 404, with different text;
   - `all.zip` returns 409;
   - 200 with `null`;
   - 200 with an empty list;
   - `available: false`;
   - 200 with all zeros.
   "Task not found" and "report not generated" are the same `NOT_FOUND`, but the frontend can only guess.
   Suggestion:
   - For original files and reports, return 404 if not available, with `error.details.reason` set to `not_ready`, and differentiate it from "task not found."
   - For summaries (quality, usage, lists), continue to return 200 with an empty value.
   - Standardize the text for file exports to `<name> not ready`.
3. **Pagination** (A2, D1, C7): There are five different rules:
   - The task list does not have `has_more`, and `limit` silently caps at 500.
   - The translation list has no upper limit for `limit`, and `limit=0` returns 200.
   - The `limit` for `data` and quality items is 1 to 1000; values outside this range return 400.
   - Events use a cursor for pagination.
   - The book task list has `has_more`.
   The frontend guesses whether there is a next page based on whether the number of items on the page equals the `limit`, and also duplicates the data.
   Suggestion:
   - All lists should return the actual effective `limit` and include `has_more`.
   - Return 400 for values outside the valid range.
   - Only add new fields; do not modify existing fields.
4. **Unrecognized query parameters** (A3, D10, B8):
   - `/jobs?q=` parses the parameter but then discards it; the frontend always sends `q`.
   - The translation list silently returns all results when the parameter is misspelled.
   - `RetryStageRequest` does not have `deny_unknown_fields`, so writing `create_new_job` as `createNewJob` causes local re-rendering to create a new task.
   Suggestion:
   - Use `deny_unknown_fields` for all request bodies, but check what the frontend actually sends before implementing this.
   - Allow the `q` parameter in `/jobs` to work first, and then tighten the restrictions.

## III. Contract Gaps

The following returns are used by the frontend but are not documented in `contracts/`:
- Returns for task creation, uploads, and book task lists (A5)
- Request and response for 7 operation interfaces (B7)
- Quality report: The frontend's manually written types no longer match the backend, and `min_scale` may be null (D7)
- Failure diagnosis (D8)
- Canvas list (C10)
- The reading interfaces and `data` have contracts, but they lack test cases that use real output for comparison (C10).

## IV. Outdated Documentation

- The documentation for task lists and details still mentions the deprecated top-level stage fields `display_stage` and `progress` (A4).
- The api-spec states that resuming and re-running do not accept `overrides`, but the code and frontend actually do accept them (B3).
- The documentation is missing pages for `cancel`, `resume`, `rerun`, and `resolve-ocr-ambiguity` (B3).
- The outer structure of the event list and the `start` and `cursor` parameters are not documented (B13).
- The example fields for failure diagnosis are incorrect (D8); the documentation for the translation interfaces is contradictory (D9).
- The reading interface documentation still mentions the non-existent `reader/ai/chat` (C11).

Suggestion: When modifying code in the first section, update the associated documentation in the same branch. For documentation that is not affected by code changes, create a separate documentation branch and update it all at once.

## V. Decide: Delete or Keep

| Endpoint | Current Status | Suggestion |
|---|---|---|
| `POST /translate/bundle` | Not used by any callers; 0 requests today. Only available on port 42000, but the documentation says it uses the frontend's same-origin proxy, which actually returns 404. The manually written field mappings have drifted from `POST /jobs` and are missing fields like the translation page number. Unknown `workflow` values are silently ignored. | Delete. The process is already covered by uploading and then creating a task (`POST /uploads` + `POST /jobs`). |
| `GET ai/reading-path`, `GET ai/canvas` | The reading path and canvas have been merged into the canvas, and the AI service no longer teaches agents to write these types of files. Only one test remains that tries to find the non-existent frontend files. | Mark as `closed` in the registry and delete in the next cycle. |
| `POST actions/rerun` | This is the same implementation as `POST actions/resume`. The registry says "re-run the entire task," but it actually resumes from the breakpoint according to the resume plan. The frontend uses both, and the backend provides the `actions.rerun.url` for the task details. | Keep `resume` as the canonical name and mark `rerun` as an old address. Delete `rerun` once the frontend starts reading `resume`. |

## VI. Cleanup (Low Priority)

These can be done concurrently with the related items in the above sections:
- **Debug remnants and dead code** (A11, B14):
  - A debug `eprintln!` statement exists in the task creation path.
  - The `workflow=ocr` branch is not reachable.
  - `store_upload` is not called.
  - The function for limiting environment variables is not called, so `RUST_API_MAX_JOB_LIMIT` is a dead configuration.
  - There is a duplicate copy of `live_translation_events_after` in `JobsFacade` that is not called.
- **Tests test copies** (A10): The `views/tests.rs` tests the `#[cfg(test)]` version of the details and list projections, not the online `presentation/` code. The calculation of `ocr_reused` is already different between the two.
- **Time-consuming operations use async threads** (B11, D12): Several functions that read large files directly use asynchronous threads instead of a blocking thread pool.
- **Minor inconsistencies:**
  - `progress/pages/:page` counts from 0, while `files/pages/:page` counts from 1 (B9).
  - File responses lack `nosniff` (C12).
  - There are two versions of `url_path_escape` with different results (C14).
  - The position, name, and empty value representation of the same meaning are inconsistent in lists and details (A9). Add new fields and create a cross-reference table for existing fields.

## Suggested Order

1. Create separate branches for the items in Section I, 1, 2, 3, and 5, and merge them after the code is modified, including tests. Write tests before modifying 4 and 6.
2. Write a document outlining the four rules in Section II and then modify each endpoint accordingly. Confirm with the frontend before changing status codes.
3. Decide on the items in Section V.
4. Complete Section III and IV concurrently with the branches in Step 1 and 2; complete the remaining items in a final pass.
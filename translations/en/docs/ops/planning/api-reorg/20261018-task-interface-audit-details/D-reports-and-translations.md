> English translation of [docs/ops/planning/api-reorg/20261018-任务接口审计明细/D-报告与译文.md](../../../../../../../docs/ops/planning/api-reorg/20261018-任务接口审计明细/D-报告与译文.md). The Chinese original is authoritative.

# Reports and Translations

**Audit Scope:** `router/jobs/{reports,translations}.rs`, `routes/jobs/{reports,translations}.rs`, `retainpdf-jobs`'s `reports/`, `translations/`, `views/translation.rs`, `views/common.rs` (`ListTranslationItemsQuery`); contracts `refine-report.v1`, `token-usage.v1`, `translation-revisions.v1`. Read-only; `cargo` was not run.

## API Overview

Paths omit the prefix `/api/v1/jobs/:job_id`. `routes/…` refers to `backend/api/src/routes/jobs/`.

| Method | Endpoint | Handler Function | Return Type | Contract | Documentation | Caller | Calls Today |
|---|---|---|---|---|---|---|---|
| GET | `/reports/failure` | `reports::get_job_diagnostics` | `JobDiagnosticsView` | None | `docs/api/08-debugging-diagnostics/01-failure-structure.md` (fields are outdated), `docs/core/api/index.md:482`, `docs/core/rust_api/02-…:214`, `api-spec/jobs-*.md` | Frontend: `frontend/packages/api/src/jobs-actions.ts:104` (`fetchJobDiagnostics`) | 15 |
| GET | `/reports/translation` | `reports::get_translation_diagnostics` | `TranslationDiagnosticsView{job_id,summary}` | None | `api-spec/translation-diagnostics.md`, `docs/api/08-…/02-translation-debug.md` | Frontend: `translation-debug.ts:7` (`fetchTranslationDiagnostics`, "Translation Debug" task details) | 0 |
| GET | `/reports/translation-qa` | `reports::get_translation_qa` | `JobReportView{job_id,report}` | None | `api-spec/translation-diagnostics.md` (schema name is incorrect), CLI: `retainpdf-agent translation qa` (`backend/api/src/bin/retainpdf-agent.rs:332`) → AI agent terminal; frontend: none | 0 |
| GET | `/reports/layout-fit` | `reports::get_fit_report` | `JobReportView` | None | Same as above, CLI: `fit-report` (agent.rs:334); frontend: none | 0 |
| GET | `/reports/refine` | `reports::get_refine_report` | `JobReportView` | `refine-report.v1` (`RefineReportView`), Python side has a test: `test_translation_refine.py:793`; Rust has no tests | Same as above, CLI: `refine-report` (agent.rs:333), `backend/ai/retainpdf_ai/agent_translation_runner.py:98`; frontend: none | 0 |
| GET | `/reports/quality` | `reports::quality_summary_route` | `QualitySummaryView` | None (frontend is manually typed, comment says "change to a typed contract after publication") | Only a directory entry, no field documentation | Frontend: `quality.ts:96` → `QualityPanel.tsx:19` | 5 |
| GET | `/reports/quality/items` | `reports::quality_items_route` | `QualityItemsView` | None | Only a directory entry, Frontend: `quality.ts:107` (`fetchQualityItems`) | 0 |
| GET | `/reports/usage` | `reports::job_usage_route` | `UsageSummaryView` | `token-usage.v1` (`reports/usage/tests.rs:159` field-by-field comparison) | Contract has its own explanation; `docs/api` only has a directory entry | Frontend: `usage.ts:29` (`fetchJobUsage`) | 0 |
| GET | `/translations` | `translations::list_translation_items` | `TranslationDebugListView{items,total,limit,offset}` | None | `api-spec/translation-diagnostics.md`, `docs/api/08-…/02-translation-debug.md` | Frontend: `translation-debug.ts:28` (`fetchTranslationItems`) | 0 |
| GET | `/translations/:item_id` | `translations::get_translation_item` | `TranslationDebugItemView` | None | Documentation is incorrect (see issue 9), Frontend: `translation-debug.ts:37`; CLI: `translation item` | 0 |
| PATCH | `/translations/:item_id` | `translations::revise_translation_item_route` | `TranslationRevisionView` | `translation-revisions.v1` (`api_tests/translation_debug/revisions.rs` tests that keys match) | CLI: `translation revise`; AI agent terminal; frontend: only mocked, no actual calls | 0 |
| GET | `/translations/:item_id/revisions` | `translations::get_translation_item_revisions` | `TranslationRevisionHistoryView` | `translation-revisions.v1` | Same as above, Frontend: none | 0 |
| POST | `/translations/:item_id/replay` | `translations::replay_translation_item_route` | `TranslationReplayView{job_id,item_id,payload}` | None | Documentation is contradictory in two places (see issue 9), Frontend: `translation-debug.ts:46` (`replayTranslationItem`) | 0 |

## Issues

### 1. The `limit` parameter for the translation list is unbounded, and the upper limit configured in the configuration is not applied.
- Location: `backend/packages/retainpdf-jobs/src/translations/index.rs:25-27`, `views/common.rs:137-152`, `backend/packages/retainpdf-core/src/config/limits.rs:7-8`
- Current Status: `ListTranslationItemsQuery.limit` is a `u32`, with a default value of 20 (`DEFAULT_LIST_LIMIT`). When read, it directly uses `start + limit` without any truncation or validation. The `limits.rs` file has a comment stating that `MAX_LIST_LIMIT` is the upper limit for "documents, jobs, translations", but the translation list does not use it. When `limit=0`, it returns an empty list with a 200 status code; when `limit=4000000000`, it returns the entire list in one go, and the returned `limit` is also 4000000000.
- Problem: Several pagination features in the same jobs API have different rules:
  - Translation list: default 20, no upper limit, no error;
  - `/reports/quality/items`: default 200, 1..=1000, returns 400 for out-of-range values;
  - `/data/*`: default 200, 1..=1000, returns 400 for out-of-range values;
  - Job list: default 20, silently clamped to `clamp(1, 500)`;
  - Events: default 500, 1..=500.

  The response shape of the translation list (`items/total/limit/offset`) is the same as `quality/items` (with an additional `kind`), but there is no `has_more` field, so you can only rely on `total`.
- Suggestion: Add an upper limit to the translation list. To be consistent with `/data/` and `quality/items`, use an out-of-range 400 (e.g., `limit` 1..=500 or 1000), and return the actual effective values for `limit` and `offset`. Also, decide on a unified rule for all interfaces (either "out-of-range 400" or "silent clamping") and document it in `docs/api`. Impact on the frontend: The frontend will pass `limit=20` (in `translation-debug.ts:21`), which will not be affected. Only callers passing larger values will see the 400 error.
- Severity: Medium

### 2. The behavior of 8 reports is inconsistent when "the report file has not been generated."
- Location: `reports/translation_reports.rs:17-49` (404), `reports/quality/mod.rs` (`read_json` returns `None` on failure), `reports/usage/api.rs:31-36` (all 0), `reports/failure.rs` (always 200)
- Current Status (already read the code for each):

| Endpoint | Task Does Not Exist | Report File Does Not Exist (Task Exists) | Task Failed |
|---|---|---|---|
| reports/failure | 404 | Does not depend on the report file; returns 200 even if the task has not failed, with the message `summary:"The task has no failure diagnostics yet"` | 200 |
| reports/translation | 404 | 404 `translation diagnostics not found: <id>` | Same as above, checks if the file exists |
| reports/translation-qa, layout-fit, refine | 404 | 404 (messages are `translation qa report not found` / `fit report not found` / `refine report not found`) | Same as above |
| reports/quality | 404 | 200, missing sections are `null` (`preparation/qa/layout/refine`), `untranslated` is 0 | 200 |
| reports/quality/items | 404 | 200, `items:[]`, `total:0` | 200 |
| reports/usage | 404 | 200, all summaries are 0 | 200 |
| translations (list/single/revisions) | 404 | 404 `translation manifest not found` | Depends on the produced files |

- Problem: Both "task does not exist" and "report not yet generated" result in `NOT_FOUND`, making it impossible to distinguish between them (the `refine-report` contract only has one error message: "job does not exist or the job has no refine report yet"). The frontend in `translation-debug.ts:30` treats the 404 for the translation list as an "empty list", and in `:9`, it treats the 404 for the diagnostics as "translation must be completed first", even though it's just guessing. When there is no data, the quality card returns 200+null, the original report returns 404, and the usage returns 200+0. The caller has to handle each interface separately.
- Suggestion: Instead of changing the existing status codes (since the frontend depends on them), add a way to distinguish between "task does not exist" and "report not yet generated" on the two 404 responses: keep `NOT_FOUND` for "task does not exist", and add `{"reason":"report_not_ready"}` to the `error.details` for the "report missing" case (there is no `NotFound` with details in `AppError`, so it needs to be added like in `TranslationRevision`). Write the rule in `docs/api` ("Original report: 404 if not found; summary types: 200 + null"). Separate the rules for the original report and summary types. Impact on the frontend: None (only add a field).
- Severity: Medium

### 3. The translation list reads the index written when the translation is complete, which is not refreshed after a PATCH, causing the list and the single item view to be inconsistent.
- Location: `translations/index.rs:44-48`, `translations/artifacts.rs:11-23`; Python side: `backend/translation/retainpdf_translation/workflow/revision.py` (does not touch `translation_debug_index.json`)
- Current Status: `load_translation_debug_index` first reads `artifacts/translation_debug_index.json`; it only rebuilds from the manifest if the file does not exist. This index is only written once when the translation phase is complete (`translate_only_pipeline.py:190`, `book_pipeline.py:120`). `translation-revise` only modifies the page file, checkpoint, and `revisions.v1.jsonl`.
- Problem: After manual or refinement changes, the `translated_preview` and `final_status` in `GET /translations` are still old; `GET /translations/:item_id` and PATCH return the new values. The search using `?q=` also searches for the old translation. Batch refinement (`source=refine`) affects more entries.
- Suggestion: Choose one of the following: (a) When `translation-revise` is called, synchronize the update of the corresponding entry in the index (on the Python side, along with the checkpoint); (b) Stop using the index for the list, and rebuild it directly from the manifest (the page file is not large, and `GET item` already scans the entire manifest). I prefer (b) because it eliminates the need to maintain a separate artifact. A test needs to be added to cover the case where `GET` is called on the list after a PATCH (`translation_debug/`). Impact on the frontend: None (the fields remain the same, only the accuracy changes).
- Severity: Medium

### 4. Replay: No validation, no timeout, 404 not found returns 500, and is inconsistent with PATCH.
- Location: `translations/replay.rs:11-98` (compared to `translations/revision.rs:46-58, 101-148`); `backend/pipeline/devtools/replay_translation_item.py:97`, `:396-405`
- Current Status:
  - Does not call `validate_item_id` (PATCH and revisions both call it). The `item_id` is passed as an argument to Python.
  - No timeout, no `kill_on_drop` (PATCH's `translation-revise` has a 120-second timeout + `kill_on_drop`). Replay involves calling the model, so the request thread hangs for a long time. After the client disconnects, the Python process continues to run.
  - If the item does not exist, Python throws a `RuntimeError("translation item not found"`, which is not caught, causing the process to exit with a non-zero code, and Rust returns 500 `translation replay failed: …` (the client only sees `internal server error (ref …)`). The frontend in `translation-debug.ts:48` has a "item not found" message for 404, but it never reaches that code.
  - No virtual tasks (`merged-…`). PATCH returns 409 `read_only_job` for virtual IDs, but replay finds the `resolve_job_root` and returns 404.
  - It is possible to replay a task that is already running (this is a read-only call, so whether this is acceptable depends on the product intention, but it is not mentioned in the documentation).
- Problem: Two actions on the same "translation item" have inconsistent error handling; users who misspell the item ID receive a 500 error.
- Suggestion: In the Rust side, reuse `load_translation_debug_item_view` to check the item first (return 404 directly if it does not exist, and also obtain the validity of the `item_id`), then add a timeout (e.g., 300 seconds) and `kill_on_drop(true)`. Change the "item not found/no key" errors in the Python side to an exit code or include an `error` in the JSON, and map them to 404/409 in Rust. Impact on the frontend: None (only the existing 500 error is changed to 404, and the frontend already has a 404 branch).
- Severity: Medium

### 5. `quality` and `usage` do not use `load_supported_job`, and have different rules for "task loading" compared to the other 11 interfaces.
- Location: `reports/quality/api.rs:39-43`, `reports/usage/api.rs:31-36`; compare with `reports/queries.rs`, `translations/queries.rs` (both use `load_supported_job`)
- Current Status: `quality` directly uses `db.get_job(...)` and any database error is treated as 404 (`.map_err(|_| not_found`)`; `usage` returns 200 even if the database cannot find the job but the directory exists. Both skip `ensure_supported_job_layout` (other interfaces return 409 `LEGACY_JOB_UNSUPPORTED_MESSAGE` when encountering old directory format tasks) and merging virtual IDs (e.g., `merged-<document>-<fingerprint>`, other read interfaces recognize this).
- Problem: For the same task ID, `reports/translation-qa` can be read, but `reports/quality` returns 404; an old format task returns 409 when read by `reports/failure`, but returns 200 when read by `reports/quality`. When there is a real database error (lock, corruption), it is reported as "job not found".
- Suggestion: Make `quality` use `load_supported_job` before calculating the path; if the "directory exists but the library does not" situation is intentional (you can still view usage after deleting the library), document it in the code comments and documentation. Impact on the frontend: None (normal task behavior remains unchanged).
- Severity: Medium

### 6. Report naming: `translation` / `translation-qa` / `quality` / `layout-fit` do not match the file names, and do not match each other in terms of relationships.
- Location: `app/router/jobs/reports.rs`; file name correspondence is in `retainpdf-core/src/storage_paths/resolvers.rs:162-192`
- Current Status:
  - `reports/translation` is actually `translation_diagnostics.json` (runtime statistics), not a "translation report"; `reports/translation-qa` is `translation_qa.v1.json` (QA violation list). It is difficult to tell which is which by the address.
  - `reports/layout-fit` corresponds to `fit_report.v1.json`, the old address was `/render/fit-report`; `refine` and `failure` have names and file names/contents that match.
  - `quality` is a summary of `translation_qa`, `fit_report`, and `refine_report`; the `kind=qa|layout|escalated` in `quality/items` are the individual projections of these three (reports/quality/mod.rs:327-420), and `kind=untranslated` scans `translated/page-*.json` and does not come from any report. There is overlap, but it is intentionally designed as a "summary + block list", with no redundant implementation.
  - The outer keys in the response are not unified: the original report is `{job_id, report}`, the translation diagnosis is `{job_id, summary}`, and the quality is flat `{job_id, preparation, qa, layout, refine, untranslated}`.
- Problem: Not a bug, but a cognitive cost. When a new report is added, there is no rule to follow. The `qa` section in `quality` and the `report` in `reports/translation-qa` are easily mistaken for the same thing.
- Suggestion: Do not change the address (the frontend and CLI are already using it), but add a table in `docs/api/01-tasks/04-task-interface-classification.md` that maps "interface → file → purpose → whether it is a summary", and explain that `reports/translation` is actually a translation diagnosis. If you want to change the name in the future, use `reports/translation-diagnostics`, and keep the old address for a period of time according to the rules of this repository. It is not recommended to change `{job_id, summary}` to `{job_id, report}` at this time, as it will break the frontend. Impact on the frontend: No impact unless the name is changed.
- Severity: Low

### 7. Inconsistent Contract Coverage and Type Mismatches

- **Location:** `frontend/packages/api/src/quality.ts:8-60` (hand-written types) vs. `reports/quality/mod.rs:109-150` (Rust view); `contracts/token-usage.v1.schema.json`'s `rust_view`; table in `contracts/README.md`.
- **Current Situation:** Out of 13 APIs, only `refine` (response), `usage` (response), `PATCH`, and `revisions` (request + response + error structure) have contracts. The following APIs lack contracts: `failure`, `translation`, `translation-qa`, `layout-fit`, `quality`, `quality/items`, `translation list`, `single item`, and `replay`. The frontend has implemented its own `QualitySummaryView`, with a comment stating that it will be switched to a typed view after the contract is released. The following inconsistencies have been identified:
  - `layout.min_scale` and `min_final_font_size`: The frontend defines these as `number`, while Rust defines them as `Option<f64>` (null when no layout data is available).
  - `refine.qa_before/qa_after`: The frontend defines these as non-nullable, while Rust defines them as `Option`.
  - `QualityItem.page`: The frontend defines this as `number`, while Rust defines it as `Option<u64>`.
  - The JSON schemas for `layout-fit` and `translation-qa` only have schema names (`fit_report_v1` and `translation_qa.v1`) on the Python side and have not been published to the `contracts/` directory. The Rust path for `refine-report` has not been tested to verify it, and only the Python side generates it (`test_translation_refine.py:793`); however, this is not a major issue because Rust simply passes the data through. The `rust_view` for `token-usage` and `refine` contracts (`services/jobs/reports/usage ::` and `JobReportView`) represent the paths before unboxing.
- **Problem:** The `quality` API is used 5 times per day by the frontend, but it lacks a contract, and the `min_scale: null` case could potentially cause errors (the frontend formats it as a number).
- **Recommendation:** Add `quality.v1.schema.json` to `reports/quality` and `quality/items`, and include a Rust test (similar to `reports/usage/tests.rs:159`). Include the `JobDiagnosticsView` for `failure` in the contract as well (see issue 8). Change the type of `min_scale` in the frontend to `number | null`. Update the `rust_view` path in `token-usage`. The `translation list` and `single item` APIs are for debugging purposes and can be documented without being included in the contract.
- **Severity:** Medium

### 8. Inconsistent Behavior and Naming for `reports/failure`, Outdated Field Documentation, and Inconsistent Null Style

- **Location:** `reports/failure.rs:36-96`, `views/job_types.rs:198-212`; documentation `docs/api/08-调试诊断/01-失败结构.md:14-26`.
- **Current Situation:**
  - The API returns a 200 status code even when a task has not failed (success, running), with the message `"The task does not currently have a failure diagnosis"`, and `failed_stage` takes the value of `job.stage` (`failure.rs:75`). Successful tasks may return `failed_stage:"render"`, so the name `failed_stage` refers to the "current/last stage."
  - Inconsistent null style: `failure_code`, `detail`, `suggestion`, and `ocr_ambiguity` use `null`; `render_diagnostics` and `translation_request_recovery` use `skip_serializing_if` and do not appear at all.
  - The example fields in `01-失败结构.md` (`failure_category`, `provider`, `raw_exception_type`, `traceback`, `raw_excerpt`) are not present in `JobDiagnosticsView`. In the actual fields (`failure_code`, `failed_stage`, `failed_substage`, `summary`, `detail`, `suggestion`, `retryable`, `resume_available`, `render_diagnostics`, `translation_request_recovery`, `ocr_ambiguity`), only 7 are listed in `docs/core/rust_api/02-…:216-226`, and `translation_request_recovery` is not documented in the `docs/api` section.
- **Problem:** If the frontend reads the fields based on the documentation, it will receive `undefined` values. Returning `failed_stage` for non-failed tasks can be misinterpreted as the failure location.
- **Recommendation:** First, update the documentation to be consistent with `JobDiagnosticsView` (remove `failure_category` and similar fields, complete the 11 fields, and state that when a task has not failed, `failure_code:null`, `failed_stage` is the current stage, and only `summary` is meaningful). Keep the code as is (the frontend uses this API 15 times per day), but in the long run, set `failed_stage` to `null` for non-failed tasks, which will change the existing response and requires confirmation from the frontend team that `controller-overview.ts` does not depend on it.
- **Severity:** Medium

### 9. Conflicting and Incomplete Documentation for Translation APIs

- **Location:** `backend/api/docs/api-spec/translation-diagnostics.md:11,29,188-250`; `docs/api/08-调试诊断/02-translation-debug.md`.
- **Current Situation:**
  - The statement "All four endpoints are job-local..." is inaccurate, as the documentation now lists 10 endpoints.
  - The "Raw Translation Item" section states that the payload shape is "the same as the saved translated item," but the actual response is `{job_id, item_id, page_idx, page_number, page_path, item}` (`views/translation.rs`'s `TranslationDebugItemView`), and the saved item is within the `item` field.
  - The "Replay Translation Item: Response Projection" section shows an example that is actually the response for GETting a single item, not for the replay operation. The actual replay response is in the next section (`{job_id,item_id,payload}`), and both sections have the title "replay."
  - The example schema name in the documentation is `translation_qa_v1`, while the Python side uses `translation_qa.v1` (`qa/models.py:13`).
  - `docs/api/08-…/02-translation-debug.md` does not mention `PATCH`, `revisions`, `translation-qa`, `layout-fit`, `refine`, or `quality`.
  - There is no documentation for the fields in `reports/quality`, `quality/items`, or `reports/usage` (only a directory listing; `usage` has a contract, and `quality` does not). The `?kind=layout|untranslated|qa|escalated[&page][&severity][&offset][&limit]` parameter for `quality/items` is only documented in the `///` comments of the handling function, and it is noted that `severity` only applies to `kind=qa` and is silently ignored for other kinds.
  - The help text in `replay_translation_item.py:369` still refers to the old address `PATCH translation/items/:item_id`.
- **Problem:** Users reading the documentation may parse the data based on the incorrect shape, and new APIs are impossible to find documentation for.
- **Recommendation:** Correct the issues mentioned above in `translation-diagnostics.md`; create a new page in `docs/api` for `quality`, `quality/items`, and `usage`.
- **Severity:** Medium

### 10. Loose Query Parameter Handling in Translation List API and Inconsistent Strictness with `quality/items`

- **Location:** `views/common.rs:136-152` (no `deny_unknown_fields`) vs. `routes/jobs/reports.rs`'s `QualityItemsParams` (has `deny_unknown_fields`).
- **Current Situation:** `/reports/quality/items?kind=qa&unknown=1` returns a 400 error (tested in `api_tests/quality.rs:47`), while `/translations?finalstatus=failed` (misspelled) is silently ignored and returns all results. In the filtering of `/translations`, `final_status`, `error_type` are matched exactly (case-insensitive), `route` is matched as a substring, `q` is matched as a substring, and `page` is a 1-based page number. This semantics is only documented in the code, while the documentation only lists the parameter names.
- **Problem:** Spelling a parameter name results in a "normal-looking" full result set, which can be misleading during debugging.
- **Recommendation:** Add `#[serde(deny_unknown_fields)]` to `ListTranslationItemsQuery`, and document the matching method for each filtering parameter.
- **Severity:** Low

### 11. Optional Concurrent Control for PATCH Operations, and Lack of "Current Generation" Information

- **Location:** `views/translation.rs` (`ReviseTranslationItemRequest.expected_generation: Option<u64>`), `translations/edits.rs:37-58`.
- **Current Situation:** `expected_generation` is optional, meaning "last write wins." If included, the caller needs to know the checkpoint's generation, but this information is not available in the following read APIs: `GET /translations`, `GET /translations/:item_id`, and `GET …/revisions`. The responses do not contain the generation (the `revisions` records contain `generation` and `previous_generation`, but these fields are empty for new tasks without revisions). The generation can only be obtained from the response of the last PATCH operation or from the real-time translation API.
- **Problem:** Multiple callers (web editor, terminal agent, refinement) modifying the same item simultaneously can render optimistic locking ineffective, and it is impossible to use it before the first modification. There are existing protections: a 409 `job_running` is returned if the task is running (queued/running); the Python side has a checkpoint file lock; and the same text returns `changed:false`. Therefore, the real risk is that "two people modify the same item sequentially, and the latter overwrites the former."
- **Recommendation:** Add a `generation` field (current checkpoint generation) to the response of `GET /translations/:item_id` or add a `current_generation` field to the `revisions` response. Document that agents should include `expected_generation`. Only add a new field.
- **Severity:** Low

### 12. Implementation Details: Two APIs Read Large Files Asynchronously, Unused Parameter, and Missing Comments

- **Location:** `backend/api/src/routes/jobs/reports.rs:81` (`_headers: HeaderMap`), `:70-109`.
- **Current Situation:** The module header comment states that "most of the reports read are from the task directory and are placed in a blocking thread," but only `quality`, `quality/items`, and `usage` use `blocking(...)`. `translation`, `translation-qa`, `layout-fit`, `refine`, `failure`, and the entire `translations` are read in an async thread using `std::fs::read_to_string` + parsing + sanitization (the reports are a few hundred KB, and the comment in `quality/mod.rs` mentions that each has "several hundred KB"; reading the manifest and all page files each time for the translation list and single item). `get_translation_diagnostics` passes an unused `_headers: HeaderMap`. The handling functions for `get_translation_diagnostics`, `get_translation_qa`, `get_fit_report`, `get_refine_report`, and `translations` are missing `///` comments.
- **Problem:** This can lead to blocking the asynchronous thread under concurrent development.
- **Recommendation:** Wrap these file reading calls in `blocking` as well, and remove the `_headers`.
- **Severity:** Low

### 13. Item Details and Revision History Always Scan All Page Files

- **Location:** `translations/item.rs:15-23`, `translations/revision.rs:211-246`.
- **Current Situation:** `GET /translations/:item_id` reads all page files using `load_manifest_pages` and then compares them one by one. `GET …/revisions` performs the same full scan (only to check if the item exists, discarding the result) and then reads the entire `revisions.v1.jsonl` to filter. When an agent checks each page individually, each call is O(entire book).
- **Problem:** Performance, not correctness. It is slower for larger books.
- **Recommendation:** Since the item ID is in the format `p003-b004`, you can infer the page number and only read that page. Change the existence check for revisions to use an index or only read the corresponding page.
- **Severity:** Low

## Things That Are Fine

- **Route Registration:** All 13 routes are in the `endpoints!` table, the address prefixes are consistent, `:job_id` and `:item_id` have consistent naming, `routes.txt` and `docs/api/00-接口目录.md` are consistent with the table, and all access levels are `signed`.
- **Query Parameter Naming:** `limit/offset/page` have the same meaning in the translation list and `quality/items`.
- **Sanitization:** `translation`, `translation-qa`, `layout-fit`, `refine`, single item, and replay all use `redact_json_value`, and there are tests for this (`translation_debug/diagnostics.rs`, `items.rs`, `replay.rs`).
- **Report Files:** Python uses `save_json_atomic` to write the reports (QA, fit, refine), so there is no risk of reading a partially written file.
- **PATCH Error Model:** The PATCH API has one of the best error models: `TranslationRevision` includes a structured `details.reason`; 422 validation failures, 409 for a running task/generation expired/source task owns the translation/read-only virtual task, all have tests (`translation_debug/revisions.rs`), the contract enumeration is consistent with Rust, request bodies have `deny_unknown_fields`, `translated_text`/`reason` length is checked in Rust first, and a new revision record is not added when `changed:false`.
- **Revision History:** The revision history returns a 404 for non-existent items, not an empty list (the reason is documented).
- **Translation Rewriting:** Translations are written back only to the task's own `translated/` directory, and a 409 `translations_owned_by_another_job` is returned if the agent tries to borrow translations from the source task, preventing silent changes to the source task.
- **Usage Contract:** The `usage` contract has field-by-field tests compared to the Rust type; `quality/items` has 400 tests for `kind` and `limit` out of bounds.
- **Data Consistency:** The same data does not have two separate implementations: the `QualitySummaryView` is an intentional projection of three reports, not a copy of the logic; the difference between `translation_item_id` (three digits) and `item_id` (four digits when reading page number) is documented in the `QualityItem` comment.
- **No "Zero-Call API":** No APIs have been found that can be deleted because they are not used by any callers: the `translation-qa`, `layout-fit`, `refine`, `PATCH`, and `revisions` APIs, which are not used by the frontend, are used by the `retainpdf-agent` CLI and AI terminal agent (they are on the white list for `agent_capabilities`); `replay` is not on the whitelist and is only called by the frontend. The APIs listed as having zero calls are only unused due to not being triggered.
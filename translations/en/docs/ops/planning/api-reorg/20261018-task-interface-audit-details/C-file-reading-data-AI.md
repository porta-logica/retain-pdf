> English translation of [docs/ops/planning/api-reorg/20261018-任务接口审计明细/C-文件阅读数据AI.md](../../../../../../../docs/ops/planning/api-reorg/20261018-任务接口审计明细/C-文件阅读数据AI.md). The Chinese original is authoritative.

```
# Files, Reader, Data, AI Documentation (files + reader + data + ai)

Scope: `router/jobs/{files,reader,data,ai}.rs`, `routes/jobs/{files,reader,data,ai}.rs`, `routes/download_response/`, `retainpdf-jobs`'s `files/ downloads/`, `reader/`, `data/`, `ai/`, snapshot `file-responses.txt`, contracts `reader-data.v1`, `job-data.v1`. Read-only audit, no `cargo` builds, no modification of running services.

## API Overview

| Method | Endpoint | Handler | Return Type | Contract | Documentation | Caller | Calls Today |
|---|---|---|---|---|---|---|---|
| GET | /jobs/:job_id/files | `files::list_job_files` | `JobFilesView` (`{code,message,data}`) | `reader-data.v1` `JobFilesView`; `job_view_contract.rs:398` (pinned keys) | `docs/api/07-产物下载/01-下载总览.md`; `file-responses.txt` | frontend `packages/api/src/jobs-artifacts.ts:127`; `frontend-status-smoke.mjs:459` | 63 |
| GET | /jobs/:job_id/files/output/*name | `files::job_output_file` | File stream (`FileDownload`) | None (binary) | Same as above; `file-responses.txt` (header pinned) | frontend `reader/domain/dialog/runtime-port.ts:71,78`, `reader/shared/data/resource-resolver.ts:101`, `book-detail/domain/artifact-resources.ts:28`; AI service `backend/ai/retainpdf_ai/tools.py:102` (concatenates `ocr/images` link) | 8 |
| GET | /jobs/:job_id/files/pages/:page | `files::job_page_file` | JPEG stream | None | Same as above; `docs/core/api/index.md:625` | frontend `reader/shared/ai/answer-enhance.ts:229` | 1 |
| GET | /jobs/:job_id/files/internal/*name (admin) | `files::job_internal_file` | File stream | None | Same as above | Only `frontend-status-smoke.mjs:474,537`; 6 calls today, source not found in frontend code | 6 |
| GET | /jobs/:job_id/reader/markdown | `reader::get_markdown_document` | `MarkdownDocumentView` | `reader-data.v1` `MarkdownDocumentView` (fields match Rust, no dedicated tests) | `04-任务接口分类.md`; `api-spec/reader-read-model.md` | frontend `packages/api/src/jobs-artifacts.ts:140,149` (two functions are identical) | 17 |
| GET | /jobs/:job_id/reader/metadata | `reader::get_reader_metadata` | `ReaderMetadataView` | `reader-data.v1` (consistent, no dedicated tests) | Same as above | frontend `packages/api/src/reader.ts:16` | 10 |
| GET | /jobs/:job_id/reader/regions | `reader::get_reader_regions` | `ReaderRegionsView` | `reader-data.v1` (consistent, no dedicated tests) | Same as above | frontend `packages/api/src/reader.ts:7` | 12 |
| GET | /jobs/:job_id/data | `data::job_data_catalog_route` | `JobDataCatalogView` | `job-data.v1`; `data/tests.rs` only self-checks the registry | `docs/core/api/index.md §7.5`; a row in the classification table | `backend/api/src/bin/retainpdf-agent.rs:313` (agent CLI does not include `--dataset`); frontend has wrapper `packages/api/src/job-data.ts:49` but not called | 0 |
| GET | /jobs/:job_id/data/:dataset | `data::job_data_route` | `JobDataView` | `job-data.v1` (includes 400/404 explanation) | Same as above | frontend `quality-list-loader.ts`, `use-editorial-flow.ts:43`, `BookDetailTermsTab.tsx`, `reader/hooks/use-reader-revised-blocks.ts:32`; agent CLI `retainpdf-agent.rs:313` | 352 |
| GET | /jobs/:job_id/ai/reading-path | `ai::download_ai_reading_path` | Raw JSON file (no envelope) | None | A row in the classification table | None. Frontend has no `reading-canvas*`; AI service no longer allows agent to write it | 0 |
| GET | /jobs/:job_id/ai/canvas | `ai::download_ai_canvas` | Raw JSON file (no envelope) | None | A row in the classification table | None. (Same as above) | 0 |
| GET | /jobs/:job_id/ai/board | `ai::list_ai_board` | `AiBoardListing` (with envelope) | None | A row in the classification table | frontend `reader/ui/terminal-chrome.tsx:295` (4-second polling) | 0 (not opened today) |
| GET | /jobs/:job_id/ai/board/:name | `ai::download_ai_board_file` | File stream | None | A row in the classification table | frontend `reader/ui/board-html.tsx:44` | 0 |

## Issues

### 1. Translated page preview cache never expires and has `immutable` for one year.
- Location: `backend/packages/retainpdf-files/src/derived_artifacts/preview.rs:76`; `backend/packages/retainpdf-jobs/src/files/downloads/files.rs:38,330-350`; `backend/packages/retainpdf-jobs/src/files/downloads/catalog.rs:73-87`; `docs/core/api/index.md:640`
- Current Status: `ensure_page_preview` only checks `output_path.exists()`, the filename is `preview-translated-p0003-w1200-d0.jpg`, determined only by page number, width, and DPI. The response header is `Cache-Control: public, max-age=31536000, immutable` (in `file-responses.txt` for `files/pages/1.jpg`). The comparison PDF and Word use `cached_output_is_fresh` (which checks mtime), but only page previews and covers do not. No place found in the codebase to clear `preview-*.jpg` ( `grep "preview-"` only appears in generation and tests).
- Problem: Translated PDFs change (due to `relaunch_in_place`, rendering retries, re-rendering after translation), but the same URL still returns the old page image, with an old copy cached in the disk and browser. `immutable` prevents the browser from asking for the file for a year. The documentation states "the content at the same URL does not change," which is not true for translated pages (but is true for original pages). Inconsistency: authenticated content uses `public` while covers use `private`.
- Suggestion: Make translated page previews compare the `mtime` of `translated.pdf` (re-render if expired), change the response header to `private, max-age=…` with ETag validation (instead of `immutable`). Keep `immutable` for original pages (`/documents/:id/files/pages`). Impact on frontend: none (the URL does not change).
- Priority: High

### 2. Page number out of range returns 500, not 404.
- Location: `files.rs:325-345` (`JobFile::Page` branch only checks `page>=1`); `preview.rs:140-157` (Python script `page out of range` throws `RuntimeError`) → `preview.rs:169`'s `AppError::internal("failed to render page preview")`
- Current Status: `catalog.rs`'s `page_file` only rejects 0 and non-numeric values (snapshot shows 404). `pages/9999.jpg` starts a Python process, which results in a 500 `internal server error` if the script fails.
- Problem: Client errors (wrong page number) should be 4xx; 500 errors go to the error log and wastefully start a subprocess. The same rendering function is used for `/documents/:id/files/pages/:page`, resulting in the same problem.
- Suggestion: Before rendering, check the total number of pages (already calculated in `/files`) to see if the page number is within range. Return 404 `no such file: pages/N.jpg` if out of range, aligning with the error for `pages/0.jpg`. Add out-of-range cases to `file-responses.rs`. Impact on frontend: none (frontend only requests `1..page_count`).
- Priority: Medium

### 3. "Not ready" has five different variations in this group.
- Location: `files.rs:214-230,285-300,355-372`; `reader/markdown.rs:35`; `reader_regions/artifacts.rs:93-96`; `reader_regions/metadata.rs`; `data/mod.rs:560-583`, `data/api.rs:27-36`; `ai/documents.rs:57-59`; `ai/ai_board.rs:168-176`
- Current Status (same meaning: "task not finished/product not available"):
  - File export: 404, but the wording is inconsistent: `pdf not ready`, `translated pdf not ready`, `source pdf not ready`, `markdown not found`, `artifact not ready`; `all.zip` is **409** `job is not finished successfully` (two entries side-by-side in `file-responses.txt`).
  - `reader/markdown`: 404 `markdown not found`.
  - `reader/regions`: Returns **200 + empty items** if no normalized document (clients can't distinguish between "not ready" and "actually not available").
  - `reader/metadata`: **200**, `source`/`translated` is null; PDF cannot be opened returns 500 (`metadata.rs:27-29`).
  - `data`: File not found is **200 + `available:false`**; If the task has no output directory, it's a **404** `job has no output directory` (the contract only says 404 means "task or dataset not found").
  - `ai/reading-path`, `canvas`: 404; `ai/board`: **200 empty list**.
  - These situations are consistently `ready:false` in the `/files` listing, with no distinction.
- Problem: The frontend has to write separate logic for each endpoint to handle "not ready" (`fetchJobMarkdown` treats 404 as null, `regions` rely on an empty array, `data` relies on `available`).
- Suggestion: Don't force a single unified representation (empty list/`available:false` is convenient for polling). But at least: ① unify the wording for file export "not ready" to `<name> not ready`, change `all.zip` to 404 (or 409, choose one, and regenerate `file-responses.txt` after the change); ② for `reader/regions`, if there's no normalized document *and* no translation list, either return 404 or add a `ready` field (only add, don't change); ③ change the "no output directory" in `data` to 200 with `available:false`, consistent with the contract; ④ write the agreement in `docs/api/00-约定`. Impact on frontend: If `all.zip` changes to a different status code, the frontend code that handles 409 needs to be updated (not checked comprehensively).
- Priority: Medium

### 4. `ai/reading-path` and `ai/canvas` have no callers and should be disabled.
- Location: `router/jobs/ai.rs`; `routes/jobs/ai.rs:20-40`; `retainpdf-jobs/src/ai/documents.rs`; `retainpdf-core/src/storage_paths/constants.rs:12-15`; `ai/ai_carryover.rs` (carryover logic still has them)
- Current Status: The frontend `frontend/web/src/features/reader/domain/` only has `board.ts`, `board-html.ts`, etc., but no `reading-canvas*`. `git log` shows that `bd088531` and `92231982` removed the reading path and canvas. Searching the entire codebase (frontend, backend/ai, backend/cli) for `reading-path` and `ai/canvas` only finds `backend/ai/tests/test_fx_workspace.py:252-281` (which uses a glob `reading-canvas*.ts` to find non-existent frontend files) and comments. The AI service's generated agent instructions (`fx_workspace.py`) only tell the agent to put files in `./board/`. The gatekeeper tests in `documents.rs` are still guarding for these two products.
- Problem: These two endpoints are alive but have no readers or writers; they return raw JSON files without an envelope, and don't validate, which is inconsistent with `ai/board` (which includes an envelope). The gatekeeper in `documents.rs` and the special handling in the carryover logic are for these two products.
- Suggestion: Change them to `closed` in the router (keep a line in `routes.txt` for record-keeping), delete the handler function, `routes/jobs/ai.rs:20-40` after observing for a version, delete `retainpdf-jobs/src/ai/documents.rs`, `retainpdf-core/src/storage_paths/constants.rs:12-15`, the gatekeeper, and the segment of code that uses the glob in `test_fx_workspace.py`. Delete two lines in `docs/api/01-任务/04-任务接口分类.md` for AI. Impact on frontend: none (nothing calls them); confirm that there's nothing else in `frontend/web/tests/reader` that reads these addresses (grep didn't find anything).
- Priority: Medium

### 5. `ai/board*` is a side-effecting GET that synchronously performs disk operations in an asynchronous thread.
- Location: `routes/jobs/ai.rs:41-58`; `retainpdf-jobs/src/ai/ai_board.rs:165-170,238-245`; `ai/ai_carryover.rs:65-80,200-269`; Compare `ai/downloads.rs:9-24` (`ai_document` uses `download_generation.run`)
- Current Status: `list_ai_board` and `download_ai_board_file` synchronously call internal functions like `read_dir`, `symlink_metadata`, and `canonicalize` in the async handler function, and also always run `carry_over_ai_workspace`: if the condition is met, it will `create_dir_all` and write a `.carried-from` marker, copying up to 500 files/64MB (`ai_carryover.rs:60-61`). The frontend `terminal-chrome.tsx:295` polls this list every 4 seconds.
- Problem: ① GET is not read-only (it creates directories, copies files); any probing triggers it. ② Copying 64MB happens on the tokio worker thread, which can block other requests. ③ `ai/reading-path` uses a blocking thread pool, which is inconsistent. The code comment itself admits "this code runs in a download request thread."
- Suggestion: Put both `board` handler functions into `download_generation.run` (or `spawn_blocking`); move the carryover to an explicitly triggered event outside the "reading path" (e.g., when opening a writing interface, or when the task is completed). GET should be read-only. Impact on frontend: none.
- Priority: Medium

### 6. `/data` doesn't recognize virtual task IDs for merged reading and doesn't check for old directory formats.
- Location: `retainpdf-jobs/src/data/api.rs:27-33`; Compare `retainpdf-api-base/src/job_loading/mod.rs:42-52` (`load_supported_job`); `api_tests/merged_reading.rs:218-249`
- Current Status: Other endpoints in this group (files, reader/*, ai/*) use `load_supported_job`, so virtual IDs like `merged-<document>-<fingerprint>` can read the merged reading, but old directory format tasks return 409. `/data` directly queries the table, so virtual IDs return 404 `job not found`, and old format tasks are read as usual.
- Problem: The reader calls `data/revisions` (from `use-reader-revised-blocks.ts:32`) in the merged reading view, which returns 404 (the frontend swallows the failure as "not found," so it's not obvious; the small marker for the revised block won't appear in the merged view).
- Suggestion: Use `load_supported_job` for `roots_for`. Let `load_virtual_job` handle virtual tasks (make sure virtual tasks have `translated`/`logs` directories; if not, set `available:false`). Impact on frontend: none (only makes the merged view display more data).
- Priority: Medium

### 7. There are several inconsistencies in the return shape of `/data:dataset`.
- Location: `retainpdf-jobs/src/data/mod.rs:320-340,575-585,655-693`; `routes/jobs/data.rs:34-39`
- Current Status: ① Paging only has `total/offset/limit`, not `has_more`; the `DocumentJobListView` (from `views/job_types.rs:612`) and other lists have `has_more`. ② When using `group_by`, `total` is the **number of rows after filtering**, while `offset/limit` is on the **grouping**, making it impossible to know if there are more groups. ③ When there's no group by, it returns both `rows:[]` and `groups:[]` (from `mod.rs:581-582`); when there is a group by, it only returns `groups`. ④ The `object` dataset returns `offset:0` but returns the requested `limit` unchanged. ⑤ Any unknown query parameters (including frontend/proxy-common `_=timestamp` for caching) return 400 for the field name (from `mod.rs:494-503`); the `files` group ignores unknown parameters.
- Problem: The contract `JobDataView` makes `rows/groups/object` optional, but the combinations are not stable; the paging format is different from other lists.
- Suggestion: Add `has_more` (add without changing); when using `group_by`, add `group_total` in addition to `total` (or change `total` to the number of groups, which needs frontend confirmation - the frontend only reads `groups` now, see `use-reader-revised-blocks.ts:23`); for unavailable cases, only return one of `rows` or `groups` depending on whether `group_by` is used; write the agreement in the `note` of the contract. Impact on frontend: adding a field has no impact.
- Priority: Low
```

### 8. Multiple Data Access Paths with No Standard Designation
- Location: `contracts/job-data.v1.schema.json` (datasets); `router/jobs/{progress,translations,reports,files}.rs`; `retainpdf-files/src/links.rs:11-26` (JOB_INTERNAL_FILES)
- Current Status: Addresses and data sources have been checked, but return shapes have not been compared individually.
  - Events: `progress/events`, `data/events`, `data/pipeline_events`, `files/internal/events.jsonl`.
  - Translations: `translations` (`/translations/:item_id`), `data/translation_items`, `files/internal/translation-manifest.json`, plus `reader/regions`'s `markdown/translated.text`.
  - Revisions: `translations/:item_id/revisions`, `data/revisions`.
  - Usage, Quality Assurance: `reports/usage` vs `data/token_usage`; `reports/translation-qa` vs `data/qa_violations`.
  - Original Markdown: `files/output/ocr.md` (original), `reader/markdown` (JSON view, two full copies: `content` and `content_with_absolute_image_urls`), `files/output/ocr.zip`. These are not duplicates and have different purposes.
  - Page Count: `files.pages.page_count` vs `reader/metadata.*.page_count` (the latter reads the PDF, the former reads the cache).
- Issue: New team members (and agents) don't know which path to use. The description of `data` is "new read requirements and registrations, no API," but the old API hasn't been deprecated, leading to potential inconsistencies.
- Recommendation: Add a section "Standard Entry Points for the Same Data" to `docs/api/01-任务/04-任务接口分类.md". Clarify: Lists/Filters/Grouping → `data`; Reading/Writing/Translating Individual Items → `translations`; Real-time data → `progress/*`; Original Files → `files/*` (`internal` is only for investigation). For overlapping datasets like `reports/usage`, `reports/translation-qa`, and `translations`, let the other auditors decide whether to merge them; our team will not make changes. Impact on frontend: None.
- Severity: Medium (design issue, no actual errors).

### 9. Inconsistent Meaning and Range of `dpi` and `width` Across APIs
- Location: `views/common.rs:153-170` (JobFilesQuery); `files.rs:67-86` (translated_docx is between 72-300; `page`'s dpi is capped at `min(300)`); `preview.rs:150-153`.
- Current Status: Both use the term `dpi`: For `translated.docx`, it's the clarity of the background bitmap, and values exceeding 72-300 are **silently truncated**. For `pages/N.jpg`, it's the rendering factor. When `dpi > 0`, `width` is **completely ignored**. A `dpi` of 10 will render a small image with 10 dpi and will not be truncated. For `docx` and `output/*`, `width` is silently ignored. Any combination of these three parameters results in a new file in the `artifacts/` directory (width 240-2400 × dpi 0-300 × number of pages), with no upper limit.
- Issue: Same parameter names with different meanings; Out-of-range values are silently truncated, making it impossible for callers to know the actual values used; Cache files can be created without limits.
- Recommendation: In the documentation, state that "dpi takes precedence over width" (`docs/api/07-产物下载/01-下载总览.md` already mentions "≤300" but doesn't mention the lower limit); Limit the dpi for page previews to 72-300; Or, keep only `width` (`dpi` is not currently used by the frontend: The frontend only uses `width=240`; `docx` includes `dpi` in `book-detail`, which needs frontend confirmation). The number of cache files can be limited by regularizing `width` to a few levels (e.g., 240/480/960/1200/1800/2400). Impact on frontend: Limiting the lower bound has no impact.
- Severity: Low.

### 10. Incomplete Contract Coverage and Lack of Testing
- Location: `contracts/reader-data.v1.schema.json`; `backend/api/src/api_tests/job_view_contract.rs:398`; `backend/contracts/check_parity.py:12-27`; `api_tests/jobs_reader/{regions,metadata}.rs`.
- Current Status: After manual comparison, the fields, required fields, optional fields, and Rust types of `JobFilesView`, `MarkdownDocumentView`, `ReaderRegionsView`, `ReaderMetadataView`, and `JobData*` are consistent, and no mismatches were found. However: ① Only `JobFilesView` has tests that "verify responses against the contract key by key". Tests for `reader/markdown`, `regions`, and `metadata` only test behavior, not contract compliance. Tests for `data` only verify registration form validation, not against the definition of `JobDataView`. ② The `AiBoardListing` (`schema`, `items[]`, `skipped`) in `ai/board` has no contract and no documentation (the classification table has only one row), and the frontend is manually parsing it (`board.ts`). ③ `check_parity.py`'s `CONTRACT_NAMES` is missing `job-data.v1.schema.json` and `token-usage.v1.schema.json` (currently, the content of these two directories is the same, which is a coincidence).
- Issue: If the contract or Rust types change, one side might drift without being tested, leading to errors.
- Recommendation: In `job_view_contract.rs`, add checks for the three reader views and `JobDataView` similar to `JobFilesView`. Create a small contract for `AiBoardListing` (can be merged into `reader-data.v1`); Add the missing files to `CONTRACT_NAMES`. Impact on frontend: None.
- Severity: Low.

### 11. Outdated or Missing Documentation
- Location:
  - `backend/api/docs/api-spec/reader-read-model.md:38`: States that `POST /jobs/{job_id}/reader/ai/chat` is a "legacy...endpoint" and that this route is not in `routes.txt` (our team only has 3 GET routes in the reader section).
  - `reader-read-model.md:28`: "Job file list" only lists `name/url/content_type/ready/on_demand/size_bytes`, missing `updated_at` and `stage` (`docs/api/07-产物下载/01-下载总览.md` includes these).
  - No documentation pages exist for `/data`, `/reader/*`, or `/ai/board`: `data` is only mentioned in `docs/core/api/index.md` §7.5, and `reader/*` and `ai/*` only have a single row in the classification table.
  - Outdated paths in code comments: `routes/jobs/ai.rs:3-4,31-32` states "see services/jobs/downloads/ai_board.rs" (now `retainpdf-jobs/src/ai/ai_board.rs`); The comment in `reader/markdown.rs` states "absolute URL directly points to /markdown/images/<rel>" (now `files/output/ocr/images/`); The header comment in `ai_board.rs` says it's "the first endpoint to receive file names from the caller" (`files/output/*name` and `internal/*name` also receive names); `catalog.rs` uses `render` as an example for `stage`, but the actual value is `rendering`.
- frontend: `reader/shared/data/reader-regions.ts:379-380` and `answer-enhance.ts:291` still support the old prefix `/markdown/images/`, with a comment stating "before backend links were changed", but the backend has already returned the new prefix.
- Recommendation: Correct the two places in `reader-read-model.md`; Add a page for "reading, data, and AI publications" that describes the returns; Update comments. The two frontend compatibility code snippets can be deleted. Impact on frontend: Only deleting dead code, optional.
- Severity: Low.

### 12. Minor Hardening/Cleanup for File Exports
- Location: `files.rs:361-368`, `catalog.rs:100-110`, `job_helpers.rs:16-21`, `catalog.rs:30,73-87`.
- Current Status:
  - All file responses lack `X-Content-Type-Options: nosniff` (no such header anywhere). The type of `ocr/images/*` is directly guessed by the file extension (`mime_guess`), which could be any file in a provider zip archive, not limited to image extensions. For `ai/board`, while SVG is explicitly disallowed and HTML/PDF attachments are forced, `text/plain` and `json` also lack `nosniff`.
  - The 404 message for `stream_file` is `file not found: <disk absolute path>` (`job_helpers.rs:17-20`), which is not masked like Internal errors. A NotFound error only occurs if the path is not a file after `is_file` has been checked, which only happens for race conditions or un-prechecked paths.
  - The 409 "artifact is a directory..." branch for the `Registered` branch is actually unreachable: all 14 items in `JOB_INTERNAL_FILES` are files, not directories.
  - The 400 branch for `PagePreviewQuery.kind` and `preview_kind` is unreachable for task interfaces ( `page_file` is fixed to `translated`) and only used for book original pages.
  - `ocr.zip` and `all.zip` are by default `Content-Disposition: inline`, which browsers actually download (the behavior is correct), but it doesn't match the约定 with `?download=1` (the snapshot shows `inline; filename="…markdown.zip"`).
- Recommendation: Add `nosniff` globally; Only allow image extensions for `ocr/images`; Don't include the path in 404 messages; Remove the unreachable branches. Impact on frontend: None.
- Severity: Low.

### 13. Inconsistent Meaning of Path Parameter `:page` and `source.url`
- Location: `router/jobs/files.rs:14` (`files/pages/:page`, value is `3.jpg`) vs `router/jobs/progress.rs:15` (`progress/pages/:page`, value is `3`); `catalog.rs:200-205` (`source.url` uses an empty string to represent "none"); `board` entries for `size/modified_ms` vs list entries for `size_bytes/updated_at`; `ai_board.rs:56`'s `schema: "retainpdf_ai_board_v1"` vs the value written in the frontend tests (`reader-board-html.test.mjs:125`).
- Current Status/Issue: The same parameter name has different meanings (one includes `.jpg`, the other doesn't); "no address" is represented as `""` in `/files.source.url`, but as `null` in the details page's `cover_url`; The size and timestamp fields in the board entries have different names and formats (milliseconds vs ISO `updated_at`) compared to the `/files` entries; The `schema` string style is inconsistent with the `xxx.v1` style used in the contracts.
- Recommendation: Change `source.url` to `null` (the contract has relaxed `url` to `string|null`, and the frontend's `jobFilesToArtifactManifest` needs to handle null, so this needs confirmation); Add `size_bytes` and `updated_at` to the board entries (keep the old fields); Don't change `:page` (the address is already public), but mention it in the documentation. Impact on frontend: Adding fields has no impact; Before changing `source.url` to null, the frontend needs to update `jobs-artifacts.ts` to handle the null value.
- Severity: Low.

### 14. Redundant Implementations
- Location: `reader/markdown.rs:171-210` and `reader/reader_regions/artifacts.rs:259-275` both have a `url_path_escape` function, with the former decoding one layer of percent signs before encoding, while the latter does not; `routes/jobs/data.rs:14-20` has a self-contained `blocking` helper function, while other processing functions in the same team use `run_job_query`/`run_job_query_once`; `frontend/packages/api/src/jobs-artifacts.ts:138-155`'s `fetchJobMarkdown` and `fetchJobMarkdownDocument` are identical line by line.
- Issue: The same image file will result in different URLs in `reader/markdown` (decoding one layer) and `reader/regions.asset_urls` (not decoding) if the filename contains a `%` character.
- Recommendation: Create a public function (place it next to `retainpdf-files/src/links.rs` to unify it to "original encoding, no decoding" because the paths come from real filenames on disk); Use `run_job_query` for `data`. Impact on frontend: None.
- Severity: Low.

## No Issues

- The routing registration table (`endpoints!`) is consistent with `routes.txt`; All 13 interfaces are in the correct category, and there are no top-level `/jobs/:id/<name>` routes left.
- The status codes and headers for the `files` group are fixed by `file-responses.txt`: The file name is case-sensitive; `internal/layout.json` and `pages/0.jpg` both return 404; Out-of-range Markdown image paths return 400; `?download=1` switches to `attachment`; `Accept-Ranges`, ETag, Last-Modified, and Range are all handled uniformly by `stream_file`; `Content-Disposition` uses `filename` and `filename*`, with correct escaping.
- The filename whitelist for `ai/board`, the prevention of symlinks, the requirement that parsed files remain in the directory, the disallowing of SVG, and the forced HTML/PDF attachments all have tests (`ai_board.rs`'s `tests`).
- The `ready`, `on_demand`, `size_bytes`, `updated_at`, and `stage` fields of `JobFilesView` are completely consistent with the contract `JobFileEntryView` and have key-by-key tests; When `internal` is not visible to administrators, the fields do not appear, and the contract also makes them optional.
- The sorting for `reader/regions` and the path checking for `asset_urls` ( `markdown_asset_relative_path` has a test to prevent `..` and absolute paths) are working correctly.
- The registration form validation, equivalent filtering, `group_by`, sorting, pagination, and caching based on mtime are all tested for `data`; Error differentiation: 404 for unregistered datasets, 400 for unregistered fields/fields that cannot be filtered/incorrect type/limit exceeded, and these are consistent with the contract; The CLI for agents and the parameters called by the frontend ( `fields`, `group_by`, `sort`, `offset`, `limit`) are the same.
- Internal errors are masked as "internal server error (ref …)" to prevent the disk path from being exposed to the client (`error.rs:455`).
- The query parameters in our team: `download`, `dpi`, `width` (for files) and `fields/group_by/sort/offset/limit` (for data) are all snake_case and are the same as `limit/offset` for `/translations`.
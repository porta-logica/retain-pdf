> English translation of [docs/api/01-任务/04-任务接口分类.md](../../../../../docs/api/01-任务/04-任务接口分类.md). The Chinese original is authoritative.

# Task Interface Classification

The interfaces under `/jobs/{job_id}` are categorized into 8 types based on "what questions they answer," with a fixed prefix for each type (as of November 3, 2026, there was a 9th type, AI, which has been removed; see "AI (Removed)" below). The "Old Address" column in the table below is for reference only:
These old addresses have all been removed since October 18, 2026, and requests will return a `404` error. Only the new addresses should be used.

The reasons for reorganizing are explained in [Task and File Interface Reorganization](../../ops/planning/api-reorg/20261015-Organize%20Job%20and%20File%20APIs.md).
A complete list of all interfaces is pinned in `backend/api/docs/routes.txt`.

| Category | Prefix | What Questions Does It Answer |
|---|---|---|
| Task | `/jobs`, `/jobs/{job_id}` | What tasks are available? How to create one? How to view one? How to delete one? |
| Action | `/jobs/{job_id}/actions/…` | What can be done with it? Perform an action. |
| Progress | `/jobs/{job_id}/progress/…` | How far has it progressed (while running)? |
| File | `/jobs/{job_id}/files/…` | What files have been generated? How to download one? See [Download Overview](../07-Artifact%20Downloads/01-Download%20Overview.md) |
| Report | `/jobs/{job_id}/reports/…` | What is the result? |
| Reader | `/jobs/{job_id}/reader/…` | What elements are needed for the reading page? |
| Translation | `/jobs/{job_id}/translations/…` | View each item individually. Manually edit. Re-translate an item. |
| Data | `/jobs/{job_id}/data/…` | General query. Retrieve a table by name. |

## Task

| Method | Address | Description |
|---|---|---|
| GET | `/jobs` | List tasks |
| POST | `/jobs` | Create a task |
| GET | `/jobs/{job_id}` | Task details |
| DELETE | `/jobs/{job_id}` | Delete a task and its associated OCR sub-tasks (the "book" is retained) (Added on October 19, 2026; the old address for deleting a book from the bookshelf, `DELETE /library/books/{job_id}`, was removed on October 22, 2026). See [Delete Task](05-Delete%20a%20Job.md) |

## Action

| Method | New Address | Old Address (Removed) | Description |
|---|---|---|---|
| GET | `/jobs/{job_id}/actions` | `/stage-actions` | What actions are currently available? See [Stage Action List](../06-Stage%20Operations/01-stage-actions.md) |
| GET | `/jobs/{job_id}/actions/resume` | `/resume-plan` | Where will the resumption begin? See [Resuming, Canceling, and OCR Ambiguity Resolution](../06-Stage%20Operations/03-Resume,%20Cancel,%20and%20OCR%20Ambiguity.md) |
| POST | `/jobs/{job_id}/actions/resume` | `/resume` | Resume from the breakpoint |
| POST | `/jobs/{job_id}/actions/cancel` | `/cancel` | Cancel. See [Resuming, Canceling, and OCR Ambiguity Resolution](../06-Stage%20Operations/03-Resume,%20Cancel,%20and%20OCR%20Ambiguity.md#取消) |
| POST | ~~`/jobs/{job_id}/actions/rerun`~~ | `/rerun` | Old name for `actions/resume`. Marked as an old address starting on October 19, 2026, and removed on November 25, 2026 (returns 404). Use `actions/resume` instead. |
| POST | `/jobs/{job_id}/actions/retry-stage` | `/retry-stage` | Retry a specific stage. See [Retry Stage](../06-Stage%20Operations/02-retry-stage.md) |
| POST | `/jobs/{job_id}/actions/resolve-ocr-ambiguity` | `/ocr/resolve-ambiguity` | When OCR request results are uncertain, the user selects how to handle it. See [OCR Request Results are Uncertain](../06-Stage%20Operations/03-Resume,%20Cancel,%20and%20OCR%20Ambiguity.md#ocr-请求结果不确定) |

## Progress

| Method | New Address | Old Address (Removed) | Description |
|---|---|---|---|
| GET | `/jobs/{job_id}/progress/events` | `/events` | List of events. See [Progress Event Overview](../02-Progress%20Events/01-Event%20Overview.md) |
| GET | `/jobs/{job_id}/progress/stream` | `/live-events` | Real-time push (SSE) |
| GET | `/jobs/{job_id}/progress/layout` | `/live-translation/layout` | Side-by-side translation: layout |
| GET | `/jobs/{job_id}/progress/pages/{page}` | `/live-translation/pages/{page_idx}` | Side-by-side translation: single page (`{page}` and the old address `{page_idx}` have the same meaning) |
| GET | `/jobs/{job_id}/progress/editorial` | — (Added on October 30, 2026) | Editorial events from the translation agent. See [Editorial Events](../02-Progress%20Events/03-Editorial%20Events.md) |

## Report

| Method | New Address | Old Address (Removed) | Description |
|---|---|---|---|
| GET | `/jobs/{job_id}/reports/quality` | `/quality-summary` | Quality health check card |
| GET | ~~`/jobs/{job_id}/reports/translation-qa`~~ | `/translation/qa` | Translation quality assurance. See [Translation Report](../08-Debugging%20and%20Diagnostics/06-Translation%20Reports.md); removed on November 25, 2026. The content is read from `data/{dataset}` |
| GET | `/jobs/{job_id}/reports/translation` | `/translation/diagnostics` | Translation diagnostics. See [Translation Report](../08-Debugging%20and%20Diagnostics/06-Translation%20Reports.md) |
| GET | ~~`/jobs/{job_id}/reports/layout-fit`~~ | `/render/fit-report` | Layout and scaling. See [Translation Report](../08-Debugging%20and%20Diagnostics/06-Translation%20Reports.md); removed on November 25, 2026. The content is read from `data/{dataset}` |
| GET | ~~`/jobs/{job_id}/reports/refine`~~ | `/translation/refine-report` | Refinement report. See [Translation Report](../08-Debugging%20and%20Diagnostics/06-Translation%20Reports.md); removed on November 25, 2026. The content is read from `data/{dataset}` |
| GET | `/jobs/{job_id}/reports/failure` | `/diagnostics` | Reason for failure. See [Failure Structure](../08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md) |
| GET | `/jobs/{job_id}/reports/usage` | — | Model usage for this task. See [Model Usage](../11-Usage/01-Model%20Usage.md) (removed on November 14, 2026, added back on November 20, 2026) |

When not yet available (defined on October 19, 2026, see [Error Conventions](../00-Conventions/02-Authentication%20and%20Errors.md#还没产出404)):

- Original reports `translation-qa`, `translation`, `layout-fit`, `refine`: `404` + `error.details.reason = "not_ready"`,
  with the following messages: `translation-qa report not ready`, `translation report not ready`, `layout-fit report not ready`, `refine report not ready`.
- Summaries `quality`, `failure`: `200`, with `null` values for missing sections; `usage` returns `200` with an empty summary when there is no usage data.
- For tasks that do not exist, a standard `404` error is returned, without a `reason`.

On November 14, 2026, two unused endpoints were removed: the list of individual quality issues `reports/quality/items` (the same data can be retrieved using `data/{dataset}`, such as `qa_violations`), and the model usage for a single task `reports/usage` (added back on November 20, 2026, see [Adding Back Single-Task Usage](../../ops/planning/api-reorg/20261120-restore-usage-for-individual-tasks.md)). Before removal, the number of requests for these endpoints was 0 since October 18, see [Second Batch of Removed Endpoints](../../ops/planning/api-reorg/20261114-second-batch-of-interface-removals.md).

## Reading

| Method | New Address | Old Address (Removed) | Description |
|---|---|---|---|
| GET | `/jobs/{job_id}/reader/regions` | No change | Region positions on the reading page |
| GET | `/jobs/{job_id}/reader/metadata` | No change | Metadata for the reading page |
| GET | `/jobs/{job_id}/reader/markdown` | `/markdown/document` | JSON view of the original Markdown (image links have been replaced with absolute URLs) |

The `reader/markdown` endpoint returns `404` + `reason: "not_ready"` (`markdown not ready`) when the Markdown is not yet available.
The `reader/regions` and `reader/metadata` endpoints are summary endpoints and return `200` (empty `items`, `source`/`translated` are `null`) even when not available.
The endpoint `reader/regions/{item_id}` (added for Studio on November 1, 2026) was removed on November 14, 2026: Studio no longer integrates with RetainPDF, so there are no callers.
The `reader/regions` endpoint includes an ETag (starting on November 3, 2026): if the `If-None-Match` header is provided and the content has not changed, a `304` response is returned. See [Reading Interface](../12-Reading/01-Reading%20API.md).

## Translation

See [Translation Debug API](../08-Debugging%20and%20Diagnostics/02-translation-debug.md).

| Method | New Address | Old Address (Removed) | Description |
|---|---|---|---|
| GET | `/jobs/{job_id}/translations` | `/translation/items` | List of translation items |
| GET | `/jobs/{job_id}/translations/{item_id}` | `/translation/items/{item_id}` | A single translation item |
| PATCH | `/jobs/{job_id}/translations/{item_id}` | `/translation/items/{item_id}` | Manually edit a translation item |
| GET | `/jobs/{job_id}/translations/{item_id}/revisions` | `/translation/items/{item_id}/revisions` | Revision history |
| POST | `/jobs/{job_id}/translations/{item_id}/replay` | `/translation/items/{item_id}/replay` | Re-translate an item |

## Data

| Method | Address | Description |
|---|---|---|
| GET | ~~`/jobs/{job_id}/data`~~ | Lists the available data tables; removed on November 25, 2026. Dataset registration is defined by the contract `job-data.v1` |
| GET | `/jobs/{job_id}/data/{dataset}` | Query a table by name (fields, filtering, grouping, pagination) |

The `data` and `reports/quality` endpoints use the same method as other read interfaces: they recognize merged task IDs (e.g., `merged-<document>-<fingerprint>`). Datasets in the merged directory that are not available have `available: false`. Datasets that are not available have `null` reports. Tasks with old directory formats return `409`.
When a task has not yet produced an output directory (queued or not yet started), `data` has `available: false` for each dataset, and `data/{dataset}` returns an empty result. `reports/quality` has `null` values for each section and returns `200` (before October 19, 2026, it returned `404 job has no output directory`).

## AI (Removed)

The endpoints `GET /jobs/{job_id}/ai/board` and `GET /jobs/{job_id}/ai/board/{name}` were removed along with RetainPDF's own AI service on November 3, 2026, and now return `404` (only Studio's AI was kept at that time; Studio no longer integrates with RetainPDF starting on November 6, 2026). Files that were previously written to the `ai/board/` directory within a task are still stored on disk but are no longer accessible via an interface.

## Removed Aliases

- Links in the response have been updated to the new addresses (fields remain the same): `actions.cancel`, `actions.rerun` (removed on November 25, 2026, use `actions.resume`), `links.events_*`, `links.cancel_*`, links to stage actions, and links to files and Markdown (see [Download Overview](../07-Artifact%20Downloads/01-Download%20Overview.md). The links for the artifact list `/artifacts` and artifact manifest `/artifacts-manifest` have also been updated to `/files` (the fields remain the same, and the returned structure is that of `/files`; see [Artifact Manifest Links Changed to File List](../../ops/planning/api-reorg/20261017-change-artifact-manifest-links-to-file-list.md).
- The group of aliases `/ocr/jobs/…` (tasks that only perform OCR) were removed on October 18, 2026. Creating an OCR task now involves first `POST /uploads` and then `POST /jobs` (with `workflow: "ocr"` and `source.upload_id`). The list, details, events, cancel, and files now use the above `/jobs/{job_id}/…`. See [OCR-only Tasks](../03-OCR/02-OCR-Only%20Jobs.md).
- A record of the removal of all 58 old addresses is available at [Removed Old Addresses](../../ops/planning/api-reorg/20261018-remove-old-URLs.md).
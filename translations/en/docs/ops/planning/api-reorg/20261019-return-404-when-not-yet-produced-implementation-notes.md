> English translation of [docs/ops/planning/api-reorg/20261019-还没产出返回404实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261019-还没产出返回404实现记录.md). The Chinese original is authoritative.

# Implementation Record: Returning 404 "not_ready" for Resources Not Yet Available

> Date: 2026-10-19
> Branch: `fix/not-ready-404`
> Source of Rules: [Rules and Conventions for Task Interfaces](20261019-task-interface-rules-and-removals.md) item 2; Source of Issue: [Task Interface Audit](20261018-task-interface-audit.md) section 2, item 2 (details C3, D2).
> Location of Update: [`docs/api/00-约定/02-认证与错误.md`](../../../api/00-Conventions/02-Authentication%20and%20Errors.md#还没产出404)

## Implementation

- **Base Package:** Added `AppError::not_ready(name)`: returns `404`, `error.details.reason = "not_ready"`, `message = "<name> not ready"`. The `is_not_ready()` function handles this for list-based interfaces, returning an empty list. If a task does not exist, it returns a standard `404` through `load_supported_job`, without the `reason`.
- **`<name>`:** Uses the external name: For file outputs, the filename from the URL (e.g., `translated.pdf`, `ocr.md`, `all.zip`, filenames under `internal/`). For reports, the report name from the URL (e.g., `refine report`, `layout-fit report`). When the input is missing, the message indicates the missing input (e.g., for a missing PDF, the message is `source.pdf not ready`). Task IDs are no longer included in the message, as they are already present in the URL.

## Before and After

| Interface | Scenario | Before | After |
|---|---|---|---|
| `files/output/translated.pdf`, `pages/N.jpg` | No translated PDF | `404 pdf not ready: <id>` / `translated pdf not ready: <id>` | `404 not_ready translated.pdf not ready` |
| `files/output/side-by-side.pdf`, `translated.docx` | Missing source PDF / translation / output directory | `404 source pdf not ready: <id>` etc. | `404 not_ready source.pdf / translated.pdf / translated.docx not ready` |
| `files/output/ocr.md`, `ocr.zip` | No Markdown | `404 markdown not found: <id>` / `markdown not ready` / `markdown bundle not found` | `404 not_ready ocr.md not ready` (If the zip file is not registered, use `ocr.zip not ready`) |
| `files/output/ocr/images/…` | No image directory | `404 markdown images not found` | `404 not_ready ocr/images not ready`; If the directory exists but the images are missing, it's a regular `404` |
| `files/output/all.zip` | Task not successful | **409 job is not finished successfully** | `404 not_ready all.zip not ready` |
| `files/internal/<name>` | Not registered / not ready | `404 artifact not found: <id>/<key>` / `artifact not ready: …` | `404 not_ready <name> not ready` |
| `reader/markdown` | No Markdown | `404 markdown not found` | `404 not_ready markdown not ready` |
| `reports/translation`, `translation-qa`, `layout-fit`, `refine` | No report file | `404 … not found: <id>` | `404 not_ready translation report / translation-qa report / layout-fit report / refine report not ready` |
| `translations/{item}`, `…/revisions`, `PATCH`, `replay` | No translation manifest | `404 translation manifest not found` / `job root not found` | `404 not_ready translation manifest not ready` |
| `translations` (list) | No translation manifest | **404 translation manifest not found** | **200 Empty List** |
| `reports/quality`, `quality/items` | Task has no output directory (queued) | **404 job has no output directory** | **200**, each section null / empty list |
| `data`, `data/{dataset}` | Task has no output directory (queued) | **404 job has no output directory** | **200**, `available: false` |

Summary-type endpoints that were already returning 200 with empty values: `reports/usage`, `reports/failure`, `files`, `reader/regions`, `reader/metadata`, `ai/board`.

## Trade-offs

1. **If the original source document is not on disk, it still returns a regular 404, without `not_ready`** (e.g., `/documents/:id/files/…`, `/documents/:id/reading`).  The original source document should be available upon upload; if it's missing, it's considered lost. Including `not_ready` would lead the client to believe it will be available soon, causing continuous polling.
2. **The `progress/layout` and `progress/pages/:page` endpoints remain unchanged.** `progress/layout` returning `409 LIVE_TRANSLATION_LAYOUT_NOT_READY` is inconsistent with this rule (404). However, the frontend determines whether to retry based on these `error.code` values, so this is noted for tracking, and the code is not changed. If unification is desired, a separate branch will be created and discussed with the frontend team.
3. **Incorrect names still return a regular 404:** A missing filename, dataset, item, page number, or image file indicates "not found," not "not ready yet."
4. **The translation list is changed to return 200 with an empty list:** According to the rules, lists are considered summary endpoints. The frontend `fetchTranslationItems` already treats 404 as an empty list, so returning 200 with an empty list provides the same result.
5. **Only three status codes were changed:** `all.zip` changed from `409` to `404`; the translation list and quality/data endpoints changed from `404` to `200` when the task is queued. All other endpoints that previously returned `404` now have `details` with the `reason` and `message` updated. The frontend does not use these English messages to determine the action, as verified with `git grep`.

## URLs Encountered by the Reader

When the reader opens the entire book (with only the document route), loading the task resources and receiving a 404 is treated as "the task is gone" and returns the original document (in `frontend/packages/reader/src/hooks/reader-session/session-load-plan.ts` within `isStaleDocumentJobFailure`). This implementation does not change any of the URLs encountered by the reader from non-404 to 404:

| URL | Before | After | reason |
|---|---|---|---|
| `GET /jobs/:id` | `404` (task does not exist) | No change | N/A |
| `GET /jobs/:id/files` | `200` | No change | — |
| `GET /jobs/:id/reader/regions` | `200` | No change | — |
| `GET /jobs/:id/reader/metadata` | `200` | No change | — |
| `GET /jobs/:id/reader/markdown` | `404` | `404` | `not_ready` if not available; `404` if the task does not exist |
| `GET /jobs/:id/files/output/ocr.md` | `404` | `404` | `not_ready` if not available; `404` if the task does not exist |
| `GET /jobs/:id/files/output/ocr/images/…` | `404` | `404` | `not_ready` if the image directory is not available; a regular `404` if the directory and images are missing |
| `GET /jobs/:id/files/output/translated.pdf` | `404` | `404` | `not_ready` if not available; `404` if the task does not exist |
| `GET /documents/:id/files/source.pdf` | `404` | No change | N/A |
| `GET /documents/:id/reading` | `200` / `404` | No change | N/A |
| `GET /jobs/:id/progress/layout` | `409 LIVE_TRANSLATION_LAYOUT_NOT_READY` | No change | — |
| `GET /jobs/:id/progress/pages/:page` | `404 LIVE_TRANSLATION_PAGE_NOT_COMMITTED` | No change | — |
| `GET /jobs/:id/ai/board`, `ai/board/:name` | `200` / `404` | No change | N/A |

The frontend needs to update `isStaleDocumentJobFailure`:  Do not treat as "task is lost" if the status code is `404` and `error.details.reason === "not_ready"`.

## Testing

- `retainpdf-api-base`: `not_ready_is_a_404_with_reason_and_uniform_message`.
- rust_api `api_tests::not_ready` (previously ran on the old code and showed 3 failures; the "task does not exist" test was already green):
  - `raw_files_and_reports_of_an_existing_job_are_404_not_ready`: 17 endpoints (output, pages, internal, reader, reports, translations).
  - `a_job_without_an_output_directory_is_also_not_ready`: Tasks in a queued state with no output directory.
  - `a_missing_job_is_a_plain_404_without_reason`: 17 endpoints; returns `404` with an empty `details` object when the task does not exist.
  - `summaries_and_lists_stay_200_with_empty_values`: Returns `200` with empty values for lists, quality, data, usage, failure diagnosis, and reader regions for both running and queued tasks.
- `file-responses.txt` was regenerated: `all.zip` changed from `409` to `404`; error messages now include `reason` for `not_ready`; three new `not_ready` test cases were added (`ocr.md`, `pages/1.jpg`, `internal/normalized-document.json`).
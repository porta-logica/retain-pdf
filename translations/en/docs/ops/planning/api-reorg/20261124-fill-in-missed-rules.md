> English translation of [docs/ops/planning/api-reorg/20261124-规矩漏网补齐.md](../../../../../../docs/ops/planning/api-reorg/20261124-规矩漏网补齐.md). The Chinese original is authoritative.

# Filling in the Gaps in the Rules

> Date: 2026-11-24
> Branch: `fix/api-rule-gaps`
> Cause: Based on the four rules defined for task APIs and the actions taken to remove or retain certain data (see [Task API Rules and Data Management](20261019-task-interface-rules-and-removals.md)), several inconsistencies were identified during audits. This change focuses on addressing these gaps, adding functionality where missing, and leaving existing functionality unchanged.

## Changes Made

### 1. Adding `reason` to 409 Errors

| Location | Before | After |
|---|---|---|
| `PUT /documents/{document_id}/translation-version` - Selecting a hidden version (`retainpdf-library/src/versions.rs`) | 409, `details` is `{}` | 409 + `version_hidden` |
| `GET /jobs/{job_id}/files/internal/{name}` - Registered artifact is a directory (`retainpdf-jobs/src/files/downloads/files.rs`) | 409, `details` is `{}` | 409 + `artifact_is_directory`.  The `internal/` paths that are now exposed are files, which is the normal case. This is a fallback for exceptional situations. |
| `retry-stage stage=translation` - Restoring OCR sub-task artifacts for failed books, CAS failure during write back (`retainpdf-jobs/src/actions/streamed_ocr_artifacts.rs`) | 409, `details` is `{}` | Same two types of responses as a retry:  "job_active" if the task is already queued or running; "stale_resolution" if the task is in a terminal state but not the one that was read. Uses the existing two values, which the frontend `ACTION_CONFLICT_MESSAGES` already recognizes. |

The reasons for these errors are documented in the [Authentication and Errors](../../../api/00-Conventions/02-Authentication%20and%20Errors.md) section (two lines added to the task operation table, and a new section "Other 409 Reasons" added).

The following 409 errors, which are outside the scope of this audit and were not addressed in this change (to be addressed later), still return `{}` in the `details` field: `job_loading` for old tasks, the event source in `progress/event_feed/files.rs` is not a file, the specified `job_id` when creating a task already exists (`submit.rs`), several places in the model request interface (`model_requests_api.rs`), and tag name conflicts (`library/src/tags.rs`).

### 2. Error Messages for Invalid Request Bodies No Longer Echo Values

For `POST /jobs` (`routes/jobs/lifecycle.rs`) and resuming/rerunning (`routes/jobs/actions.rs`), the `Value` or raw bytes are first received, then parsed according to the type. Previously, the error message was `invalid job payload: {serde原文}`, which included the submitted value (e.g., `invalid type: string "…"`, `unknown variant …`).

For the `/translate` and `/ocr` endpoints for books (`retainpdf-library/src/views.rs`), the same code has been modified.

Now, a unified error `AppError::invalid_json_body(prefix, &serde error)` is used (from `retainpdf-api-base`), consistent with the `ApiJson` extractor:

- Unknown field: ``<prefix>: unknown field `x`, expected ... in the request body`` (only the field name is returned).
- Incorrect type, unrecognized enum value, or missing field: `<prefix>: request body does not match the expected schema`.
- Not JSON: `<prefix>: invalid JSON request body`.

The function that finds the "unknown field" string in the extractor has been moved to `retainpdf-api-base` as `unknown_field_detail` for reuse.

**The HTTP status code remains unchanged:** These errors still return 400. The extractor returns 422 for similar cases. Standardizing the status code to 13 is a future task.

### 3. Returning 400 for Unrecognized Query Parameters

Added `deny_unknown_fields`:

| Query Type | Used In | Recognized Parameters |
|---|---|---|
| `JobFilesQuery` | `/jobs/{job_id}/files/` (for `output/…`, `pages/…`, `internal/…`), `/documents/{document_id}/files/{name}`, `/documents/{document_id}/files/pages/{page}` | `download`, `dpi`, `width`, `watermark`, new parameter `version` |
| `DeleteJobQuery` | `DELETE /jobs/{job_id}` | `force` |
| `LiveTranslationEventsQuery` | `GET /jobs/{job_id}/progress/stream` | `after_seq` |

`ListJobsQuery` (`GET /jobs`) remains unchanged (as documented, this is deferred).

**Clients to check before tightening:** (2026-11-24, checked in `frontend/web/src`, `frontend/packages/*/src`, `frontend/desktop`, Python worker, CLI):

- File Export:
  - `frontend/packages/domain/src/job/file-paths.ts`: `jobOutputFilePath` includes `?download=1`; `documentSourcePdfPath` includes **`?version=<original version>`** (used by the reader in `session-helpers.ts` and `host/data.ts`). The backend previously ignored this and only used it for browser cache versioning (`retainpdf-library/src/media.rs` comment).  Strict enforcement would cause readers accessing the original document to receive a 400 error, so `version` is added as a recognized parameter (the backend still doesn't use it).
  - `frontend/web/src/features/book-detail/domain/word-export-settings.ts` includes `dpi`, and `artifact-resources.ts` includes `download=1`.
  - `frontend/packages/domain/src/job/actions.ts`'s `resolveJobMarkdownBundleAction` (called by `status-card-result-actions-view-model.ts`) adds `?include_job_dir=true` to the "Download Markdown" URL. Initially, the backend didn't return the fields used to construct this URL, leading to a dead end.  Review confirmed that the file manifest (`retainpdf-jobs/src/files/downloads/catalog.rs`'s `output/ocr.zip`, key `markdown_bundle_zip`) includes this field, and the frontend is still using it, so `version` is added as a recognized parameter (the backend still doesn't use it, and the zip doesn't include the task directory) to avoid a 400 error.
  - The backend constructs URLs that only include `download=1` (`retainpdf-files/src/links.rs`, `retainpdf-library/src/documents.rs`).
  - The `?k=` parameter in the desktop shell's local network sharing is stripped by the proxy layer (`frontend/desktop/src/main/lan-share.js`) and does not reach the backend.
  - The Python worker and CLI do not call the file export endpoint.
- Deleting Tasks: Only the client-generated `deleteJob` (`frontend/packages/api/src/generated/library-books.ts`) is used, and the query type `LibraryDeleteQuery` only includes `force`. The contract for `LibraryDeleteQuery` is updated to add `additionalProperties: false`.
- Live Translation Streaming: Only `frontend/packages/api/src/live-translation.ts` is used, and it only includes `after_seq` (resuming uses the `Last-Event-ID` header).

### 4.  Providing an Error Message Before Disconnecting Live Translation Streams

For `progress/stream` (`routes/jobs/progress.rs`), if the backend encounters an error while streaming, it previously only logged the error and disconnected the stream. Now, it first sends a message:

```text
event: error
data: <JSON envelope for the error>
```

before disconnecting. The `data` is the JSON envelope that would be returned for the error in a regular API call (including `code`, `message`, `error.code`, `error.http_status`, `error.details`, and `reason` if available). For 500 errors, only `error_id` is returned, and the reason is logged. This does not include an `id` field, so the client's resuming functionality will not be affected.

The `frontend/packages/api/src/live-translation.ts`'s `streamLiveTranslationEvents` only recognizes `translation_units_committed` and returns `null` for other event names, effectively skipping them. The stream then ends, and the frontend's loop in `use-live-translation.ts` will attempt to reconnect. Therefore, the frontend does not need to be changed and will not break.  If you want to display the reason, see the handover documentation.

### 5. Limiting the `limit` Parameter for Editorial Events

For `GET /jobs/{job_id}/progress/editorial`, the `limit` parameter was previously silently capped at 1-2000 and not echoed. Now, values outside this range (0 or greater than 2000) return a 400 error with the message `limit must be 1..=2000` (using the shared `checked_limit` function). The request is checked before reading the task. The actual applied value of `limit` is returned as a new field. Paging is still done with `after` / `next_after`, which are unchanged (and the frontend uses these).

Verification: The frontend only uses `useEditorialLive.ts`, which calls `fetchEditorialEvents` and only includes `after`, not `limit`, so it is not affected. The contract `job-events.v2` adds the required `limit` to `EditorialEventListView` and changes the range for `EditorialEventsQuery.limit` to 1..=2000. The frontend's `EditorialEventPage` type only uses the three old fields, so the new field does not cause issues.

## Not Implemented

- Unifying 400/422 (status code 13, user decision pending).
- The few 409 errors without a `reason` (see the end of section 1).
- Tightening the query parameters for `GET /jobs` (as documented, this is deferred).
> English translation of [docs/api/00-约定/02-认证与错误.md](../../../../../docs/api/00-约定/02-认证与错误.md). The Chinese original is authoritative.

# Authentication and Errors

## Authentication

In addition to the following, all endpoints require the following header:

```http
X-API-Key: your-api-key
```

- `GET /health`, `GET /ready` (also available on the second port);
- Login and registration: `GET /api/v1/auth/session`, `POST /api/v1/auth/login`, `POST /api/v1/auth/register`;
- Three internal endpoints of the model executor: `/api/v1/internal/model/jobs/{job_id}/requests…`. These require a capability token ( `Authorization: Bearer …`) that is only valid for a single job, and do not require the API key.

Authentication failures typically return `401` or `403`.

### AI-Specific Key (2026-11-25)

Another key is used for AI agents (`retainpdf mcp` tools, the built-in agent for reading pages and answering questions, and the command line's `--agent`). It is also placed in the `X-API-Key` header. It comes from two sources, and both are accepted:

- **Issued by the backend itself** (2026-12-01): in single-machine mode, the backend generates one on its first start and stores it in `<数据目录>/auth/agent-key` (data directory; directory 0700, file 0600, starting with `rpa_`).
  Each time the backend checks a key, it looks at whether this file has changed and rereads it if so: after `retainpdf agent key rotate` replaces it, the old key gets 401 immediately, no restart needed; if the file is deleted, this key no longer exists.
  Multi-user mode does not issue one. The key handed to the agent for reader-page questions: `RUST_API_AGENT_KEYS` if configured, otherwise this one.
- **Environment variable** `RUST_API_AGENT_KEYS` (comma-separated, optional).

Keys from both sources are treated the same:

- This key can only be used to access endpoints that have "agent" listed in the "who is using" section of the [endpoint directory](../00-API%20Index.md): listing books, reading a book, full-text search, retrieving a translated sentence, modifying a translated sentence, image of the original page, image of the translated page, and blocks in the reading page (`reader/regions`, starting 2026-11-25, for the built-in agent used for reading); starting 2026-12-01, also the job list, details, cancel, failure reason,
  downloading results, upload, changing the book title and reading status, and reading, writing and deleting tags and notes; starting 2026-12-02, also submitting translations and resuming, with page-quota accounting and suspension pending the user's approval when the quota is exceeded
  ([Jobs submitted by AI](../06-Stage%20Operations/04-AI%20Job%20Holds%20and%20Approval.md); the approval endpoint is not available to AI).
  A `403` error is returned for other endpoints, with `error.details.reason = "agent_key_not_allowed"`.  If the address does not exist, a `404` error is returned as usual.
- When modifying a translation (`PATCH /jobs/{job_id}/translations/{item_id}`), the `source` field must be set to "agent". Using any other value will result in a `403` error (`agent_source_required`). This allows distinguishing between edits made by humans and those made by AI in the revision history.
- The credentials are associated with the user of the local machine (there is only one user in the single-machine version). It cannot be the same as the main key; if it is, the backend will not start.  For non-loopback listening, it must also be at least 16 characters long.
- On the desktop version, this is just an extra layer: the agent and the user are the same system user, and the user can see the main key.  What truly prevents access is that the agent panel does not provide shell access, only the tools from `retainpdf mcp` (see [How AI Accesses Book Data](../../ops/planning/ai-data-access/20261124-How%20AI%20Accesses%20Book%20Data.md)).

When comparing keys, each key is compared byte by byte. The comparison time does not change based on the number of bytes that match (starting 2026-10-24; `rust_api` and `retain-jobsd` share `retainpdf-core`'s `api_key_matches`). Previously, there was a helper terminal handshake, which was removed along with the AI service on 2026-11-03. Request logs only record the method and path, not the query string.

## Request ID

Starting 2026-10-24, every response (successful, error, unregistered address, same on both ports) includes the `X-Request-ID` header. If the request includes an `X-Request-ID` that is 1-64 alphanumeric characters or `-_.:`, it is used as is (nginx can pass `$request_id`). If the request does not include this header or the value is invalid, the backend generates a 16-character hexadecimal value. This value is also included in the backend's request logs, so you can find the corresponding request by searching for it in the logs if you have a problem.

## Version and Security Headers

Starting 2026-11-24, every response (both ports, successful, error, preflight, unregistered address) includes the following:

| Header | Value | Description |
|---|---|---|
| `X-RetainPDF-Version` | Application version, e.g., `2026.11.23` | Same as `data.version` in `GET /health`, and the same source as the frontend's `APP_VERSION` (`RETAIN_PDF_VERSION`). |
| `X-Content-Type-Options` | `nosniff` | Instructs the browser to handle the content based on the `Content-Type` header, and not to guess the type. |
| `Referrer-Policy` | `no-referrer` | When opening a page from the backend (a file opened directly in the browser), the `Referrer` header will not be included. |

For responses containing file content (task files `/api/v1/jobs/{job_id}/files/...`, book files `/api/v1/documents/{document_id}/files/...`, page previews, glossary CSV exports), the following header is also included: `Content-Security-Policy: sandbox`. This opens the file in a sandbox in the browser, preventing script execution and same-origin restrictions.  This header is **not** included for PDF files: the built-in PDF viewer in Chrome and Electron cannot open files in a sandbox. Using `fetch`, `<img>`, or pdf.js to retrieve the file is not affected by this header. The `backend/api/docs/file-responses.txt` file contains a list of endpoints that include this header.

The web container (nginx) in the Docker environment adds `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin` (does not include the page address when navigating to external sites), and `Content-Security-Policy: frame-ancestors 'self'` (only allows same-origin pages to embed) to the page itself (see `ops/deployment/docker/nginx.conf.template`).

In single-machine mode, a `403` error ( `error.code = "FORBIDDEN"`, starting 2026-10-22) is returned if the origin and host are incorrect:

| Condition | `message` |
|---|---|
| The backend listens on a loopback address, and the `Host` header is not `localhost`, a literal IP address, or a hostname listed in the `RUST_API_ALLOWED_HOSTS` environment variable (to prevent DNS rebinding; a list is only checked when listening on a non-loopback address). | `request host is not allowed` |

Ordinary HTTP requests from origins not on the list will **not** return an error, but will not include CORS headers. See the rules in [Health Checks, Ports, and CORS](05-Health%20Checks%20and%20CORS.md#单机模式的来源和主机).

## Credential Fields

Task requests may contain credentials for downstream providers, such as:

- `ocr.mineru_token`
- `ocr.paddle_token`
- `translation.api_key`
- `ocr.options.credential` for command providers

The backend response will not echo these credentials in plain text. The frontend can only determine if they are configured by checking for boolean fields like `*_configured`.  The same applies to the credentials library (`/api/v1/credentials`): only metadata is returned. Previously, `GET /credentials?include_values=true` would return all credentials in plain text, but this was removed on 2026-10-22. Now, any query parameters will result in a `400` error. See [Credentials](../14-Credentials/01-Credentials.md) for information on how to create, reference, and inline credentials, and when to clear inline keys.

## Error Handling Principles

- HTTP status codes indicate request-level errors, such as authentication failures, invalid parameters, or missing resources.
- `job.status=failed` indicates that the task failed.
- Prioritize reading the `failure` or diagnostics endpoints to understand the reason for task failure, rather than inferring it from the `stage_detail`.

Common status codes:

- `400`: The request itself is incorrect: invalid fields, unsupported combinations, unrecognized fields in the request body, incorrect field types, or missing required fields. This is independent of the current status of the task; the same request will return 400 regardless of the task's status. Three cases where the request body cannot be parsed will include `error.details.reason` (see "Request Body Errors (400)" below).
- `401`: Missing or incorrect API key.
- `404`: The job, book, collection, or artifact does not exist. A `404` error is only returned if the record does not actually exist in the database; if the record exists but cannot be read (e.g., decoding error, library locked), a `500` error will be returned, and the error message will not indicate "job not found" or "document not found." For book library endpoints (`/documents`, `/collections`, book files, reading, coverage, usage, metadata suggestions), a `404` error is returned starting 2026-10-19 (previously, all read errors returned 404).
- `404`: If a task exists, but the original file or report has not been generated, a `404` error is returned, but with `error.details.reason = "not_ready"`.
- `409`: The request is valid, but the current state of the task or artifact does not allow the operation (e.g., task is running, artifact does not exist, the result is uncertain). `409` errors for task operations always include `error.details.reason` (see "Machine-Readable Reasons" below).
- `500`: Internal server error. The response does not include the reason, only an error code: `message` is `internal server error (ref <number>)`, and `error.details.error_id` is the same number. Use this number to search for the complete reason in the backend logs by searching for `error_id=<number>`.

## Division of Labor Between 400 and 409

The rules defined on 2026-10-19 apply to all endpoints:

- `400`: The request itself is incorrect: invalid field values, unsupported combinations (e.g., `create_new_job=false` used with `ocr`), unrecognized fields in the request body (misspelled fields will not be silently ignored). Query parameters on interfaces that have been tightened (see [Pagination](03-Pagination.md), section 5; book and collection library endpoints, searches also starting 2026-10-22) will also return a `400` error if they contain unrecognized parameters, with the message ``unknown field `<name>`, expected one of ... in the query string``. If the unrecognized parameter is in the request body, the message is ``... in the request body``. Only the field name is returned, not the value.
- Invalid field types, missing required fields, and unrecognized enumeration values also result in a `400` error (starting 2026-11-24; previously, many interfaces returned the `422 UNPROCESSABLE_ENTITY` status code, while a few interfaces returned `400`.
- If the request is valid, but the current status of the task or artifact does not allow the operation, a `409` error is returned. The same request may succeed if the status changes.
- The order of checking is as follows: first, check if the request is written correctly (400), then check the status (409). If a running task receives a request with an error, a `400` error is returned, not a `409` error.

## Request Body Errors (400)

Starting 2026-11-24 (rule #13, see [Unified 400 Errors for Request Bodies](../../ops/planning/api-reorg/20261124-standardize-invalid-request-bodies-to-return-400.md)): If the request body cannot be parsed, a HTTP `400` error is returned for any interface, regardless of the type of error. The envelope is a standard `400` error (top-level `code: 40000`, `error.code = "BAD_REQUEST"`), and `error.details.reason` indicates the type of error:

| `reason` | When | `message` (for interfaces using the `ApiJson` parser) |
|---|---|---|
| `invalid_json` | The JSON is not valid (syntax error, truncation) | `invalid JSON request body` |
| `unknown_field` | The request body contains fields that the interface does not recognize (misspelled fields will not be silently ignored) | ``unknown field `<name>`, expected one of ... in the request body`` |
| `schema_mismatch` | The JSON is valid, but the structure does not match the expected structure: incorrect field types, missing required fields, or unrecognized enumeration values | `JSON request body does not match the expected schema` |

```json
{
  "code": 40000,
  "message": "JSON request body does not match the expected schema",
  "error": {
    "code": "BAD_REQUEST",
    "http_status": 400,
    "details": { "reason": "schema_mismatch" }
  }
}
```

- For interfaces that parse the request body as JSON and then parse it by type (`POST /jobs`, book `/translate`, `/ocr` return `invalid job payload: …`, `resume` for retries return `invalid rerun request: …`), the `message` includes a prefix (see above).
- Only the field name is included in the `message`, not the submitted value.
- Previously: For `schema_mismatch`, most interfaces returned `422` (top-level `42200`, `error.code = "UNPROCESSABLE_ENTITY"`), while `invalid_json` and `unknown_field` returned `400`, but the `details` were `{}`. Starting 2026-11-24, these are unified, and clients should no longer interpret `422` as an indication of a request body error.
- The `Content-Type` for non-JSON requests remains `415 UNSUPPORTED_MEDIA_TYPE`, and requests exceeding the size limit remain `413 PAYLOAD_TOO_LARGE`. Errors in the query string or path parameters continue to return a standard `400` error ( `invalid query parameters`, `invalid path parameters`). If an unrecognized parameter is in the query string, the message is ``unknown field `<name>`, expected one of ... in the query string`` (see above).
- If the fields are correct, but the request cannot be accepted based on business rules (e.g., out-of-range values, unsupported combinations), a specific `400` error is returned by each interface, and may not include a `reason`.
- There are no more `422` errors globally. The last error, modifying the **content** of a translation (`PATCH /jobs/{job_id}/translations/{item_id}`), was changed to `400` starting 2026-11-25 (previously `422`): `error.code = "TRANSLATION_REVISION_REJECTED"` (top-level `code` is the same string), `reason = "validation_failed" / "item_not_translatable", and includes `details.validation.issues`. The request body itself is correct, but the translation content (e.g., mismatched delimiters) is not valid. This is different from the `400` error for request body errors, which is distinguished by the `error.code` (`BAD_REQUEST` / `TRANSLATION_REVISION_REJECTED`) and `reason`.

## Machine-Readable Reasons: `error.details.reason`

A stable `reason` can be included with a `4xx` error, which the client can use to branch. The client should not parse the `message` (the `message` is for humans and the wording may change).  An error without a `reason` is identical to an error with the same top-level `code` and `error.code`, but the `error.details` includes an additional field:

```json
{
  "code": 40900,
  "message": "job is queued or running; cancel it before retrying a stage",
  "error": {
    "code": "CONFLICT",
    "http_status": 409,
    "details": { "reason": "job_active" }
  }
}
```

Errors without a `reason` have `details` set to `{}`. The `reason` is only added, not changed. If the client does not recognize a value, it should treat it as "the operation is not allowed due to the current status" and consult the `message`.

### Reasons for Task Operation 409 Errors

This applies to `POST /jobs/{job_id}/actions/` for `retry-stage`, `resume`, `resolve-ocr-ambiguity`, and `cancel`.

| `reason` | When | Endpoint |
|---|---|---|
| `job_active` | The task is queued or running; cancel it before operating. If two requests arrive at the same time for a local retry (local rerender, refine, or resume), the latter request will receive this reason: the first request has already started. This also applies when retrying a stage or补回ing OCR subtask results from the translation stage, and the task is not the one the client read at the time (starting 2026-11-24, previously not included). | `retry-stage` (all stages, including local rerender and refine), `resume` |
| `job_not_active` | Attempts to cancel a task that is not queued or running. | `cancel` |
| `artifacts_missing` | The stage or resume operation requires artifacts that are no longer available (the original file or report has not been generated). | `retry-stage`, `resume` |
| `translations_not_owned` | Attempts to refine a task that is rendering translations from another task's translation directory. The user must refine the translation in the source task. | `retry-stage stage=refine` |
| `ambiguous_ocr_dispatch` | The OCR dispatch result is uncertain: use `resolve-ocr-ambiguity` to bind the receipt or retry the OCR with `ambiguous_request_policy=accept_duplicate_risk`. This cannot be used to handle "retry from the translation stage". | `retry-stage` (OCR), `resume` |
| `ambiguous_translation_request` | The translation request result is uncertain: `retry-stage` with the translation stage and `ambiguous_request_policy=accept_duplicate_risk` (this is blocked for general retries). | `retry-stage` (translation), `resume` |
| `request_journal_corrupt` | The translation request journal is corrupted; even accepting duplicate risks will not fix it. | `retry-stage stage=translation`, `resume` |
| `model_executor_unsupported` | The task is bound to the Rust model executor, but this old path does not support it (refine, or retry/resume other than rendering). | `retry-stage`, `resume` |
| `stale_resolution` | The `resolution_revision` for OCR ambiguity resolution is outdated or has been processed by another request; when performing a local retry, the task has been run again since the client read it (the run count has changed). Refresh and try again. This also applies when retrying from the translation stage or补回ing OCR subtask results, and the task is not the one the client read at the time (starting 2026-11-24, previously not included). | `resolve-ocr-ambiguity`, `retry-stage` (local rerender/refine, translation), `resume` (local rerender) |
| `no_ocr_dispatch` | The task has no OCR ambiguity to resolve: it is not failed, not canceled, or not recorded. | `resolve-ocr-ambiguity` |
| `ocr_dispatch_unsupported` | The uncertain OCR dispatch belongs to a service provider/operation that is not supported for binding receipts. | `resolve-ocr-ambiguity` |
| `glossary_missing` | When creating a new task, the retry operation must re-parse using the current glossary, but the glossary used by the original task has been deleted (starting 2026-10-22, previously `404 glossary not found`). `retry-stage` can use `overrides.translation.glossary_id` to switch to a new glossary or enter a blank string; this is only known at submission time, and is not included in the `disabled_code`. | `resume`, `retry-stage` (creating new tasks for OCR and translation), `resolve-ocr-ambiguity` (binding receipts) |
| `glossary_disabled` | Same as above, but the glossary is still present but disabled (`enabled=false`). | Same as above. |
| `derived_job_active` | This task has created a new task through resume/retry, and that new task is queued or running: wait for it to complete or cancel it (to prevent double clicks and network retries from creating two tasks that cost money). Only two requests will create one task. This only applies when **creating new tasks** (local rerender and refine are handled by `job_active` and `stale_resolution`). This is not included in the `disabled_code` or `reason_code` and is only known at submission time (starting 2026-11-24, see [Preventing Duplicate Submissions](06-Idempotency.md)). | `resume`, `retry-stage` (when creating new tasks), `resolve-ocr-ambiguity` |

If multiple conditions are met, `job_active` is checked first, and the order of checking the others is not guaranteed.

For `derived_job_active`, the `error.details` includes not only `reason` but also `active_job_id`:

```json
{
  "code": 40900,
  "message": "job 20261124…-a1b2c3 already has a resumed or retried job that is queued or running (20261124…-d4e5f6); wait for it to finish or cancel it first",
  "error": {
    "code": "CONFLICT",
    "http_status": 409,
    "details": { "reason": "derived_job_active", "active_job_id": "20261124…-d4e5f6" }
  }
}
```

For each stage of `GET /jobs/{job_id}/actions`, the `disabled_code`, and for `GET /jobs/{job_id}/actions/resume`, the `reason_code`, are the same values (the textual descriptions are still in `disabled_reason` / `reason`). You can determine the reason without making a request.

### `Idempotency-Key` 409 Reasons

For job creation requests that include an `Idempotency-Key` header (see [Preventing Duplicate Submissions](06-Idempotency.md) for details on the relevant interfaces and semantics), starting November 24, 2026:

| `reason` | When |
|---|---|
| `idempotency_key_in_flight` | If a previous request with the same key is still being processed, retry with the same key later. |
| `idempotency_key_reused` | If the same key has already been used in another request (with a different method, path, or request body), use a new key.  Use a 409, not a 422 (starting November 25, 2026, there will be no 422s for the entire site; only 400 or 409). |

If the key is invalid (empty, exceeds 255 characters, contains spaces or non-ASCII characters, or is duplicated), a `400` error is returned without a `reason`.

### 409 Reasons for Deletion

`DELETE /jobs/{job_id}`, `DELETE /documents/{document_id}` (the old address for deleting bookshelves: `DELETE /library/books/{job_id}`, which was removed on October 22, 2026).

| `reason` | When | Interface |
|---|---|---|
| `job_active` | The job to be deleted (the document itself, the `-ocr` sub-task, or any task associated with the document) is in a queued or running state. Use `force=true` to first cancel and then delete. This is the same value as `job_active` for task operations. | `DELETE /jobs/{job_id}`, `DELETE /documents/{document_id}` |
| `job_has_dependents` | Other tasks are using artifacts produced by the task being deleted (e.g., `source.artifact_job_id` points to it, typically a re-rendering task; or deleting only the `P-ocr` sub-task while the parent task `P` is still running). Delete the dependents first, or use `force=true`. | `DELETE /jobs/{job_id}` and its old address (`DELETE /documents/{document_id}`). The `job_has_dependents` reason can also be triggered when dependents are in another book. |

Before October 19, 2026, 409 errors for jobs that were "queued/running" did not have a `reason`. Starting October 19, 2026, the `job_active` reason is included. If both reasons apply, `job_active` is reported first. See [Deleting Tasks](../01-Jobs/05-Delete%20a%20Job.md).

### Other 409 Reasons

The following reasons were added on November 24 and 25, 2026 (previously, the `details` for these 409 errors were `{}`). See [Completing Missing Rules](../../ops/planning/api-reorg/20261124-fill-in-missed-rules.md) and [Finishing the Rules](../../ops/planning/api-reorg/20261125-Finish%20Up%20the%20Remaining%20Rules.md). Starting November 25, 2026, all 409 errors include a `reason`. This also applies to 409 errors from internal model execution interfaces (e.g., `job_not_active`, `model_connection_changed`, `operation_content_changed`, `job_paused`, `unit_budget_exceeded`).  Internal interfaces are only called by Python pipelines, and they treat all 409 errors as "requiring manual intervention."

| `reason` | When | Interface |
|---|---|---|
| `version_hidden` | The translation version you are trying to switch to is hidden.  First, restore it using `PATCH /documents/{document_id}/translation-versions/{version_id}` with `{"hidden": false"}` and then select it. | `PUT /documents/{document_id}/translation-version` |
| `artifact_is_directory` | The artifact you are trying to download is a directory in the artifact registry and cannot be downloaded directly.  The `internal/` directory name is a file, and this situation should not normally occur; it is a fallback. | `GET /jobs/{job_id}/files/internal/{name}` |
| `legacy_job_unsupported` | The job was created using an older version (with an old artifact directory layout or absolute paths stored in the library). You cannot read its artifacts. Re-upload the translation. Starting November 25, 2026. | Interfaces for reading task artifacts, reading, and reporting. |
| `event_source_not_file` | The event file for the task is not a regular file (it has been changed to a directory). You cannot read the events. This is a fallback and should not normally occur. Starting November 25, 2026. | Interfaces for importing event history (e.g., `GET /jobs/{job_id}/progress/events`), task details, and real-time stage lists. |
| `job_exists` | The `job_id` you specified for job creation already exists in the system. Do not specify a `job_id`; let the backend generate one, or use a different ID. Starting November 25, 2026. | `POST /jobs` (and other job creation entry points) |
| `tag_name_taken` | The tag name you are trying to change is already used by another tag.  The `details.existing_tag_id` indicates the tag that is already using the name. Starting November 25, 2026. | `PATCH /tags/{tag_id}` |
| `ask_thread_limit` | The number of questions on a book's reading page has reached the limit (e.g., `details.limit`, currently 500). Delete the old questions first. Starting November 25, 2026. | `POST /documents/{document_id}/ask-threads` |

When retrying a translation stage (`retry-stage stage=translation`), you need to re-add the OCR sub-task artifacts to the book if the request fails. If the job has changed since the last request, a 409 error will be returned. Previously, this error did not have a `reason`; now, it will include either `job_active` or `stale_resolution` based on the situation (see the section above on "409 Reasons for Task Operations").

### Metadata Suggestion Reasons for Books

For errors returned by `POST|GET /documents/{document_id}/metadata-suggestions` and `POST …/metadata-suggestions/{suggestion_id}/apply`, the top-level `code` is a string code (e.g., `DOCUMENT_TITLE_CHANGED`), and `error.details.reason` is a lowercase, stable reason (available starting October 19, 2026; previously, `details` was `{}`). A 404 error is returned if the book does not exist or if the original PDF is not found on disk.

| `reason` | HTTP | Top-level `code` | When |
|---|---|---|---|
| `field_unsupported` | 400 | `DOCUMENT_METADATA_FIELD_UNSUPPORTED` | You requested fields other than `title` in the `fields` parameter. |
| `job_not_found` | 404 | `OCR_JOB_NOT_FOUND` (`error.code` is `DOCUMENT_METADATA_JOB_NOT_FOUND`) | The specified `job_id` does not exist. |
| `job_mismatch` | 409 | `DOCUMENT_METADATA_JOB_MISMATCH` | The specified job does not belong to this book. |
| `source_not_ready` | 409 | `DOCUMENT_METADATA_SOURCE_NOT_READY` | The specified job has not yet produced the normalized OCR document that can be read. |
| `source_invalid` | 409 | `DOCUMENT_METADATA_SOURCE_INVALID` | The normalized OCR document is corrupted (previously a 422). |
| `title_candidate_not_found` | 409 | `DOCUMENT_TITLE_CANDIDATE_NOT_FOUND` | No available book titles are found in the original Info or OCR data (previously a 422). |
| `source_too_large` | 413 | `DOCUMENT_METADATA_SOURCE_TOO_LARGE` | The normalized OCR document exceeds 256MB. |
| `suggestion_not_found` | 404 | `DOCUMENT_METADATA_SUGGESTION_NOT_FOUND` | This book does not have this suggestion. |
| `title_changed` | 409 | `DOCUMENT_TITLE_CHANGED` | The book title is locked by the user, or the source is no longer the filename. |
| `revision_conflict` | 409 | `DOCUMENT_REVISION_CONFLICT` | The `expected_document_updated_at` is outdated. |

The top-level code `OCR_JOB_NOT_FOUND` is also used when reusing OCR jobs for job creation (in that case, it includes a top-level `reason` and `can_fallback_to_ocr`). Therefore, the `error.code` for the metadata interface has been changed to `DOCUMENT_METADATA_JOB_NOT_FOUND`, while the `error.details.reason` for both sides is `job_not_found`. See [Metadata Suggestions](../13-Library/03-Metadata%20Suggestions.md) for details on interface usage.

### Not Yet Ready (404)

Following the rules established on October 19, 2026 (see [Rules and Cleanup](../../ops/planning/api-reorg/20261019-task-interface-rules-and-removals.md), item 2), all interfaces follow this pattern:

- **The task (or book) does not exist:** A standard `404` error is returned, with `error.details` containing `{}` and a message indicating "job not found: ..." (for books, the message is "document not found: ..."). The `GET /documents/{document_id}/usage` endpoint also returns `404` if the book does not exist (previously returned `200` with all values set to zero); if a book exists but there is no associated task, the endpoint returns `200` with an empty summary.
- **Original files and reports:** The task exists, but the requested files or reports have not yet been generated. A `404` error is returned with `error.details.reason = "not_ready"`, with a message indicating `<name> not ready` (where `<name>` is the missing file or report, e.g., `translated.pdf not ready`, `all.zip not ready`, `refine report not ready`). The request will succeed if the task continues to run and this step is completed.
- **Summaries (quality summaries, usage, failure diagnostics, various lists, table of contents, reading sections, and metadata):** These return `200` and return `null`, empty lists, `0`, or `available: false` for missing elements, rather than a `404`.
- **Misspelled names (the filename, dataset, entry, or page does not exist):** This results in a standard `404` error without a `reason` because it is not "not ready" but rather "does not exist."

```json
{
  "code": 40400,
  "message": "all.zip not ready",
  "error": {
    "code": "NOT_FOUND",
    "http_status": 404,
    "details": { "reason": "not_ready" }
  }
}
```

Clients should look at the `reason` to distinguish between "task not found" and "not ready," and should not parse the `message`.

| Interface | When not ready |
|---|---|
| `GET /jobs/{job_id}/files/output/{name}`, `files/pages/{page}.jpg`, `files/internal/{name}` | `404` + `not_ready`. See [Download Overview](../07-Artifact%20Downloads/01-Download%20Overview.md#通用约定) for `<name>`. `all.zip` previously returned a `409`. |
| `GET /jobs/{job_id}/reader/markdown` | `404` + `not_ready` (`markdown not ready`) |
| `GET /jobs/{job_id}/reports/translation`, `translation-qa`, `layout-fit`, `refine` | `404` + `not_ready` (`translation report not ready`, etc.) |
| `GET /jobs/{job_id}/translations/{item_id}`, `…/revisions`, `PATCH …/translations/{item_id}`, `POST …/replay` | No translation manifest: `404` + `not_ready` (`translation manifest not ready`). If the manifest exists but the entries do not, a standard `404` is returned. |
| `GET /jobs/{job_id}/translations` | `200`, empty list (previously `404`) |
| `GET /jobs/{job_id}/reports/quality` | `200`, each segment `null` (previously `404` when the output directory was missing) |
| `GET /jobs/{job_id}/data/{dataset}` | `200`, `available: false` (previously `404` when the output directory was missing) |
| `GET /jobs/{job_id}/reports/failure`, `files`, `reader/regions`, `reader/metadata` | `200`, null values (no change) |

The following interfaces are not covered by this rule:

- `GET /jobs/{job_id}/progress/layout` returns `409` + `error.code = "LIVE_TRANSLATION_LAYOUT_NOT_READY"` when the layout is not yet ready. `progress/pages/{page}` returns `404` + `LIVE_TRANSLATION_PAGE_NOT_COMMITTED`. The client should retry based on these `error.code` values.
- If the original PDF for a book is not found on disk (`/documents/{document_id}/files/…`, `/documents/{document_id}/reading`), a standard `404` is returned: the original PDF should be available upon upload; if it is not found, it is missing and will not be generated later.

### Merged Reading Expired (404 `merged_reading_expired`)

When a book has been translated multiple times, with only a few pages translated each time, the `GET /documents/{document_id}/reading` endpoint returns a virtual task ID for the merged result: `merged-<book ID>-<fingerprint>`. The reader uses this ID to read the merged result as a normal task (`/jobs/{job_id}`, `files/…`, `reader/…`). If the merged directory is not accessed for more than one day, it is cleaned up (the time is based on the last access time, not the creation time; the reading entry now points to the new ID).

Subsequently, a read request using the old ID returns `404`, with a message similar to "job not found: merged-…" and a `error.details.reason = "merged_reading_expired"`:

```json
{
  "code": 40400,
  "message": "job not found: merged-…-0123456789abcdef",
  "error": {
    "code": "NOT_FOUND",
    "http_status": 404,
    "details": { "reason": "merged_reading_expired" }
  }
}
```

The client should re-issue the `GET /documents/{document_id}/reading` request (where the book ID is the 64 hexadecimal characters in the middle of the ID) to obtain the new ID and continue reading. If the ID is malformed (not in the format `merged-<64 hex characters>-<16 hex characters>`), a standard `404` is returned without a `reason`. Added on October 19, 2026.

### 400 for Server-Only OCR Options

If a job creation request's `ocr.options` includes options that can only be set by the server (e.g., the `command` for local or command-line OCR, the `raw_provider` name, or `env` entries in `ocr_providers.json`), a `400` error is returned. The `message` starts with `ocr.options.<key> is server-owned` (e.g., `ocr.options.command is server-owned` if multiple keys are included). No `reason` is included because this is a request error. This applies to `POST /jobs`, `POST /documents/{document_id}/translate`, `/ocr`, and the `overrides.ocr.options` in `retry-stage`. If an existing job request contains these keys, they are removed when the request is replayed or the stage is retried. See `GET /providers/ocr` for the list of options that are client-settable. Added on October 22, 2026.

### 409 Reasons for Credentials

`POST|PUT|DELETE /api/v1/credentials…` returns a `409` error. The top-level `code` and `error.code` are uppercase codes (e.g., `CREDENTIAL_IN_USE`), and the `error.details.reason` is a lowercase, stable reason (available starting October 22, 2026; previously, `details` was `{}`). Other credential errors do not include a `reason`.

| `reason` | `error.code` | When | Interface |
|---|---|---|---|
| `credential_in_use` | `CREDENTIAL_IN_USE` | The credential is referenced by tasks (including completed tasks). Use `force=true` to confirm the impact and proceed. (As of November 3, 2026, AI runtime configurations are no longer checked.) | `DELETE /credentials/{credential_ref}` |
| `credential_revision_conflict` | `CREDENTIAL_REVISION_CONFLICT` | The `expected_credential_revision` is outdated, indicating that the credential has been modified elsewhere. | `PUT /credentials/{credential_ref}` |
| `credential_vault_revision_conflict` | `CREDENTIAL_VAULT_REVISION_CONFLICT` | The credential vault's `expected_revision` is outdated (an older client implementation). | `POST`, `PUT`, `DELETE` |

A `PUT` request that changes the `kind` of credential results in a `400` error (a request error), and precedes these `409` errors.

### Service Not Ready (503)

If `GET /ready` indicates that the service is not ready, an HTTP `503` is returned, with `code: 50300`, `message: "not ready"`, `error.code = "SERVICE_UNAVAILABLE"`, and `error.details.reasons` listing the reasons (e.g., `db_unavailable`, `jobsd_not_healthy`). The AI service was removed on November 3, 2026, so `ai_service_not_healthy` will no longer appear. The `data` field still contains the full readiness view. Before October 22, 2026, a 503 error had `code: 0` and `message: "ok"`. Check the HTTP status code to determine readiness. See [Health Checks, Ports, and CORS](05-Health%20Checks%20and%20CORS.md#健康和就绪) for field details.

### Disk Full (503 `insufficient_storage`)

Starting October 24, 2026. If the remaining space on the disk where the data directory is located is below the lower limit (`RUST_API_MIN_FREE_DISK_MB`, default is 1024, 0 is not checked), new uploads, job creation (`POST /jobs`), translation and OCR for books, retries, and continues are rejected with an HTTP `503` error. The envelope contains `code: 50300`, `error.code = "SERVICE_UNAVAILABLE"`, `error.details.reason = "insufficient_storage"`, and a message indicating the remaining and required space (in MiB). When the error is returned, no new data is written to the upload directory, the job queue, or the job directory. The remaining space is not checked when the Windows operating system is used. The current remaining space is reported by `GET /health`.

### Queue Full (429 `queue_full`)

Starting October 24, 2026:

When the number of queued tasks has reached the maximum limit (defined by `RUST_API_MAX_QUEUED_JOBS`, default is 1000, `0` means unlimited), attempting to create a new task (the entry point for all new tasks, as mentioned above) will return an HTTP `429` error. The response will include `code: 42900`, `error.code = "TOO_MANY_REQUESTS"`, `error.details.reason = "queue_full"`, and a `message` indicating the current number of queued tasks and the maximum limit. Tasks that are already running are not included in this count. When rejected, no message is provided.  Please try again later.  If two requests simultaneously reach the threshold, one or two might be accepted, exceeding the limit. This limit is designed to prevent runaway scripts, not to enforce a strict quota.

### Recovering from a Backup (409 `restore_in_progress`)

Starting October 28, 2026:

When restoring a database backup (`POST /backups/{id}/restore`), from the point of checking the backup to the point of switching databases, attempting to upload files (`POST /uploads`), create a new task (the entry point for all new tasks, as mentioned above), or rerun a task locally will return an HTTP `409` error. The response will include `error.code = "CONFLICT"`, `error.details.reason = "restore_in_progress"`, and a message in English: "a database backup is being restored; try again in a moment". When rejected, no message is provided. (Any data created during this period will be overwritten by the restored database, but task directories and uploaded files will remain, so creating new data is discouraged during this process). Tasks that are already running will complete before the restore process begins.  Once the restore is complete (`running` status changes back to `false` in `GET /backups`), you can proceed.

### Reasons for 409 Errors Related to Backups and Synchronization

Starting October 22, 2026 (previously, the `details` field was `{}`):

See [Database Backups](../10-Backups/01-Database%20Backups.md) and [Multi-Device Synchronization](../09-Sync/01-Multi-Device%20Sync.md).

| `reason` | When | API Endpoint |
|---|---|---|
| `restore_blocked` | When there are tasks in the queue or running (prior to November 20, 2026, this also included AI processing documents, and AI calculations that were not yet complete); checked at the beginning of the restore process and just before switching databases. | `POST /backups/{id}/restore` |
| `backup_damaged` | The backup file is corrupted. Previously, this resulted in a `400` error, indicating an incorrect request, even though the request itself was not the problem; the issue was with the state of the file. | `POST /backups/{id}/restore` |
| `backup_newer` | The backup is from a newer version of the program. Previously, this resulted in a `400` error. | `POST /backups/{id}/restore` |
| `sync_disabled` | Synchronization is not enabled. | `POST /sync/run` |
| `sync_not_configured` | Synchronization is enabled, but the synchronization location has been cleared. | `POST /sync/run` |
| `restore_in_progress` | A database backup is being restored (see the previous section). Added October 28, 2026. | `POST /uploads`, the entry point for creating new tasks, and local re-runs. |

### Reasons for 409 Errors Related to Glossaries

| `reason` | When | API Endpoint |
|---|---|---|
| `glossary_changed` | The `expected_updated_at` value provided in the `PUT` request does not match the actual `updated_at` value of the glossary: the glossary has been modified elsewhere (e.g., in another window, via the command line, or through synchronization) after being read. Re-read the glossary and then make the change; if you do not provide `expected_updated_at`, the request will still overwrite the existing data. Added October 22, 2026. | `PUT /glossaries/{glossary_id}` |

If `translation.glossary_id` points to a non-existent or disabled glossary during task creation, a `400` error is returned (indicating an incorrect request; previously, a non-existent glossary resulted in a `404` error). If the glossary cannot be retrieved (e.g., the database is locked, or the glossary entry is corrupted), a `500` error is returned, instead of a `404` or an empty glossary response. See [Glossaries](../04-Translation/03-Glossaries.md).
> English translation of [docs/ops/planning/api-reorg/20261124-请求体错误统一回400.md](../../../../../../docs/ops/planning/api-reorg/20261124-请求体错误统一回400.md). The Chinese original is authoritative.

# Request Body Errors Consistently Return 400

> Date: 2026-11-24
> Branch: `fix/api-error-format`
> Cause: Addressing two remaining issues from [Filling in the Gaps in the Rules](20261124-fill-in-missed-rules.md), as requested by users:
> 1. Rule 13:  Currently, some API endpoints return 422 for request body errors (e.g., incorrect type or missing fields), while others return 400. This will be unified to return 400.
> 2. Rule 12:  The top-level `code` field in error responses is sometimes a number and sometimes a string.
> The existing behavior will not be changed; instead, the documentation will be updated to clearly explain how to use the API.

## Rule 13: All Request Body Errors Will Result in a 400 Error

### Where Did the 422 Errors Originate?

A comprehensive review was conducted to identify all locations in the backend that currently return a 422 error (`UNPROCESSABLE_ENTITY`, `unprocessable_entity`, `42200`, and errors from axum's `Json`/`Query`/`Path`/`Form` extractors):

| Location                                           | When                                                                                                                             | This Change |
| -------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- | ----------- |
| `backend/api/src/routes/common/extractors.rs`'s `safe_json_rejection` (ApiJson extractor) | `JsonDataError`: Incorrect field type, missing required fields, unrecognized enum values.  axum's `Json` extractor defaults to returning 422 for these errors; this behavior is being adopted. | **Change to 400** |
| Same file, `parse_json_body` (internal API for `POST /api/v1/internal/model/jobs/{job_id}/requests`, parsing after token validation) | Same as above.                                                                                                         | **Change to 400** |
| `retainpdf-jobs/src/translations/revision.rs`'s `outcome_from_payload` | Modifying a single translation (`PATCH /jobs/{job_id}/translations/{item_id}`): The new translation **content** failed validation (`TRANSLATION_REVISION_REJECTED`, `validation_failed` / `item_not_translatable`). | **No Change** (See Below) |
| `retainpdf-data`'s PaddleOCR error classification, `retainpdf-providers`'s DeepSeek detection | The upstream service returns 422; this is not something we return to the calling party. | Not Applicable |

The other extractors do not currently return 422: `ApiQuery`, `ApiPath`, and `ApiMultipart` reject requests with 400 errors. The routing files explicitly prohibit the direct use of axum's native extractors (enforced by `check_architecture.py`), and `Form` is not used. The `retain-jobsd` service (`backend/jobs/src/main.rs`) uses the native `Path` extractor, which results in a plain text 400 error from axum when there's a parsing error. This is an internal inter-process protocol and not subject to unified error envelopes in this change.  Entry points that parse JSON after receiving it (e.g., `POST /jobs`, the book `/translate`, `/ocr`, resuming/rerunning, which use `AppError::invalid_json_body`) already return 400.

### How the Change Was Implemented

A unified conversion was applied, rather than modifying each endpoint individually:

*   In `retainpdf-api-base`, the `AppError` type was extended with `bad_request_because(reason, message)` (a 400 error with a `Reasoned` envelope, which has the same top-level structure as a regular 400: `code: 40000`, `error.code = "BAD_REQUEST"`, and an additional `error.details` field). Two new constructor methods were also added:
    *   `request_body_syntax_error(prefix)`:  Returned when the request body is not valid JSON; `reason` is `invalid_json`.
    *   `request_body_data_error(prefix, serde original, fixed message)`:  If an unrecognized field is detected, the field name is included, and `reason` is `unknown_field`. For other errors (incorrect type, missing field, unrecognized enum value), a fixed message is returned, and `reason` is `schema_mismatch`. The original `serde` representation is only used to identify unrecognized fields and is not returned to the calling party.
*   The `ApiJson`, `parse_json_body`, and `invalid_json_body` methods were all modified to call these new methods.  The `message` content remains unchanged, but the HTTP status code (422 → 400) and the `error.details` field (`{}` → `{"reason": …}`) have been updated.
*   The `AppError::UnprocessableEntity` variant is being kept (as a public constructor), but the documentation clarifies that it should not be used for request body errors.  The top-level `42200` and `error.code = "UNPROCESSABLE_ENTITY"` will no longer appear in the backend.

### Why Include the `reason` Field

The user requested that the error include a `reason`.  Previously, the `message` field could be used to differentiate between different types of errors. However, the convention is for clients not to parse the `message`.  By including `invalid_json`, `unknown_field`, and `schema_mismatch` in the `reason` field, clients (especially agents) can determine whether the error is due to invalid JSON, a misspelled field name, or an incorrect value type.  This only adds a new key to the existing `details` field (which was previously either `{}` for syntax errors or for unrecognized fields), and the HTTP status code remains unchanged.

The decision does not include adding a `reason` for query string or path parameter errors (e.g., `invalid query parameters`, `invalid path parameters`).  These will be addressed separately if needed.

### Why No Change for `TRANSLATION_REVISION_REJECTED`

For modifying a single translation, the 422 error is returned when the request body is **correct**, but the new translation content fails validation (e.g., mismatched delimiters, the content is retained as per policy). The `details.validation.issues` field is used to inform the calling party how to correct the error. This is not a "type or field error" and is therefore outside the scope of Rule 13. The contract (`translation-revisions.v1`) and the frontend (`frontend/packages/api/src/translation-debug.ts`, which translates the `details.reason`) are designed to work with the current behavior. When the request body is malformed (e.g., missing `source` or unrecognized `source`), a 422 error (`UNPROCESSABLE_ENTITY`) was previously returned, but now a 400 error is returned. These two scenarios (malformed request body and content validation failure) can be distinguished by the HTTP status code and the `error.code`. Whether to also change the content validation failure to a 400 error will be determined based on further user feedback.

### Frontend

A `git grep` search of the `frontend/` directory did not reveal any locations where the frontend code explicitly checks for a 422 or `42200` error or `UNPROCESSABLE_ENTITY`. The 422 errors that do appear in the tests are either `TRANSLATION_REVISION_REJECTED` (`tests/shared/translation-debug-client.test.mjs`, `tests/book-detail/edit-translation.test.mjs`, `tests/reader/reader-block-edit.test.mjs`) or are mock responses created for testing purposes (e.g., the OCR reuse error in `tests/shared/document-ocr-client.test.mjs`, which is actually a 404 or 409 on the backend). These test cases are not affected by this change.  **No frontend changes are required.** A note has been added to the release notes.

### Testing

*   `retainpdf-api-base`: `request_body_errors_are_400_with_reason` verifies the status code, top-level `code`, `error.code`, and `reason` for three different error scenarios, and ensures that the original value is not echoed back.
*   `extractors.rs`: `ApiJson` tests verify that incorrect types and missing fields result in a 400 error with the `schema_mismatch` reason, syntax errors result in an `invalid_json` reason, and unrecognized fields result in an `unknown_field` reason.
*   `rust_api`: `http_contract::json_data_mismatch_is_400_and_redacts_parser_details` (previously tested a 422), `invalid_job_payload_uses_json_bad_request_envelope`, `malformed_axum_json_rejection_uses_unified_error_envelope` verify that missing fields in a PUT request to the glossary, a malformed translation revision request, and a type error in the internal model execution API all now return 400 errors.
*   The API snapshots (`routes.txt`, `file-responses.txt`, `submissions.txt`) are not affected by this change.

## Rule 12: Type of Top-Level `code`

The existing behavior will not be changed. The documentation ( [Response Format](../../../api/00-Conventions/01-Response%20Format.md#top-level-code-types) ) clarifies:

*   Clients should make branching decisions based on the `error.code` and `error.details.reason`, not the top-level `code`. They should not branch based on whether the top-level `code` is a number or a string.
*   For any new errors added, the top-level `code` should always be a number (in the format of "HTTP status code × 100"). The list of string top-level `code` values will only be reduced, not expanded.

The locations where the top-level `code` is a string have been identified as being in `backend/packages/retainpdf-api-base/src/error.rs`, specifically in variants that include `code: &'static str`:

| Variant                       | Endpoint                                                              | Value(s)                                                                                                                               |
| ----------------------------- | --------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `OcrArtifactReuse`            | Creating a job and using OCR results ( `POST /jobs`, book `/translate`) | `OCR_JOB_NOT_FOUND`, `OCR_JOB_NOT_SUCCEEDED`, `OCR_ARTIFACT_MISSING`, `OCR_ARTIFACT_NOT_REUSABLE`, `OCR_PAGE_COVERAGE_MISMATCH` |
| `CredentialReference`         | Credential library, creating jobs using `credential_ref`               | `CREDENTIAL_*` (9 values)                                                                                                                 |
| `LiveTranslation`             | Live translation progress/layout, progress/pages/{page}                | `LIVE_TRANSLATION_*` (6 values)                                                                                                         |
| `DocumentMetadata`            | Book metadata suggestions                                              | `DOCUMENT_METADATA_*`, `DOCUMENT_TITLE_*`, `DOCUMENT_REVISION_CONFLICT`, `OCR_JOB_NOT_FOUND` (where `error.code` is `DOCUMENT_METADATA_JOB_NOT_FOUND`) |
| `TranslationRevision`         | Modifying a single translation                                         | `TRANSLATION_REVISION_REJECTED`, `TRANSLATION_REVISION_CONFLICT`                                                                         |
| `Account`                     | Account, login, invitation, administrator, platform settings, page quota (multi-user version, no longer maintained) | `INVALID_CREDENTIALS`, `TOO_MANY_ATTEMPTS`, `INVITE_*`, `PAGE_QUOTA_EXCEEDED`, `INVALID_*` etc.                                   |

The top-level `code` for hand-written error responses (e.g., 503 for `GET /ready`, 500 in event streams) are all numbers.  In addition to the `OCR_JOB_NOT_FOUND` in the document metadata suggestions, all string top-level `code` values are the same as the `error.code` value.
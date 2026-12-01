> English translation of [docs/ops/planning/error-codes/20261123-前端报错线索与分工.md](../../../../../../docs/ops/planning/error-codes/20261123-前端报错线索与分工.md). The Chinese original is authoritative.

# Frontend Error Handling and Task Assignments

2026-11-23: During a frontend session, the team discussed "what information is missing from the error API responses." Assignments were made: 6 backend tasks were assigned to a dedicated backend team (with the instruction to "have the backend team create agents to handle these"), while two frontend tasks were prioritized and to be implemented without waiting for the backend. Once the backend error code catalog is merged into the main branch, the frontend will integrate the error messages.

## Backend (5 parallel branches)

1.  Add `upstream: {provider, http_status, code}` for task failures; for OCR failures, directly specify the manufacturer ID in the `provider` field (`feat/failure-upstream`).
2.  Separate HTTP status codes and vendor-specific error codes for detection, model loading, and model querying (`fix/probe-status-codes`).
3.  Treat quota-related error codes as vendor-specific codes and handle them accordingly, avoiding rate limiting (`fix/translation-quota-codes`).
4.  Add more classifications for the "unable to identify the root cause" fallback category (`fix/failure-fallback-classes`).
5.  Include progress event information when rate limiting is applied (`feat/upstream-wait-events`).

The manufacturer ID should consistently use the vendor ID from the error code catalog.

## Frontend Tasks (feat/error-diagnostics)

-   **Attach Request IDs to Errors:** For `@retainpdf/api` calls, read the request ID from the backend logs (use `error.details.error_id` for 500 errors, otherwise use the `X-Request-ID` header).  Attach this ID to the `requestRef` of the error. For 5xx errors, display the ID after the error message ("... (ID: ...)"). Avoid redundant information if the backend message already contains the ID. This integration has been implemented for generated request functions (`request.ts`), submissions (`http.ts`), backups, synchronization, credentials, glossary exports, and font lists. For issues like #156 (e.g., "Failed to read glossary"), the request ID will allow developers to find the corresponding request in the backend logs.
-   **Complete Diagnostic Information:** When copying a failure card, fetch the task details again to include the failure code, upstream information (manufacturer, code, hostname), the OCR and translation models used (only display the hostname), backend recovery suggestions, software version, and platform. Do not include API keys.

## Integrating the Error Code Catalog (Same branch, after backend `feat/provider-error-codes` merges into main)

-   Run `npm --prefix frontend/packages/api run generate:client` to generate `listProviderErrorCodes`.
-   For `@retainpdf/api`'s `fetchProviderErrorHint(manufacturer, code / status_code)`: Use the code for precise matching when a vendor-specific code is available; otherwise, only recognize the unique HTTP status code (the same 429 could indicate rate limiting or a quota issue, and guessing incorrectly is worse than not providing any information). Fetch only when needed, and avoid pulling the entire catalog.
-   Determine the manufacturer and code: If `upstream` information is available (from the backend `feat/failure-upstream`), use it; otherwise, for OCR failures, combine the `ocr.provider` from the task creation process with the `provider_code` from the failure information; for translation failures, vendor codes are often not available, so do not attempt to retrieve them.
-   On failure cards, add a line like "智谱 GLM-OCR 1113: Insufficient balance or resources in the ZhiPu account..." above the backend explanation. Hovering over this line will display the official explanation from the vendor; if no information is found, do not display anything.
-   Change the `by(none)` parameter in the frontend's `GET /providers/error-codes` API endpoint to `by(web)`.

## Following Up on Merged Backend Branches (feat/error-followups)

After the backend branches `feat/failure-upstream`, `fix/probe-status-codes`, `fix/translation-quota-codes`, `fix/failure-fallback-classes`, and `feat/upstream-wait-events` are merged into main:

-   Add `upstream` information to failure summaries (for frontend failure summary field validation); replace manufacturer IDs in the failure source labels with the configured name (remove labels like "OCR · ocr" that are not informative).
-   Create a new `environment` category (e.g., insufficient memory, path too long, insufficient permissions, faulty runtime environment) with its own explanations, labeled as "Not resolvable by retrying."
-   When submitting, check for translation keys and display a warning if `quota_exceeded` (quota or spending limit exceeded).
-   Below the status line on the progress page: Display "Service provider rate limiting / busy / temporarily unavailable, waiting (manufacturer, approximately N seconds until retry)" when `stage_snapshot.upstream_wait` is present.
-   When the "Check API" feature is used and a manufacturer code or status code is present, append the service provider's explanation from the error code catalog (do not check for custom APIs).

## OCR Token Validation (feat/ocr-probe-hints)

If PaddleOCR, MinerU, or GLM-OCR token validation fails, and the service provider returns a code or status code, append the corresponding explanation from the error code catalog (e.g., Paddle 12001: Daily quota exceeded; ZhiPu 1113: Insufficient balance). The `features/credentials/domain/error-hint.ts` file is used for both translation and OCR validation.

## Not Yet Implemented

-   (Completed) Handle translation failures from the Rust model execution engine. The backend `fix/executor-failure-upstream` (2026-11-23) now includes `upstream` information, so no frontend changes are needed.
-   If the execution engine does not receive a response from the upstream service (e.g., connection failure, local timeout), the failure card will not display manufacturer information.
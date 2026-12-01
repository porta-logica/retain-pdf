> English translation of [docs/ops/planning/frontend-migration/batch5/api-canonical-diff.md](../../../../../../../docs/ops/planning/frontend-migration/batch5/api-canonical-diff.md). The Chinese original is authoritative.

# Comparison of Two HTTP Client Implementations

This document details the differences between two HTTP client implementations, based on commit C2 of batch 5C (bypassing the API gateway directly for 5 specific endpoints).

The analysis was performed on 2026-09-08, based on the source code at that time, supplemented by browser-based network captures.

## Conclusion: Risks of C2 are Significantly Lower than Initially Estimated

The 5 files that bypass the gateway use **18 network functions**.  In `platform/api/index.ts`, **100% of these functions already have `mockable()` entries; there are no new ones**.

This means that the canonical implementations of these functions are **already being used by other callers in real mode**. C2 does not introduce any new legacy-to-canonical replacements; it simply brings these 5 files into alignment.

A function-by-function comparison reveals that: `searchLibrary`'s legacy version already redirects to the canonical version (the code is identical); `askLibraryAi`, `patchDocument`, `createFavorite`, and the `conversations` module (7 functions in total), as well as the request formats, error messages, and side effects of `resumeJob` and `rerunJob`, are **completely identical**.

The original plan designated C2 as "the only behavioral change in the entire batch 5, requiring endpoint-by-endpoint comparison and manual testing against the real backend." This should be downgraded to "low-risk alignment," subject to the preconditions outlined below.

## However, There Are Three Systemic Issues in the Canonical Layer, Which Are Already Present in the Production Environment

These three issues affect **all callers that currently use the gateway**. They are existing problems, not introduced by C2.  However, they should be fixed *before* C2 is implemented, otherwise, those 5 files will inherit the same problems.

### S1. All GET/DELETE Requests Are Forced to Include `Content-Type: application/json`

   // packages/api/src/internal/runtime.ts
   const out = { "Content-Type": "application/json", ...headers };   // unconditionally

   This contrasts with the legacy implementation (`web/src/js/config/runtime.ts`): `{ ...extraHeaders }`, which does not add this header by default.

   **Observed:** During a test, a single page load triggered **30 GET requests, all with this header**, including requests to fetch binary images like `library/books/*/thumbnail`.

   **Consequence:**  `Content-Type: application/json` is not in the CORS safe list, which downgrades each GET request from a simple request to a preflighted request, adding an extra `OPTIONS` round trip. While the current backend uses `CorsLayer::permissive()` and avoids errors, loading a book in the reader requires multiple requests to `favorites`, `documents`, `events`, and `manifest`, each incurring an unnecessary round trip.  In the future, stricter reverse proxies/WAFs that do not allow `OPTIONS` or the `content-type` header will cause widespread failures.

   **Solution:** Modify the canonical `buildApiHeaders` function to only add the `Content-Type` header when it is explicitly provided in the `headers` object. POST and PATCH requests already explicitly include this header. This change will cover 13+ GET/DELETE requests.

### S2. `unwrapEnvelope` Lacks a Check for `code !== 0`

| | legacy (`packages/domain/src/job/core.ts`) | canonical (`packages/api/src/internal/runtime.ts`) |
|---|---|---|
| Unwrapping Condition | `"data" in payload && "code" in payload` | Only checks `"data" in envelope"` |
| `code !== 0` | **Throws** `Error(envelope.message ?? ...)` | Does not check; silently returns `data` |
| Return Value | `envelope.data ?? null` | `envelope.data` |

If the backend returns an HTTP 200 response with `{code: 40001, message: "...", data: null}`, the legacy implementation displays the backend's error message to the user.  The canonical implementation silently returns `null`, which the upper layers interpret as "no data found," rendering a blank state.

Currently, the Rust backend uses `ApiResponse::ok` only when `code: 0`; all errors return non-2xx status codes and **do not trigger** this issue. However, the lack of this check means that any future backend changes that downgrade business errors to 200 status codes will result in "silent empty data" scenarios.

Furthermore, the canonical implementation only checks for `"data" in envelope"`. This can lead to misinterpretation of 2xx JSON responses that do not have an `envelope` but do have a top-level `data` field.  The AI FastAPI `/v1/ask` endpoint currently does not have a `data` key in its non-streaming responses, but this is a potential issue.

### S3. The Canonical Layer Does Not Read Environment Variables

The environment variables `RETAIN_PDF_FRONTEND_API_BASE`, `RETAIN_FRONTEND_API_BASE`, `RETAIN_PDF_FRONTEND_X_API_KEY`, and `RETAIN_FRONTEND_X_API_KEY` are not read in the canonical `apiBase()` and `frontendApiKey()` functions. Instead, they fall back to the live environment's `window.__FRONT_RUNTIME_CONFIG__`, effectively reverting to the host.

This has no impact in browser scenarios (since `scripts/serve_static.py` injects environment variables into the `window` object).  The difference only exists in **Node.js environments**: tests that set these environment variables but do not set the `window` object will fall back to `http://127.0.0.1:41000`. It's necessary to confirm whether `tests/shared/config-resolution.test.mjs` covers this scenario.

## Function-Specific Differences: Category C (Significant Differences)

### C3/C4. `fetchJobEvents` and `fetchJobArtifactsManifest` 404 Fallbacks

In the canonical implementation, when a 404 error occurs, it will **re-issue** the request to `<prefix>/ocr/jobs/<id>/events` (or `/artifacts-manifest`) before returning an error. The legacy implementation simply returns an empty response.

- For OCR-only jobs: This changes the behavior from "event stream is always empty" to "events are now displayed" – **a functional improvement**.
- For truly non-existent jobs: The number of requests doubles.
- The `fetchJobArtifactsManifest` issue is **already present in other files that use the gateway**, and the risk has been validated in the production environment.
- It's important to confirm that the backend actually has the `/ocr/jobs/<id>/events` route; otherwise, it's just a wasted 404 request.

### C6. `fetchProtected` Includes `Content-Type: application/json` for Binary Downloads

The `fetchProtectedResource` function in `data-port.ts` is used to download assets (PDFs, images, and zip files). This is a concrete example of issue S1.

## Category B (Differences That Do Not Affect Behavior)

- `submitJson`: The error object now includes `status` and `url` fields. These are new, non-breaking changes.
- `AiAskError` class: The type check has changed. The reader-side code does not perform `instanceof` checks, and the `platform/api` exports the canonical class, so switching to the new implementation unifies the reader and home pages, which is considered a **fix** for inconsistencies.
- `buildJobDetailEndpoint`: Added `encodeURIComponent`. Existing job IDs do not contain characters that need to be encoded.
- Return value TypeScript type name: `MockDocumentListResult` -> `DocumentListView`. The fields are the same.
- **No changes in mock mode**: The gateway's `mockable()` function falls back to the same legacy function in mock mode, and the `fetchProtected`'s mock-aware logic is identical.

## Appendix: Complete Chain of Events for `mock://` 404 Errors (Existing Defect, Not Related to C2)

1. `js/mock/documents.ts:192`: Defines `MOCK_DOCUMENT_COVER_URL = "mock://document-cover.png"`.
2. `js/mock/index.ts:48`: Merges this URL into the job item returned by `getMockJobList()`.
3. `recent-job-card-presenter.ts:127`: Returns this URL as is (`dedupe` does not check the protocol).
4. `packages/api/src/job-images.ts`: The `normalizeJobImageUrl` function takes branch 3 (neither http/https nor starting with `/api/v1/`), so it constructs the URL as `http://127.0.0.1:41000/mock://document-cover.png`.
5. `job-images.ts:64`: Uses the raw `fetch` function, not the mock-aware `fetchProtected` function, so it is not intercepted by `fetchMockProtected` and returns a 404.  This results in a blank cover image.

**Two changes are required**: In `normalizeJobImageUrl`, add `if (/^mock:\/\//i.test(raw)) return raw;` at the beginning of branch 1. Also, change `fetchJobImageBlob` to use the mock-aware `fetchProtected` function. A single change is not sufficient to fix the issue.

This issue should be fixed separately from C2.

## Recommended Implementation Order

1. Modify the canonical `buildApiHeaders` function (eliminates S1 and C6, covering 13+ GET/DELETE requests in one change).
2. Add the `code` check to the canonical `unwrapEnvelope` function (eliminates S2).
3. Confirm whether `tests/shared/config-resolution.test.mjs` covers the Node.js environment (S3).
4. Confirm that the backend has the `/ocr/jobs/<id>/events` route (C3/C4).
5. Then, switch the 5 files in C2.
6. Fix the `mock://` 404 issue in `job-images` separately.
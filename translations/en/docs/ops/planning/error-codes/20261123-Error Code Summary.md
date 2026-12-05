> English translation of [docs/ops/planning/error-codes/20261123-错误码汇总.md](../../../../../../docs/ops/planning/error-codes/20261123-错误码汇总.md). The Chinese original is authoritative.

```text
# Error Code Summary (2026-11-23)

Origin: A user requested to "collect error codes from issues and organize them together." This document maps error codes and error messages encountered by users in GitHub issues, along with the current failure classifications in the code: This clarifies the meaning of error codes from upstream providers, how we handle them, which issues they appear in, and what is still missing.

Scope: All issues from `wxyhgk/retain-pdf` (both open and closed, a total of **104** issues, excluding 59 PRs), including comments, captured on 2026-11-23. The code is based on the `main` branch as of that day (`a5a719b00`).
- Issues are referenced only by their number, without mentioning the reporter.
- Paths, disk links, and contact information posted in the issues are not copied.
- The following three issues, which were being fixed at the time, were initially marked as "Under Repair." They were all merged into `main` on the same day (`5be51a96e`):
  - [#164](https://github.com/wxyhgk/retain-pdf/issues/164) (GLM-OCR: Quota errors caused the process to stop at the first stage. `fix/glm-ocr-error-codes`)
  - [#163](https://github.com/wxyhgk/retain-pdf/issues/163) (Responses: When reverting to `json_object`, JSON is required in the input. `fix/responses-json-fallback`)
  - [#162](https://github.com/wxyhgk/retain-pdf/issues/162) (deb: Python's `RUNPATH` is included. `fix/deb-libpython`) The status below has been updated after the merge.
- **Added on 2026-11-23:** The error code comparison tables for each provider have been moved to the data and generated documentation (branch `feat/provider-error-codes`):
  - Data: `backend/packages/retainpdf-providers/error-codes/` (one file per provider)
  - Documentation: [Provider Error Codes](../../../reference/error-codes/README.md) (one file per provider, including "How we handle it" and "What's missing")
  - API: `GET /api/v1/providers/error-codes`
  This document only lists discovered and unresolved issues. The original second section, which contained tables for each provider, now points to those files. Changes to the comparison tables will be made in the data, not here.
- The phrase "How we handle it" indicates that the result was obtained by feeding example errors to `classify_exception` (Python structured failure classification).
  The remaining results were derived from the code.

## 1. How We Classify and Display Failures

### 1.1 Origin of Failures

The title and suggestions displayed to the user when a task fails are from the `failure` section ( `GET /api/v1/jobs/{job_id}/reports/failure`) of the task details. There are two sources for classifying failures:

1. **Python worker**: `backend/pipeline/retainpdf_pipeline/foundation/shared/structured_errors.py`'s `classify_exception`.
   The worker classifies the exception and outputs a `structured failure json: {...}`. The Rust code directly uses this JSON without running further text matching.
   **Note:** Only code within `run_with_structured_failure` will produce this line. The worker module is imported outside of this function (e.g., `backend/pipeline/retainpdf_pipeline/ocr/__main__.py`), so import-time crashes do not result in structured failures.
2. **Rust Fallback**: `backend/packages/retainpdf-core/src/job_failure.rs`'s `classify_job_failure_inner`.
   When structured failures are not available, this performs substring matching and status code matching based on the error text and log tail. The classification for OCR service providers (`OcrErrorCategory`) only applies to authentication-related errors (`job_failure_structured.rs`'s `classify_provider_auth_failure`).
3. **Resume Directory**: `backend/packages/retainpdf-core/src/job_failure_catalogue.rs`.
   This provides `resume_from` and a `recovery_hint` based on the `failure_code` (with additional categorization by failure stage). The frontend only renders the `summary` and `recovery_hint` provided by the backend and does not perform its own classification.

Upstream errors are first routed at the request layer (retry or immediate stop) in `backend/translation/retainpdf_translation/llm/shared/upstream_resilience.py` and `backend/translation/retainpdf_translation/llm/providers/deepseek/{client,transport}.py`.
OCR retries are handled in `backend/pipeline/retainpdf_pipeline/ocr/retry.py` (Python: GLM-OCR, Paddle in parallel) and `backend/packages/retainpdf-data/src/ocr_provider/{paddle,mineru}/` (Rust: Paddle, MinerU).

### 1.2 Existing Failure Codes (`failure_code`)

The complete table (source, `summary`, retry status, resume point, which upstream categories it falls under, and whether it has appeared in an issue) has been moved to [RetainPDF Error Codes](../../../reference/error-codes/retainpdf/Error%20Codes.md), which is generated from data. Key points:
- Many upstream errors fall under the generic `python_unhandled_exception` / `unknown` categories ("Task failed, but the root cause is not yet identified") (#18 #38 #44 #84 #132 #7).
- The suggestion text for `auth_failed` is hardcoded as "Check MinerU Token...", without differentiating between providers. Issue #81 shows a misclassification.
- Rate limiting has different naming conventions (Python: `upstream_rate_limited`, Rust: `rate_limited`), but both are registered in the resume directory.

HTTP errors (400/401/404/409/500, `error.details.reason`) for our own API are documented in [Authentication and Errors](../../../api/00-Conventions/02-Authentication%20and%20Errors.md).
The following two errors have appeared in issues:

| User-facing message | Meaning | Issue | Status |
|---|---|---|---|
| `Submission failed: 400 invalid pdf: Invalid file trailer` | Unable to read the number of pages during upload validation (the PDF trailer is not formatted correctly) | [#37](https://github.com/wxyhgk/retain-pdf/issues/37) | 4.1.2-beta1: Fixed (now attempts to repair before reporting `invalid pdf after repair`; `backend/packages/retainpdf-ingest/src/uploads/service.rs`) |
| `409 translation request outcome is ambiguous` | There is a pending translation request with an unclear result; retries should first confirm the possibility of duplicate billing (`reason=ambiguous_translation_request`) | [#132](https://github.com/wxyhgk/retain-pdf/issues/132) | v2026.11.22: Fixed (added a secondary confirmation prompt on the homepage) |

## 2. Error Code Comparisons for Each Provider

The tables for each provider (provider-specific codes / HTTP codes / meanings / user-facing messages / how we handle them / discrepancies / origin) have been moved to the generated documentation, with one file per provider:

| Provider | File | Key Points |
|---|---|---|
| GLM-OCR | [ocr/glm_ocr.md](../../../reference/error-codes/ocr/glm_ocr.md) | Quota errors (`429`) cause the process to stop at the first stage (fixed in #164); 401/403/400 are still categorized as "root cause not yet identified" (fifth section, fifth item) |
| PaddleOCR | [ocr/paddle.md](../../../reference/error-codes/ocr/paddle.md) | 12001 is incorrectly reported as an authentication failure (high); Python code loses `errorCode`/`errorMsg` and only reads `errorCode` (the official field is `code`); 10010 is not retried. |
| MinerU | [ocr/mineru.md](../../../reference/error-codes/ocr/mineru.md) | All 27 codes have classifications and Chinese suggestions, but the task layer only recognizes authentication-related categories; the provider says that -60001/-60010/-60016/-60020/-60021 (which are marked as retryable) are not retried. |
| OpenAI | [llm/openai.md](../../../reference/error-codes/llm/openai.md) | `insufficient_quota` (429) and spending limits are incorrectly categorized as rate limiting (high); `model_not_found` (404) does not cause the process to stop; #161 and #163 have been fixed. |
| Anthropic | [llm/anthropic.md](../../../reference/error-codes/llm/anthropic.md) | Spending limits are treated as 429 (no `retry-after`); spending limit / insufficient balance (400) are treated as a normal request failure. |
| DeepSeek | [llm/deepseek.md](../../../reference/error-codes/llm/deepseek.md) | Only differentiated by status code, which aligns with the request layer rules; only 422 falls under the generic category. |
| Zhipu (Translation) | [llm/zhipu.md](../../../reference/error-codes/llm/zhipu.md) | 1113 and 1308–1321 are still treated as rate limiting in the translation context (high); on the GLM-OCR side, they are handled as business codes. |
| Alibaba Cloud (Qwen) | [llm/qwen.md](../../../reference/error-codes/llm/qwen.md) | Codes under 429 for insufficient funds (e.g., `CommodityNotPurchased`) are treated as rate limiting (high); `Arrearage` is treated as a 400 error. |
| OpenCode | [llm/opencode.md](../../../reference/error-codes/llm/opencode.md) | `Policy budget exceeded` (429) is treated as rate limiting; #144 has been fixed. |

The following handling is applied at the request layer for shared protocols used by each provider (OpenAI chat, Responses, and Anthropic Messages, in `model_wire.py`):
- 401/403 cause the entire request to stop and are categorized as `auth_failed`.
- 402 cause the entire request to stop and are categorized as `upstream_quota_exhausted`.
- 400 cause only the request to fail (automatic downgrade when `temperature`, thought fields, or `json_schema` are provided).
- 408/429/5xx/529 are subject to retries; 429 requests have a cumulative waiting time of 300 seconds before being abandoned.
- Other 4xx errors cause only the request to fail and are categorized as the generic fallback.
**Only the status code is checked; the `error.code` in the response body is not read**—this is the root cause of section 5, item 1. The detection interface (`provider_probe/deepseek.rs`) reports 429 as "Available (currently rate limited)."

## 3. Errors from Desktop, Packaging, and Runtime Environments

These are not errors from upstream providers, but they are the most common in issues. Currently, they almost all fall under "root cause not yet identified" or are misclassified.

| Error Feature | Platform / Version | Component | Issue | Status |
|---|---|---|---|---|
| "The identity of this application cannot be verified" | macOS 15.5 | Desktop package signature (Gatekeeper isolation attribute) | [#1](https://github.com/wxyhgk/retain-pdf/issues/1) | `xattr` is used to bypass; signature is covered in the desktop-auto-update plan. |
| `dyld: Library not loaded: /Library/Frameworks/Python.framework/Versions/3.11/Python`; `bundled python startup probe failed: exit_code=null signal=SIGABRT`; "RetainPDF startup failed" | macOS 4.0.7-beta, 4.1.1-beta5 | Python chain within the desktop package links to the system framework | [#7](https://github.com/wxyhgk/retain-pdf/issues/7) [#25](https://github.com/wxyhgk/retain-pdf/issues/25) [#40](https://github.com/wxyhgk/retain-pdf/issues/40) | Fixed in the official 4.1.1 release. |
| `ModuleNotFoundError: No module named 'fitz'` (displayed as `unknown` "root cause not yet identified", normalization stage) | macOS 4.0.7-beta | PyMuPDF is missing from the desktop package | #7 | Fixed. |
| `ImportError: …/_ssl.cpython-311-x86_64-linux-gnu.so: undefined symbol: _PyModule_Add` | Ubuntu 26.04 (system-provided python3.14), deb v2026.11.22 | Linux package is missing libpython3.11 | [#162](https://github.com/wxyhgk/retain-pdf/issues/162) | Merged into `main` on 2026-11-23 ( `fix/deb-libpython`: `RUNPATH` changed to a relative path), pending release. |
| OCR worker: `latex_commands.json` cannot be found during import (PaddleOCR is parsed successfully but judged as a failure, **displayed as `render_failed` "PDF rendering or compilation stage failed"**) | Docker (2026-09-19 image) | Missing `package-data` in the pipeline package | [#135](https://github.com/wxyhgk/retain-pdf/issues/135) | Fixed in v4.2.6 (#137, `aef211e71`); the root cause of the misclassification is still being investigated. |
| `ModuleNotFoundError: No module named 'fcntl'`, frontend displays "AI service temporarily unavailable (the supervisor is restarting it), please try again in a while (503)" | Windows 4.2.6 | The built-in AI service | [#143](https://github.com/wxyhgk/retain-pdf/issues/143) | The import error has been fixed; the AI service was completely removed starting with v2026.11.22. |
| `GPU process exited unexpectedly: exit_code=-1073741515`; `GPU process isn't usable. Goodbye.` (-1073741515 = 0xC0000135, missing DLL) | Windows, integrated graphics | Electron startup | [#22](https://github.com/wxyhgk/retain-pdf/issues/22) | Closed, unable to reproduce. |
| `A JavaScript error occurred in the main process … ReferenceError: buildDesktopRuntimeConfig is not defined` | Windows v4.2.2-hotfix-3 | Desktop shell main process | [#95](https://github.com/wxyhgk/retain-pdf/issues/95) | Closed after fixing. |
| `TypeError: Failed to fetch dynamically imported module: file:///…/app.asar/vendor/pdfjs-dist/build/pdf.mjs` (when validating PDF) | Windows 4.1.7, Electron 33 | Frontend packaging | [#72](https://github.com/wxyhgk/retain-pdf/issues/72) | Fixed. |
| Blank screen; `runtime-config.local.js: Uncaught SyntaxError: Unexpected token '<'`; `pdf.mjs` MIME is `text/html` | Windows, new version; Docker | Frontend packaging, static files | [#11](https://github.com/wxyhgk/retain-pdf/issues/11) [#30](https://github.com/wxyhgk/retain-pdf/issues/30) | Fixed. |
| All static files: `Content-Type: application/octet-stream`, browser directly downloads `index.html` | Docker web image | nginx `types {}` overrides the mime table | [#41](https://github.com/wxyhgk/retain-pdf/issues/41) | Fixed according to the suggestion in the issue. |
| "You must complete the initial configuration first" repeatedly appears; "startup failed"; after selecting MinerU, it reverts to PaddleOCR; "You must first enter the credentials for the current OCR provider." | Windows 4.1.1-beta2/3, macOS 4.1.2 | Desktop shell configuration save, OCR selection | [#28](https://github.com/wxyhgk/retain-pdf/issues/28) [#29](https://github.com/wxyhgk/retain-pdf/issues/29) [#31](https://github.com/wxyhgk/retain-pdf/issues/31) [#23](https://github.com/wxyhgk/retain-pdf/issues/23) [#46](https://github.com/wxyhgk/retain-pdf/issues/46) [#48](https://github.com/wxyhgk/retain-pdf/issues/48) | Fixed in beta4 for the initial configuration; the reversion to PaddleOCR was intentional. |
| "This application is not supported on this Mac" | Intel Mac | Only arm64 packages are distributed | [#25](https://github.com/wxyhgk/retain-pdf/issues/25) [#55](https://github.com/wxyhgk/retain-pdf/issues/55) [#159](https://github.com/wxyhgk/retain-pdf/issues/159) | Not supported (no test machine). |
| `ConnectionError: ('Connection aborted.', PermissionError(13, 'Permission denied'))`, displayed as `python_unhandled_exception` | Windows 4.1.1-beta5 | Permissions on the local machine (installation directory / security software) | [#38](https://github.com/wxyhgk/retain-pdf/issues/38) | Resolved by running as administrator; the classification is still missing. |
| `FileNotFoundError: [Errno 2] No such file or directory: '…\render_prewarm\<very long paper title>…'` (`pikepdf.save`) | Windows 4.1.8-beta1/beta2 | PDF rendering uses `--root` in Typst | [#79](https://github.com/wxyhgk/retain-pdf/issues/79) [#81](https://github.com/wxyhgk/retain-pdf/issues/81) | Fixed in v4.1.9 (`181c4f3` - uses a short hash for the filename instead of the full path). |
| `MemoryError` (writing JSON, validating JSON, approximately 180MB of `document.v1.json`) | Windows 4.1.7, very large document | Streaming JSON read/write in the pipeline | [#80](https://github.com/wxyhgk/retain-pdf/issues/80) | Changed to streaming read/write (`c0d1b84`); the `MemoryError` itself still lacks a classification. |
| Typst `source file must be contained in project root`, displayed as `render_failed` "Translation was partially completed, but the rendering or PDF compilation stage was interrupted" | Windows 4.1.1 (prior version) | Rendering calls Typst with `--root` | [#24](https://github.com/wxyhgk/retain-pdf/issues/24) | Fixed in the new version released on 2026-04-27. |
| `Translation checkpoint cannot commit with pending items`, displayed as `python_unhandled_exception` | v4.2.3–v4.2.5 | Translation completion check (dead letter queue) | [#132](https://github.com/wxyhgk/retain-pdf/issues/132) | Fixed in v4.2.6 (#130, `6f316f98b`). |
| "Failed to read the terminology table, please try again later." | Version not specified | The frontend's terminology table list interface has a generic failure message | [#156](https://github.com/wxyhgk/retain-pdf/issues/156) | Open, missing reproduction information; the message does not include a status code, so it cannot be remotely identified. |

## 4. Walking Through Each Issue

### 4.1 Issues with Error Codes, Error Messages, or Installation Failures (50 Issues)
```

| Issue | Status | Error Characteristic | Component | Result |
|---|---|---|---|---|
| [#1](https://github.com/wxyhgk/retain-pdf/issues/1) | Closed | "Corrupted" | macOS signature | Provided a bypass command |
| [#5](https://github.com/wxyhgk/retain-pdf/issues/5) | Closed | MinerU token detection failed | Windows, OCR credential detection | Fixed in the new version |
| [#7](https://github.com/wxyhgk/retain-pdf/issues/7) | Closed | dyld Python.framework; `No module named 'fitz'` (unknown) | macOS packaging | Fixed |
| [#11](https://github.com/wxyhgk/retain-pdf/issues/11) | Closed | White screen after installation | Windows frontend | Fixed |
| [#16](https://github.com/wxyhgk/retain-pdf/issues/16) | Closed | Only screenshot | Release package | Ask users to try the new version |
| [#18](https://github.com/wxyhgk/retain-pdf/issues/18) | Closed | "Task failed, but the root cause is not yet identified" (screenshot) | Windows | Ask users to upgrade |
| [#22](https://github.com/wxyhgk/retain-pdf/issues/22) | Closed | GPU process exit_code=-1073741515 | Windows Electron | Not located |
| [#23](https://github.com/wxyhgk/retain-pdf/issues/23) | Closed | After saving with MinerU, it jumps back to Paddle, and all tasks fail | Desktop OCR selection | MinerU is gradually being phased out |
| [#24](https://github.com/wxyhgk/retain-pdf/issues/24) | Closed | `render_failed`; Typst `source file must be contained in project root` | Rendering / Windows | Fixed |
| [#25](https://github.com/wxyhgk/retain-pdf/issues/25) | Closed | "This Mac is not supported"; Missing python3.11 | macOS packaging | arm package was fixed later; Intel is not supported |
| [#28](https://github.com/wxyhgk/retain-pdf/issues/28) | Closed | "Please complete the initial configuration first" | Windows desktop shell | beta4 fixed |
| [#29](https://github.com/wxyhgk/retain-pdf/issues/29) | Closed | Same as above | Same as above | Fixed |
| [#30](https://github.com/wxyhgk/retain-pdf/issues/30) | Closed | `Unexpected token '<'`, MIME text/html | Docker frontend | Fixed |
| [#31](https://github.com/wxyhgk/retain-pdf/issues/31) | Closed | "Please complete the initial configuration first", "startup failed" | Windows desktop shell | Fixed |
| [#37](https://github.com/wxyhgk/retain-pdf/issues/37) | Closed | `400 invalid pdf: Invalid file trailer` | Upload validation | 4.1.2-beta1 fixed |
| [#38](https://github.com/wxyhgk/retain-pdf/issues/38) | Closed | `PermissionError(13)`, `python_unhandled_exception` | Windows permissions | User resolved on their own |
| [#39](https://github.com/wxyhgk/retain-pdf/issues/39) | Closed | The second document "failed, no feedback information" | - | Not handled separately |
| [#40](https://github.com/wxyhgk/retain-pdf/issues/40) | Closed | `startup probe failed … SIGABRT`, dyld | macOS packaging | 4.1.1 fixed |
| [#41](https://github.com/wxyhgk/retain-pdf/issues/41) | Closed | `application/octet-stream` | Docker nginx | Fixed |
| [#44](https://github.com/wxyhgk/retain-pdf/issues/44) | Closed | "Root cause not yet identified" on the English interface | - | User eventually got it working |
| [#47](https://github.com/wxyhgk/retain-pdf/issues/47) | Closed | Fails after 4 minutes (screenshot) | PaddleOCR backend | Backend is unstable |
| [#48](https://github.com/wxyhgk/retain-pdf/issues/48) | Closed | "Please fill in the current OCR provider credentials first." | Desktop OCR selection | MinerU was not available at the time |
| [#52](https://github.com/wxyhgk/retain-pdf/issues/52) | Closed | "Layout or compilation phase failed" | Rendering / Resume from breakpoint | Suggest resubmitting |
| [#60](https://github.com/wxyhgk/retain-pdf/issues/60) | Closed | "Layout and compilation phase failed" | Rendering | No reproduction provided |
| [#65](https://github.com/wxyhgk/retain-pdf/issues/65) | Closed | CSV import too many, save button not displayed | Terminology frontend | Fixed |
| [#72](https://github.com/wxyhgk/retain-pdf/issues/72) | Closed | `Failed to fetch dynamically imported module … pdf.mjs` | Windows frontend packaging | Fixed |
| [#79](https://github.com/wxyhgk/retain-pdf/issues/79) | Closed | Rendering `FileNotFoundError` (long path) | Windows rendering | v4.1.9 fixed |
| [#80](https://github.com/wxyhgk/retain-pdf/issues/80) | Closed | `MemoryError` | Large book JSON read/write | `c0d1b84` fixed |
| [#81](https://github.com/wxyhgk/retain-pdf/issues/81) | Closed | Rendering `FileNotFoundError`, **displays `auth_failed` "Authentication failed"** | Windows rendering + failure category | Fixed after upgrade; see 4.2 |
| [#82](https://github.com/wxyhgk/retain-pdf/issues/82) | Closed | Fails immediately after OCR completion (screenshot, 3 people encountered, 4.1.10) | Unknown | Closed without investigation |
| [#84](https://github.com/wxyhgk/retain-pdf/issues/84) | Closed | "Root cause not yet identified" | PaddleOCR backend | Wait for the backend to recover |
| [#95](https://github.com/wxyhgk/retain-pdf/issues/95) | Closed | `ReferenceError: buildDesktopRuntimeConfig is not defined` | Windows desktop shell | Fixed |
| [#132](https://github.com/wxyhgk/retain-pdf/issues/132) | Closed | `Translation checkpoint cannot commit with pending items`; `409 translation request outcome is ambiguous` | Translation completion, retry | v4.2.6 + v2026.11.22 fixed |
| [#135](https://github.com/wxyhgk/retain-pdf/issues/135) | Closed | Missing `latex_commands.json`, **displays `render_failed`** | Docker packaging + failure category | v4.2.6 fixed packaging |
| [#143](https://github.com/wxyhgk/retain-pdf/issues/143) | Closed | `No module named 'fcntl'`, 503 | Windows AI service | Fixed, then deleted |
| [#144](https://github.com/wxyhgk/retain-pdf/issues/144) | Closed | Missing `x-opencode-session` | Translation relay | v2026.11.22 fixed |
| [#156](https://github.com/wxyhgk/retain-pdf/issues/156) | Open | "Failed to read terminology list, please try again later" | Terminology frontend | Need to reproduce |
| [#161](https://github.com/wxyhgk/retain-pdf/issues/161) | Closed | OpenAI 400 `unsupported_value` (temperature); Detection misreports "Model unavailable" | Translation, detection interface | v2026.11.22 fixed |
| [#162](https://github.com/wxyhgk/retain-pdf/issues/162) | Open | `undefined symbol: _PyModule_Add` | Linux deb | Merged into main, pending release |
| [#163](https://github.com/wxyhgk/retain-pdf/issues/163) | Open | Responses 400 `must contain the word 'json'`, `param=input` | Translation Responses protocol | Merged into main, pending release |
| [#164](https://github.com/wxyhgk/retain-pdf/issues/164) | Open | GLM 429 / 1113, `GLM-OCR rate limited after 5 attempts` | GLM-OCR | Merged into main, pending release |
| [#50](https://github.com/wxyhgk/retain-pdf/issues/50) | Closed | 300-page limit prompt | Page limit | Fixed |
| [#141](https://github.com/wxyhgk/retain-pdf/issues/141) | Closed | Cannot OCR over 200 pages | OCR page limit | v2026.11.22: Paddle sharding, GLM unlimited pages |
| [#154](https://github.com/wxyhgk/retain-pdf/issues/154) | Closed | Same as above | Same as above | Same as above |
| [#148](https://github.com/wxyhgk/retain-pdf/issues/148) | Open | Two OCR peak periods with long queues | OCR service provider | Need to research adaptation to other OCR providers |
| [#56](https://github.com/wxyhgk/retain-pdf/issues/56) | Closed | Maintainer replied that 429 is due to inconsistent error codes from each vendor | Translation protocol | Suggest reducing concurrency |
| [#26](https://github.com/wxyhgk/retain-pdf/issues/26) | Closed | Maintainer replied: Inconsistent error codes from each vendor; need to adapt | Translation protocol | OpenAI compatibility already supported |
| [#46](https://github.com/wxyhgk/retain-pdf/issues/46) | Closed | After selecting MinerU, it reverts to PaddleOCR | Desktop OCR selection | Intentionally done at the time |
| [#55](https://github.com/wxyhgk/retain-pdf/issues/55) | Closed | Cannot install on Intel Mac | macOS packaging | Not supported |
| [#159](https://github.com/wxyhgk/retain-pdf/issues/159) | Open | Cannot install on Intel Mac | macOS packaging | No test machine |

### 4.2 Two Cases of "Misclassification"

- **#81 Rendering failure misclassified as "Authentication Failed"** (4.1.8-beta2): In the structured failure line, it was clearly `render_failed` (`FileNotFoundError`), but the external `failure` was `auth_failed`, suggesting to check MinerU token, model API key, or backend X-API-Key configuration.  The speculation is that the Rust fallback was searching for 401 as a substring in the log, which happened to be present in the job ID at that time. This issue no longer reproduces because structured failures now take precedence, and the HTTP status code matching is boundary-based (in `job_failure.rs` `contains_http_status`).
- **#135 OCR worker import failure misclassified as "Layout or Compilation Phase Failed"**: The module import is outside `run_with_structured_failure`, so it's not a structured failure. The Rust fallback's `contains_render_failure_signal` incorrectly identified it as a rendering failure because it saw "No such file or directory" along with the path `direct_typst_math.py` (containing typst). The incorrect suggestions in all three prompts were misleading. The packaging issue has been fixed, but **this misclassification path still exists** (see the third item in the fifth section).

### 4.3 Issues with No Error Codes (54)

Feature requests, questions, layout and translation quality issues, none of which can be classified, are listed by number for reference:

- Translation / Layout Quality: #2 #3 #6 #10 #15 #19 #33 #39 #43 #71 #85 #87 #133 #134 #140 #147 #151
- Feature Requests, Questions, Announcements: #4 #8 #9 #12 #14 #17 #27 #32 #35 #36 #42 #45 #49 #53 #58 #64 #69 #70 #76 #77 #88 #89 #90 #92 #96 #97 #98 #99 #138 #139 #145 #146 #150 #152 #155 #21
- Irrelevant (promotion posts, group invitation issues): #78 #86

(#39 has both a quality issue and a sentence "failure with no feedback", listed in both, counted as 4.1: 4.1's 50 + the 54 excluding #39 = 104).

## 5. To-Do List (Prioritized by User Impact)

The status and suggestions for each issue are in the data. Here's a summary by problem category:

1. **Quota exhaustion misidentified as rate limiting** (High): OpenAI 429 `insufficient_quota` / spending limit, GLM as a translation model with 1113 and 1308-1321, Anthropic 400 for exceeding spending limits without a `retry-after` header.
   Currently, each request is backed off for 300 seconds before being abandoned, and all concurrent requests are waiting together, ultimately prompting "You can try again later without changing your configuration" - users who do so will only wait for another round.
   Suggestion: In `upstream_resilience.py`, extract `error.code`/`type` from the response body (not just the status code), treat quota-related errors as 402 (rejected credentials), stop the entire process, and suggest "Quota exceeded, please recharge or wait for reset".
   Also, 429 for the detection interface should distinguish between quota and rate limiting, and quota-related errors should not be reported as "unavailable".
   The GLM-OCR portion (#164) **has been fixed** (merged into main on 2026-11-23), but this is a separate code in the translation section and needs to be fixed separately.
2. **Paddle's daily quota of 12001 is misidentified as "Authentication Failed"** (High): Python path actually shows `auth_failed`, and users will change their tokens.
   Also, the Python path discards the entire `errorCode`/`errorMsg` from Paddle (only keeping the status code and sanitized address). Suggest: Extract only `errorCode`, `errorMsg`, and `logId` (without the address) from the response and put them into the error. Treat 12001 and MinerU `-60018/-60019` as a quota-related failure code (e.g., `ocr_quota_exhausted`, "OCR quota exceeded for today, try again tomorrow or switch OCR providers").
3. **Import-time and runtime errors are not classified and are incorrectly identified as rendering failures** (High, #7, #135, #143, #162):
   - Move module imports in `ocr/__main__.py` (and other worker entry points) into `run_with_structured_failure` so that import errors also have structured failures.
   - Add a new runtime error code (e.g., `runtime_environment_broken`): `ImportError`, `ModuleNotFoundError`, `undefined symbol`, `Library not loaded`, missing package-data files. Suggest "Installation is missing files, please upgrade or reinstall, retrying won't work".
   - The Rust `contains_render_failure_signal` should no longer identify rendering failures simply because the path contains "typst". It should require that the failure phase is actually rendering.
4. **OCR provider classifications are not mapped to task failure codes** (Medium): Paddle and MinerU have over 30 suggestions for their respective error categories, but the task layer only recognizes authentication errors.
   The rest (e.g., file too large, page limit exceeded, format not supported, parsing failed, queue full) are all "root cause not yet identified" (#47, #84).
   Suggestion: Create a table mapping "OCR Category → `failure_code`" and include the original provider message in the `summary`. Also, change the suggestion for `auth_failed` to be provider-specific.
5. **GLM-OCR 401/403/400 are classified as "root cause not yet identified"** (Medium, confirmed in testing): The classifier cannot recognize `GlmOcrRequestRejected` (#164's fix did not address this).
   Suggestion: `GlmOcrRequestRejected` should include `status_code`, and the classifier should recognize 401/403/400. 1308-1321, 1309/1311/1314/1315 are already handled as quota/configuration-related errors (only for GLM-OCR; the same code for the translation model with GLM is still the gap mentioned in the first item).
6. **Model not found (404 `model_not_found` / `not_found_error`) during translation does not stop the entire process** (Medium): Each segment fails individually, making it difficult to determine the cause.
   Suggestion: Like 401/403, stop the entire process at the first occurrence and categorize it as a `model_not_found` error. Allow resuming translation from the failed segment.
7. **Paddle's queue full 10010 is not retried, and Python path still marks it as non-retryable** (Medium, #148's queue): The backend explicitly rejects requests, with no risk of duplicate billing, so retries can be backed off on the client side; mark it as retryable.
8. **Anthropic's spending limit 400** (Medium): The main path treats it as a regular 400; extract the spend limit / credit balance and categorize it as a quota-related error (already done for the development-use direct path).
9. **Native environment errors** (Low to Medium): Provide suggestions that users can act on for `PermissionError` (#38), `MemoryError` (#80), and Windows long path `FileNotFoundError` (#79, #81) (e.g., "Run as administrator or check security software", "The document is too large, insufficient memory", "Path too long") instead of "root cause not yet identified".
10. **Miscellaneous** (Low): 413 `request_too_large`, DeepSeek 422 should be categorized as `upstream_bad_request`; check `finish_reason` (e.g., `sensitive`, `content_filter`, `length`) in the chat protocol; the English text for Anthropic's region not supported should be specific; the frontend "Failed to read terminology list" should include the status code and request ID (#156, frontend change, discuss with the frontend team).

The following issues have been fixed and do not need to be addressed again: #24, #37, #41, #72, #79, #80, #132, #135 (packaging part), #143, #144, #161; #162, #163, #164 have been merged into main and are pending release.
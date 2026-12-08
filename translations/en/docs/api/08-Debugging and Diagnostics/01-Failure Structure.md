> English translation of [docs/api/08-调试诊断/01-失败结构.md](../../../../../docs/api/08-调试诊断/01-失败结构.md). The Chinese original is authoritative.

## Failure Structures

> Addresses have been reorganized into 8 categories (new addresses are `/jobs/{job_id}/reports/failure`). The corresponding old addresses have been removed on 2026-10-18 (returning 404). See [Task Interface Classification](../01-Jobs/04-Job%20Endpoint%20Categories.md) for a mapping of old and new addresses.

When a task fails, prioritize retrieving the `failure` and diagnostics endpoints of the job details.

See [Service Provider Error Codes](../../reference/error-codes/README.md) for the mapping between each service provider's error codes (meaning, user-facing messages, and how we handle them) and the `failure_code` used here (one file per provider; all failure codes are listed in [RetainPDF Failure Codes](../../reference/error-codes/retainpdf/Error%20Codes.md)). The endpoint for service provider error codes is available at [Service Provider Error Code Endpoint](03-Provider%20Error%20Codes.md).

User-encountered error codes are listed in [Error Code Summary](../../ops/planning/error-codes/20261123-Error%20Code%20Summary.md).

## Task Diagnostics

Contract: [`job-reports.v1`](../../../../../contracts/job-reports.v1.schema.json) (returns `JobDiagnosticsView`, the frontend type is imported from `@retainpdf/contracts/job-reports`; quality checks, quality manifest, and translation diagnostics are also in this contract).

```http
GET /api/v1/jobs/{job_id}/reports/failure
```

Summary Endpoint: This endpoint returns a `200` status code even for tasks that have not failed. The response is:

```json
{
  "failure_code": "upstream_timeout",
  "failed_stage": "translation",
  "failed_substage": "continuation_review",
  "summary": "Translation stage timeout",
  "detail": "provider timed out",
  "suggestion": "Resume the task from the breakpoint",
  "retryable": true,
  "resume_available": true,
  "render_diagnostics": {
    "typst_cover_fallback_pages": {"count": 2, "head": [2, 5], "tail": []},
    "typst_cover_fallback_items": {"count": 3, "head": ["p002-b002", "p005-b004", "p005-b007"], "tail": []}
  },
  "ocr_ambiguity": null,
  "upstream": {"provider": "deepseek", "http_status": 504, "code": null}
}
```

| Field | Description |
|---|---|
| `failure_code`, `failed_stage`, `failed_substage` | Failure code, the stage and substage where the failure occurred (not null) |
| `summary`, `detail`, `suggestion` | One-sentence summary, details, and suggestion |
| `retryable`, `resume_available` | Whether a direct retry is likely to succeed, and whether resuming is possible |
| `render_diagnostics` | Optional. Only present when render diagnostics are available in `artifacts/pipeline_summary.json` (e.g., `typst_cover_fallback_pages`, `typst_cover_fallback_items`: which pages/sections used Typst fallback when physical deletion failed). This is for operational diagnostics and does not indicate task failure, nor is it a failure classification field. |
| `translation_request_recovery` | Optional. The status of the translation request log (same field in the task details). See "Automatic Resumption After Restart" below. |
| `ocr_ambiguity` | Description of OCR results if the results are uncertain; otherwise, `null`. See [OCR Result Uncertainty](../06-Stage%20Operations/03-Resume,%20Cancel,%20and%20OCR%20Ambiguity.md#ocr-请求结果不确定) for how to handle this. |
| `upstream` | Optional. Information about the upstream service provider (see below). |

## `failure` in Task Details

The `failure` field (`JobFailureInfo`) in the task details represents the formal failure object and is only available after the task enters a structured failure classification. The main fields include:
`failed_stage`, `failure_code`, `failure_category`, `provider`, `provider_stage`, `provider_code`, `summary`, `root_cause`,
`retryable`, `upstream_host`, `suggestion`, `last_log_line`, `raw_excerpt`, `resume_from`, `recovery_hint`, and `upstream` (optional, added on 2026-11-23).
Additionally, the fields `raw_error_excerpt` and `raw_diagnostic` (including traceback, anonymized) are included for debugging purposes. The old fields `stage`, `category`, and `code` are still present for backward compatibility, but new code should use `failed_stage`, `failure_category`, and `failure_code`. The `failure_diagnostic` field in the task details is a compatibility projection for older clients and is derived from the `failure` field when available. The task list only includes a simplified version (see [Task List](../01-Jobs/03-Job%20List.md)).

## Failure Field Example

```json
{
  "failed_stage": "translation",
  "failure_code": "python_unhandled_exception",
  "failure_category": "translation",
  "summary": "Task failed, but the root cause is not yet identified",
  "root_cause": "translation review gate blocked",
  "retryable": true,
  "provider": "translation"
}
```

Examples of `upstream` for translation 429 (OpenAI quota exceeded), GLM-OCR insufficient balance, and Paddle failure (see the next section):

```json
{ "failure_code": "upstream_rate_limited", "provider": "translation",
  "upstream": { "provider": "openai", "http_status": 429, "code": "insufficient_quota" } }
{ "failure_code": "upstream_quota_exhausted", "provider": "glm_ocr",
  "upstream": { "provider": "glm_ocr", "http_status": 429, "code": "1113" } }
{ "failure_code": "unknown", "provider": "paddle",
  "upstream": { "provider": "paddle", "http_status": 403, "code": "12001" } }
```

## `upstream` Information and OCR Failure `provider`

(Added on 2026-11-23, only added, not modified) The `upstream` field contains information about the response from the upstream service provider when a failure occurs. The frontend uses this information to look up entries in the error code directory
(`GET /api/v1/providers/error-codes`, data is in `backend/packages/retainpdf-providers/error-codes/{ocr,llm}/*.json`) to retrieve corresponding messages:

```json
"upstream": { "provider": "openai", "http_status": 429, "code": "insufficient_quota" }
```

- Appears in: Task details (`failure.upstream` in `JobFailureInfo`), task list, book task list (`failure.upstream` in `JobFailureBriefView`),
  `GET /jobs/{job_id}/reports/failure` (`upstream` in `JobDiagnosticsView`), and failure events (`failure_classified` / `job_terminal`) (`payload.upstream`).
  All these locations are defined by the `JobFailureUpstream` contract (`job-status.v1`, `job-reports.v1`, `library-documents.v1`).
- When upstream information is available, all three keys are present; if the HTTP status and error code are unknown (e.g., timeout, connection failure, local error), the entire `upstream` key is not present.
  For tasks that failed before 2026-11-23, this key is not present.
- `provider` is the service provider ID in the error code directory:
  - For translation, the service provider is identified based on the configured endpoint address: `openai` (api.openai.com), `anthropic` (api.anthropic.com), `deepseek` (api.deepseek.com),
    `zhipu` (open.bigmodel.cn, api.z.ai), `qwen` (dashscope.aliyuncs.com, dashscope-intl.aliyuncs.com), and `opencode` (opencode.ai).
    Subdomains are also considered. For unrecognized addresses (self-hosted proxies, other compatible endpoints), the value is `custom`.
  - For OCR: `paddle`, `mineru`, and `glm_ocr` (local OCR services use their own names, e.g., `local`).
- `http_status` is the HTTP status code returned by the upstream service. For MinerU and Paddle synchronous interfaces, the business code may be `200` or `null` even when the HTTP status is `200`.
- `code` is the service provider's own error code in the response body, written as a string: OpenAI uses `error.code` (if not available, use `error.type`), Anthropic uses `error.details.error_code` (if not available, use `error.type`), Zhipu uses its own business codes (e.g., `1113`), DashScope uses `code`, Paddle uses `errorCode` / `code`, and MinerU uses `code` (e.g., `-60018`). GLM-OCR uses `error.code` or the top-level `code`. A successful code of `0` is not considered an error.

**Lookup Table:** `upstream.provider` is used to look up the service provider ID in the error code directory. The entries are first sorted by `upstream.code` against `entries[].code` (then `aliases`), and if there is no match, they are sorted by `upstream.http_status` against `entries[].http_status`. If `upstream.provider` is `custom` or `null`, there is no corresponding service provider, and a generic message is provided based on `failure_code`.

**Where to Fill:**

| Source | How to Fill |
|---|---|
| Translation request (Python request layer, three protocols) | When a request fails, record the service provider identified by the base URL in the exception. Read the status code and error code from the response.  Include the entire response when authentication is rejected, and include the error when a rate limit is encountered. |
| Translation "when no blocks are translated" | Extract the upstream error from the error message (e.g., `429 Client Error … for url: … \| response_body={…}`). |
| GLM-OCR | Record insufficient balance, rate limits (if a `status_code` or `provider_code` is available), and "request rejected" or 5xx errors (write as `upstream_*`, do not change the classification). |
| Paddle, MinerU (Python path) | Read the HTTP status and response body for HTTP errors. For Paddle, use `errorCode`; for MinerU, use the business code when the HTTP status is 200 and the `code` is not 0. |
| Paddle, MinerU (Rust path) | For OCR failures and when a worker does not provide upstream information, take the `http_status` and `provider_code` from the OCR diagnostics (`ocr_provider_diagnostics.last_error`).  Do not take information from translation, rendering, or standardization stages (as those might be from a previously recovered error). |
| Parallel OCR and Translation (Streaming) | When OCR fails, write the upstream information to the streaming manifest (`ocr/stream/manifest.json`'s `upstream`). The `OcrStreamFailed` exception includes this information. |
| Translation request (Rust model execution, task with `translation.execution_connection`) | When the Python client cannot receive the upstream response, the executor's response includes `upstream_provider` (the service provider ID identified by the endpoint address), `upstream_status` (the last HTTP status code received from the upstream service; this is not present if the retry is successful), and `upstream_code` (the business code when the service is stopped). The worker writes these to the error message. If there is no upstream response (e.g., connection failure, timeout), the `upstream` key is not present. For requests that are too long (400/413, as of 2026-11-23), the `error_code` is set to `request_too_long`, and the recognized code (e.g., `prompt_too_long`, `context_length_exceeded`, `1261`) is written to `upstream_code`. If the response is incomplete (`finish_reason` is `length` / `content_filter`, etc.), set `failed` + `output_incomplete` (previously `ambiguous`), and include the `finish_reason` in the response. The `summary` for these two types of task failures are "Request is too long..." and "Model response is incomplete...", respectively, and the `failure_code` does not change. |

**OCR Failure `provider`:** Previously, the Python OCR worker (`provider-ocr`, `normalize-ocr`) used the generic name `ocr`. Now, the service provider ID (e.g., `paddle`, `mineru`, `glm_ocr`, `local`, etc.) is used, which is read from the stage spec's `ocr.provider`. The frontend no longer needs to read `request_payload.ocr.provider`. The Paddle and MinerU services in Rust have always used the service provider ID. For tasks that run the entire process in a single process (`provider-case`), the failures in the translation and rendering stages are handled as before. The `failure_code`, `failure_category`, `retryable`, `summary`, and `suggestion` fields do not change.

## Automatic Resumption After Restart

(Added on 2026-11-12) After an API or task service restart, running tasks that are stuck in the translation stage are automatically resumed. However, if the translation request log contains requests that are "issued but have no final state" (the result is unknown, resuming them will resend them), they will not be automatically resumed. The task will be marked as `failed` with `failure_code` set to `translation_request_ambiguous` (`failure_category=translation`, `resume_from=translation`, `retryable=true`), and `reports/failure` and the `translation_request_recovery.requires_confirmation` field in the task details will be set to `true`. The user can confirm the risk of duplicate requests and proceed with the `retry-stage` operation (`stage=translation`, `ambiguous_request_policy=accept_duplicate_risk`) - this path is identical to the manual retry and ambiguity gate. If the log is clean (each request has a final state) or there is no log at all, the task will be automatically resumed as before. This rule does not apply to rendering or polishing stages.

When the application exits (or `docker stop` is used, starting on 2026-11-26), the backend first stops any running translation tasks. These tasks are given a maximum of 2 seconds to allow any requests that have already been sent to return and write their final state before the application exits; requests that have returned are not considered to have an unknown state. Requests that have not returned are considered to have an unknown state and will be flagged during the next startup. Requests that were not even sent (e.g., network outage, connection refused, DNS failure, connection timeout) will have `failed_not_sent` recorded in their logs and will not be counted towards the unknown state.

## `resume_from` Based on Failure Stage (`auth_failed`)

(Added on 2026-11-12) The `resume_from` and `recovery_hint` fields are determined by looking up the `failure_code` in the recovery directory (`backend/packages/retainpdf-core/src/job_failure_catalogue.rs`), with further differentiation by `failed_stage` (using `STAGE_OVERRIDES` in the same file). Below is the `auth_failed` entry; since 2026-11-27, network failures and
`upstream_rate_limited` in the translation stage also resume from translation (see "Network failure codes" above):

| `failure_code` | `failed_stage` | `resume_from` | `recovery_hint` |
|---|---|---|---|
| `auth_failed` | `translation` | `translation` | The translation API key is invalid or you do not have permission. The OCR product is complete; resume from the translation stage after changing the key in the settings. |
| `auth_failed` | Other (e.g., OCR stage) | `null` | The credentials are invalid or expired. Please update them and retry. |

When a translation key is rejected by the upstream service (HTTP 401/403), the translation will stop the entire process ( `failed_stage=translation`). At this point, the OCR process has already completed. Note that `retryable` is still `false` (meaning "a direct retry will not work; first change the key"); after changing the key, resume from the translation stage using `resume_from` (`retry-stage`, `stage=translation`). The interface fields have not changed.

## Network failure codes (split up on 2026-11-27)

Previously, only two kinds of network problems were recognized, "DNS resolution failed" and "timeout"; everything else fell into `python_unhandled_exception` ("no clear root cause identified yet").
The translation agent also reported every connection failure as rate limiting (stop reason `reason=rate_limited`). The case a user reported with desktop version 2026.11.23 (macOS) was exactly this:
the certificate actually failed verification, while the UI said "rate limited" and "retryable". These are now split into the kinds below; `failure_category` is `network` for all of them (timeout stays `timeout`):

| `failure_code` | Situation | `retryable` | Gist of the suggestion (`suggestion`) |
|---|---|---|---|
| `tls_certificate_untrusted` | HTTPS certificate verification failed: unknown issuer, self-signed, expired, or hostname mismatch | `false` | Three wordings by cause: unknown issuer → a proxy / VPN / antivirus software intercepting HTTPS or a self-signed certificate; upgrade old desktop versions; expired → first check the local date and time; hostname mismatch → check the endpoint address |
| `tls_handshake_failed` | TLS errors other than certificates (handshake failure, `wrong version number`, `EOF occurred in violation of protocol`, record layer failure) | `true` | Mostly an unstable network or proxy interference; `wrong version number` usually means http / https are swapped or the proxy port is wrong |
| `proxy_failed` | The proxy cannot be reached, requires authentication (407), or refuses to forward | `true` | Check the proxy address, port and account; turn it off if not needed |
| `dns_resolution_failed` | The domain name cannot be resolved (the wording of every system is recognized: macOS `nodename nor servname provided`, Linux `Name or service not known`, Windows `getaddrinfo failed`, reqwest `dns error`) | `true` | Check the network, the domain in the endpoint address, and the proxy / VPN / DNS |
| `connection_refused` | No service is listening at the remote address (errno 61 / 111, WinError 10061) | `true` | Check the endpoint address and port; start local model services (Ollama, vLLM, LM Studio) first |
| `network_unreachable` | No route to the remote host (offline, Wi-Fi / VPN not connected; errno 51 / 65 / 101 / 113) | `true` | Retry once the network is back |
| `upstream_timeout` | Waited too long (including handshake timeout) | `true` | Unchanged |
| `connection_reset` | The connection was dropped after being established (`Connection reset by peer`, `RemoteDisconnected`, `connection closed before message completed`) | `true` | Mostly an unstable network; just retry; if it keeps happening, switch networks or check the proxy |

- Both producers recognize them the same way: Python's `structured_errors.py` matches against "exception type + message + traceback", and the Rust fallback (when there is no structured failure, `job_failure_network.rs`)
  matches against the job's error; the substrings and their order are identical word for word (pinned by tests). Classifications declared by the provider (quota exhausted, key rejected, model unavailable, region not supported) come before the network checks.
- For these kinds (and `upstream_rate_limited`) raised **in the translation stage**, `resume_from` is `translation`: OCR is already done, so resume from translation without paying for OCR again; other stages are rerun in full as before.
- Translation agent: when it stops after retrying network-layer errors, the reason is `reason=network_error` (no longer `rate_limited`; genuine rate limiting stays as before); certificate verification failures **stop on the first occurrence**,
  instead of waiting in vain through 6 rounds of backoff. The shared request layer (classic translation, the agent's OpenAI protocol) also no longer retries certificate errors.

## Native Environment Failure Codes and OCR Quota Exhaustion

(Added on 2026-11-23, branch `fix/failure-fallback-classes`) Previously, these failure types were either classified as "Task failed, but the root cause is not yet identified" or misclassified (e.g., a path length issue was reported as an authentication failure, an OCR worker import crash was reported as a rendering failure, and a Paddle quota exceeded error was reported as an authentication failure).
The Python code uses the exception type name to identify the failure, and the Rust code uses a fallback mechanism based on text analysis. The code, `summary`, and `recovery_hint` are consistent between the two implementations.
The `failure_category` for these four native environment codes is the new value `environment`, `retryable` is `false` (a direct retry is likely to fail, so handle the error according to the instructions), and `resume_from` is `null`.

| `failure_code` | When | `summary` | `recovery_hint` (recovery directory) | issue |
|---|---|---|---|---|
| `out_of_memory` | When a `MemoryError` or "Cannot allocate memory" occurs in the exception chain | Out of memory; the process was interrupted | Close other programs that consume a lot of memory, or split the PDF into smaller files | #80 |
| `runtime_environment_broken` | When an `ImportError` / `ModuleNotFoundError`, `undefined symbol`, `DLL load failed`, or `Library not loaded` occurs, or when files are missing from the installation package (`site-packages`, `retainpdf_*` directories) | The runtime environment is incomplete: missing modules, dependencies, or installation files | Upgrade to the latest version or reinstall (pull the latest Docker image); retrying will not fix the problem | #7 #135 #143 #162 |
| `path_too_long` | When `WinError 206` or `ENAMETOOLONG` occurs, or when a file is not found on Windows and the path is longer than 248 characters | The file path is too long and exceeds the system limit | Rename the file to a shorter name or move it to a directory with a shallower hierarchy, and then retry; or enable long path support on Windows | #79 #81 |
| `local_permission_denied` | When a `PermissionError` occurs in the exception chain, or when `WinError 32` occurs (the file is occupied by another program) | Insufficient local permissions; file or network access is denied | Check for anti-virus/security software interference, file locks, and directory write permissions; try running as an administrator on Windows | #38 |

Only the exception type name and system error code are recognized, not the raw "permission denied" or "403" messages. A 403 error could indicate an authentication failure from the upstream service.

**OCR Quota Exhausted:** When using the official asynchronous OCR API from PaddleOCR, exceeding the number of pages processed per day results in an HTTP 403 error with `code=12001`.

**OCR failure with structured errors:** The Python OCR worker now uses structured errors. The `structured_errors.py` module recognizes failures based on the exception type, and the Rust-based fallback mechanism (`job_failure_fallback.rs`) uses the same logic for cases where structured failures are not available. The code, `summary`, and `recovery_hint` are consistent between the two implementations.
The text-based fallback for rendering failures has been tightened: Previously, any "file not found" error combined with the presence of "typst" in the full text was classified as `render_failed`. Now, it requires that the missing file is specifically a typst or font file (in the same line), or that the traceback is within the rendering module (`retainpdf_pipeline/render/`, `render_stage.py`). The traceback from the OCR worker should not include `direct_typst_math.py`.

**Upstream information for OCR quota exceeded:** The `upstream` information for PaddleOCR quota exceeded errors, including HTTP status codes and error codes, is now available.

- **Rust (full submission, polling):** `12001` is categorized as `quota_exceeded` by OCR (previously categorized as `permission_denied` as 403; task was marked as `unknown`); tasks failing due to OCR diagnostics categorized as quota-related errors (`quota_exceeded`, `html_quota_exceeded`, including MinerU `-60018`/-60019) are classified as `upstream_quota_exhausted` with `failure_category=billing`. The `summary` includes the provider and service code, e.g., "PaddleOCR: Today's page parsing quota exceeded (12001)" or "MinerU: Today's parsing quota exceeded (-60018)". The `provider_code` is the service code.  The Paddle Token validation endpoint (`POST /api/v1/providers/paddle/validate-token`) now also returns `status=provider_error` instead of "Token invalid" when encountering a `12001` error.

- **Python (OCR and translation running in parallel, chunked uploads):** Paddle responses are read based on the official fields `code`, `msg`, and `traceId`.  The older `errorCode`, `errorMsg`, and `logId` formats are also recognized.  4xx errors that are not retryable also return the response body. The error message includes the service code and the provider's original message (without the request URL). `12001` is mapped to `upstream_quota_exhausted` with the summary "PaddleOCR: Today's page parsing quota exceeded (12001)". The `suggestion` is "Try again tomorrow, or use a different token or OCR service".  This error is not retryable.

- The `recovery_hint` for `upstream_quota_exhausted` remains unchanged (referring to the recharge section in the recovery guide). Specific quota-related explanations are in the `summary` and `suggestion`.

- **`auth_failed` suggestions are provider-specific:** Previously, the message was hardcoded as "Check MinerU token, model API key, or backend X-API-Key configuration". Now, even PaddleOCR users see MinerU-related suggestions.  The `suggestion` provided by Rust is: "For the translation stage, check the API key for the translation model..." For Paddle, "Check if the PaddleOCR token is valid and matches the API endpoint." For MinerU, "Check if the MinerU token is valid or expired." If the provider is not recognized, the suggestion is "Check the OCR service token, the API key for the translation model, or the backend X-API-Key configuration." The `recovery_hint` (in the recovery guide) does not specify the provider, so it remains unchanged.

- **Frontend changes are minimal:** Display `summary` and `recovery_hint` according to existing rules. The `failure_category` now includes the value `environment`.

## Translation Request Model Unavailable, Region Not Supported, Content Rejection

(Added on 2026-11-23, branch `fix/llm-request-codes`. Only adds, no modifications). For translation requests, 4xx responses from the upstream service are now parsed for service codes (see `backend/translation/README.md` for the code table, under "Concurrency and Failure Handling"). Previously, these errors either resulted in each stage failing individually and ultimately being categorized as "Root cause not identified" or were incorrectly reported as authentication failures.

| Scenario | Example | Behavior | `failure_code` | `summary` | `retryable` | `resume_from` |
|---|---|---|---|---|---|---|
| Model not found / not enabled / incorrect endpoint | OpenAI `model_not_found`(404), Anthropic `not_found_error`(404), Qianwen `ModelNotFound` (404), `Endpoint.AccessDenied`(403), `invalid_parameter_error`(400, model not enabled), Baichuan 1211(400), any 404 | Stops the entire process immediately (like 401/403) | `upstream_model_unavailable` (new, `failure_category=auth`: same as changing a key, so go to settings) | Translation model unavailable (HTTP 404): Incorrect model name, this key does not enable this model, or incorrect endpoint. | `false` | `translation` |
| Region not supported | OpenAI 403 `unsupported_country_region_territory` | Stops the entire process immediately | `upstream_region_unsupported` (starting 2026-11-24, `failure_category=auth`; previously `auth_failed`) | This translation service is not supported in the region you are connected to (suggestion: change network or service provider, changing the key will not help) | `false` | `translation` |
| Content rejection | Baichuan 1301, Qianwen `DataInspectionFailed` / `FaqRuleBlocked`, OpenAI `invalid_prompt`, etc. | Not retried, task continues: The original text is preserved in that stage (dead letter, counted as "N blocks preserved in completed tasks"). The translation diagnostics record `upstream_content_rejected` "Content rejected". | No task failure | — | — | — |
| Other non-retryable 4xx | 409, 415, 422 (OpenAI, DeepSeek), 405 (413 and "context too long" 400 are treated as "single request too long", see above) | Not retried, this stage fails (same as 400) | `upstream_bad_request` (previously 409/413/422 mapped to `python_unhandled_exception`) | Upstream service rejected the request (422): <Provider's original message> | `false` | `null` |

- The `recovery_hint` for `upstream_model_unavailable` (in the recovery guide): "Translation model unavailable: Incorrect model name, this API key does not enable this model, or incorrect endpoint. OCR output is available. Go to settings to correct the model (or enable it, or check the endpoint) and resume the translation stage from the translation stage without re-running the OCR." The `upstream` information still includes `{provider, http_status, code}` (when the 404 does not have a service code, `code` is `null`).

- Starting 2026-11-24, the "region not supported" error is a separate code, `upstream_region_unsupported` (branch `feat/failure-brief-code`): Previously, it was categorized as `auth_failed`. The failure summary in the task list only shows `category=auth`, which is misleading ("Credentials rejected, change key"). The recovery guide also suggests changing the key, which is ineffective. The category remains `auth`, and the error is not retryable. The `recovery_hint` is "The translation service provider does not offer services to the region where your network出口 is located. Changing the API key will not help. OCR output is available. Change your network (出口 region) or the translation service provider in settings and resume the translation stage without re-running the OCR." Existing tasks that previously recorded this error will remain as `auth_failed`.

- For `upstream_bad_request`, the `summary` was previously a generic "Upstream service rejected the request (400)". Now, it includes the actual status code and, when available, the provider's original message (limited to one line, maximum 160 characters; does not include the request body or the entire response body). If the original message is not available, the summary remains "Upstream service rejected the request (400)".

- The translation agent engine also handles these errors (the list of reasons for stopping now includes `model_unavailable` and `region_unsupported`; the `run_stopped.reason` event might show these values). The agent processes requests page by page, and if content rejection occurs, the entire agent stage fails and is categorized as `upstream_bad_request` with the summary "The translation service provider's content review failed (HTTP 400)".

- The operation `error_code` in the Rust model executor now includes `model_unavailable` and `region_unsupported` (pauses the task), and `content_rejected` (does not pause the task).

- The provider error code directory (`backend/packages/retainpdf-providers/error-codes/`) has been updated for these entries, and `failure-codes.json` now includes `upstream_model_unavailable` (and `upstream_region_unsupported` added on 2026-11-24).

## OCR Provider Error Codes: `ocr_file_rejected`, `ocr_provider_failed`

(Added on 2026-11-23, branch `fix/ocr-provider-codes`. Only adds, no modifications). Previously, only authentication and quota errors from the OCR provider resulted in specific failure codes. Errors such as file size, page limit, parsing failures, and queue full issues were categorized as "Task failed, but the root cause could not be identified" (Rust `unknown`, Python `python_unhandled_exception`), and the provider's message was only available in the OCR diagnostics. Now, failure codes are assigned based on the provider's error codes, and the `summary` includes the provider's name, service code, and original message. The `provider_code` is the service code, and the `upstream` information remains as described above. Two new failure codes have been added:

| `failure_code` | `failure_category` | `retryable` | `resume_from` | `recovery_hint` (Recovery Guide) |
|---|---|---|---|---|
| `ocr_file_rejected` | `input` | `false` | `null` | The OCR provider rejected this file (empty, corrupted, too large, too many pages, or unsupported format). Retrying as is will not work. Try a different file, or compress/split the PDF and re-upload. |
| `ocr_provider_failed` | `provider` | `true` (MinerU `-60017` is `false`) | `null` | The OCR provider failed to process this time (temporary service error, parsing failure, or task expiration). Retry later to resubmit the OCR from the beginning; if the issue persists, try a different OCR service. |

The location where these codes are mapped (for Rust, according to the OCR diagnostics classification in `backend/packages/retainpdf-core/src/job_failure_ocr_provider.rs`; for Python, according to the service code in `backend/pipeline/retainpdf_pipeline/ocr/provider_failures.py`) is consistent on both sides:

| Classification | PaddleOCR | MinerU | Failure Code |
|---|---|---|---|
| Non-compliant file | `10001` (empty), `10003` (too large), `10004` (unsupported format), `10005` (unable to parse), `10006` (page limit), `10007`～`10009`, `11001` | `-60002`～`-60006`, `-60015` | `ocr_file_rejected` |
| Incorrect request parameters | `10002`, `10007`～`10009`, `11001` | `-500`, `-10002`, `-60012`, `-60014` | `upstream_bad_request` |
| No permissions | 403 (without a service code) | `-60013` (only access to submitted tasks) | `auth_failed` |
| Queue full, request too frequent | `10010`, `12002` (429) | `-60009` | `upstream_rate_limited` (retryable) |
| Provider processing failure | Task failed (`11003` / `state=failed`, summary includes `data.errorMsg`), `11002` (task expired), HTTP 500 (task failed, summary includes `data.errorMsg`) | `-10001`, `-60001`, `-60007`, `-60008`, `-60010`, `-60011`, `-60016`, `-60020`～`-60022`, `state=failed` (includes `err_msg`) | `ocr_provider_failed` |
| Retry limit reached |  | `-60017` | `ocr_provider_failed` (not retryable) |

`summary` examples: "PaddleOCR rejected this file: File too large (10003): File size exceeds limit", "MinerU failed to parse this file (-60010): ...", "PaddleOCR failed to parse this file: Error on page 3", "PaddleOCR: Queue full or request too frequent (10010): Task submission queue is full, please try again later", "PaddleOCR: Temporary service error (HTTP 500), please try again later". This only applies to failures in the OCR stage; failures during translation or layout processing after OCR are not categorized this way. For Rust, `upstream_bad_request` has `failure_category` set to `input`, and `upstream_rate_limited` has `failure_category` set to `rate_limit`, which is consistent with Python.

Retry behavior is also updated:

- **PaddleOCR submission:** When the queue is full (`10010`) or the request is too frequent (429 / `12002`), the system will back off and retry the submission. The number of retries is the same as the request retry count (Rust `RUST_API_PADDLE_REQUEST_RETRY_ATTEMPTS`, Python `RETAIN_PADDLE_RETRY_ATTEMPTS`, default 3), with a backoff period of 20 * n seconds (default 10 seconds). For Rust, an HTTP 500 from the Paddle service is also treated as the provider rejecting the submission (canceling the submission intent, so retries will not be blocked by "OCR request result unclear"). 502/503/504, timeouts, and connection errors are still considered unclear. Retries are not performed for errors related to incorrect files or parameters.
- **PaddleOCR polling (Rust):** When rate-limited (HTTP 429 / `12002`), the system will back off before checking again. When a task fails, the official response is HTTP 200 + `code=11003`: This is treated as a task failure (previously, Python treated this as a request rejection, and chunked uploads did not retry this).
- **MinerU queries:** For errors that MinerU recommends retrying later (`-60001`, `-60010`, `-60016`, `-60020`, `-60021`), these are added to the retry list (Rust's `retryable_query`, Python's `get_json`) and are categorized as `ocr_provider_failed`.
- The OCR diagnostics `ocr_provider_diagnostics.last_error.category` now has two new values: `export_failed` (MinerU `-60016`, previously the same as `-60015` which is `conversion_failed`) and `task_expired` (PaddleOCR `11002`); Paddle task failures (`state=failed`) are changed from `provider_failed` to `parse_failed`.

GLM-OCR error codes (401/403, 400) can be found in [GLM-OCR](../03-OCR/06-GLM-OCR.md). No frontend changes are required: display `summary` and `recovery_hint` according to existing rules.

## Automatic Resume Limit and `auto_resume_limit_exceeded`

(Added on 2026-10-19) The resume feature and runtime checks now restart tasks that were previously stopped due to errors, placing them back in the queue for automatic resumption. If a task repeatedly fails (same pipeline attempt) **3 times consecutively** and there is no new progress (no new chunks submitted, no new stages completed), it is likely that the input data is causing the task to crash repeatedly. On the 4th failure, the task is not resumed again and is marked as `failed`:

- `failure_code` / `category`: `auto_resume_limit_exceeded`, `failure_category=internal`, `failed_stage=startup_recovery`, `retryable=true`, `resume_from=null`.
- `summary`: "Automatic resume limit exceeded, likely due to the task crashing during runtime". The `detail` (root cause) specifies the number of consecutive resume attempts and the limit.
- `recovery_hint`: Refer to the recovery guide: First, check the logs to troubleshoot, then retry manually.

The count resets if there is new progress between interruptions. Normal restarts (e.g., desktop shutdown and reboot) will not cause long-running tasks to be marked as failed. A manual retry or resume by the user is considered a new attempt, resetting the count to 0. The count includes retries after restoring the database from a backup. The limit is the constant `MAX_AUTO_RESUMES_WITHOUT_PROGRESS` in the runner, and the count is stored in `pipeline_attempts.auto_resume_count` (migrated in v27). No frontend changes are required: display `summary` and `recovery_hint` according to existing rules.

## Frontend Rules

- Use `summary` as the primary error title.
- If `upstream` is present, you can use it to look up the error code in the provider's error code directory and provide the provider's explanation for that code (see "Upstream Information" above).
- Use `detail` to display additional information.
- Whether to display the retry button depends on `retryable` and the response from `GET /jobs/{job_id}/actions`.
- Do not display the full traceback to regular users by default.
- `raw_excerpt`, `traceback`, and diagnostics payloads may have been sanitized.

## Translation Debugging

```http
GET /api/v1/jobs/{job_id}/reports/translation
GET /api/v1/jobs/{job_id}/translations
GET /api/v1/jobs/{job_id}/translations/{item_id}
POST /api/v1/jobs/{job_id}/translations/{item_id}/replay
```

These endpoints are used for troubleshooting translation issues, model output errors, batch failures, and replay, and should not be used as dependencies in the normal user workflow.
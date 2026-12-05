> English translation of [docs/ops/planning/api-reorg/20261022-服务商探测与用量.md](../../../../../../docs/ops/planning/api-reorg/20261022-服务商探测与用量.md). The Chinese original is authoritative.

# Provider Probes and Usage

> Date: 2026-10-22
> Branch: `fix/provider-probes`
> Cause: [Settings and Platform Interface Audit](20261022-settings-and-platform-interface-audit.md) Section 1, items 6, 7 (probe-related), 12 (usage), Section 2, "Unknown Field 400" (validation interface), and Section 6, "Unable to validate local model services"; details are in [A. Provider, Key, and Usage Details](20261022-settings-and-platform-interface-audit-details/A-provider-keys-and-usage.md), items 3, 4, 5, 8, 9, 11, and 13.
> Excluding `/providers/ocr` (being modified in `fix/ocr-server-owned-options`).

See interface documentation in [Provider Validation Interface](../../../core/rust_api/08-Provider%20Validation%20API.md) and [Model Usage](../../../api/11-Usage/01-Model%20Usage.md).

## Changes Made

### MinerU Probe Error Chain Handling (A3)

The `classify_probe_error(err.to_string())` function only captured the outermost context ("MinerU apply upload URL failed"). Invalid, expired, or timed-out tokens were all categorized as `provider_error`, and the user was prompted to retry. This has been changed to first search for errors within the chain, similar to how Paddle handles them:

1. `err.downcast_ref::<MineruResponseError>()` (using `anyhow`'s `downcast` to traverse the context layer): Extracts the `info`. If it's `Unauthorized` / `PermissionDenied`, it's categorized as `unauthorized`; if it's `CredentialExpired`, it's categorized as `expired`; if it's a 3xx status code, it's categorized as `redirected`; otherwise, it's categorized as `provider_error`.
2. `reqwest::Error` in the chain: Timeouts, connection failures, or interruptions are categorized as `network_error` (the summary for timeouts is "Timeout").
3. If none of the above are found, the original string-based check is used, feeding `format!("{err:#}")` (the entire chain) to the check.

The existing string-based tests have been retained (and are still used in step 3), along with new tests using a realistic scenario: a fake MinerU server returns 401 (without an error code), 200 + `A0202`, 200 + `A0211`, and a server that drops the connection. Before these changes, all of these scenarios resulted in `provider_error`, and the tests initially failed and then passed.

### Inconsistent Timeouts (A4)

In the frontend (`frontend/packages/api/src/providers.ts`), all four interfaces previously waited only 30 seconds (`PROVIDER_PROBE_TIMEOUT_MS = 30_000`, using the `AbortController` of `submitJson`). The CLI always waits indefinitely. On the backend, MinerU used the `RUST_API_MINERU_REQUEST_TIMEOUT_SECS` (120 seconds) for official tasks, Paddle used 120 seconds and retried 3 times (with exponential backoff) for timeouts and connection failures, with a maximum total wait time of over 6 minutes in case of a server outage. Translation and balance interfaces used 20 seconds.

- A new `RUST_API_PROVIDER_PROBE_TIMEOUT_SECS` (default 20 seconds) is used for all four interfaces. If not set, the old `RUST_API_DEEPSEEK_PROBE_TIMEOUT_SECS` is used.
- This value is accessed through `ProviderRuntimeConfig.probe_timeout_secs` and `DeepSeekRuntimeConfig.probe_timeout_secs` (used by multi-user platforms).
- A separate HTTP client is created for validation (`ProbePolicy::http_client_builder` handles connection timeouts and overall timeouts). MinerU and Paddle clients use the `with_http_client` constructor to receive this builder. `with_runtime` (for official tasks) remains unchanged.
- For Paddle validation, `request_retry_attempts` is set to 1, allowing only one retry.
- There is no upper limit: operators can increase the timeout on slow networks. However, the frontend will initially display "Timeout" before the request completes. This is documented.

### Redirect Handling (A5)

All four interfaces previously set `redirect::Policy::none()`. When a provider returns a 3xx status code:

- For translation and balance interfaces, the 3xx response itself is returned, with `status: "redirected"` and `provider_message` containing the `Location` header.
- For MinerU and Paddle clients, the non-2xx response is wrapped in the client's specific error type. The validation process extracts the 3xx status code from this, and returns `redirected` (but cannot access the `Location` header).

`redirected` is a new `status` value (`ok: false`, `retryable: false`, summary: "… Returned a redirect (HTTP 302). Please check the API endpoint address").
It is not included in `provider_error`: Users are expected to correct the address, not retry. A test was created with a fake server that returns a 302 to a second server for all paths. The second server logs each received request. Assertions are made that all six probe methods (MinerU, Paddle, OpenAI, Anthropic, Anthropic model list, and Responses) and the balance functionality all return `redirected`, and that the second server receives no requests. These tests fail if `Policy::none()` is removed.

Risk: If the default three official addresses perform redirects on the probe paths, the validation will change from "pass" to `redirected`. This has not been tested (the endpoints that require authentication are not called), but based on the documentation, these API endpoints are not expected to perform redirects.

### Unknown Fields (A8)

`MineruTokenValidationRequest`, `PaddleTokenValidationRequest`, and `DeepSeekTokenValidationRequest` now include `deny_unknown_fields`, using the unified 400 envelope from `ApiJson`, with the `message` field containing the name of the unknown field. The following verified calling points:

| Caller                                   | Interface         | Field Sent      |
|------------------------------------------|-------------------|-----------------|
| `frontend/web/src/app/home/composition/create-credentials.ts:118` | MinerU            | `mineru_token`  |
| Same as above `:123`                       | Paddle            | `paddle_token`, `base_url` (hardcoded official address) |
| `frontend/web/src/features/credentials/domain/validation.ts:192` | Translation       | `api_key`, `base_url`, `model`, `api_protocol` |
| Same as above `:246`                       | Balance           | `api_key`, `base_url` |
| `backend/cli/src/cmd/setup.rs:52,56`       | Translation, Balance | `api_key`, `base_url`, `model`, `api_protocol` (Balance also sends these four) |
| `backend/cli/src/cmd/setup.rs:73-74`       | MinerU, Paddle      | `mineru_token` / `paddle_token` |

Not used by `frontend/desktop`, `backend/ai`, or scripts. The `ListCredentialQuery` is handled by `fix/credentials-no-plaintext` and is not modified here.

### Return Structures (A9)

- The Rust type `MineruTokenValidationView` has been renamed to `ProviderProbeView` (used by all three providers) and the JSON fields remain unchanged.
- `provider_message` and `operator_hint` are truncated to 500 characters, with "…" added if they exceed this limit (`ProviderProbeView::bounded`). The balance feature only truncates `provider_message`.
- During review, it was found that the documentation stating "The entire segment of the non-JSON body is returned as is" was incorrect: Non-JSON bodies return `None` from `summarize_deepseek_error_payload`. The code now returns the entire segment of the body if it's "JSON but does not have `error.message` / `message`". The tests have been updated accordingly.
- All possible `status` values for each provider have been added to [Provider Validation Interface](../../../core/rust_api/08-Provider%20Validation%20API.md), which previously only listed the 5 values for MinerU.
- **No contract is added:** Contract definitions will be finalized in the fourth section of the audit and implemented uniformly later. A `provider-probe.v1` file will be created, and the `status` field will be an `enum`. The frontend's `Promise<any>` will be replaced with the contract type.

### Usage (A11)

In `summarize`, `record.ts[..7]` slices the data by bytes: The `ts` field in the ledger is a string, and slicing at the beginning of multi-byte characters (e.g., `2026-1月1日`) causes a panic, resulting in a 500 error ("usage summary task failed") and preventing the entire usage page from loading.

- This has been changed to `month_of(ts)`: If `ts.get(..7)` cannot be obtained or does not match the pattern `\d{4}-\d{2}` (the expected format for the `month` field in the `token-usage.v1` contract), the row is still included in the total, broken down by phase and model, but is not included in `by_month`.
- The `first_at` and `last_at` fields now use the same validation: Previously, non-empty values were included in the comparison, which could result in invalid values like "zzz" being used for `last_at`. The contract specifies RFC 3339 format.
- The test `odd_timestamps_are_left_out_of_the_monthly_breakdown` failed before the change (panicked at `mod.rs:314`).
- **Full scan only records initially:** Each `GET /usage` call currently iterates through every task directory under `output/` and reads the ledger and report files. There is no caching. After the number of tasks increases, caching will be added based on the modification time of each directory (the ledger is appended, so the directory's modification time may not change, requiring a check of the ledger file's modification time).
- `docs/api/` has been updated with a page for [Model Usage](../../../api/11-Usage/01-Model%20Usage.md), which links to the contract.

### Inability to Validate Local Model Services (A13)

**Code and what it protects:** The `validate_provider_base_url` function in `provider_probe/url_policy.rs` only checks the literal address of the `base_url` before sending a request. It blocks `localhost`, loopback addresses, private networks, link-local addresses, and `0.0.0.0`. The `base_url` in the four validation interfaces is a randomly generated value provided in the request body. The probe sends the key to this address and then converts the error information ( `provider_message`) from the provider's response. In a multi-user website, the address is provided by the website user, and this blocking prevents:

- SSRF (Server-Side Request Forgery): Allowing the server to make requests on behalf of the user to internal networks or services on the server itself, and retrieve content from the `provider_message`.
- Metadata addresses for cloud providers (`169.254.169.254`).
- The platform administrator's test key being sent to an internal network address.

The toggle is `RUST_API_ALLOW_PRIVATE_PROVIDER_URLS` (default: off). This is not set in `ops/development` or `frontend/desktop`. Therefore, a single-user instance that directs a translation request to `http://127.0.0.1:11434/v1` (Ollama) receives a 400 error (displayed as a network error in the frontend), but can create tasks without checking the `translation.base_url`.

**Change to deployment mode:** (`PrivateTargets`, defined in `ProviderApiDeps::from_runtime(&ProviderRuntimeConfig, DeploymentMode`)):

|                                     | Private Networks | Link-Local |
|-------------------------------------|-------------------|------------|
| Single-user (`AllowLocal`)        | Allowed           | Blocked    |
| Multi-user (`Block`)               | Blocked           | Blocked    |
| `RUST_API_ALLOW_PRIVATE_PROVIDER_URLS=1` (`AllowAll`) | Allowed           | Allowed    |

- Reason for allowing in single-user mode: The user making the request is the owner of the machine (a single-user instance only has one local user), and loopback and private networks are part of their own network. The same user can create tasks and allow translation requests to be sent to any address.
- Reason for blocking link-local addresses: Real model services should not be running on `169.254.x` or `fe80::` addresses. Even in a single-user instance, the service may be running on a cloud host, and this segment only poses the risk of metadata addresses.
- Remaining concerns: In single-user mode, CORS is completely open. The publicly available key used in the development stack (`dev-local-key` - see audit section 3) allows a webpage to make requests to the local machine and the local network. While limited, this is not ideal. The fix for tightening single-user CORS is in progress (`fix/single-mode-origin-checks`).
- Multi-user: Validation interface behavior remains the same (`Block`). The platform administrator's "test" functionality (`admin/platform/test`) is only available in multi-user mode and uses the default `Block` setting, as before. This test also uses short timeouts, does not retry, and does not follow redirects. The concern about "resolving a domain name to an internal network address without blocking" has not been addressed: This requires connecting and resolving the domain name before making a request (or using a resolver that checks the resolution result).

## Impact on Frontend

No code changes are required: The fields and addresses have not changed, and the frontend currently displays `ok` and a summary.

- A new `status` value, `redirected` (`ok: false`), has been added. If the frontend is unaware of this value, it will display the summary.
- In single-user mode, local and internal model services that previously returned a 400 error (displayed as a network error in the frontend) can now be validated successfully.
- Fields that were previously ignored if misspelled will now return a 400 error (the frontend is designed to recognize the fields sent, see the table above).
- The comments in `frontend/packages/api/src/providers.ts:4-6` incorrectly state `RUST_API_DEEPSEEK_PROBE_TIMEOUT_SECS`; the correct value is `RUST_API_PROVIDER_PROBE_TIMEOUT_SECS` (used for all four interfaces, default 20 seconds).
> English translation of [docs/api/08-调试诊断/05-服务商校验.md](../../../../../docs/api/08-调试诊断/05-服务商校验.md). The Chinese original is authoritative.

# Service Provider Validation

Starting November 24, 2026, this section merges content from `docs/core/api/index.md` (section 11) and the original `docs/core/rust_api/08-Provider validation interface.md` (which will only serve as a reference). The section number remains the same as the original, and references to "section 3" or "section 8" in the contract refer to this section.

## API Overview

| API Endpoint | Description |
|---|---|
| `GET /api/v1/providers/ocr` | List of OCR service providers (unpaginated). See [OCR Provider List](../03-OCR/01-Provider%20List.md) |
| `GET /api/v1/providers/error-codes` | Directory of service provider error codes (updated November 23, 2026). See [Service Provider Error Codes](03-Provider%20Error%20Codes.md) |
| `POST /api/v1/providers/mineru/validate-token` | Validate MinerU token |
| `POST /api/v1/providers/paddle/validate-token` | Validate Paddle token |
| `POST /api/v1/providers/deepseek/validate-token` | Validate DeepSeek translation API key (the request body can include `base_url`, `model`, and `api_protocol`, using the same endpoint name as before). |
| `POST /api/v1/providers/deepseek/balance` | Check DeepSeek balance |
| `POST /api/v1/providers/translation/models` | Retrieve the list of models from the translation API (updated November 19, 2026) |
| `POST /api/v1/providers/translation/ask` | Query a model using the translation API configuration. Can include an image: up to 4 images, each with a maximum size of 4 MB. The request body has a maximum size of 24 MB (updated November 22, 2026). |

In multi-user mode, only administrators have access to these endpoints, except for `/providers/ocr` and `/providers/error-codes`.

## Validation and Balance

These are four endpoints, all using the `POST` method. The `admin` parameter specifies the user (local user in single-machine mode). The frontend sends a request to these endpoints when a user clicks the "Validate" button, and the response is displayed on the frontend. The request and response formats are defined in the contract: [`provider-probes.v1`](../../../../../contracts/provider-probes.v1.schema.json) (updated November 24, 2026). This contract defines the functions `validateMineruToken`, `validatePaddleToken`, `validateDeepSeekToken`, and `queryDeepSeekBalance`):

| API Endpoint | Request Body Fields | Response |
|---|---|---|
| `/api/v1/providers/mineru/validate-token` | `mineru_token` (required), `base_url`, `model_version` | Validation result (see section 3) |
| `/api/v1/providers/paddle/validate-token` | `paddle_token` (required), `base_url` | Validation result |
| `/api/v1/providers/deepseek/validate-token` | `api_key` (required), `base_url`, `model`, `api_protocol` | Validation result |
| `/api/v1/providers/deepseek/balance` | Same as above (only uses `api_key` and `base_url`) | Balance result (section 4) |

- If any unknown fields are present in the request body, a 400 error is returned (starting October 22, 2026). Previously, a misspelled `base_url` would silently use a default value, causing validation of a different provider. The fields sent by the frontend (`frontend/packages/api/src/providers.ts`) and CLI (`backend/cli/src/cmd/setup.rs`) are listed in the table above. The CLI recognizes all four fields when checking the balance.
- If a required field is missing, a 400 error is returned (e.g., "mineru_token is required"). If the URL is invalid, a 400 error is also returned (section 5). In addition, connection failures, invalid keys, or provider errors will result in a 200 status code. The actual result is indicated in the `data.ok` and `data.status` fields.
- The frontend waits for a maximum of 30 seconds (`PROVIDER_PROBE_TIMEOUT_MS`). The backend timeout should be shorter (see section 6).

## 1. Request Body Examples

```json
{ "mineru_token": "mineru-xxxx", "base_url": "https://mineru.net", "model_version": "vlm" }
{ "paddle_token": "xxxx", "base_url": "https://paddleocr.aistudio-app.com" }
{ "api_key": "sk-xxxx", "base_url": "https://api.deepseek.com/v1", "model": "deepseek-chat", "api_protocol": "openai" }
```

- If `base_url` is empty, the default URL for each provider is used (`RUST_API_MINERU_BASE_URL`, `RUST_API_PADDLE_BASE_URL`, `RUST_API_DEEPSEEK_BASE_URL`; `https://api.anthropic.com/v1` is the default if `api_protocol=anthropic`).
- `model_version` defaults to `vlm`. The `api_protocol` can be `openai` (default), `openai_responses`, or `anthropic`. The probe sends a request using the actual protocol used by the translation API.
- If the `model` field is empty for the translation API, only the list of models can be retrieved (only the key is validated). If the `model` field is present, a minimal request with `max_tokens: 1` is sent. The key, URL, and model are all validated together. For OpenAI-formatted requests, the provider may return a 400 error if `max_tokens` is not recognized (OpenAI's gpt-5.x and o series). In this case, the request is resubmitted with `max_completion_tokens: 16` (issue #161).

## 2. How Each Provider is Validated

- MinerU: Creates a batch file upload request ( `POST /api/v4/file-urls/batch`) without uploading any files or creating an OCR task.
- Paddle: Retrieves a random job ( `GET /api/v2/ocr/jobs/<random_id>`). A 404 error (job not found) indicates successful authentication.
- Translation API: Sends a minimal request to `/chat/completions`, `/responses`, or Anthropic's `/messages`. If `model` is empty, it retrieves the model list (only the key is validated).
- Balance: Only checks the balance if the `base_url` is the official DeepSeek address. The request is sent to the fixed URL `RUST_API_DEEPSEEK_BALANCE_URL` defined in the configuration, and the key is not sent to the user-provided URL.

## 3. Validation Results

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "ok": false,
    "status": "expired",
    "summary": "MinerU Token 已过期 (MinerU token has expired)",
    "retryable": false,
    "http_status": 200,
    "provider_code": "A0211",
    "provider_message": "token expired",
    "operator_hint": "更换新 Token (Replace with a new token)",
    "trace_id": "trace-1",
    "base_url": "https://mineru.net",
    "checked_at": "2026-04-06T08:30:00Z"
  }
}
```

These three validation endpoints share the same structure (called `ProviderProbeView` in Rust, previously `MineruTokenValidationView` before October 22, 2026, but the JSON structure remains the same).

- `summary` is the Chinese message displayed to the user. `operator_hint` provides a suggestion for the next step, which may include the original error message from the provider.
- `http_status` (a number, updated November 23, 2026): The HTTP status code returned by the provider. If no response is received (connection failure, timeout), it is set to `null`. For MinerU and Paddle, a successful validation does not set a status code, so it is also `null`.
- `provider_code` (a string): **The provider's internal business code**. This is read from the provider's documentation (MinerU `A0211`, Paddle `errorCode`, ZhiPu `1113`, OpenAI `insufficient_quota`, Baidian `Arrearage`, etc. - see section 3.1). If the code is not found in the documentation, it is set to `null`. Before November 23, 2026, the translation API used the HTTP status code in this field (e.g., `"429"` or `"200"` for success). MinerU also used the HTTP status code when no business code was available. Now, the HTTP status code is only available in the `http_status` field. The frontend and CLI do not read this field (as of November 23, 2026), so its meaning has been changed without introducing a new field.
- `provider_message` and `operator_hint` are limited to 500 characters. If they exceed this limit, they are truncated and end with "…". This prevents the frontend from displaying an entire error page returned by the provider.
- The API key is not included in the response. The key is only included in the request header. Sending the API key along with the base URL and password will result in a 400 error.
- The `ok` field is used by the UI to determine whether the validation was successful. The `status` field is used to provide more specific information and **may be extended in the future**. If an unrecognized value is present, it is treated as `ok` with the `summary` message.

### `status` Values

| `status` | `ok` | MinerU | Paddle | Translation API | Meaning |
|---|---|---|---|---|---|
| `valid` | true | ✓ | ✓ | ✓ | Available |
| `rate_limited` | true |  |  | ✓ | The key and model are accepted, but the service is currently rate-limited or overloaded (429, and the business code is not related to billing or quotas, see 3.1) |
| `unauthorized` | false | ✓ | ✓ | ✓ | The key/token is invalid or there is no permission (401, 403, MinerU `A0202`, etc.); The model is not included in the plan, or the key type is incorrect (ZhiPu `1311`, `1315`, although it returns 429) |
| `expired` | false | ✓ |  |  | The token has expired (MinerU `A0211`) |
| `model_unavailable` | false |  |  | ✓ | The key is valid, but the model does not exist or is not enabled; This does not apply if the upstream indicates that the issue is due to different parameters (e.g., `error.param` is not `model`, or the code is `unsupported_parameter` / `unsupported_value`), which is classified as `provider_error` |
| `insufficient_balance` | false |  |  | ✓ | Insufficient funds, balance, not subscribed, or plan expired: 402, or the business code falls into this category (OpenAI `credit_balance_exhaus

## 6. Timeouts, Retries, and Redirects

Separate the validation interface from the client used for running actual tasks (to avoid affecting the timeout and retry behavior of official tasks):

- **Timeouts:** The four interfaces share the `RUST_API_PROVIDER_PROBE_TIMEOUT_SECS` setting, defaulting to 20 seconds. If not set, it uses the old name `RUST_API_DEEPSEEK_PROBE_TIMEOUT_SECS`.
  Previously, MinerU and Paddle validation used the official task's 120-second timeout (with Paddle also retrying 3 times), but the frontend initially gave up after 30 seconds. Setting a value longer than 30 seconds will cause the webpage to display "Timeout" first.
- **No Retries:** Paddle validation only attempts once.
- **No Following Redirects:** If the provider returns a 3xx status code, it's directly returned as `redirected`. Following redirects would pass the Key to the redirected URL (reqwest only removes `Authorization` across hosts, and doesn't recognize Anthropic's `x-api-key`), and also bypasses the address checking in section 5. Common causes: HTTP and HTTPS are reversed, or there's an extra or missing path segment in the URL.

## 7. How to Use in the Frontend

1. The user enters or updates a Key/Token and clicks "Test."
2. The corresponding interface is called, and `data.ok` is checked to display `data.summary`.
3. If it fails, the user can add `operator_hint`. In debug mode, also add `http_status`, `provider_code`, `provider_message`, and `trace_id`.

## 8. Retrieving the List of Translation Interface Models (2026-11-19)

`POST /api/v1/providers/translation/models` (admin; contract `translation-providers.v1` [../../../contracts/translation-providers.v1.schema.json]); calls the function `listTranslationProviderModels`.  Use this to "pull" models from providers in the settings.  Browsers cannot directly call provider services (due to cross-origin restrictions and the inability to send the Key), so the backend makes a single `GET {base_url}/models` request.  The Key is not stored or displayed.

**Request:** (`deny_unknown_fields`)

```json
{ "base_url": "https://api.deepseek.com/v1", "api_key": "sk-…", "api_protocol": "openai" }
```

- `api_protocol`: `openai` (default, also includes `openai_responses`) sends `GET {base_url}/models` with `Authorization: Bearer`.
  `anthropic` sends `GET {…/v1}/models` with `x-api-key` + `anthropic-version`, using `has_more` / `last_id` for pagination (up to 10 pages).
- If `base_url` is empty: Anthropic uses the official address, and others use the default translation address (same as the validation Key).
- Address checking, timeouts, and not following redirects are the same as in sections 5 and 6.  A 400 error is returned if there's no Key or if the address is invalid.

**Response:** (All responses are 200; check `ok` / `status`)

```json
{ "ok": true, "status": "ok", "summary": "Retrieved 4 models, 2 of which are chat models", "source": "provider",
  "base_url": "https://api.deepseek.com/v1", "fetched_at": "…", "http_status": null, "provider_code": null, "provider_message": null,
  "chat_models": 2,
  "models": [ { "id": "deepseek-flash", "display_name": null, "owned_by": "deepseek", "created": 1760000000,
                "kind": "chat", "price_provider": "deepseek", "price_basis": "host",
                "price": { "input": 0.15, "output": 0.6, "cache_read": 0.003, "cache_write": null, "tiers": [], "peak_multiplier": 2.0 } } ] }
```

- `models` are sorted by `id` and duplicates are removed (the first occurrence is kept); up to 2000 models. It recognizes list formats like: `{"data": [...]}`, a bare array, or `{"models": [...]}` (the Gemini `name: "models/…" ` prefix is removed).
- `kind`:  If the name indicates it's a vector, audio, image, moderation, re-ranking, OCR, real-time, or video model, it's marked as `other`; otherwise, it's `chat`. `chat_models` is the number of `chat` models. The frontend initially only displays `chat` models; clicking "Show All" displays the others.
- `price`: Has the same format and pricing rules as `POST /api/v1/usage/prices` (the price in USD per million tokens; `null` if not available).
- If `status` is not `ok`, the `models` array is empty:

| `status` | When | Interface |
|---|---|---|
| `unsupported` | Provider returns 404 / 405 / 501, or returns something that is not JSON, or doesn't include a list of models | "This interface does not support listing models; please fill in manually." |
| `unauthorized` | 401 / 403 | Key is invalid or there is no permission. |
| `invalid_input` | The Key contains newline characters, full-width spaces, or other characters that cannot be included in the request header. | Ask the user to re-paste. |
| `unreachable` | Cannot connect, timeout, or connection is interrupted. | Try again later. |
| `provider_error` | Other errors, redirects, or a list that is too large (8 MB). | Displays the `summary` and, in debug mode, the `http_status`, `provider_code`, and `provider_message`. |

`provider_message` is the original error message from the provider, truncated to 500 characters, with any Keys replaced by `[REDACTED]`.

`http_status` is the HTTP status code returned by the provider in case of an error (null for successful responses or when no response is received), and `provider_code` is the business code in the body (section 3.1, null if not present).  Before 2026-11-23, `provider_code` contained the HTTP status code.  Starting 2026-11-23, the `status` remains the same (401/403 are `unauthorized`, others are `provider_error`) for cases of unpaid balances, exceeding limits, or套餐 not including the feature, but the `summary` is changed to "The provider said this Key is currently unusable: <reason>".

## 9. Using the Translation Interface to Query a Model with an Image (2026-11-22)

`POST /api/v1/providers/translation/ask` (admin; contract `translation-providers.v1` [../../../contracts/translation-providers.v1.schema.json]); calls the function `askTranslationProviderModel`. Used for the frontend, debugging, and agent table formatting. Browsers cannot directly call provider services (due to cross-origin restrictions), so the backend makes a single conversation request. The Key is not stored or displayed. Implemented in `backend/packages/retainpdf-providers/src/provider_probe/ask.rs`.

**Request:** (`deny_unknown_fields`; request body limit is 24 MB, larger than the 2 MB limit for other JSON interfaces; see the interface registration for `large_body`)

```json
{ "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "api_key": "sk-…", "api_protocol": "openai",
  "model": "qwen-vl-max", "system": "You are a formatting checker.", "prompt": "Are these two tables the same?",
  "images": [ { "media_type": "image/png", "data": "<base64>" } ], "max_tokens": 512 }
```

- Required: `api_key`, `model`, and `prompt` (maximum 100,000 characters). `images` can be up to 4 images, each with a maximum decoded size of 4 MB, types: png / jpeg / webp / gif, and `data` is a standard base64 encoding (without the `data:` prefix). `max_tokens` defaults to 1024 and can be up to 8192.
- Changes based on `api_protocol`:  `openai` (default) sends `POST {base_url}/chat/completions` with images as `image_url` + data URL.  For new models that do not recognize `max_tokens`, use `max_completion_tokens` and send the request again. `openai_responses` sends to `/responses` (`input_image`, `store: false`); `anthropic` sends to `/messages` (an `image` block with base64 encoding).
- Address checking and not following redirects are the same as in sections 5 and 6.  A 400 error is returned for missing Key, invalid address, unrecognized model, invalid image, or unrecognized fields.

**Response:** (The provider's responses are all 200; check `ok` / `status`)

```json
{ "ok": true, "status": "ok", "summary": "Model answered", "base_url": "…", "model": "qwen-vl-max", "protocol": "openai",
  "text": "The two tables are the same", "usage": { "input_tokens": 812, "output_tokens": 6 }, "images": 1, "elapsed_ms": 2310,
  "http_status": 200, "provider_code": null, "provider_message": null, "asked_at": "…" }
```

| `status` | When |
|---|---|
| `unauthorized` | 401 / 403;套餐 does not include this model, or the Key type is incorrect (e.g.,智谱 `1311`, `1315`). |
| `rejected` | Other 4xx errors: Common causes include the model not supporting image recognition, the image is too large, or the model name is incorrect (check `provider_message`). |
| `rate_limited` | 429 and the business code indicates rate limiting or the provider is busy, or there is no code (section 3.1). |
| `insufficient_balance` | Starting 2026-11-23: unpaid balance, insufficient funds, not subscribed, or套餐 expired (402, or the business code for unpaid balances as described in section 3.1, often 429). |
| `quota_exceeded` | Starting 2026-11-23: usage or spending limits (business codes for exceeding limits as described in section 3.1). |
| `provider_error` | 5xx errors, redirects, or non-JSON response. |
| `unreachable` | Cannot connect, timeout, or connection is interrupted. |
| `empty` | Received a response but there is no text (possibly all tokens were used for thinking; increase `max_tokens`). |
| `invalid_input` | The Key contains characters that cannot be included in the request header. |

`http_status` is the HTTP status code returned by the provider (can be present even for successful responses; null if there is no response or if the request was not sent), and `provider_code` is the business code in the body (section 3.1). Before 2026-11-23, `provider_code` contained the HTTP status code; starting 2026-11-23, the `status` remains the same for unpaid balances and exceeded limits (401/403 are `unauthorized`, others are `provider_error`), but the `summary` is changed to "The provider rejected this: <reason> (retrying is not helpful)".

## 10. Relationship to Runtime Failure Diagnosis

These interfaces are "pre-validation checks". If authentication problems still occur during runtime, the failure diagnosis process will continue to identify the cause (e.g., MinerU `A0202` invalid Token, `A0211` Token expired). These interfaces provide early detection and prevention, while runtime failure diagnosis provides a fallback for identifying the cause.

A separate directory contains the upstream error codes for each provider (meaning, user-facing messages, how we handle them in runtime, and whether the official documentation matches). This directory is located at `GET /api/v1/providers/error-codes` (2026-11-23, signed, contract `provider-error-codes.v1`), see [Provider Error Codes Interface](03-Provider%20Error%20Codes.md) and [Provider Error Codes](../../reference/error-codes/README.md). The validation interface previously reported all 429 errors as "Available (currently rate-limited)"; starting 2026-11-23, they are separated by business code (section 3.1).  Missing gaps for the same issue in the translation side are also documented in that directory.

See [Provider Probing and Usage](../../ops/planning/api-reorg/20261022-provider-probing-and-usage.md) for solutions and trade-offs.
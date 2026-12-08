> English translation of [docs/api/08-调试诊断/05-服务商校验.md](../../../../../docs/api/08-调试诊断/05-服务商校验.md). The Chinese original is authoritative.

# Provider validation

Since 2026-11-24 this page merges section 11 of `docs/core/api/index.md` and the former `docs/core/rust_api/08-Provider 校验接口.md` (which now only points here). Section numbers follow that former page; "section 3" and "section 8" in the contracts refer to this page.

## Endpoints at a glance

| Endpoint | Description |
|---|---|
| `GET /api/v1/providers/ocr` | OCR provider list, not paginated; see [OCR provider list](../03-OCR/01-Provider%20List.md) |
| `GET /api/v1/providers/error-codes` | Provider error code catalogue (2026-11-23); see [Provider error codes](03-Provider%20Error%20Codes.md) |
| `POST /api/v1/providers/mineru/validate-token` | Check a MinerU token |
| `POST /api/v1/providers/paddle/validate-token` | Check a Paddle token |
| `POST /api/v1/providers/deepseek/validate-token` | Check the key of the translation API (the request body may carry `base_url`, `model`, `api_protocol`; the address keeps its old name) |
| `POST /api/v1/providers/deepseek/balance` | DeepSeek balance |
| `POST /api/v1/providers/translation/models` | Fetch the model list from the translation API (2026-11-19) |
| `POST /api/v1/providers/translation/ask` | Ask the model once using the translation API configuration, optionally with images: at most 4, 4 MB each, request body limit 24 MB (2026-11-22) |

In multi-user mode, everything in this group except `providers/ocr` and `providers/error-codes` is admin-only.

## Checks and balance

Four endpoints, all `POST` and `admin` (in single-machine mode that is the local user); they are foreground requests where the user has clicked a "检测" (Check) button and is waiting for the result. Requests and responses have the contract
[`provider-probes.v1`](../../../../../contracts/provider-probes.v1.schema.json) (2026-11-24; calling functions `validateMineruToken`, `validatePaddleToken`,
`validateDeepSeekToken`, `queryDeepSeekBalance`):

| Endpoint | Request body fields | Returns |
|---|---|---|
| `/api/v1/providers/mineru/validate-token` | `mineru_token` (required), `base_url`, `model_version` | Validation result (section 3 below) |
| `/api/v1/providers/paddle/validate-token` | `paddle_token` (required), `base_url` | Validation result |
| `/api/v1/providers/deepseek/validate-token` | `api_key` (required), `base_url`, `model`, `api_protocol` | Validation result |
| `/api/v1/providers/deepseek/balance` | Same as above (only `api_key` and `base_url` are used) | Balance result (section 4) |

- **Unknown fields in the request body give 400** (since 2026-10-22; previously a misspelled `base_url` silently fell back to the default address and validated a different provider).
  The fields sent by the frontend (`frontend/packages/api/src/providers.ts`) and the CLI (`backend/cli/src/cmd/setup.rs`) are all in the table above; all four fields the CLI sends when querying the balance are accepted.
- An empty required field is also 400 (`mineru_token is required` and the like); a non-compliant address is 400 (section 5). Apart from that, connection failures, wrong keys and provider errors
  are all **200**, with the verdict in `data.ok` and `data.status`.
- The frontend waits only 30 seconds (`PROVIDER_PROBE_TIMEOUT_MS`); the backend timeout must be shorter, see section 6.

## 1. Request body

```json
{ "mineru_token": "mineru-xxxx", "base_url": "https://mineru.net", "model_version": "vlm" }
{ "paddle_token": "xxxx", "base_url": "https://paddleocr.aistudio-app.com" }
{ "api_key": "sk-xxxx", "base_url": "https://api.deepseek.com/v1", "model": "deepseek-chat", "api_protocol": "openai" }
```

- An empty `base_url` uses each provider's default address (`RUST_API_MINERU_BASE_URL`, `RUST_API_PADDLE_BASE_URL`, `RUST_API_DEEPSEEK_BASE_URL`;
  with `api_protocol=anthropic` the default is `https://api.anthropic.com/v1`).
- `model_version` defaults to `vlm`. `api_protocol` is `openai` (default), `openai_responses` or `anthropic`; the probe sends its request in the protocol translation actually uses.
- If the translation API's `model` is empty, only the model list is queried (only the key is verified); if it is filled in, one minimal request with `max_tokens: 1` is sent, verifying key, address and model together. In OpenAI format, if the provider answers 400 saying it does not accept `max_tokens` (OpenAI's gpt-5.x and o series; `param` is `max_tokens` or the body mentions `max_completion_tokens`), the request is sent again with `max_completion_tokens: 16` (issue #161).

## 2. How each provider is probed

- MinerU: request an upload URL (`POST /api/v4/file-urls/batch`); no file is uploaded and no OCR job is created.
- Paddle: query a job with a random ID (`GET /api/v2/ocr/jobs/<随机>`, `<随机>` = random); 404 / job not found counts as authentication passed.
- Translation API: a minimal request to `/chat/completions`, `/responses` or Anthropic `/messages`; `GET /models` when `model` is empty.
- Balance: only queried when `base_url` is the official DeepSeek address; sent to the fixed `RUST_API_DEEPSEEK_BALANCE_URL` from the configuration, so the key is never sent to a user-entered address.

## 3. Validation result

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "ok": false,
    "status": "expired",
    "summary": "MinerU Token 已过期",
    "retryable": false,
    "http_status": 200,
    "provider_code": "A0211",
    "provider_message": "token expired",
    "operator_hint": "更换新 Token",
    "trace_id": "trace-1",
    "base_url": "https://mineru.net",
    "checked_at": "2026-04-06T08:30:00Z"
  }
}
```

(`"MinerU Token 已过期"` = "MinerU token has expired"; `"更换新 Token"` = "Replace with a new token".)

The three validation endpoints share this one structure (called `ProviderProbeView` in Rust; before 2026-10-22 it was `MineruTokenValidationView`, the JSON did not change).

- `summary` is Chinese text for the user; `operator_hint` is a suggested next step and may include the raw underlying error.
- `http_status` (number, since 2026-11-23): the HTTP status code the provider returned; `null` when no response was received (connection failure, timeout).
  When MinerU or Paddle validation succeeds the status code is not recorded either, so it is also `null`.
- `provider_code` (string): **the provider's own business code**, read from the body (MinerU `A0211`, Paddle `errorCode`, Zhipu `1113`,
  OpenAI `insufficient_quota`, Bailian `Arrearage`…; how it is read is in section 3.1); `null` when the body has none.
  Before 2026-11-23 the translation API put the HTTP status code here (`"429"`, `"200"` on success), and MinerU also substituted the HTTP status code when it had no business code;
  now the HTTP status code is only in `http_status`. Neither the frontend nor the CLI reads this field (checked 2026-11-23), so its meaning was changed directly instead of adding a new field.
- `provider_message` and `operator_hint` are at most 500 characters; longer values are truncated and end with `…` (so a whole error page returned by the provider is not passed to the frontend verbatim).
- The response never contains the key itself: the key goes only in request headers, and a `base_url` with username/password gives 400 straight away.
- The UI decides by `ok`; `status` is for finer hints and **may gain values in the future**; treat unknown values by `ok` + `summary`.

### `status` values

| `status` | `ok` | MinerU | Paddle | Translation API | Meaning |
|---|---|---|---|---|---|
| `valid` | true | ✓ | ✓ | ✓ | Usable |
| `rate_limited` | true | | | ✓ | Key and model were both accepted, but right now rate-limited or the provider is busy (429, and the business code is not of the arrears/quota kind, see 3.1) |
| `unauthorized` | false | ✓ | ✓ | ✓ | Key / token invalid or lacks permission (401, 403, MinerU `A0202`, etc.); also when the plan does not include this model or the key type is wrong (Zhipu `1311`, `1315`, even though they are 429) |
| `expired` | false | ✓ | | | Token has expired (MinerU `A0211`) |
| `model_unavailable` | false | | | ✓ | Key passed, but the model name does not exist or is not enabled; when upstream points at a different parameter (`error.param` is not `model`, or `code` is `unsupported_parameter` / `unsupported_value`) it does not count and goes to `provider_error` |
| `insufficient_balance` | false | | | ✓ | Arrears, insufficient balance, not subscribed, plan expired: 402, or a business code of this kind (OpenAI `credit_balance_exhausted`, Zhipu `1113`/`1309`/`1314`, Bailian `Arrearage`, etc., often 429 or 400) |
| `quota_exceeded` | false | | | ✓ | Since 2026-11-23: a usage or spending limit was reached (OpenAI `insufficient_quota`, Anthropic `enforced_spend_limit_reached`, Zhipu `1308`/`1310`/`1316`–`1321`, Bailian `BudgetLimitExceeded`, OpenCode "Policy budget exceeded", etc.); wait for the reset or raise the limit |
| `invalid_input` | false | | | ✓ | The key contains line breaks, full-width spaces or other characters that cannot go in a request header; the request was not sent |
| `redirected` | false | ✓ | ✓ | ✓ | The provider returned 3xx. Validation does not follow redirects (section 6); check the address |
| `network_error` | false | ✓ | ✓ | ✓ | No response received from the provider (connection failure, timeout, dropped midway); Paddle and the translation API also count 5xx here |
| `provider_error` | false | ✓ | ✓ | ✓ | The provider returned some other error; unclear whether it is a key problem |

For `insufficient_balance`, `quota_exceeded` and the plan-related `unauthorized`, the `summary` is 「翻译 API 不可用：<原因和下一步>」 ("Translation API unavailable: <reason and next step>"),
for example 「翻译 API 不可用：智谱账户欠费或余额不足（也没有可用资源包），请充值后再用」 ("Translation API unavailable: the Zhipu account is in arrears or has insufficient balance (and no usable resource pack); top up before using it again"); `operator_hint` is 「这不是限流，过一会儿重试也没用；处理好之前翻译会失败。」 ("This is not rate limiting; retrying later will not help; translation will fail until this is resolved.").

`retryable` is `true` only for `network_error` and `provider_error` (key, model, balance and address problems all need the user to change the configuration first);
`provider_error` can also be `false`, for example when the provider does not support the `/responses` endpoint, or rejects some parameter in the probe request (`summary` names the parameter, and `provider_message` ends with the upstream error code).

### 3.1 Business codes and 429 (2026-11-23)

With several providers HTTP 429 is not just rate limiting: OpenAI's exhausted quota, Zhipu arrears `1113`, Bailian `Arrearage`, Anthropic's monthly spending cap
and OpenCode's workspace budget all come as 429. Previously translation API validation looked only at the status code and reported every 429 as 「可用（当前被限流）」 ("usable (currently rate-limited)"), so a key in arrears also got a green light.
Now the business code in the body is read to tell them apart; the code is in `backend/packages/retainpdf-providers/src/upstream_limits.rs`
(`upstream_error_code`, `classify_upstream_limit`, exported from the `retainpdf-providers` facade; anywhere else in Rust that needs to classify 429 uses it too).

The business code is looked up in this order; the first one with a value counts:

1. Anthropic's `error.details.error_code`;
2. `error.code` (OpenAI, Zhipu, Bailian compatible mode; numbers accepted too);
3. top-level `code` (Bailian native protocol, Z.ai's alternative format);
4. `error.type` (Anthropic; OpenAI billing errors that only give a type);
5. if none of those, a fixed phrase in the message is used: OpenCode's `Policy budget exceeded`, `Insufficient account funds`,
   Bailian Coding Plan's `hour/week/month allocated quota exceeded`. These phrases are checked before the codes (when OpenCode forwards inside an Anthropic wrapper, the wrapper's type is a generic rate limit).

| Category | Codes (examples) | `status` from key validation |
|---|---|---|
| Rate limit | 429 without a code, OpenAI `rate_limit_exceeded`/`slow_down`, Anthropic `rate_limit_error`/`ramp_limit_exceeded`, Zhipu `1302`, Bailian `Throttling.*` (except the overload kind), `limit_requests` | `rate_limited` (`ok: true`, 「可用（当前被限流）」 "usable (currently rate-limited)") |
| Provider busy | Zhipu `1305`, Bailian `Throttling.ServiceOverloaded`/`ResourceExhausted` (all 429) | `rate_limited` (`ok: true`, 「可用（服务商当前繁忙）」 "usable (provider currently busy)") |
| Arrears | 402; OpenAI `credit_balance_exhausted`; Anthropic `billing_error`, 400 "Your credit balance is too low"; Zhipu `1113`/`1309`/`1314`; Bailian `Arrearage` (400/403), `CommodityNotPurchased`, `PrepaidBillOverdue`, `PostpaidBillOverdue`; OpenCode "Insufficient account funds" | `insufficient_balance` |
| Quota, limits | OpenAI `insufficient_quota` (code or type), `billing_hard_limit_reached`, `*_spend_limit_exceeded`, `organization_usage_limit_exceeded`; Anthropic `enforced_spend_limit_reached`, 400 "You have reached your specified … limits"; Zhipu `1308`/`1310`/`1313`/`1316`–`1321`; Bailian `BudgetLimitExceeded`, `AllocationQuota.FreeTierOnly` (403), Coding Plan time-window quotas; OpenCode "Policy budget exceeded" | `quota_exceeded` |
| Not in plan, wrong key type | Zhipu `1311`, `1315` | `unauthorized` |

Two special rules:

- Bailian compatible mode's `insufficient_quota` is TPS/TPM rate limiting (`Throttling.AllocationQuota`), the opposite of OpenAI's code of the same name: if the host name contains
  `dashscope` or ends with `aliyuncs.com` it is treated as rate limiting, and counts as quota exhausted only when the message mentions the free quota (free / 免费).
- When the official Anthropic address (`*.anthropic.com`) returns 429 `rate_limit_error` with no `details.error_code` and no `retry-after` response header,
  it is treated as a spending cap (per the official documentation). Third-party Anthropic-compatible addresses do not get this rule.

Unrecognised 429s are still treated as rate limiting; non-429s with unrecognised codes follow the old classification (401/403 → `unauthorized`, 5xx → `network_error`…).
No extra requests are sent; only this one response's body and headers are inspected. When only a key is filled in and no model (going through `GET /models`), arrears and quota kinds are still reported as unavailable, and an ordinary 429 is still `provider_error`.

The code tables come from each provider's official error code documentation (fetched 2026-11-23), the same batch of data as the error code catalogue ([Provider error codes](../../reference/error-codes/README.md));
the table here is a small copy for the probe endpoints only (covering just the five kinds rate limit, busy, arrears, quota and plan), and the unit test `codes_agree_with_the_error_code_catalogue`
checks that every code is in the catalogue and the categories match (the only intentional difference is Zhipu `1313`: the catalogue classes it as rate limiting, here it counts as unusable because it requires a manual appeal).

## 4. Balance result

```json
{
  "ok": true, "status": "available", "summary": "DeepSeek 余额可用：CNY 12.30", "retryable": false,
  "is_available": true,
  "balance_infos": [{ "currency": "CNY", "total_balance": "12.30", "granted_balance": "0.00", "topped_up_balance": "12.30" }],
  "http_status": 200, "provider_code": null, "provider_message": null, "trace_id": null,
  "base_url": "https://api.deepseek.com/v1", "checked_at": "2026-10-22T08:30:00Z"
}
```

(`"DeepSeek 余额可用：CNY 12.30"` = "DeepSeek balance available: CNY 12.30".)

| `status` | Meaning |
|---|---|
| `available` | Balance available |
| `insufficient_balance` | Insufficient balance (`is_available=false` in the response, or 402) |
| `unauthorized` | Invalid key (401, 403) |
| `unsupported_provider` | `base_url` is not the official DeepSeek address; not queried |
| `redirected` | The balance endpoint returned 3xx; not followed |
| `network_error` | No response received, or 5xx |
| `provider_error` | Other HTTP error |

`http_status` and `provider_code` are kept separate as in the validation result (since 2026-11-23): `http_status` is the status code returned by the balance endpoint, `provider_code` is the business code in the body
(DeepSeek hardly has any, so it is mostly `null`; previously the HTTP status code was stored here).

## 5. Address check

`base_url` first goes through `validate_provider_base_url`: it must be http(s) and must not carry a username/password; whether it may reach the local machine and private networks depends on the deployment mode:

| Deployment | Loopback (`127.0.0.1`, `localhost`, `::1`) and private networks (`10/8`, `172.16/12`, `192.168/16`, `fc00::/7`) | Link-local (`169.254/16`, `fe80::/10`, cloud host metadata) |
|---|---|---|
| Single-machine (default) | Allowed (since 2026-10-22; local Ollama and vLLM must be validatable) | Blocked |
| Multi-user | Blocked (behaviour unchanged) | Blocked |
| `RUST_API_ALLOW_PRIVATE_PROVIDER_URLS=1` set | Allowed | Allowed |

A blocked address gives 400, with `message` stating the reason (`base_url host is not allowed; …`). Only the literal address is checked; a domain resolving to a private network is not blocked (multi-user is frozen, so this is only recorded).

## 6. Timeouts, retries, redirects

The validation endpoints use a client separate from the one for real job runs (timeouts and retries of real jobs are unaffected):

- Timeout: all four endpoints share `RUST_API_PROVIDER_PROBE_TIMEOUT_SECS`, default 20 seconds; if unset, the old name `RUST_API_DEEPSEEK_PROBE_TIMEOUT_SECS` is accepted.
  Previously MinerU and Paddle validation used the 120 seconds of real jobs (Paddle also retried 3 times), so the frontend gave up first after 30 seconds. If it is set longer than 30 seconds, the web UI will show 「检测超时」 ("check timed out") first.
- No retries: Paddle validation tries only once.
- No redirect following: a 3xx from the provider directly gives `redirected`. Following it would carry the key to the redirect target (reqwest only strips `Authorization` across hosts,
  and does not know Anthropic's `x-api-key`), and the redirect target would also bypass the address check of section 5. Common causes: http and https swapped, or the address has one path segment too many or too few.

## 7. How the frontend uses them

1. The user enters or updates a key / token and clicks Check;
2. Call the corresponding endpoint, look at `data.ok`, show `data.summary`;
3. On failure `operator_hint` can be added; in debug mode also `http_status`, `provider_code`, `provider_message`, `trace_id`.

## 8. Fetching the translation API's model list (2026-11-19)

`POST /api/v1/providers/translation/models` (admin; contract [`translation-providers.v1`](../../../../../contracts/translation-providers.v1.schema.json), calling function `listTranslationProviderModels`). Used by 「从服务商拉取」 ("Fetch from provider") for models in the settings: the browser cannot call the provider directly (CORS, and the key must not be sent out),
so the backend performs one `GET {base_url}/models` on its behalf. The key is not stored after use and not echoed back.

Request (`deny_unknown_fields`):

```json
{ "base_url": "https://api.deepseek.com/v1", "api_key": "sk-…", "api_protocol": "openai" }
```

- `api_protocol`: `openai` (default, also covers `openai_responses`) sends `GET {base_url}/models` with `Authorization: Bearer`;
  `anthropic` sends `GET {…/v1}/models` with `x-api-key` + `anthropic-version`, paging by `has_more` / `last_id` (at most 10 pages).
- When `base_url` is empty: Anthropic uses the official address, others use the default translation address (same as key validation).
- Address check, timeout and no redirect following are the same as in sections 5 and 6 above; a missing key or non-compliant address is 400.

Response (always 200; look at `ok` / `status`):

```json
{ "ok": true, "status": "ok", "summary": "拉到 4 个模型，其中 2 个对话模型", "source": "provider",
  "base_url": "https://api.deepseek.com/v1", "fetched_at": "…", "http_status": null, "provider_code": null, "provider_message": null,
  "chat_models": 2,
  "models": [ { "id": "deepseek-flash", "display_name": null, "owned_by": "deepseek", "created": 1760000000,
                "kind": "chat", "price_provider": "deepseek", "price_basis": "host",
                "price": { "input": 0.15, "output": 0.6, "cache_read": 0.003, "cache_write": null, "tiers": [], "peak_multiplier": 2.0 } } ] }
```

(`"拉到 4 个模型，其中 2 个对话模型"` = "Fetched 4 models, 2 of them chat models".)

- `models` is sorted by `id` and deduplicated (the first of duplicates is kept), at most 2000. Recognised list shapes: `{"data": [...]}`, a bare array, `{"models": [...]}`
  (Gemini's `name: "models/…"` has the prefix stripped).
- `kind`: names that show embedding, speech, image generation, moderation, reranking, OCR, realtime, video and the like are recorded as `other`, the rest as `chat`; `chat_models` is the count of `chat`.
  The frontend lists only `chat` by default, and the others under 「显示全部」 ("Show all").
- `price`: the same shape and the same pricing-match rules as `POST /api/v1/usage/prices` (US dollars per million tokens; `null` if not found).
- When `status` is not `ok`, `models` is empty:

| `status` | When | UI |
|---|---|---|
| `unsupported` | Provider returns 404 / 405 / 501, or returns something that is not JSON / has no model list | 「这个接口不支持列模型，请手动填」 ("This API does not support listing models; please fill it in manually") |
| `unauthorized` | 401 / 403 | Wrong key or no permission |
| `invalid_input` | The key contains line breaks, full-width spaces or other characters that cannot go in a request header | Ask the user to paste it again |
| `unreachable` | Connection failure, timeout, dropped midway while reading | Retry later |
| `provider_error` | Other errors, redirects, list too large (8 MB) | Show `summary`; when debugging look at `http_status`, `provider_code`, `provider_message` |

`provider_message` is the provider's raw error text, truncated to 500 characters, with any occurrence of the key replaced by `[REDACTED]`.

`http_status` is the HTTP status code the provider returned on error (`null` on success or when no response was received), `provider_code` is the business code in the body (section 3.1; `null` if none);
before 2026-11-23 `provider_code` held the HTTP status code. When the business code identifies arrears, exhausted quota or a plan that does not include the model, `status` stays as before (401/403 is `unauthorized`,
everything else `provider_error`), and `summary` becomes 「服务商说这个 Key 现在不能用：<原因>」 ("The provider says this key cannot be used right now: <reason>").

## 9. Asking the model once with the translation API configuration, optionally with images (2026-11-22)

`POST /api/v1/providers/translation/ask` (admin; contract [`translation-providers.v1`](../../../../../contracts/translation-providers.v1.schema.json), calling function
`askTranslationProviderModel`). For the frontend, debugging and the future table-layout agent: the browser cannot call the provider directly, so the backend sends one chat request on its behalf. The key is not stored after use and not echoed back.
Implemented in `backend/packages/retainpdf-providers/src/provider_probe/ask.rs`.

Request (`deny_unknown_fields`; request body limit 24 MB, larger than the 2 MB of other JSON endpoints, see `large_body` in the endpoint registry):

```json
{ "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "api_key": "sk-…", "api_protocol": "openai",
  "model": "qwen-vl-max", "system": "你是排版检查员。", "prompt": "这两张表一样吗？",
  "images": [ { "media_type": "image/png", "data": "<base64>" } ], "max_tokens": 512 }
```

(`"你是排版检查员。"` = "You are a layout checker."; `"这两张表一样吗？"` = "Are these two tables the same?")

- Required: `api_key`, `model`, `prompt` (at most 100000 characters). `images`: at most 4, each at most 4 MB after decoding, type png / jpeg / webp / gif;
  `data` is standard base64 (without a `data:` prefix). `max_tokens` defaults to 1024, at most 8192.
- The format changes with `api_protocol`: `openai` (default) sends `POST {base_url}/chat/completions` with images as `image_url` + data URL, and if a newer model does not accept `max_tokens`
  it is sent again with `max_completion_tokens`; `openai_responses` sends `/responses` (`input_image`, `store: false`); `anthropic` sends
  `/messages` (`image` blocks, base64).
- Address check and no redirect following are the same as in sections 5 and 6; the timeout is extended to 180 seconds (looking at images takes time). A missing key / model / prompt, bad images, a non-compliant address
  or unknown fields give 400.

Response (all provider-side outcomes are 200; look at `ok` / `status`):

```json
{ "ok": true, "status": "ok", "summary": "模型已回答", "base_url": "…", "model": "qwen-vl-max", "protocol": "openai",
  "text": "两张表一样", "usage": { "input_tokens": 812, "output_tokens": 6 }, "images": 1, "elapsed_ms": 2310,
  "http_status": 200, "provider_code": null, "provider_message": null, "asked_at": "…" }
```

(`"模型已回答"` = "The model answered"; `"两张表一样"` = "The two tables are the same".)

| `status` | When |
|---|---|
| `unauthorized` | 401 / 403; the plan does not include this model, or the key type is wrong (Zhipu `1311`, `1315`) |
| `rejected` | Other 4xx: commonly the model does not support images, the image is too large, or the model name is wrong (see `provider_message`) |
| `rate_limited` | 429 and the business code is rate limiting or provider busy, or there is no code (section 3.1) |
| `insufficient_balance` | Since 2026-11-23: arrears, insufficient balance, not subscribed, plan expired (402, or an arrears-kind business code from section 3.1, often 429) |
| `quota_exceeded` | Since 2026-11-23: usage or spending limit (a quota-kind business code from section 3.1) |
| `provider_error` | 5xx, redirect, response is not JSON |
| `unreachable` | Connection failure, timeout, dropped midway while reading |
| `empty` | A response came back but without text (possibly all spent on thinking; increase `max_tokens`) |
| `invalid_input` | The key contains characters that cannot go in a request header |

`http_status` is the HTTP status code the provider returned (present on success too; `null` on connection failure, timeout, or when the request was not sent), `provider_code` is the business code in the body (section 3.1).
Previously every 429 was `rate_limited` with the `summary` 「服务商限流或额度不够」 ("provider rate limit or insufficient quota"), and `provider_code` held the HTTP status code; since 2026-11-23 they are separated by business code,
and the `summary` for the arrears and quota kinds is 「服务商拒绝了：<原因>（重试没用）」 ("The provider refused: <reason> (retrying will not help)").

On the Python side (`request_chat_content`, used by the translation and table agents) images can now be sent too: write the message `content` as a list of parts (`model_wire.text_part` /
`model_wire.image_part`), and each of the three protocols uses its own format; see the beginning of `backend/translation/retainpdf_translation/llm/shared/model_wire.py`.
The Rust model executor (`RETAIN_MODEL_EXECUTOR`) also accepts images since 2026-11-25: only data URL images in user messages, at most 4 at a time; the rules are in "模型执行器的内部接口" (Internal API of the model executor) in `docs/core/api/runtime.md`;
anything it cannot accept (URL images, images in system, more than 4) raises an error right away on the Python side, so images are never silently dropped.

## 10. Relation to runtime failure diagnosis

These endpoints are "pre-flight validation". If authentication problems still occur at runtime, job failure diagnosis keeps identifying them (for example MinerU `A0202` invalid token, `A0211` token expired):
these endpoints catch problems before submission, and failure diagnosis provides the fallback attribution during the run.

Upstream error codes of each provider (meaning, hint for the user, how we handle them at runtime, and whether they match the official descriptions) have a separate catalogue endpoint `GET /api/v1/providers/error-codes`
(2026-11-23, signed, contract `provider-error-codes.v1`); see [Provider error codes endpoint](03-Provider%20Error%20Codes.md),
[Provider error codes](../../reference/error-codes/README.md). The probe endpoints used to report every 429 as 「可用（当前被限流）」 ("usable (currently rate-limited)"); since 2026-11-23 they are separated by business code (section 3.1);
the corresponding gap on the runtime translation side is still recorded in the catalogue.

For the plan and trade-offs see [Provider probing and usage](../../ops/planning/api-reorg/20261022-provider-probing-and-usage.md).

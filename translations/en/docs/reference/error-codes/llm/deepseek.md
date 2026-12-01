> English translation of [docs/reference/error-codes/llm/deepseek.md](../../../../../../docs/reference/error-codes/llm/deepseek.md). The Chinese original is authoritative.

```
<!-- This file is generated from backend/api/src/api_tests/provider_error_codes.rs in the backend/packages/retainpdf-providers/error-codes/ directory.  Do not modify it manually:
     UPDATE_ERROR_CODES=1 cargo test -p retainpdf-api --lib provider_error_codes -->

# DeepSeek Error Codes

This section describes the error codes for the DeepSeek translation model service. The API hostname is `api.deepseek.com`. Data is located at [`backend/packages/retainpdf-providers/error-codes/llm/deepseek.json`](../../../../../../backend/packages/retainpdf-providers/error-codes/llm/deepseek.json); the API endpoint is `GET /api/v1/providers/error-codes?provider=deepseek`.  Return to the [error code index](../README.md).

The meanings and prompts are paraphrased; the original source is indicated for each entry.

## What DeepSeek Errors Look Like

DeepSeek distinguishes errors only based on HTTP status codes; it does not have a separate table of business-specific error codes. The `code` column below represents the HTTP status code. The official error code documentation does not provide the structure of the error response body, but it mentions that error messages in 400/422 errors will provide instructions on how to correct the issue. DeepSeek uses an OpenAI-compatible API, and the actual error body is typically in the OpenAI format: `{"error": {"message", "type", "param", "code"}}`. However, this is not explicitly documented and is unverified. The documentation does not mention the `Retry-After` header. Additionally, non-streaming requests will continuously receive empty lines while queuing, while streaming requests will receive the SSE comment `: keep-alive`, which needs to be skipped during HTTP parsing. If a request does not begin processing within 10 minutes, the server will close the connection.

## How to Distinguish Different Meanings for the Same Status Code

- No business-specific codes; the HTTP status itself is used for differentiation: 429 indicates concurrency/rate limiting (retryable), 402 indicates insufficient balance (non-retryable), and 503 indicates overload, unlike ZhiPu, which often combines multiple reasons into a single 429 error.
- The documentation does not have dedicated status codes for "model not found," "context too long," or "content violation." These are likely to fall under 400 or 422, and the specific meaning must be determined by examining the error message (unverified).
- When queuing, non-streaming requests will continuously receive empty lines, while streaming requests will receive the SSE comment `: keep-alive`, which must be skipped. If processing does not begin within 10 minutes, the server will disconnect.

## How RetainPDF Handles These Errors

These errors are handled within the translation request layer (using the OpenAI chat protocol) and represent the default translation service provider. DeepSeek errors are mapped to our request layer rules based on the HTTP status code. The balance is checked separately for the detection API.

There are 10 entries, with 0 gaps (0 high, 0 medium, 0 low), and 1 entry is "not found." A complete table of gaps based on user impact can be found at the [index](../README.md#缺口汇总).

## Error Codes

The "Code" column shows the code returned by the service provider. If the service provider does not have a code, we have assigned a number in parentheses (which corresponds to the `id` in the API).

| Code | HTTP | Category | Retryable | Meaning | User Prompt | How RetainPDF Handles | Matches | Source |
|---|---|---|---|---|---|---|---|---|
| (http_400) | 400 | Invalid Request ( `invalid_request` ) | No | The request body is incorrectly formatted. | DeepSeek does not accept this request format; please check the request parameters according to the instructions in the error message. | Fails only in this part → `upstream_bad_request`: 400 is not retried; the request fails, but other parts continue; if the entire document fails, it is categorized as "Upstream service rejected the request (400)." Automatic downgrade and retry for `temperature`, `think_steps`, and `json_schema`. | Matches | [Documentation](https://api-docs.deepseek.com/quick_start/error_codes) |
| (http_401) | 401 | Authentication Failed ( `auth` ) | No | Invalid API Key, authentication failed. | Check if the DeepSeek API Key is entered correctly. If not, create one on the DeepSeek platform. | Translation stops completely → `auth_failed`: Not retried; this API endpoint and Key are recorded as rejected. Subsequent requests in the same run will not be sent, and the entire translation will stop (the agent engine will also report AuthFailed). Translation can be resumed after changing the Key. The detection API reports "Invalid DeepSeek API Key." | Matches | [Documentation](https://api-docs.deepseek.com/quick_start/error_codes) |
| (http_402) | 402 | Insufficient Balance ( `billing` ) | No | Account balance is insufficient. | The DeepSeek account balance is insufficient; please recharge before trying again. | Translation stops completely → `upstream_quota_exhausted`: 402 is not retried; the entire translation stops and is categorized as "Upstream account balance insufficient" (non-retryable) (the agent engine reports QuotaExhausted). | Matches | [Documentation](https://api-docs.deepseek.com/quick_start/error_codes) |
| (http_408) | 408 | Timeout ( `timeout` ) | Yes | Timeout caused by slow file upload (OCR, speech-to-text, etc.). | The file upload to DeepSeek timed out; check the network and retry. | Retry with backoff: Retry with exponential backoff (408, 429, 500, 502, 503, 504, 529 are on the retry list); if retries are exhausted, this part fails, and the rest of the document continues. | Matches | [Documentation](https://api-docs.deepseek.com/quick_start/error_codes) |
| (http_413) | 413 | File Issue ( `file` ) | No | The uploaded file exceeds the size limit (OCR, speech-to-text, etc.). | The file exceeds the size limit of DeepSeek; please reduce the file size. | Not found: 413 only occurs in file upload interfaces (OCR, speech); it is rarely encountered in chat completion requests. | — | [Documentation](https://api-docs.deepseek.com/quick_start/error_codes) |
| (http_422) | 422 | Invalid Request ( `invalid_request` ) | No | The request contains invalid parameter values. | DeepSeek does not accept a specific parameter value; adjust the model parameters according to the error message. | Fails only in this part → `upstream_bad_request`: Not retried; this part fails and is categorized as `upstream_bad_request`; the summary includes the actual status code and the service provider's `error.message` (one line, maximum 160 characters, excluding the request body and Key); the Rust executor records `provider_rejected_request`. | Matches | [Documentation](https://api-docs.deepseek.com/quick_start/error_codes) |
| (http_429) | 429 | Rate Limit ( `rate_limit` ) | Yes | The request is too frequent or exceeds the concurrency/QPS limit. | The DeepSeek concurrency limit has been triggered; reduce concurrency and retry. | Retry with backoff → `upstream_rate_limited`: Retry with exponential backoff, respecting the `Retry-After` header; abandon the request after waiting for more than 300 seconds. DeepSeek's 429 only indicates concurrency/rate limiting; insufficient balance results in 402 and is not combined. ([#56](https://github.com/wxyhgk/retain-pdf/issues/56)) | Matches | [Documentation](https://api-docs.deepseek.com/quick_start/error_codes) |
| (http_500) | 500 | Server Error ( `server` ) | Yes | A DeepSeek server error occurred. | A DeepSeek server error occurred; retry after a while. If this continues to occur, please contact DeepSeek. | Retry with backoff: Retry with exponential backoff (408, 429, 500, 502, 503, 504, 529 are on the retry list); if retries are exhausted, this part fails, and the rest of the document continues. | Matches | [Documentation](https://api-docs.deepseek.com/quick_start/error_codes) |
| (http_503) | 503 | Service Unavailable ( `overloaded` ) | Yes | The server is overloaded due to high traffic. | The DeepSeek service is busy; try again later. | Retry with backoff: Retry with exponential backoff (408, 429, 500, 502, 503, 504, 529 are on the retry list); if retries are exhausted, this part fails, and the rest of the document continues. | Matches | [Documentation](https://api-docs.deepseek.com/quick_start/error_codes) |
| (http_504) | 504 | Timeout ( `timeout` ) | Yes | The request did not complete within the timeout period (OCR or document upload, etc.). | DeepSeek processing timed out; try again later or reduce the file size. | Retry with backoff: Retry with exponential backoff (408, 429, 500, 502, 503, 504, 529 are on the retry list); if retries are exhausted, this part fails, and the rest of the document continues. | Matches | [Documentation](https://api-docs.deepseek.com/quick_start/error_codes) |

## Related Code

- [`backend/packages/retainpdf-providers/src/model_executor/upstream_codes.rs`](../../../../../../backend/packages/retainpdf-providers/src/model_executor/upstream_codes.rs)
- [`backend/pipeline/retainpdf_pipeline/foundation/shared/structured_errors.py`](../../../../../../backend/pipeline/retainpdf_pipeline/foundation/shared/structured_errors.py)
- [`backend/translation-agent/retainpdf_translation_agent/agent.py`](../../../../../../backend/translation-agent/retainpdf_translation_agent/agent.py)
- [`backend/translation-agent/retainpdf_translation_agent_engine/agent_openai.py`](../../../../../../backend/translation-agent/retainpdf_translation_agent_engine/agent_openai.py)
- [`backend/translation/retainpdf_translation/llm/providers/deepseek/client.py`](../../../../../../backend/translation/retainpdf_translation/llm/providers/deepseek/client.py)
- [`backend/translation/retainpdf_translation/llm/providers/deepseek/transport.py`](../../../../../../backend/translation/retainpdf_translation/llm/providers/deepseek/transport.py)
- [`backend/translation/retainpdf_translation/llm/shared/upstream_error_codes.py`](../../../../../../backend/translation/retainpdf_translation/llm/shared/upstream_error_codes.py)
- [`backend/translation/retainpdf_translation/llm/shared/upstream_resilience.py`](../../../../../../backend/translation/retainpdf_translation/llm/shared/upstream_resilience.py)

## Notes

- DeepSeek does not have business-specific codes; the HTTP status code itself is used for differentiation: 429 indicates concurrency/rate limiting (retryable), 402 indicates insufficient balance (non-retryable), and 503 indicates overload, unlike ZhiPu, which often combines multiple reasons into a single 429 error.
- The documentation does not have dedicated status codes for "model not found," "context too long," or "content violation." These are likely to fall under 400 or 422, and the specific meaning must be determined by examining the error message (unverified).
- 408, 413, and 504 are not listed in the task's status codes, but they are present in this document, indicating that they are more common in OCR, speech-to-text, and document upload interfaces, and are less common in regular chat completion requests.
- Rate limiting: Concurrency is calculated per account (regardless of the Key used), with a default concurrency limit of 2500 for `deepseek-flash` and 500 for `deepseek-v4-pro`. Exceeding this limit results in a 429 error. With user ID isolation enabled, each user ID also has the same limit.
- The official documentation does not specify the error response body structure or the `Retry-After` header.

## References

- [Error Codes](https://api-docs.deepseek.com/quick_start/error_codes) (Archived 2026-11-23)
- [Rate Limit & Isolation](https://api-docs.deepseek.com/quick_start/rate_limit) (Archived 2026-11-23)

## Seen in Issues

- [#56](https://github.com/wxyhgk/retain-pdf/issues/56): A maintainer suggested reducing concurrency to avoid 429 errors.

## Related Documentation

- [`docs/reference/LLM_api/DeepSeek/错误码.md`](../../../../docs/reference/LLM_api/DeepSeek/错误码.md)
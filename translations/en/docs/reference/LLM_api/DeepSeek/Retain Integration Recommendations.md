> English translation of [docs/reference/LLM_api/DeepSeek/Retain_接入建议.md](../../../../../../docs/reference/LLM_api/DeepSeek/Retain_接入建议.md). The Chinese original is authoritative.

# Recommendations for Integration

Based on the current documentation in the `docs/reference/LLM_api/DeepSeek` directory and the latest official model specifications, the following capabilities are most valuable for direct use in the current project.

## 1. Default Model

- The default model is `deepseek-flash`.
- `deepseek-chat` / `deepseek-reasoner` are currently compatible, but the official documentation indicates that they will be deprecated in the future. They should not be used as the new default.

### Why `deepseek-flash` instead of `deepseek-v4-flash` as mentioned in the documentation?

The sections "Models & Pricing" and "First API Call" in the same directory are direct transcriptions from the official documentation, which state:
`deepseek-v4-flash`; however, on September 16, 2026, testing revealed that the DeepSeek API specifications do not match the documentation:

| Source | Model Name |
|---|---|
| Official Documentation (archived in this directory) | `deepseek-v4-flash`, `deepseek-v4-pro` |
| Response from `GET /v1/models` | `deepseek-flash`, `deepseek-v4-pro` |
| Error message for unknown model (400) | "supported API model names are deepseek-flash, deepseek-v4-pro" |

While sending `deepseek-v4-flash` still works, the `model` field in the response body returns:
`deepseek-flash` – the service provider is performing an alias mapping. Therefore, the project's default value is unified to `deepseek-flash`, which is the actual model accepted by the API, avoiding reliance on this mapping. If the provider tightens the alias, hardcoding the documented name would cause errors across the board.

The official documentation archive should remain unchanged to avoid modifying the original transcriptions, even if it doesn't "match the code."
The files under `tests/fixtures/golden-jobs/**` are historical task snapshots, and the `deepseek-v4-flash` within them represents the parameters that were actually used at the time and should not be modified.

## 2. Most Directly Useful Capabilities for the Current Project

- `JSON Output`:
  Suitable for our current translation categorization, failure diagnosis, and structured return scenarios.
- `1M context`:
  Beneficial for long documents, long-context rules, and terminology tables.
- `Context Cache / KV Cache`:
  Offers significant cost optimization benefits for batch translation of repetitive system prompts, long rules, and long terminology tables.
- `Tool Calls`:
  Not essential in the main process, but potentially valuable for failure diagnosis, rule selection, and external terminology queries.
- `Error Codes`:
  401 / 402 / 422 / 429 / 500 / 503 should be mapped to our existing failure categories and retry strategies.

## 3. Recommended Priority Tasks for the Backend

- Standardize the default model to `deepseek-flash`.
- Maintain the structured return capability with `response_format={"type":"json_object"}`.
- Continue to strengthen retries and fallback mechanisms for DeepSeek 429 / 503 errors.
- Evaluate the feasibility of integrating long system prompts, rule text, and terminology tables into the context cache.
- Avoid using `deepseek-chat` in new examples, default values, and debugging tools.

## 4. Related Documentation

- [Models & Pricing](../../../../../../docs/reference/LLM_api/DeepSeek/模型 & 价格.md)
- [JSON Output](./JSON_output.md)
- [Tool Calls](../../../../../../docs/reference/LLM_api/DeepSeek/Tool Calls.md)
- [Error Codes](./错误码.md)
- [Token Usage Calculation](../../../../../../docs/reference/LLM_api/DeepSeek/Token 用量计算.md)
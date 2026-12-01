> English translation of [docs/reference/LLM_api/README.md](../../../../../docs/reference/LLM_api/README.md). The Chinese original is authoritative.

# LLM Provider Documentation

This section archives documentation related to LLM providers and integration.
It is not the main protocol documentation for RetainPDF, but rather a reference guide for "what to look for when integrating a model service."

## Scope

- Use this section as a reference when exploring LLM service integration.
- If you want to understand RetainPDF's own translation pipeline, please refer to the [Python documentation](../../core/python/README.md) and the [Rust API documentation](../../core/rust_api/README.md) first.

## DeepSeek

Recommended reading:

1. [RetainPDF Integration Guidelines](./DeepSeek/Retain_接入建议.md)
2. [Initial API Call](../../../../../docs/reference/LLM_api/DeepSeek/首次调用 API.md)
3. [Models and Pricing](../../../../../docs/reference/LLM_api/DeepSeek/模型 & 价格.md)
4. [Token Usage Calculation](../../../../../docs/reference/LLM_api/DeepSeek/Token 用量计算.md)
5. [JSON Output](./DeepSeek/JSON_output.md)
6. [Error Codes](./DeepSeek/错误码.md)

Supplementary Materials:

- [Multi-turn Conversations](./DeepSeek/多轮对话.md)
- [Thinking Mode](./DeepSeek/思考模式.md)
- [Tool Calls](../../../../../docs/reference/LLM_api/DeepSeek/Tool Calls.md)
- [Integrating Coding Agents](../../../../../docs/reference/LLM_api/DeepSeek/接入 Coding Agents.md)
- [Checking Balance](./DeepSeek/查询余额.md)

## Implementation Entry Points within the Project

- [Translation Module Description](../../../backend/translation/README.md)
- [Python: Single Source of Truth for Dependencies](../../core/python/dependency_source_of_truth.md)
> English translation of [docs/ops/planning/translation-agent/20261118-agent接OpenAI协议.md](../../../../../../docs/ops/planning/translation-agent/20261118-agent接OpenAI协议.md). The Chinese original is authoritative.

# Agent Integration with OpenAI Protocol

2026-11-18. User: "The 'agent' translation seems to only support the Anthropic protocol." This needs to be addressed. Simultaneously, issue #161 uses the OpenAI official interface (gpt-5.6-luna).

## Previous State

- Task Creation Validation: If `translation.engine=agent` but `api_protocol` is not `anthropic`, a 400 error is returned.
- Frontend: When the protocol is not Anthropic, the "agent" option is not selectable in the "translation engine" dropdown.
- The 'agent' package (`backend/translation-agent`) uses the standard library to make Anthropic message requests (`make_http_transport`). Both the request body and the response are formatted according to Anthropic's specifications:
  - System prompts include cached breakpoints.
  - Tool usage is mandatory for reading and review; initial translation, re-translation, and revisions are submitted as plain text (`@@ block number` separates each block).

## Approach: Translation Package Adaptation, No Changes to the Agent Package

The 'agent' package should only use the standard library. Differences in OpenAI-compatible services (e.g., handling `temperature`, the "thinking" field, JSON schema support, streaming, Rust execution, retries, and key expiration) are already handled in the shared `request_chat_content` function.  Duplicating the OpenAI client within the 'agent' package would be redundant. Therefore:

- A new file, `backend/translation/retainpdf_translation/workflow/agent_openai.py`, is created: This file handles the transport for the agent (receives Anthropic request bodies and returns Anthropic responses). It converts the request into a single call to `request_chat_content`:
  - System prompts are converted into a single system message, and user messages are passed through as is. `cache_control`, `thinking`, `output_config`, `max_tokens`, and `strict` are not passed down.
  - Requests that require tool usage have the `response_format` set to JSON according to the tool schema (the `strict` attribute is not included because OpenAI's `strict` requires listing all attributes as required). The schema is appended to the end of the system prompt (service providers that only support `json_object` must rely on the prompt). The response is stripped of code block delimiters and parsed as JSON, then packaged into the `tool_use` structure. If parsing fails, `tool_use` is not included (the agent handles this as it would with Anthropic).
  - Plain text requests do not include the `response_format`, and the response is packaged as `text`.
  - Request labels are changed: `submit_reading` becomes `agent-read`, `submit_review` becomes `agent-review`, and all other requests become `agent-translate`. Usage statistics are still divided into "translation / reading / review."
  - Each request includes its own diagnostic information. The token count is used to map Anthropic field names (e.g., `input_tokens` does not include cache hits, `cache_read_input_tokens`, `output_tokens`). Agent-specific counters and editor events remain unchanged. Usage statistics are recorded at the shared request layer, and the `_UsageRecorder` in `agent_flow` is no longer used for OpenAI protocols (to avoid duplication).
  - Errors: 401/403 errors result in `AuthFailed`; 402 errors result in `QuotaExhausted`; 429, 5xx errors, and network disconnects (after the shared request layer retries) result in `RateLimited`. All of these are handled by the agent's `StopRun` function.
  - `AuthFailed`, `QuotaExhausted`, `RateLimited` are used. The progress is saved, and the stage fails. Retries continue from the breakpoint. Other errors are raised as is (similar to a 400 error with Anthropic).
  - The `temperature` is set to 0.0 (same as legacy translation requests). The model is selected by the shared request layer and is remembered after a single 400 error (addresses issue #161).
  - Each request creates a unique range (`agent` + hash of the request body). This allows it to be sent in Rust execution mode.
- `agent_flow.translate_book_with_agent`: The protocol is determined by the connection registered at the stage entry point (`model_wire.registered_profile`, which is newly added and returns `None` if not registered). If `anthropic` or not registered (legacy entry point and development tools), it behaves exactly like before. If `openai` or `openai_responses`, the transport described above is used. The `effort` field is not sent (the "thinking" level is converted from the task's "thinking" by the shared request layer, and "auto" uses `qwen3.8-flash` without "thinking" and `glm-5.3-flash` with "low," similar to legacy).
- The task creation validation rule that returns a 400 error is removed. The description of the `engine` parameter in the contract is updated (two versions). The frontend changes are documented in `docs/api/04-翻译/01-翻译参数.md` and the frontend integration documentation.

The 'agent' package remains unchanged. The `PROMPT_VERSION`, check rules, and breakpoint fingerprints have not changed. The request body and request cache keys for Anthropic tasks are identical byte-for-byte to the previous version.

## Known Differences

- The shared request layer only returns text and cannot provide the `finish_reason`. This means the agent is unaware when a response is truncated by length (with Anthropic, the last block is considered not submitted and re-translated). The agent's validation (length ratio, paired `$`, and markers) provides a fallback for partially translated text. The `max_tokens` field is also not sent (nor is it sent with legacy translations). Service providers with lower default limits (e.g., 4K for DeepSeek) may truncate a full page.
- The request cache key is a hash of the Anthropic request body, which includes the model name but not the address. This means that for the same model name used with two different service providers, the cache is shared (which is already the case with Anthropic).
- "Thinking": Based on testing, the "thinking" formula is preserved as is with Anthropic (97.1% vs. 88.1%, see [Returning plain text for initial translation](20261031-Return%20the%20Initial%20Translation%20as%20Plain%20Text.md)). With the OpenAI protocol, and with "auto" mode, the behavior is similar to the legacy approach, which often disables "thinking." To improve quality, the "thinking" depth can be adjusted in the settings to "low."

## Testing

`backend/pipeline/devtools/tests/translation/test_agent_openai.py`:  Tool requests must be in JSON format, and the response must be packaged as `tool_use` (code block delimiters are also accepted). Plain text requests must not include Anthropic-specific fields. Requests that are not in JSON format are not considered tool calls. 401/402/403/429/503 errors, and network disconnects, result in the corresponding `StopRun` error. A 400 error is raised as is. When a task is registered as `openai_responses`, the entire agent process runs successfully (without using the Anthropic transport, and usage statistics are not double-counted). Rust: `build_translation_job_snapshot_accepts_agent_engine_with_every_protocol`.
> English translation of [docs/ops/planning/frontend-migration/20261101-翻译去掉chat接口.md](../../../../../../docs/ops/planning/frontend-migration/20261101-翻译去掉chat接口.md). The Chinese original is authoritative.

# Translation API: Removal of "/chat/completions" endpoint and consideration of default disabling

2026-11-01. User: "Consider removing the '/chat/completions' endpoint and defaulting to disabling it."  "The 'depth of thought' setting, for example, should default to 'no thought'."

## Changes Made

- In "API Settings → Translation API → API Protocol," only two options remain: OpenAI Responses format (/responses) and Anthropic format (/messages).
  The `TRANSLATION_API_PROTOCOL_OPTIONS` variable no longer includes 'openai'.
- For all service providers except Anthropic (Qwen, DeepSeek, OpenAI, Zhipu, OpenCode Go, and custom), the default protocol has been changed to `openai_responses`.
- When previously saved `openai` (/chat/completions) settings are loaded, they now default to the service provider's default protocol (the fallback value of `normalizeTranslationApiProtocol` has been changed to Responses).
  Therefore, existing settings **do not need to be resaved**, and the next time a task is submitted, it will use /responses.
- The "depth of thought" option remains available, but the default has been changed from "Automatic" to "Disabled" (with "Disabled" now listed first in the options). Previously saved settings for this option are preserved.
- In the desktop application, when reading configuration from `~/.retainpdf`, if the protocol and depth of thought are not specified, they will default to Responses and Disabled (as implemented in `retainpdf-home.js`).

## Important Considerations

- Using the /responses endpoint requires that the service provider supports the Responses interface.  It has not been verified whether DeepSeek, Zhipu, Qwen, and the relay station support this. If they do not, translation and the "interface detection" feature will result in errors.
- The user is aware of this limitation and has still decided to only support the Responses endpoint.
- The protocol list in the administration backend (for multi-user environments, which is no longer being maintained) is sourced from the backend and has not been modified.
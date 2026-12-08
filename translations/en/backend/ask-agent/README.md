> English translation of [backend/ask-agent/README.md](../../../../backend/ask-agent/README.md). The Chinese original is authoritative.

# retainpdf-ask-agent

This is the built-in agent for handling questions on the RetainPDF reading page. It uses the Agent Client Protocol (ACP) over standard input/output (stdio), and streams responses from a model configured in the settings.
The backend ACP bridge (`retainpdf-providers/acp`, `GET /api/v1/ai/agents/retainpdf/acp`) is started using `python -m retainpdf_ask_agent`.
Model configuration and credentials are provided through environment variables (`RETAIN_ASK_MODEL`, `RETAIN_ASK_BASE_URL`, `RETAIN_ASK_API_PROTOCOL`, `RETAIN_ASK_THINKING`, `RETAIN_ASK_API_KEY`).
See the documentation for details on the backend ACP bridge and the built-in agent: [Backend ACP Bridge and Built-in Agent](../../docs/ops/planning/reader-ask/20261125-Backend-ACP-Bridge-and-Built-in-Agent.md).

- `initialize` (with `promptCapabilities.image` and `embeddedContext` set to true; start a new session after loading previous question history), `session/new`,
  `session/prompt`, `session/cancel`.
- Responses are streamed: the agent sends `agent_thought_chunk` (its thought process) and `agent_message_chunk` (the actual text).  Finally, `usage_update` (ACP's `used` and `size`) is sent, providing information about token usage, model details, and response time. This information is also available in the `_meta.retainpdf.usage` section and in the result of `session/prompt`.
- The first few turns (up to 20 messages) of a conversation are included in subsequent prompts.  Anthropic uses a cache breakpoint in the previous response, while compatible OpenAI service providers automatically add a cache prefix.
- Errors are returned as JSON-RPC errors (-32603, with a service provider status code and an explanation). The conversation can continue after an error.  If a session is canceled, a `stopReason: cancelled` is returned.
- Reading (2026-11-25): The agent uses the backend `reader/regions` and page image APIs (using only standard libraries in `tools.py`).  The code first inserts the material into the prompt (including the section title, and portions of the text on the same page and the adjacent pages; if no text is present, the image of that page is included). The tools (`read_pages`, `search_book`, `view_page`) are always available, and the model determines whether or not to use them based on the prompt.  There is an upper limit of 4 turns to prevent runaway behavior. See the documentation for details on the built-in agent for reading: [Built-in Agent for Reading](../../docs/ops/planning/reader-ask/20261125-Read-with-Built-in-Agent.md).

- Thinking Intensity (2026-11-26): The `session/new` response includes ACP's `configOptions` (a `thought_level` option, which corresponds to a specific model level based on the underlying `model_wire.thinking_menu`).  The `session/set_config_option` API is used to change the `thought_level` for subsequent turns in the conversation.  If the model is not recognized, no error is raised; instead, the model selection option is suppressed.
  2026-11-27, user: 「只有开和关……太诡异了」 ("only on and off… that's too weird"). Each level is reported with an English name (Off / On / Low …; user: 「思考不要用中文!」 ("no Chinese for thinking!")) and a one-sentence Chinese description (`THINKING_LABELS` in the wiring); DashScope's Qwen is split into five levels by thinking budget.
  The level a user changed is remembered per model connection in the `RETAIN_ASK_THINKING_FILE` the bridge provides (`thinking_choice.py` in the wiring) and becomes the default next time. After each answer, `_meta.retainpdf.usage.thinking`
  reports `{level, thought}`; when the level is a guess (self-hosted Qwen3, the generic switch) and thinking was turned on but the model did not think, an extra `notice` is added.
  Levels are first asked from the service provider's API (`thinking_probe.py`: Anthropic, OpenRouter, Ollama; results cached); if that gives nothing, the table we maintain is checked
  (the translation base's `thinking_models.json`, where Qwen3.8 is listed), and then the rules in the code.

- Interactive Blocks (2026-11-26, `openui.py`, using only standard libraries): The bridge provides `RETAIN_OPENUI_PROMPT` and other settings (see the `contracts/openui/` documentation). The interactive blocks are displayed with the system prompt followed by L0 (read from the documentation file at runtime, not copied).  The `openui_spec` tool (used to retrieve documentation by ID) and `openui_check` (which runs `@openuidev/lang-core` for parsing) are also available.  Interactive blocks are also available even when reading. The quota and reading are separated: the documentation is retrieved twice, and the check is performed three times.
See the documentation for details on the backend implementation of interactive blocks: [Backend Implementation of Interactive Blocks](../../docs/ops/planning/reader-ask/20261126-Interactive-Block-Backend-Implementation.md).

- Revised translations (2026-11-27): when the user asks whether a translation is accurate or wants it revised, the system prompt tells the model to put the suggested full paragraph translation on its own in a ```` ```译文 ```` (translation) code block (translation only).
  The 「改这段译文」 ("Revise this translation") button below the answer in the frontend takes the last `译文` / `translation` / `zh` / `zh-CN` code block and fills it into that block's edit box; the user saves it themselves.
  pi (`backend/pi-agent`) uses the same `ask_system.txt`, so it needs no separate change.

The package contains two Python packages:

- `retainpdf_ask_agent`: The core component (ACP server, content chunk conversion, system prompts), using only standard libraries.  The streaming call to the model is provided by the calling code (`AskAgent(stream_fn, tools=…)`, `stream_fn(messages, cancel, **options)`), which produces `("thought" | "text", text)`, `("usage", dict)`, `("stop", reason)`, and `("tool_call", …)`, `("native", …)` when tools are available.  The tool loop is also in the core. The entry point is `__main__.py` (which is the connection point).
- `retainpdf_ask_agent_engine`:  Provides streaming requests for three protocols (OpenAI Chat, Responses, Anthropic Messages), using the `model_wire` from the underlying model.

## Testing

```bash
python -m pytest backend/ask-agent/tests
```

Real-world testing (using a real model) is only performed locally and after user consent, using either claude-haiku-5-5 or qwen3.8-flash.
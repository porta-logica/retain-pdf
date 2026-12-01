> English translation of [docs/ops/planning/reader-ask/20261125-第2步：自带agent.md](../../../../../../docs/ops/planning/reader-ask/20261125-第2步：自带agent.md). The Chinese original is authoritative.

# Step 2: Built-in Agent (Python, ACP via stdio)

2026-11-25. Step 2 of the "Backend ACP Bridge and Built-in Agent" feature (branch: feat/ask-agent, built on top of feat/acp-bridge).

## What was done

- A new package `backend/ask-agent` (`retainpdf-ask-agent`): The core `retainpdf_ask_agent` uses only the standard library (ACP server, content chunk conversion, system prompts).
  `retainpdf_ask_agent_engine` handles streaming requests using three different protocols. The entry point is `python -m retainpdf_ask_agent`, which bridges to it.
- Responses are streamed in the background as `agent_thought_chunk` and `agent_message_chunk`, followed by `usage_update` (token usage is tracked in `_meta.retainpdf.usage`).
  The `session/cancel` endpoint checks each line of the stream and terminates the connection if a cancellation is requested.
- The request body uses the constructor from the translation base `model_wire` (thinking level, image handling, and translation are the same). Anthropic used `cache_control` in the previous response, but the thinking format was rejected (400) and replaced with a different one.
  Responses require `reasoning.summary = auto` to include a thinking summary.
- End-to-end testing revealed a real issue: when `text/event-stream` is not written with a charset, `requests` decodes it using ISO-8859-1, resulting in garbled Chinese characters. This has been changed to consistently use UTF-8, and the standard input/output of the entry point are also fixed to UTF-8.

## Actual Model Testing (User: "Don't consider costs")

The same conversation was asked repeatedly (page 12, the translation of the Schrödinger equation is correct -> how to simplify the Hamiltonian without time -> how to handle time-dependent equations):

| Model | First Response | Thinking | Cache | Content |
|---|---|---|---|---|
| claude-haiku-5-5 (Anthropic, high thinking) | 2.5-3.6 seconds (initial thinking summary) | 42-86 segments per question (English) | 999 tokens written in the second question, 999 tokens read in the third question | Correct for Chinese, inline formulas, and independent formulas.  Follow-up questions are answered correctly. |
| qwen3.8-flash (OpenAI compatible, low thinking) | 0.6 seconds | 70-127 segments per question | No cache hits (prefix too short, below the automatic caching threshold) | Same as above, also provided a table. |

- Initially, Haiku didn't provide any thinking output, but the first response took 4-10 seconds, and the output token count was significantly higher – the model was thinking, but not sending the output. The user pointed out that **Claude only provides a summary of the thinking process, not the full text**:
  `thinking.display = "summarized"` (if not specified, it's omitted).  The code was changed to include this initially, but if it's rejected (400), it's removed.
- The language of the summary is determined by Anthropic (tested to be English), which is beyond our control.

## Not Done

- Usage was not recorded in the usage accounting system (the accounting system tracks usage by task, and Q&A does not fall under that category).  Q&A records will be tracked together in the future.
- No tools are called: the context of the book is provided by the frontend in the prompt. `retainpdf mcp` is for external agents.
- Q&A records, `session/load` (Step 3).
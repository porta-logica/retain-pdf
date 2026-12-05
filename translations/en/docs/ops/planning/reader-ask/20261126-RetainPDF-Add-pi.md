> English translation of [docs/ops/planning/reader-ask/20261126-RetainPDF加pi.md](../../../../../../docs/ops/planning/reader-ask/20261126-RetainPDF加pi.md). The Chinese original is authoritative.

## RetainPDF + pi: Using pi as a Second Built-in Agent

2026-11-26, branch `feat/pi-agent`. Following the second part of the [ACP official registration form](20261126-ACP-Official-Registry.md), "Using pi as our own agent":
User set it to **do** on 2026-11-26, initially using the pi-acp wrapper script (step 2 in the plan) without replacing the built-in Python agent.
See [docs/api/16-AI/01-阅读页提问.md](../../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md) for usage of the interface, specifically the "RetainPDF + pi" section.

## What has been done

```
Browser ──WebSocket──▶ Backend ACP Bridge ──stdio──▶ pi-acp ──PI_ACP_PI_COMMAND──▶ backend/pi-agent/bin/retainpdf-pi ──exec──▶ pi
                     (acp/pi.rs)            (installed locally)                       (with locking parameters)                        └ -e extension/index.ts
```

- **New agent ID `retainpdf-pi`**, `kind: "builtin"`, placed after `retainpdf`. Uses the same settings as `retainpdf` (model, `base_url`, `api_protocol`, `thinking`, `credential_ref`, `job_id`), and the same environment variables for reading ( `RETAIN_ASK_JOB_ID` / `DOCUMENT_ID` / `BACKEND_URL` / `BACK_END_KEY`).
- **Extension** `backend/pi-agent/extension/` (TS, pi uses jiti to load, without compilation; Node directly runs tests without types):
  - `book.ts`: Three read-only tools: `read_pages`, `search_book`, `view_page`. Materials (`background`, `prefetch`, `overview`).
    **Copied directly** from `backend/ask-agent/retainpdf_ask_agent/tools.py` – the same interface, page number conversion, truncation limits, and the same number of characters sent to the model. The tests use the same set of books and assertions.
  - `index.ts`: Registers the tools (parameters are written as plain JSON Schema, without importing pi's packages; a fake pi object can be used for testing). The `input` hook places the materials at the **very beginning** of the prompt (same as the Python version, as the system prompt says "the message at the very beginning..."). `before_agent_start` adds a `<book>` section (page number, table of contents) to the system prompt. `turn_start` / `tool_call` manages the limit to prevent runaway behavior (4 rounds, 4 calls per round; if exceeded, the execution stops and a single message is sent; the conversation ends if it goes beyond two more rounds).
    **All tool calls are blocked except for these three** (a safety measure in case pi is upgraded and its default behavior changes).
- **The system prompt is not copied anew**: The wrapper script uses `--system-prompt` for `ask_system.txt` and `--append-system-prompt` for `ask_tools.txt` (both are in `backend/ask-agent/retainpdf_ask_agent/prompts/`). pi will add `<cwd>` (the path to the book folder) and our `<book>` after it, and it will not add its own "coding assistant" section.
- **Wrapper script** `backend/pi-agent/bin/retainpdf-pi` (POSIX sh): The parameters passed to pi-acp (`--mode rpc --no-themes [--session file]`) are passed directly. The following parameters are added:

| Parameter | Reason |
|---|---|
| `--model retainpdf/<model> --thinking <level>` | The only service provider in the private `models.json` written by the bridge |
| `--system-prompt …/ask_system.txt`, `--append-system-prompt …/ask_tools.txt` | Uses the same prompts as the Python version |
| `-e …/extension/index.ts` | Our extension (loaded explicitly with `-ne`) |
| `-nbt --tools read_pages,search_book,view_page` | Disables pi's `read`, `bash`, `edit`, `write` and only enables the three reading tools |
| `--no-mcp` | Disables any MCP connection (MCP is a built-in extension in pi 0.99) |
| `-ne -ns -np` | Does not load automatically discovered extensions, skills, or prompt templates (from the user's `~/.pi`) |
| `-nc` | Does not read `AGENTS.md` / `CLAUDE.md` (pi will search from the working directory upwards) |
| `-na` | Does not trust the `.pi/` directory in the working directory (even if it's in the book folder) |
| `--offline` | Disables updating the model directory online |
| `--session-dir <data_directory>/ask-pi/sessions` | Session data is stored in our data directory |

- **Bridge** (`backend/packages/retainpdf-providers/src/acp/pi.rs`):
  - If it's **installed**, it uses the pi-acp parsing and `requires` from the registration form ( `registry.rs` only adds `resolve_local_agent_and_requirement`, and also retrieves the path to pi). This means that when the "backend managed installation" branch is merged, the pi-acp and pi in the managed directory will automatically become active. If it's **not installed**, `available: false`, `reason`, `install` are the same as the pi-acp of the local agent.
  - **Gateway**: pi is a user's local Node program, running on the same path as the local agent (single-machine, listens only on the local machine, opens with the local address, without a proxy, without disabling `RUST_API_LOCAL_AGENTS`). The server and Docker only have `retainpdf`. Windows is not supported yet (the wrapper script is sh). The installation package lists it as unusable if it doesn't include `backend/pi-agent` or the prompt files, and clarifies the reason.
  - **Connects to a private configuration directory each time** (`PI_CODING_AGENT_DIR` = `<data_directory>/ask-pi/connections/<time>-<random>/`), which is deleted after the connection ends (`AgentProcess.scratch_dir`, deleted when the bridge ends). Two files are in the directory:
    - `models.json`: Only the `retainpdf` service provider. `api_protocol` → `api`: `openai` → `openai-completions`, `openai_responses` → `openai-responses`, `anthropic` → `anthropic-messages`. The address for Anthropic removes `/v1` (pi uses the official SDK's style), and an empty value uses `https://api.anthropic.com` for Anthropic; DeepSeek's is used for OpenAI's protocol if empty. The `apiKey` is written as **`$RETAIN_ASK_API_KEY`**: the key is only in the environment variable, not on disk.
    Compatibility switches (discovered through testing): Anthropic `forceAdaptiveThinking: true`; if not `api.openai.com`, `supportsDeveloperRole: false`. The context window is the same as the Python version (Anthropic 200k, others 128k), and the output limit is 16384.
    - `settings.json`: Default model and three tools; `cacheWarming: off` (pi defaults to sending requests to warm up the cache), `enableInstallTelemetry: false`, `defaultProjectTrust: never`, `enableSkillCommands: false`. **No `auth.json`** (it takes precedence over `models.json`; pi will write an empty `{}` when it starts).
  - `PI_CODING_AGENT_DIR` is changed to `<data_directory>/ask-pi/home`: pi-acp's session map (`~/.pi/pi-acp/session-map.json`), the directory it reads prompts from when listing agents (`~/.pi/agent/prompts`), and the `extensions` directory do not access the user's `~/.pi`. The wrapper script also changes pi's `HOME` back to the user's ( `RETAIN_PI_USER_HOME`): pi's installer places Node in `~/.local/share/pi-node`, and changing HOME will prevent it from being found; pi's configuration directory remains private.
  - Also sets `PI_OFFLINE=1`, `PI_SKIP_VERSION_CHECK=1`, `PI_TELEMETRY=0`.
  - Does not include `retainpdf mcp` (pi-acp does not pass `mcpServers` to pi); `cwd` is still the book folder.
- Thinking levels: `off`, `low`, `medium`, `high` are passed as is; `max` is initially set to `high` (pi's `xhigh` / `max` needs to register `thinkingLevelMap` separately); if not provided ("automatic"), Anthropic uses `low` (the same as the automatic level for claude-haiku-5-5 in the Python version), and others use `off`.

### What is locked down

| | How it's locked down | How it's verified |
|---|---|---|
| No bash, no file modification | `-nbt` + `--tools` whitelist + the extension's `tool_call` blocks all other tools; the `defaultTools` in `settings.json` only includes these three | `pi-acp.test.ts`: a fake model tries to call `bash`, which returns "Tool bash not found"; the model request only declares these three tools (passed in pi 1.1.0 and 1.6.1) |
| No access to the user's `~/.pi`, `AGENTS.md`, skills, or MCP | Private `PI_CODING_AGENT_DIR`; pi-acp's HOME is private; `-ne -ns -np -nc -na --no-mcp` | Tests check that the system prompt doesn't contain `AGENTS.md` or the coding assistant section; pi-acp's session map is written in a private HOME |
| No `auth.json`, key not persisted | `models.json` only writes `$RETAIN_ASK_API_KEY` | Rust tests read each file in the private directory and cannot find the key; `pi-acp.test.ts` scans the entire temporary directory (configuration, session, HOME) after running and cannot find the key |
| Cannot choose the model or the book | The book, backend address, and reading key are only in environment variables; the tools are hardcoded GET requests | Same as the Python version |
| No wasted money | `cacheWarming: off`, `--offline`, installation telemetry is disabled | — |

What is not locked down (known):
- pi-acp's own slash commands (problems start with `/export` and `/compact`, which pi-acp handles first; `/export` writes an HTML file in the book folder). The frontend's questions always have the source text at the beginning, so it won't be affected; to completely disable it, change the Node entry point (see "later").
- The backend process inherits the environment variables that pi-acp and pi inherit (same as the built-in agent and the local agent); there is no bash, so the model cannot read it.
- If there are environment variables like `ANTHROPIC_API_KEY` in the backend environment, pi's built-in service provider will become "usable," and pi-acp's `configOptions` can switch to it; the frontend does not send a request to switch models, and `enabledModels` only writes `retainpdf/<model>`.

### pi version

- Locally: pi 1.1.0 (pi installed by the installer, `~/.pi/agent/install/releases/1.1.0`), pi-acp 0.0.35; also installed pi 1.6.1 in the temporary directory with `npm install --prefix`.
- Every parameter in the wrapper script exists in the `--help` of both 1.1.0 and 1.6.1, and `pi-acp.test.ts` passes both versions.
- **Minimum 1.1.0**: pi 1.0.2 (also locally installed) does not have `--no-mcp`, which causes pi to fail (pi-acp returns `Cannot call write after a stream was destroyed`). The bridge does not check the version (it starts `pi --version` every time), so if the version is too old, the error message will be shown in the question window.
- pi-acp 0.0.x is maintained by a single person; its behavior (tool card, usage, slash commands) follows its development.

## Discovered through testing (2026-11-26)

- **claude-haiku-5-5 returns 400**: " `thinking.type.enabled` is not supported for this model. Use `thinking.type.adaptive` and `output_config.effort`". pi's default behavior for models in the built-in directory (our service provider is `retainpdf`) is to send `enabled` + a budget; Anthropic models after 4.6 all have `forceAdaptiveThinking`. Therefore, `forceAdaptiveThinking: true` is added to Anthropic's protocol; older models (before 4.5) do not support adaptive, so select "off" for thinking.
- **qwen3.8-flash (DashScope) returns 400**: "developer is not one of ['system', 'assistant', 'user', 'tool', 'function']". In pi 1.1.0, custom service providers by default send the system prompt as `developer`; if it's not `api.openai.com`, `supportsDeveloperRole: false`.
- pi-acp **directly concatenates the segments of text from each prompt without separation** (`message += text` in `promptToPiMessage`). The source text at the end ("(RetainPDF task ... , page N)") is immediately followed by the question. The extension splits this into "source" and "question" (`splitPrompt`), and "page N" in the question only searches within the question segment (same as the Python version).
- `pi -p` will wait indefinitely if standard input is not closed (reads stdin as an additional message). This does not happen with the `--mode rpc` used by pi-acp.

## Actual testing (with a real model, compared to the built-in Python agent)

On 2026-11-26. Start a temporary backend (this branch's `rust_api`, port 41150, temporary data directory: the database is copied with `sqlite3 .backup`, only one task is copied - and compared to the [built-in agent reading](20261125-Read-with-Built-in-Agent.md) for the same 70-page paper; your own API key; does not touch the developer's development stack on port 41000),
Store the keys for claude-haiku-5-5 and qwen3.8-flash in the temporary credential store, **connect to `retainpdf` and `retainpdf-pi` through the backend ACP bridge (WebSocket)**,
The handshake parameters are the same as the frontend (`model`, `base_url`, `api_protocol`, `thinking=low`, `credential_ref`, `job_id`). Locally, pi 1.1.0, pi-acp 0.0.35.
Each question starts a new session, waits 1 second after `session/new` and then asks; questions with text include the source in the format of the frontend's `anchorPromptBlocks`. Delete the temporary data directory after running.

The table shows the "number of tool calls / first word time / total time". The first word is the time to the first thinking or the first paragraph (both are streamed):

| Question | Haiku: Python | Haiku: pi | Qwen: Python | Qwen: pi |
|---|---|---|---|---|
| (a) Is this translation correct | 0 / 3.8 / 11.6 | 0 / 6.3 / 15.7 | 2 / 0.6 / 29.9 | 0 / 0.7 / 20.0 |
| (a) Explain this | 0 / 4.9 / 8.9 | 0 / 3.9 / 10.4 | 0 / 1.7 / 27.4 | 0 / 0.6 / 48.4 |
| (a) What does this formula mean | 0 / 5.0 / 7.8 | 0 / 5.1 / 10.1 | 0 / 5.7 / 27.9 | 3 / 1.6 / 32.7 |
| (a) What does this word refer to when selected | 0 / 5.1 / 5.4 | 0 / 3.8 / 6.1 | 0 / 0.7 / 21.5 | 0 / 1.0 / 21.7 |
| (b) When a word is selected, how is it used elsewhere in the book | 1 / 2.7 / 8.4 | 1 / 2.6 / 6.6 | 1 / 3.3 / 29.6 | 1 / 0.7 / 12.0 |
| (b) When a concept is selected, where is it defined | 1 / 6.8 / 12.0 | 1 / 3.1 / 6.6 | 1 / 0.6 / 10.3 | 1 / 2.5 / 12.2 |
| (c) What does page 5 say | 0 / 2.0 / 5.5 | 0 / 6.3 / 10.8 | 0 / 2.6 / 23.1 | 1 / 2.7 / 27.2 |
| (c) Where in the book is this inequality mentioned | 1 / 4.1 / 8.2 | 1 / 5.3 / 8.3 | 1 / 16.4 / 29.9 | 1 / 0.6 / 13.8 |
| (c) What are the main conclusions and proof steps | 1 / 7.5 / 19.4 | 1 / 2.5 / 13.5 | 1 / 2.5 / 29.5 | 3 / 0.6 / 35.5 |
| Total tools / median first word time / median total time | 4 / 4.9 / 8.4 | 4 / 3.9 / 10.1 | 6 / 2.5 / 27.9 | 10 / 0.7 / 21.7 |

- **Haiku is almost the same on both sides**: The number of tool calls is the same for questions that require tools (the question of whether the translation is correct, and the question of where a selected word is used elsewhere are both 0, and the question of "where in the book" is 1 each); the total time for 9 questions is 87 seconds vs. 88 seconds.
  The first word of pi is occasionally 2-4 seconds slower (the first question, "page 5"), because pi first sends a thinking message before answering, while the Python version has a shorter summary; there is no systemic difference.
- **pi calls tools more often (10 times vs 6 times)**: For "what does this formula mean", it searched for the definition of `d_\phi` twice and then read page 4; for "main conclusions", it read pages 1-10 twice after being blocked by the parameter limit (maximum of 5 pages); for "page 5", it had already been given the text on that page, but it read it again.
  The prompt is the same, but the difference is mainly due to the different organization and formatting of pi's system prompt and tool descriptions (pi's system prompt has `<addendum>`, `<cwd>`, and `<book>` tags). If you want to adjust it, change the prompt without adding code rules.
- **Answers are on point on both sides**: (a) both answer based on the text and cite the page number; (b) "where is it used elsewhere in the book" both find the definition (page 4) and the usage elsewhere, "where is it defined" both locate the definition on page 4; (c) "where is this mentioned" both find the appendix (pages 37-41) and the theorem (page 40), "main conclusions" both give the boundary and theorem 1.1.
- **The Python version encountered Anthropic read timeouts**: In the first run, 3 of the Haiku questions returned `ReadTimeout ... read timeout=15` (JSON-RPC error); the pi version didn't encounter this in this run (pi's timeout and retry are its own: `httpIdleTimeoutMs` is the default 5 minutes, `retry` is the default 3 times). The Python version's 15-

- The frontend needs to be updated accordingly (as specified in the handover documentation): Currently, only models with `id === "retainpdf"` are supported. Clicking on `retainpdf-pi` results in a 400 error. This needs to be changed to check for `kind === "builtin"` instead.
- Windows: The packaging script is currently a `.sh` script, which is not compatible. To support Windows, either a `.cmd` script needs to be created, or the entry point needs to be changed to Node.
- When a user wants to modify the agent, should they directly modify the `backend/pi-agent/extension/` directory, or should a separate "user extension directory" be provided (e.g., by adding another user directory with the `-e` option, or enabling the `--skill` feature)? Currently, this feature is disabled, but enabling it would bypass the restrictions mentioned above.
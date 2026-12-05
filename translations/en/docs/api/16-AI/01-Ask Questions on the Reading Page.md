> English translation of [docs/api/16-AI/01-阅读页提问.md](../../../../../docs/api/16-AI/01-阅读页提问.md). The Chinese original is authoritative.

## Reading Page Questions: Agent and ACP Bridge

Starting 2026-11-25. The question-and-answer window on the reading page only supports [ACP](https://agentclientprotocol.com/protocol/overview) (Agent Client Protocol): a bridge that connects the browser via WebSocket to the backend. This bridge starts an agent subprocess (stdio, one JSON-RPC 2.0 object per line) and forwards data in both directions. The contract is `ai-agents.v1` (`@retainpdf/contracts/ai-agents`). See [Backend ACP Bridge and Built-in Agent](../../ops/planning/reader-ask/20261125-Backend-ACP-Bridge-and-Built-in-Agent.md) for design and trade-offs. The native agent now uses the official ACP registry [ACP Official Registry](../../ops/planning/reader-ask/20261126-ACP-Official-Registry.md). See [Native Agent Default Installation](../../ops/planning/reader-ask/20261126-Install-Local-Agent-by-Default.md) for how to install the native agent by default (desktop version includes adapters for pi and Claude Code).

The second built-in agent using pi (`retainpdf-pi`) is described in [RetainPDF with pi](../../ops/planning/reader-ask/20261126-RetainPDF-Add-pi.md).

## Available Agents: `GET /api/v1/ai/agents`

Signed. Returns (wrapped in `{code, message, data}`):

```json
{
  "agents": [
    {"id": "retainpdf", "name": "RetainPDF Built-in Model", "kind": "builtin", "available": true, "reason": ""},
    {"id": "retainpdf-pi", "name": "RetainPDF + pi", "kind": "builtin", "available": true, "reason": "",
     "description": "Uses the model specified in the settings. The agent's core is the locally installed pi (read-only for this book, no bash, no file modifications).",
     "homepage": "https://github.com/earendil-works/pi"},
    {"id": "claude-code", "name": "Claude Code", "kind": "local", "available": true, "reason": "",
     "launch": "claude-agent-acp", "install": "npm install -g @agentclientprotocol/claude-agent-acp",
     "registry_id": "claude-acp", "description": "ACP wrapper for Anthropic's Claude", "version": "0.110.0",
     "homepage": "https://github.com/agentclientprotocol/claude-agent-acp", "license": "proprietary",
     "distribution": "npx", "featured": true,
     "install_status": {"state": "installed", "managed": false, "installable": true, "method": "npm"}},
    {"id": "pi-acp", "name": "pi ACP", "kind": "local", "available": true, "reason": "", "launch": "pi-acp",
     "install": "npm install -g pi-acp", "registry_id": "pi-acp", "version": "0.0.35", "distribution": "npx", "featured": true,
     "install_status": {"state": "installed", "managed": true, "installable": true, "method": "npm", "installed_version": "0.0.35"},
     "...": "…"},
    {"id": "antigravity-acp", "name": "Google Antigravity", "kind": "local", "available": false,
     "reason": "Google Antigravity is not installed: RetainPDF can download and install it for you (https://dl.google.com/agy-extensions/releases/macos/agy-acp-server-1.5.2-darwin-arm64.zip)",
     "install_url": "https://dl.google.com/agy-extensions/releases/macos/agy-acp-server-1.5.2-darwin-arm64.zip",
     "registry_id": "antigravity-acp", "distribution": "binary", "featured": true,
     "install_status": {"state": "missing", "managed": false, "installable": true, "method": "binary"}, "...": "…"},
    {"id": "goose", "name": "goose", "kind": "local", "available": false,
     "reason": "goose is not installed: download https://github.com/block/goose/releases/download/v1.61.0/goose-aarch64-apple-darwin.tar.bz2, unpack it, and put goose in your PATH (instructions: https://block.github.io/goose/)",
     "install_url": "https://github.com/block/goose/releases/download/v1.61.0/goose-aarch64-apple-darwin.tar.bz2",
     "registry_id": "goose", "distribution": "binary", "featured": true,
     "install_status": {"state": "missing", "managed": false, "installable": false,
                        "reason": "Unknown archive format (only .zip, .tar.gz are supported. RetainPDF does not install binaries)"}, "...": "…"}
  ],
  "local_agents": {"enabled": true, "reason": ""}
}
```

- Built-in agents (`retainpdf`) are listed first and are available on the server. The second entry is `retainpdf-pi` (added 2026-11-26, also `kind: "builtin"`). It uses the model specified in the settings, but runs the locally installed pi (read-only for this book, no bash, no file modifications). It is only available within the native agent's interface (see "RetainPDF + pi" below).
- Starting 2026-11-26, native agents come from the [ACP Official Registry](https://agentclientprotocol.com/get-started/registry) (`cdn.agentclientprotocol.com/registry/v1/latest/registry.json`). The backend uses a snapshot from the repository (`backend/packages/retainpdf-providers/src/acp/registry-snapshot.json`), which is refreshed with `python3 ops/development/update_acp_registry.py`. It **does not fetch from the network at runtime**, only includes agents listed in the snapshot. Commands, parameters, and environment variables are hardcoded from the snapshot and do not accept client-provided values. Currently, 40 agents are listed (Claude Code, Codex, Google Antigravity, pi, OpenCode, Qwen Code, Kimi Code, goose, GitHub Copilot, Cursor, etc.; Antigravity replaces Gemini CLI in the recommended list starting 2026-11-26). Agents not listed are: paid agent marketplaces, old IDs, and agents that cannot be run on this platform. The list of reasons for not being listed is in the `agents.json` file in the same directory (`hidden`).
- Sorting: Installed agents are listed first, followed by agents in the recommended order (`featured: true`), and then alphabetically. The frontend can optionally expand only the recommended agents and the installed agents, hiding the rest.
- "Installed" first checks the backend's installation directory (`<data directory>/acp-agents/`), then checks if the command is available in the PATH (without using the shell): Binary packages (`distribution: "binary"`) use the command name from the package; npm packages (`npx`) use the `bin` entry from npm (not written in the registry, `agents.json`'s `bins` is checked manually); Python packages (`uvx`) use the package name. If multiple types are available, they are searched in the order: binary, npm, Python. If `pi-acp` is not found in the PATH, `pi` (the pi core, `@earendil-works/pi-coding-agent`) is also required, and if not found, `available: false` with a `reason` explaining what is missing.
- If not installed, `available: false` with a `reason` explaining how to install it. For commands (npm, uv), `install` is the installation command (run once in the terminal; pi-acp installs pi along with it). For packages only, there is no `install` command, but `install_url` is the download address for this platform. `launch` is the actual execution method (command name plus parameters from the registry, e.g., `gemini --acp`, `qwen --acp --experimental-skills`, `goose acp`).
- Before 2026-11-25, `npx -y` was used for on-demand downloads: The adapter for Claude Code required approximately 384 MB to download the first time. If the connection was interrupted, a broken executable file would be left in `~/.npm/_npx`. Afterwards, `spawn ... -88` would be used to avoid downloading.
- **id**: The `id` of the native agent is the ID from the registry (`pi-acp`, `opencode`, `qwen-code`, etc.). Two agents use the old format: `claude-code` (registry ID `claude-acp`), `codex` (registry ID `codex-acp`), and `gemini` (both sides are the same). `registry_id` is the ID in the registry. The registry ID can be used in the WebSocket URL (e.g., `/ai/agents/claude-acp/acp` and `/ai/agents/claude-code/acp` are the same), and only one entry is displayed in the list.
- Fields added on 2026-11-26 (only new): `registry_id`, `description` (a short English description from the registry), `version` (the version in the snapshot, not the locally installed version), `homepage` (the official website, or the code repository if no website exists), `license`, `distribution` (`binary` / `npx` / `uvx`: for installed agents, the type found; for not installed agents, the recommended installation method), `install_url`, `featured` (only agents in the recommendation list have this, `true`). These are not present for built-in agents.
- `install_status` (added on 2026-11-26, only new):
  - `state`: `missing` (not installed), `installing` (backend is currently installing), `installed` (installed in the installation directory or in the PATH), `failed` (previous installation failed).
  - `managed`: `false` (not installed in the backend's installation directory, or installed by the user in the PATH). `installed_version`: the version in the installation directory.
  - `installable`: `true` (backend can install it), otherwise `reason` explains why (only for uv packages, or if the archive is not a .zip or .tar.gz, or if the npm package cannot be found).
  - `method`: how the backend installs it (for not installed agents, this indicates how the backend will install it: `npm` / `binary`).
  - This field is not present for built-in agents or when the native agent is disabled.
- When `local_agents.enabled = false` (multi-user mode, backend not only listening on the local machine, `RUST_API_LOCAL_AGENTS=0`), all native agents have `available: false` with a `reason` that is the same as `local_agents.reason`.

## Installing a Native Agent: `POST /api/v1/ai/agents/{agent_id}/install`

Starting 2026-11-26. Signed. No request body. This installs the agent into the backend's installation directory `<data directory>/acp-agents/`. This is a **background operation and returns immediately**. If the agent is already in the snapshot version in the installation directory, it returns `200`. Otherwise, it returns `202` (the `install_status.state` is `installing`). Afterwards, poll `GET /ai/agents` to check the `install_status` (if installed, `installed` and `available: true`; if failed, `failed`, with `error` explaining the reason, and you can try installing again).

- How to install (without modifying the user's global environment):
  - If there is an npm package and it can be found: `npm install --prefix <data directory>/acp-agents/npm/<registry ID>/<version> <package@snapshot version>`. Node and npm are used with `RUST_API_NODE_DIR` (the Node directory in the desktop version, containing `node` and `npm`). If not found, the PATH is used. pi-acp installs pi along with it (`@earendil-works/pi-coding-agent@1.6.1`, the version is fixed in `agents.json` in the `requires` section).
  - For packages that are only available as archives (e.g., Google Antigravity): Download from the address specified in the snapshot, **verify the sha256**, and extract to `<data directory>/acp-agents/binary/<registry ID>/<version>/`. The commands and parameters are the same as in the snapshot. Agents are not installed if the sha256 is not provided or if the file is not a .zip or .tar.gz.
  - All packages are first installed in a temporary directory in `<data directory>/acp-agents/.staging/`. After installation, the name is changed to the final location. If interrupted, only a partially installed agent will remain. Only one agent is installed at a time. When a new version is installed, the old version is deleted.
  - Python (uv) packages are not installed, but the terminal command is provided (in the `install` field).
- When starting a managed npm package, the PATH is prefixed with the Node directory and the `node_modules/.bin` directory for that prefix (the entry point of the npm package is `#!/usr/bin/env node`). For example, pi-acp finds pi in that directory.
- Native agents are not started in multi-user mode, if the backend is not only listening on the local machine, if `RUST_API_LOCAL_AGENTS=0`, if the `Host` is not the localhost or loopback address, or if it is accessed through a proxy, a `403` error is returned. The browser's `Origin` is checked according to the CORS rules. A `404` error is returned for unknown agents (not in the snapshot, not listed, cannot be run on this platform). A `400` error is returned if the native agent is not enabled or if the above checks fail. A `401` error is returned if not authenticated.
- If the connection fails before the handshake, an HTTP error is returned. If the connection is not upgraded, the agent process is terminated. If the agent exits, the connection is closed with a status code of `1011`, and the reason includes the exit code and the last line of stderr (up to 123 bytes).
- A message is one JSON-RPC 2.0 object (text message). The message is forwarded as is in both directions, including `session/request_permission` from the agent.
- The bridge only modifies the `session/new` and `session/load` messages from the client (`retainpdf-pi` removes the model selection item reported by pi-acp, see "RetainPDF + pi" above for details). The `cwd` field is set to the book directory ( `<data directory>/books` ), which is empty if it does not exist. A `retainpdf mcp` entry is added to the `mcpServers` array if there is no `retainpdf` ( [command-line documentation](../../core/cli/README.md)'s "MCP service" ), along with the AI-specific key (the first key in `RUST_API_AGENT_KEYS`, which is not included if not configured), and starting 2026-11-26, also includes the interactive block description file and the inspector location (`RETAIN_OPENUI_*`, see "Interactive Blocks in Responses" below). If the `retainpdf` command is not found, it is not added.

The built-in agent is started using `python -m retainpdf_ask_agent` (`backend/ask-agent`, in the same Python environment as the translation worker). The model configuration and keys are passed as environment variables (`RETAIN_ASK_MODEL`, `RETAIN_ASK_BASE_URL`, `RETAIN_ASK_API_PROTOCOL`, `RETAIN_ASK_THINKING`, `RETAIN_ASK_API_KEY`).

- `initialize`: `promptCapabilities.image = true` (screenshot of the page), `embeddedContext = true`; `loadSession = false` (reading history will be implemented later).
- The content in `session/prompt` is a block of: `text`, `image` (png / jpeg / webp / gif), `resource` (embedded text), `resource_link` (only mentions the resource as text).
- The answer is sent in chunks: `agent_thought_chunk` (the agent's thought), `agent_message_chunk` (the main text); the complete answer includes `usage_update`.

```json
  {"sessionUpdate": "usage_update", "used": 1520, "size": 200000,
   "_meta": {"retainpdf": {"usage": {"model": "claude-haiku-5-5", "elapsed_ms": 3120, "first_token_ms": 640,
     "input_tokens": 1400, "output_tokens": 120, "cache_read_tokens": 1100, "cache_write_tokens": 0}}}}
  ```

  `used` represents the combined input and output tokens. `size` is the context window (Anthropic estimates 200,000, while others use 128,000; `RETAIN_ASK_CONTEXT_WINDOW` can be modified).
  `input_tokens` represents the total input for the request (including cached tokens), while `cache_read_tokens` indicates the number of tokens read from the cache. OpenAI also has a `reasoning_tokens` parameter.
  The result of `session/prompt`, which includes `{stopReason, _meta.retainpdf.usage}`, is also provided.
- The first few turns of the same session (up to 20 messages, excluding images) are sent along with the next question. Anthropic sets a cache breakpoint on the previous answer.
- In case of an error, a JSON-RPC error `-32603` is returned (including the service provider's status code and a description, without a key). The session can continue normally. `session/cancel` returns `stopReason: cancelled`.
- A session answers only one question at a time. If the answer is not complete and another question is asked, a `-32602` error is returned.

### Thinking Intensity: `configOptions` and `session/set_config_option` (starting 2026-11-26)

This exposes the actual thinking levels supported by the model, as defined by the ACP [Session Config Options](https://agentclientprotocol.com/protocol/session-config-options), and allows them to be changed within the session. Only one option is available, with `category` being `thought_level`.  The `category: "model"` is **not** exposed – the model is a connection stored in the settings, and changing the model will also require a new handshake and session start.

The result of `session/new`:

```json
{"sessionId": "ask-…",
 "configOptions": [{"id": "thought_level", "name": "Thinking", "category": "thought_level", "type": "select",
   "currentValue": "low",
   "options": [{"value": "low", "name": "low"}, {"value": "medium", "name": "medium"}, {"value": "high", "name": "high"},
               {"value": "xhigh", "name": "xhigh"}, {"value": "max", "name": "max"}]}]}
```

- `options` are ordered from weak to strong. Both `value` and `name` are the original names used by the model (and are not translated). The table of levels is located in the translated base file `model_wire.thinking_menu` (used for both translation and question answering):

  | Model (identification) | Level | Fields sent per level |
  |---|---|---|
  | Claude (`api_protocol=anthropic`) | `low` / `medium` / `high` / `max`; Opus 4.7, 4.8 and 5.x, Fable, Mythos, Sonnet 5.x, Haiku 5.5 have `xhigh`; if the thinking field is not sent, the model does not think (Opus 4.6—4.8, Sonnet 4.6, older versions, and unrecognizable models have `off` at the beginning). | `thinking: {type: adaptive}` + `output_config.effort` (falls back to `budget_tokens` if not recognized, then to no addition); `off` adds nothing. |
  | Qwen (address is `dashscope.aliyuncs.com`, OpenAI protocol) | `off` / `on` | `enable_thinking: false / true` |
  | DeepSeek (address is `api.deepseek.com`, OpenAI protocol; also valid without the address) | `off` / `on` | `thinking: {type: disabled / enabled}` |
  | Migu (智谱) (`open.bigmodel.cn`) | `off` / `low` / `medium` / `high` / `max` | `reasoning_effort`; `off` is `thinking: {type: disabled}`; if it cannot be turned off, it falls back to `low`. |
  | GPT (identified by model name, includes OpenAI Chat and Responses, also includes `openai/gpt-5` proxied); | o1 / o3 / o4: `low` / `medium` / `high`; GPT-5: `minimal` / `low` / `medium` / `high`; GPT-5.1 and later: `none` / `low` / `medium` / `high` / `xhigh` | Chat uses `reasoning_effort`, Responses uses `reasoning.effort`. |
  | Others (unrecognized models) | `configOptions` is not sent, this section is not displayed in the frontend | The standard `thinking` field is sent. |

- `currentValue` is the converted level from the handshake `thinking` (the `auto`, `off`, `low`, `medium`, `high`, or `max` setting), and matches the actual field sent in the first question:
  The first matching field in the ordered list of fields to try for each level is the one used (for Claude, `off` sends `effort` as `low`, so it reports `low`; for GPT-5, `off` first tries `none`, and if not recognized, tries `minimal`, and reports `minimal`; `max` is `high` in models without `xhigh`). Qwen and DeepSeek have `off` as `off`, and the rest are `on`.
  If `auto` is selected, the actual measured rules are applied (claude-haiku-5-5 is `low`, qwen3.8-flash is `off`, glm-5.3-flash is `low`), and for other models, nothing is added, and the default level when the service provider doesn't add a field is reported: Claude Opus 5.5 and Haiku 5.5 are `medium`, other Claudes that don't send the thinking field are `high`, and Claudes that don't send the thinking field are `off`; DashScope is `on`; DeepSeek models with `reasoner` in the name are `on`, and the rest are `off`; Migu is `max`; GPT-5 and o series are `medium`, and GPT-5.1 and later are `none`.
- `session/set_config_option`: `{"sessionId", "configId": "thought_level", "value": "<one of the options>"}`. This only changes the thinking level for the **next** question in the session (the current question remains unchanged). The result is a complete `{"configOptions": [...]}` (the `currentValue` is changed to the new value). After changing the level, the fields corresponding to that level in the table are sent (if the service provider returns 400, the fields are tried in the order listed in the table, and if not found, no thinking field is added; starting with 2026-11-26, OpenAI Chat and Responses also follow the same process as Anthropic).
- Errors (JSON-RPC error): `value` is not in `options` or is not a string -32602; `configId` is not `thought_level` (including `model`) -32602; the session does not exist -32002. For unrecognized models (those that do not send `configOptions`), attempting to change the level will result in -32602.
- The `config_option_update` notification is not sent (the level changes only when modified on the client side, and the result includes the complete `{"configOptions": [...]}`). The `_meta.retainpdf.usage` for `session/prompt` includes an additional `thinking_level` (the level used for this question).

### Agent Reading Materials (starting 2026-11-25, with `job_id` in the handshake)

After the bridge completes the task, the agent receives four pieces of information from environment variables: `RETAIN_ASK_JOB_ID` (the book), `RETAIN_ASK_DOCUMENT_ID` (the book ID, used for original page images), `RETAIN_ASK_BACKEND_URL` (the backend's own loopback address, which is `127.0.0.1` when listening on `0.0.0.0`), and `RETAIN_ASK_BACKEND_KEY` (the key for reading; the AI-specific key `RUST_API_AGENT_KEYS` is used if available, otherwise the local main key is used; the model does not see this key, and the requests are hardcoded for a few read-only requests).
The blocks of the book are obtained from `GET /jobs/{job_id}/reader/regions` (the reading page is the same, the page number is the same; starting 2026-11-25, this is also provided to the `agent`), and are obtained before the session starts.

**Materials are provided first, the tools are always available, and the model decides whether to use them:** The same set of tools is provided for each question, and the code does not remove the tools based on the nature of the question. Before the model's first question, the code places the materials at the beginning of the question (a section like "【RetainPDF excerpts from the book...】"). For common questions, answer directly from the materials without using the tools.

| Question | Identification | Materials provided in the code |
|---|---|---|
| With text: A segment or word is selected, or the frontend provides the original text translation of that segment. | `_meta.retainpdf.anchor`'s `selection` / `source_text` / `translated_text` are not empty, or the question starts with the frontend-written text like "I selected this segment: ", "This is the original text of this section: ", "This is the translation of this section: " | The selected text is already provided by the frontend; the section, the page before and after, are added (up to 500 characters per segment); if the question includes "Page N", the page is also included. If the book has not been loaded, wait up to 1.5 seconds; if it is not loaded, do not include it. |
| Without text: Clicking on a blank space, a scanned page, asking about the entire book, or following up. | None of the above | The page containing the selection, or the page specified in the question (up to 6000 characters per page; if a block ID is available, it is the block and the page before and after); if the page does not have a text layer, include the **page image**. |

The system prompt also includes the number of pages and table of contents (up to two levels) for the book. The prompt instructs the model to answer directly from the materials if the question is about the text itself; if the answer is obviously elsewhere (another page, another chapter, a definition, how the word is used elsewhere in the book, or the entire book), the tools should be used. After using the tools, provide the answer without first saying "Let me check around".

The frontend can directly provide the anchor in the `session/prompt` parameter (using the same format as the question and answer history), so the backend does not need to recognize the page and block from the text segment in the question:

```json
{"sessionId": "…", "prompt": […], "_meta": {"retainpdf": {"anchor": {"page": 5, "item_id": "p005-b0002", "selection": "Selected text",
  "source_text": "…", "translated_text": "…"}}}}
```

If not provided, the page number and block number are recognized from the last line of the question's origin, which is " (RetainPDF task <task>, block <block>, page <page>)"

## Interactive Blocks in Responses (OpenUI, starting 2026-11-26)

Responses continue to be in Markdown format. When interaction is required, insert a ` ```openui-lang``` ` code block (the frontend also accepts ` ```openui``` `), containing a
[OpenUI Lang](https://github.com/thesysdev/open-intelligent-ui) program. The question window renders this as an interactive interface (sliders, flashcards, charts, diagrams, etc.).
**Always Enabled:** No handshake parameters are required; this applies to all three types of agents. See the [Layered Prompting for Interactive Blocks](../../ops/planning/reader-ask/20261126-Interactive-Block-Layered-Prompts.md) for requirements.
The backend implementation is described in [Backend Implementation for Interactive Blocks](../../ops/planning/reader-ask/20261126-Interactive-Block-Backend-Implementation.md).

**Layered Structure:** The frontend generates two files (`contracts/openui/`) from the component library (generated by the frontend, read-only by the backend). The `intro` section of `ask-openui-prompt.v1.json` is
**L0** (approximately 450 tokens: when it's worth writing, how to package, check after description, directory of selectable sections), and is **included in every session**. The `sections` are 17 descriptive paragraphs that the model retrieves by `id` using a tool. `ask-openui-library.v1.json` contains the JSON specification for the component library and is used by the checker.

| Agent | L0 Location | Two Tools |
|---|---|---|
| `retainpdf` (Python) | System prompt: `ask_system.txt` → L0 → The section about reading when a book is available (fixed, uses cache) | Alongside `read_pages` and others (available even without a book) |
| `retainpdf-pi` | Same as above (the bridge writes L0 to the `openui-intro.md` file in the private configuration directory, using the `--append-system-prompt` script) | Extension registration (available even without a book), included in the `--tools` whitelist |
| Local Agent | Appended after `instructions` in `session/new` for `retainpdf mcp` | Two additional tools for the same MCP (without invoking the backend) |

The two tools:

| Tool | Parameters | Response |
|---|---|---|
| `openui_spec` | `sections`: A list of `id`s for the paragraphs (accepts a single string) | Concatenates the `text` of these paragraphs in the given order (removing duplicates, with a blank line between paragraphs). If an `id` is not recognized, it returns "Unknown paragraph: ...". The selectable sections are: [list of `id`s, descriptions, and approximate token count for each section (if all are unknown, it reports a tool error; otherwise, it retrieves the recognized sections and adds a sentence at the end indicating which sections were not retrieved). |
| `openui_check` | `program`: The program within the code block (without the surrounding fences; if present, it removes them and issues a reminder). | "No problems." if correct. If there are errors: "There are N problems. Fix them and run `openui_check` again:". For each problem: `N. [code] statementId: message` (maximum 20 errors). The `code` comes from the parser's `meta.errors` (`unknown-component` includes a list of available components, `missing-required`, `type-mismatch`, `unknown-function`, etc.). Also includes four additional error types: `incomplete` (not finished), `unresolved-reference` (using an undefined name), `orphaned-statement` (defined but not referenced, cannot be displayed), `empty-program`. |

- The checker is a backend Node package (`backend/openui-check`) (**1.2.0** of `@openuidev/lang-core`), using `createParser(component_library, "Col").parse(program).meta.errors`.
  Command line: `node bin/openui-check.mjs --library <component_library>`. Receives the program via stdin and returns a JSON object via stdout: `{ok, errors: [{code, statementId?, message}], statements, text}`.
  If it fails (component library not found, `lang-core` not installed), it exits with a code of 2 and returns `{ok: false, fatal}`.
- Telemetry: When started, always set `OPENUI_TELEMETRY_DISABLED=1` and `DO_NOT_TRACK=1`, and remove `OPENUI_RUNTIME_TELEMETRY_ENABLED` (the script also sets these before loading `lang-core`).
  Install dependencies using `npm ci --ignore-scripts` (`lang-core` has a `postinstall` script for installing statistics).
- Limits: The program must be no more than 40,000 characters. Wait 15 seconds. The stdout must be no more than 256 KB. If the program fails (component library not found, dependencies not installed, timeout, incorrect output), a message is returned to the model (tool error). The entire response proceeds as usual. However, a problem detected during the check does not count as a tool error (the card is marked as `completed`).
- Quota for each question (to prevent runaway behavior, separate from reading): `openui_spec` can be called a maximum of 2 times, and `openui_check` can be called a maximum of 3 times. If these limits are exceeded, the calls are not executed, and a message is returned. Reading continues with a maximum of 4 rounds (each round that calls a reading tool counts as one round), for a total of 9 rounds. The Python agent and the PI extension behave the same way. The local agent is managed separately.
  If the Python agent's quota is used up, it is not allowed to call it again in the next round (the 4 rounds of reading are also counted). After the last tool result, add the sentence: "The tool quota for this question has been used... The interactive block did not pass the check, so it will not be included in the response. I will explain it in text."
- Tool Card (`retainpdf`): The `title` of `openui_spec` is "Retrieve Interactive Block Description: core, components:inputs", and `kind: "read"`. The summary is "core, components:inputs (approximately 1874 tokens)".
  The `title` of `openui_check` is "Check Interactive Block", and `kind: "other"`. The summary is "No problems" or "2 problems: unknown-component, type-mismatch".
- `_meta.retainpdf.usage`: An additional `openui` entry is added (only if interactive block tools are used in the question): `spec_calls`, `sections` (which sections were retrieved), `check_calls`,
  `check_problems` (how many times it failed), `refused` (calls that were refused due to exceeding the quota). Even without a book, the `rounds` and `tool_calls` are present.
- The `retainpdf` agent does not include the tools in the history when passing to the next question: If you want to write another interactive block in the next question, you need to retrieve the description again (the quota is reset for each question).

**Finding the Files:** The bridge searches using `RUST_API_OPENUI_DIR` (defaults to `<project_root>/contracts/openui`) and `RUST_API_OPENUI_CHECK_DIR` (defaults to `<project_root>/backend/openui-check`).
Node searches first in `RUST_API_NODE_DIR`, then in `RETAINPDF_NODE_BIN` (points to the Electron binary for desktop, starts the checker with `ELECTRON_RUN_AS_NODE=1` starting 2026-11-26), and finally in the PATH. The agent receives these environment variables: `RETAIN_OPENUI_PROMPT`, `RETAIN_OPENUI_LIBRARY`, `RETAIN_OPENUI_CHECK`,
`RETAIN_OPENUI_NODE` (it will not proceed if Node is not found, and the agent will search the PATH). If the description files are not found (or are not v1), nothing is returned, and the response does not include the interactive block.
The Docker image includes the two files and the checker with its dependencies installed (`/app/contracts/openui` and `/app/services/openui-check`).

## Question/Answer Records: `/api/v1/documents/{document_id}/ask-threads`

Starting 2026-11-25 (step 3, database v39). Saves each question for each book—a "?" mark on the book page: indicates the location (anchor), the agent used, the ACP session ID, and the question/answer.
Contract: `ask-threads.v1` (`@retainpdf/contracts/ask-threads`). Deleted when the book is deleted; not synchronized to other devices. See the design in
[Step 3: Question/Answer Records](../../ops/planning/reader-ask/20261125-Step-3-QA-History.md).

| Method | Endpoint | Request | Response |
|---|---|---|---|
| `GET` | `/documents/{document_id}/ask-threads` | — | `{threads: [questions]}`. The most recently modified questions are listed first, **without the question/answer body** (only the "?" mark and the list). |
| `POST` | `/documents/{document_id}/ask-threads` | `{agent_id, session_id?, anchor, messages?}` | A single question including the answer. |
| `GET` | `/documents/{document_id}/ask-threads/{thread_id}` | — | A single question including the answer. |
| `PATCH` | `/documents/{document_id}/ask-threads/{thread_id}` | `{agent_id?, session_id?, messages?}` | A single question including the answer. |
| `DELETE` | `/documents/{document_id}/ask-threads/{thread_id}` | — | `{thread_id, deleted: true}` |

All requests and responses are signed and wrapped in `{code, message, data}`. Fields in the request body that are not recognized return a 400 error.

A single question (a list item; includes the answer when read, created, or modified):

```json
{
  "thread_id": "ask-20261125103000-a1b2c3",
  "document_id": "<book_id>",
  "agent_id": "retainpdf",
  "session_id": "sess-1",
  "title": "What does this sentence mean?",
  "anchor": {
    "pane": "translated", "page": 3, "item_id": "p3-b7",
    "selection": "selected sentence", "source_text": "Original paragraph.", "translated_text": "Translated paragraph.",
    "section": "Method 2", "point": {"x": 0.1, "y": 0.42}
  },
  "message_count": 2,
  "created_at": "2026-11-25T10:30:00Z",
  "updated_at": "2026-11-25T10:30:00Z",
  "messages": [
    {"role": "user", "text": "What does this sentence mean?", "thought": null, "usage": null},
    {"role": "assistant", "text": "It means...", "thought": "First, check the context",
     "usage": {"model": "claude-haiku-5-5", "input_tokens": 1400, "output_tokens": 120, "cache_read_tokens": 1100}}
  ]
}
```

- The **anchor** corresponds one-to-one with the `ReaderAskAnchor` in the reader, but field names are converted to underscores (`itemId` → `item_id`, `sourceText` → `source_text`,
  `translatedText` → `translated_text`). In the request, only `pane` (`source` / `translated`) and `page` (starting from 1) are required. `item_id`, `point` can be `null` or omitted. Empty strings, `null`, or omission are acceptable for multiple lines. `point` is the proportion of the page (x and y are between 0 and 1). All keys are present in the response.
- **Question/Answer:** `role` is `user` / `assistant`; `text` is the body (Markdown); `thought` is the summary of the reasoning (if empty, it is `null`);
  `usage` is the usage object (passed as-is; if it's the agent's `_meta.retainpdf.usage`, it's included directly). If it's missing, it's `null`.
- **Title:** Generated by the backend: the first sentence, spaces are replaced with a single space, maximum 80 characters; if no question is asked, it is an empty string.
- **Workflow:** The frontend `PATCH`es the entire conversation after each round of answers (replaces the entire `messages` array with the new one). After the first round of answers, it can also `POST`
  including the `messages`. `session_id`: If not provided, it is cleared; if changed or the session is restarted, `agent_id` is also changed. `updated_at` is updated to the current time.
- **ACP Session:** `session_id` is currently used for tracking. When reopening a question, the agent starts a new session, and the frontend includes the recorded question/answer in the first question;
  `loadSession` is still `false`.

Limits and Errors:

| Condition | Result |
|---|---|
| No such book; the question is not for this book (changed to a different book's address) | `404` |
| The book has 500 questions already | `409`: `error.details.reason = ask_thread_limit`, `details.limit = 500`: delete old ones |
| A single question contains more than 200 question/answer pairs; a single body exceeds 50,000 characters, a thought exceeds 20,000 characters; the body and thought combined exceed 1,000,000 bytes; the usage is not an object or is not valid JSON (exceeds 4096 bytes) | `400` |
| `pane` is not recognized, `page` is less than 1, `point` is outside the range of 0–1; `agent_id` is not a 1–64 character string of letters, numbers, `-`, `_`, or `.`; `session_id` or `item_id` is too long (256, 200 characters) | `400` |
| The selected text in the anchor exceeds 4,000 characters, the original and translated text each exceed 8,000 characters, the section exceeds 200 characters | Truncated (only the source is indicated, no error is returned) |
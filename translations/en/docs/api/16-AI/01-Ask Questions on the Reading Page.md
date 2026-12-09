> English translation of [docs/api/16-AI/01-阅读页提问.md](../../../../../docs/api/16-AI/01-阅读页提问.md). The Chinese original is authoritative.

# Asking questions on the reading page: agents and the ACP bridge

Since 2026-11-25. The Q&A window on the reading page speaks only [ACP](https://agentclientprotocol.com/protocol/overview) (Agent Client Protocol): the browser connects over
WebSocket to the backend's bridge, and the bridge starts an agent subprocess (stdio, one JSON-RPC 2.0 message per line) and relays in both directions. Contract `ai-agents.v1`
(`@retainpdf/contracts/ai-agents`). For design and trade-offs see [Backend ACP bridge and built-in agent](../../ops/planning/reader-ask/20261125-Backend-ACP-Bridge-and-Built-in-Agent.md);
for local agents now coming from the official ACP registry see [Official ACP registry](../../ops/planning/reader-ask/20261126-ACP-Official-Registry.md);
for the backend installing local agents on the user's behalf (the desktop edition installs the pi and Claude Code adapters by default; since 2026-12-02 OpenCode is installed first) see [Default installation of local agents](../../ops/planning/reader-ask/20261126-Install-Local-Agent-by-Default.md),
[Use OpenCode by default (backend)](../../ops/planning/reader-ask/20261202-The%20default%20backend%20for%20the%20reading%20page%20question%20is%20OpenCode.md).

For the second built-in agent, built with pi (`retainpdf-pi`), see [RetainPDF plus pi](../../ops/planning/reader-ask/20261126-RetainPDF-Add-pi.md).

## Which agents are available: `GET /api/v1/ai/agents`

signed. Returns (wrapped in `{code, message, data}`):

```json
{
  "agents": [
    {"id": "retainpdf", "name": "RetainPDF 自带模型", "kind": "builtin", "available": true, "reason": ""},
    {"id": "retainpdf-pi", "name": "RetainPDF + pi", "kind": "builtin", "available": true, "reason": "",
     "description": "用设置里的模型，agent 骨架是本机装的 pi（只读这本书，没有 bash、不改文件）",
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
     "reason": "没装 Google Antigravity：RetainPDF 可以替你下载安装（https://dl.google.com/agy-extensions/releases/macos/agy-acp-server-1.5.2-darwin-arm64.zip）",
     "install_url": "https://dl.google.com/agy-extensions/releases/macos/agy-acp-server-1.5.2-darwin-arm64.zip",
     "registry_id": "antigravity-acp", "distribution": "binary", "featured": true,
     "install_status": {"state": "missing", "managed": false, "installable": true, "method": "binary"}, "...": "…"},
    {"id": "goose", "name": "goose", "kind": "local", "available": false,
     "reason": "没装 goose：下载 https://github.com/block/goose/releases/download/v1.61.0/goose-aarch64-apple-darwin.tar.bz2 解压，把 goose 放进 PATH（说明见 https://block.github.io/goose/）",
     "install_url": "https://github.com/block/goose/releases/download/v1.61.0/goose-aarch64-apple-darwin.tar.bz2",
     "registry_id": "goose", "distribution": "binary", "featured": true,
     "install_status": {"state": "missing", "managed": false, "installable": false,
                        "reason": "压缩包格式不认识（只认 .zip、.tar.gz），RetainPDF 不代装"}, "...": "…"}
  ],
  "local_agents": {"enabled": true, "reason": ""}
}
```

English rendering of the Chinese strings in the example:

- `RetainPDF 自带模型`: "RetainPDF built-in model"
- `用设置里的模型，agent 骨架是本机装的 pi（只读这本书，没有 bash、不改文件）`: "Uses the model from the settings; the agent framework is the locally installed pi (reads only this book, no bash, does not change files)"
- `没装 Google Antigravity：RetainPDF 可以替你下载安装（…）`: "Google Antigravity is not installed: RetainPDF can download and install it for you (…)"
- `没装 goose：下载 … 解压，把 goose 放进 PATH（说明见 …）`: "goose is not installed: download …, unpack it and put goose on PATH (instructions at …)"
- `压缩包格式不认识（只认 .zip、.tar.gz），RetainPDF 不代装`: "Archive format not recognised (only .zip and .tar.gz are), RetainPDF does not install it for you"

- The built-in one (`retainpdf`) always comes first and also works on a server. The second row is `retainpdf-pi` (added 2026-11-26, also `kind: "builtin"`; it uses the model from the settings,
  but starts the locally installed pi, so it is only available behind the local-agent gate; see "RetainPDF + pi" below).
- Local agents (since 2026-11-26) come from the [official ACP registry](https://agentclientprotocol.com/get-started/registry)
  (`cdn.agentclientprotocol.com/registry/v1/latest/registry.json`): the backend uses the snapshot in the repository
  (`backend/packages/retainpdf-providers/src/acp/registry-snapshot.json`, refreshed with `python3 ops/development/update_acp_registry.py`),
  **does not fetch it over the network at runtime**, only starts agents that are in the snapshot, and hard-codes command names, arguments and environment variables from the snapshot, accepting none from the client. About 40 are listed now (Claude Code, Codex,
  Google Antigravity, pi, OpenCode, Qwen Code, Kimi Code, goose, GitHub Copilot, Cursor …; since 2026-11-26 Antigravity replaces
  Gemini CLI on the recommended list, Gemini is still listed; since 2026-12-02 OpenCode is first). Not listed: paid agent marketplaces, old ids, agents this platform cannot start; the list and the reasons are in `agents.json` in the same directory (`hidden`).
- Order: installed ones first, then in recommended order (the few with `featured: true`), the rest by name. The frontend can expand only the recommended and installed ones and collapse the rest.
- "Installed" is checked first in the backend's own install directory (`<data directory>/acp-agents/`, see "Installing on the user's behalf" below), then by whether the command is on PATH (without going through a shell): for archive releases (`distribution: "binary"`) it is the command name inside the archive; for npm packages (`npx`) it is
  npm's `bin` (the registry does not give it; the `bins` in `agents.json` were checked by hand); for Python packages (`uvx`) it is the package name. For agents installable several ways, it looks in the order archive, npm, Python.
  pi-acp also needs `pi` on PATH (pi itself, `@earendil-works/pi-coding-agent`); without it, `available: false` and `reason` says what is missing.
- Not installed means `available: false`, and `reason` says how to install it: for those with a single command (npm, uv), `install` is the install command (run once in a terminal; for pi-acp without pi it installs pi as well);
  those available only as an archive have no `install`, and `install_url` is the download address for this platform. `launch` is how it is actually started (command name plus the registry's arguments, e.g. `gemini --acp`,
  `qwen --acp --experimental-skills`, `goose acp`).
- Before 2026-11-25, when the adapter was not installed it was downloaded on the spot with `npx -y`: the Claude Code adapter needs about 384 MB the first time, and if the connection drops halfway it leaves a broken executable in `~/.npm/_npx`,
  after which every start fails with `spawn ... -88`; so nothing is downloaded on the spot any more (neither npx nor uvx).
- **id**: a local agent's `id` is the registry id (`pi-acp`, `opencode`, `qwen-code` …); only the two that existed on 2026-11-25 keep their old spelling:
  `claude-code` (registry `claude-acp`) and `codex` (registry `codex-acp`); `gemini` is the same on both sides. `registry_id` is the registry id;
  the WebSocket address also accepts the registry id (`/ai/agents/claude-acp/acp` and `/ai/agents/claude-code/acp` are the same), and the list shows only one row.
- Fields added on 2026-11-26 (additions only): `registry_id`, `description` (the registry's one-sentence English description), `version` (the version recorded in the snapshot, not the one installed locally),
  `homepage` (the website, or the code repository if there is none), `license`, `distribution` (`binary` / `npx` / `uvx`: for installed agents the kind that was found, for uninstalled ones the recommended way to install),
  `install_url`, `featured` (only on recommended ones, `true`). The built-in agents have none of these.
- `install_status` (added 2026-11-26, additions only):
  - `state`: `missing` not installed, `installing` the backend is installing it, `installed` installed (in the install directory or on PATH), `failed` the last install on the user's behalf failed (`error` is the reason; it can be installed again);
  - `managed`: installed in the backend's own install directory (`false` means not installed, or installed by the user on PATH); `installed_version`: the version in the install directory;
  - `installable`: whether the backend can install it on the user's behalf; if not, `reason` says why (uv package only, archive without sha256 or not .zip / .tar.gz, npm not found);
  - `method`: for managed agents, how it was installed; for uninstalled ones, how the backend would install it (`npm` / `binary`).
  - Built-in agents, and all agents while local agents are disabled, do not have this field.
- When `local_agents.enabled = false` (multi-user mode, the backend not listening only on the local machine — servers and Docker, `RUST_API_LOCAL_AGENTS=0`), all local agents
  are `available: false`, with the same `reason` as `local_agents.reason`.

## Installing a local agent on the user's behalf: `POST /api/v1/ai/agents/{agent_id}/install`

Since 2026-11-26. signed, no request body. Installs this agent into the backend's own install directory `<data directory>/acp-agents/`, **in the background, returning immediately** with the agent's
current state (the same as an item in the list): `202` if installation has started or is already running (`install_status.state` is `installing`); `200` if the install directory already has the snapshot's version.
Then poll `GET /ai/agents` and watch `install_status` (on success `installed` and `available: true`; on failure `failed`, with `error` as the reason; call again to reinstall).

- How it installs (without touching the user's global setup):
  - npm packages, when npm can be found: `npm install --prefix <data directory>/acp-agents/npm/<registry id>/<version> <package@version in snapshot>`.
    npm and node come from `RUST_API_NODE_DIR` first (the Node directory bundled with the desktop edition, the level holding `node` and `npm`; the root of a Node distribution also works), otherwise from PATH.
    pi-acp is installed together with pi (`@earendil-works/pi-coding-agent@1.6.1`, version pinned in `requires` in `agents.json`).
  - Archive-only agents (e.g. Google Antigravity): the address for this platform is taken from the snapshot and downloaded, **the sha256 in the snapshot is verified**, and it is unpacked to
    `<data directory>/acp-agents/binary/<registry id>/<version>/`; command and arguments follow the snapshot. Agents whose snapshot entry has no sha256, or that are not .zip / .tar.gz, are not installed on the user's behalf.
  - Everything is first installed into a temporary directory under `<data directory>/acp-agents/.staging/` and moved into place with one rename once complete; an interruption never leaves a "half-installed" agent.
    Only one install of the same agent runs at a time. After a new version is installed, old versions are deleted.
  - Python (uv) packages are not installed on the user's behalf; the terminal command (`install`) is given as before.
- When a managed npm package is started, the Node directory and that prefix's `node_modules/.bin` are prepended to the subprocess's PATH (npm package entry points are `#!/usr/bin/env node`; pi-acp finds pi there).
- Same gate as starting local agents: multi-user mode, the backend not listening only on the local machine, `RUST_API_LOCAL_AGENTS=0`, a `Host` that is not a local address, or going through a proxy all give `403`;
  the browser's `Origin` is checked as for CORS. Unknown agent `404`; the built-in one (`retainpdf`) `400`; one the backend cannot install `409`,
  with `error.details.reason` being `agent_not_installable` and `message` the reason.
- State lives only in memory: after a backend restart, an install in progress does not continue (its temporary directory is cleared the next time the same agent is installed), failure reasons are lost too, and `state` is recomputed from the directories.

### Default installation in the desktop edition

When the backend starts with `RUST_API_ACP_DEFAULT_INSTALL=1` and local agents enabled, it installs in the background those agents from `default_install` in `agents.json` (currently, in order, `opencode`, `pi-acp`,
`claude-acp`; OpenCode is archive-only and is verified against the snapshot's sha256) that are not yet installed: it does not block startup, installs one at a time, and failures are only logged and recorded in `install_status`. Agents the user already installed on PATH are not installed;
an old version in the install directory is replaced with the snapshot's version. Servers and Docker do not set this switch.

## Connecting to an agent: `GET /api/v1/ai/agents/{agent_id}/acp` (WebSocket)

- Authentication: the `X-API-Key` request header, or `?api_key=` (the browser's WebSocket cannot send request headers; a key in the query string is only valid for the WebSocket handshake,
  and the request log does not record query strings). The browser's `Origin` is checked as for CORS (single-user: local pages, same host, `RUST_API_ALLOWED_ORIGINS`).
- Built-in agents (`retainpdf`, `retainpdf-pi`, i.e. those with `kind: "builtin"`) need a model configuration (query parameters): `model` (required), `base_url`, `api_protocol` (`openai` default / `openai_responses` /
  `anthropic`), `thinking`, `credential_ref` (required, a reference of the `translation_api_key` kind in the credential store; plaintext keys are not accepted).
- Built-in agents reading the book (since 2026-11-25): additionally pass `job_id` — the job number the reading page is reading, the one used to open the reading page (given by `/documents/{id}/reading`;
  the virtual job `merged-…` of a merged reading also works). With it, the agent reads the book from the backend itself (nearby context is fetched by code; tools are given to the model only when the question carries no text, see "Built-in agents reading the book" below);
  without it, as before, it relies only on the context attached to the question. Only letters, digits and `-_.:` are allowed, otherwise `400`; no such job `404`; in multi-user mode it must be your own (otherwise `403`). `retainpdf-pi` uses it like `retainpdf`. Since 2026-11-29 local agents look at it too: every agent's control session is bound to this book ([AI control tree](03-AI-Controlled%20Trees.md)); it is what local agents read through `retainpdf mcp`, and without it there is no `/book`.
- Which conversation the built-in Python agent continues (since 2026-11-26): additionally pass `conversation_id` (a number from `/ai/ask-conversations`; only letters, digits and `-_.:`, otherwise `400`);
  when opening the session the agent fetches the memory and the last few turns from the backend itself, see "How the built-in agent uses it" in [Main conversation and memory](02-Main%20Conversation%20and%20Memory.md). `retainpdf-pi` and local agents ignore it.
- Additional requirements for local agents: the handshake's `Host` is `localhost` or a loopback address, and there is no `Forwarded` / `X-Forwarded-*`.
- Each connection registers a control session in the AI control tree (2026-11-29): the token goes into the agent process's environment variable `RETAINPDF_CONTROL_SESSION` and into the `env` of the `retainpdf mcp` added to `session/new`, and is revoked when the connection drops; the book-reading, memory and translation-editing tools of all three kinds of agent are forwarded to `/ai/control/*`, see [AI control tree](03-AI-Controlled%20Trees.md).
  What is started is the command installed in the install directory (since 2026-11-26, preferred) or the one found on PATH, with arguments and environment variables from the snapshot (e.g. Factory Droid gets `DROID_DISABLE_AUTO_UPDATE=true`), added on top of the inherited environment.
- Anything that fails before the handshake returns an HTTP error and does not upgrade: unknown agent (not in the snapshot, not listed, cannot be started on this platform), not installed, or the `job_id` job does not exist `404`; local agents disabled or failing the checks above `403`;
  malformed model configuration, credential or `job_id` `400`; not authenticated `401`.

Once connected:

- One text message is one ACP message (JSON-RPC 2.0), relayed unchanged in both directions, including `session/request_permission` sent by the agent.
- The bridge only modifies `session/new` and `session/load` sent by the client (for `retainpdf-pi` it also removes the model-selection option reported by pi-acp, see "Thinking level" under "RetainPDF + pi" below): an empty `cwd` is filled with the book folder (`<data directory>/books`; if nothing has been exported yet, the empty directory `<data directory>/ask-workspace`; before 2026-12-02 it was the whole data directory);
  if `mcpServers` has none named `retainpdf`, one is added — `retainpdf mcp` ("MCP service" in the [command-line documentation](../../core/cli/README.md)),
  with environment variables carrying the AI-only key (the first of `RUST_API_AGENT_KEYS`; if none is configured, the backend's own issued `auth/agent-key`, 2026-12-01), and since 2026-11-26 also
  the locations of the interactive-block instructions file and checker (`RETAIN_OPENUI_*`, see "Interactive blocks in answers" below). If the `retainpdf` command line cannot be found, nothing is added.
- When the connection closes, the agent process is terminated; when the agent exits, the connection is closed with close code `1011`, the reason giving the exit code and the last line of stderr (at most 123 bytes).
- A message may be at most 32 MB (prompts with screenshots).

## Built-in agent

The backend starts it with `python -m retainpdf_ask_agent` (`backend/ask-agent`, the same Python environment as the translation worker), passing model configuration and key through environment variables
(`RETAIN_ASK_MODEL`, `RETAIN_ASK_BASE_URL`, `RETAIN_ASK_API_PROTOCOL`, `RETAIN_ASK_THINKING`, `RETAIN_ASK_API_KEY`).

- `initialize`: `promptCapabilities.image = true` (screenshots of scanned pages), `embeddedContext = true`; `loadSession = false` (the database is the source of truth; continuing relies on the handshake's `conversation_id`).
  Since 2026-11-26 it also reports `agentCapabilities._meta.retainpdf = {selection, memory, conversation}`, see [Main conversation and memory](02-Main%20Conversation%20and%20Memory.md).
- Content blocks accepted by `session/prompt`: `text`, `image` (png / jpeg / webp / gif), `resource` (embedded text), `resource_link` (only mentioned as text).
- The answer is streamed as it arrives: thinking as `agent_thought_chunk` (the thinking text the model provides), body as `agent_message_chunk`; at the end one `usage_update` is sent:

  ```json
  {"sessionUpdate": "usage_update", "used": 1520, "size": 200000,
   "_meta": {"retainpdf": {"usage": {"model": "claude-haiku-5-5", "elapsed_ms": 3120, "first_token_ms": 640,
     "input_tokens": 1400, "output_tokens": 120, "cache_read_tokens": 1100, "cache_write_tokens": 0}}}}
  ```

  `used` is input plus output, `size` is the context window (estimated at 200k for Anthropic, 128k for others, adjustable with `RETAIN_ASK_CONTEXT_WINDOW`).
  `input_tokens` is the whole input of this request (including the part served from cache), `cache_read_tokens` the part read from cache; OpenAI-compatible ones also have `reasoning_tokens`.
  The result of `session/prompt`, `{stopReason, _meta.retainpdf.usage}`, carries a copy too.
- The previous turns of the same session (at most 20 messages, without images) are sent with the next question; for Anthropic a cache breakpoint is set on the previous answer.
- Errors return JSON-RPC error `-32603` (the provider's status code and a short explanation, without the key), and the session can carry on with further questions; a stop requested with `session/cancel` returns `stopReason: cancelled`.
- A session answers only one question at a time; asking again before the answer is finished returns `-32602`.

### Thinking level: `configOptions` and `session/set_config_option` (since 2026-11-26)

Following ACP's [Session Config Options](https://agentclientprotocol.com/protocol/session-config-options), it reports the thinking levels this model **actually has**,
which can be changed within the session. There is only one option, with `category` `thought_level`; **no `category: "model"` is reported** — the model is the connection stored in the settings, and changing models still means reopening the session with new handshake parameters.

Result of `session/new`:

```json
{"sessionId": "ask-…",
 "configOptions": [{"id": "thought_level", "name": "Thinking", "description": "想得越深，难题答得越准，但越慢、越费钱",
   "category": "thought_level", "type": "select", "currentValue": "low",
   "options": [{"value": "low", "name": "Low", "description": "稍微想一下：快、省"},
               {"value": "medium", "name": "Medium", "description": "想得适中：速度和准确折中"},
               {"value": "high", "name": "High", "description": "想得久一些：难题更准，慢、费"},
               {"value": "xhigh", "name": "XHigh", "description": "想得更久：更慢、更费"},
               {"value": "max", "name": "Max", "description": "想到最透：最准，也最慢、最费"}]}]}
```

English rendering of the descriptions:

- `想得越深，难题答得越准，但越慢、越费钱`: "The deeper it thinks, the more accurately it answers hard questions, but the slower and more expensive it is"
- `稍微想一下：快、省`: "Thinks a little: fast, cheap"
- `想得适中：速度和准确折中`: "Moderate thinking: a compromise between speed and accuracy"
- `想得久一些：难题更准，慢、费`: "Thinks longer: more accurate on hard questions, slow, costly"
- `想得更久：更慢、更费`: "Thinks even longer: slower, costlier"
- `想到最透：最准，也最慢、最费`: "Thinks it through completely: most accurate, also slowest and costliest"

- `options` go from weakest to strongest; `value` is the model-side level name (used to change the level). **`name` is the English name shown to the user, `description` a one-sentence explanation in Chinese** (since 2026-11-27; before that `name` was just `value`; the user: 「思考不要用中文!」 ("Don't use Chinese for thinking!")):
  `off` / `none` Off, `on` On, `minimal` Minimal, `low` Low, `medium` Medium, `high` High, `xhigh` XHigh, `max` Max, with descriptions about speed and cost; the option's `name` is `Thinking`
  (the table is `THINKING_LABELS` in the wiring `retainpdf_ask_agent_engine/stream.py`). The option's `description`: when the levels are guessed from the name or a generic scheme
  ("guessed" in the table below), it says 「这个模型认不出来，开关不一定起作用；回答完会告诉你它有没有真的思考」 ("This model is not recognised, the switch may not take effect; after answering you will be told whether it really thought"); otherwise 「想得越深，难题答得越准，但越慢、越费钱」 ("The deeper it thinks, the more accurately it answers hard questions, but the slower and more expensive it is").
  **Where the levels come from** (2026-11-27, the user: 「我记得是可以通过 api 得到思考强度的啊」 ("I remember the thinking level can be obtained through the API"), 「我们的 qwen3.8 啊，我们可以自己去维护表格」 ("our qwen3.8 — we can maintain a table ourselves")), in order:
  1. **Ask the provider's API** (the built-in agent asks when opening a session, `retainpdf_ask_agent_engine/thinking_probe.py`): Anthropic `GET /v1/models/{model}`
     `capabilities.effort`, `capabilities.thinking.types`; OpenRouter `GET /api/v1/models` `reasoning` (`supported_efforts`, `default_effort`,
     `default_enabled`, `mandatory`); Ollama `POST /api/show` `thinking` (`values`, `default`, only asked on port 11434 or hosts whose name contains ollama).
     If the API says outright that the model does not think, the option is not reported. It asks exactly the address and key this connection would use anyway; timeout 4 seconds; results are cached in `<data directory>/ask/thinking-capabilities.json`,
     for one day when an answer was obtained, one hour when not. The official OpenAI API, Bailian, DeepSeek, Zhipu, vLLM and SGLang have no such field in their APIs and are not asked.
  2. **Our maintained table** `backend/translation/retainpdf_translation/llm/shared/thinking_models.json`: the first entry matching protocol, address and model name (regex).
     It currently has Qwen3.8: on Bailian, levels by thinking budget (flash is off in automatic mode; under the OpenAI Responses protocol it has the same five levels, since 2026-11-29, sending `reasoning.effort` plus `enable_thinking` / `thinking_budget`; tested, only the on/off switch makes a real difference); self-hosted (one entry each for OpenAI Chat and Responses) has only on/off. Adding a model only changes this file;
     `checked` records how it was verified; empty counts as guessed (a reminder is given if no thinking is seen after answering).
  3. **Rules written in code** (`model_wire.thinking_menu`, shared by translation and Q&A), see the table below.

  For levels from the API or the table, the first question, if the level has not been changed, also sends the fields for the reported current level; the code rules switch fields according to the settings as before (same as translation). `configOptions` does not report the source.

  Rules in code:

  | Model (how it is recognised) | Levels | Fields sent for each level |
  |---|---|---|
  | Claude (`api_protocol=anthropic`) | `low` / `medium` / `high` / `max`; Opus 4.7, 4.8 and 5.x, Fable, Mythos, Sonnet 5.x, Haiku 5.5 add `xhigh`; those that do not think unless thinking fields are sent (Opus 4.6–4.8, Sonnet 4.6, older and unrecognised ones) add `off` at the front | `thinking: {type: adaptive}` + `output_config.effort` (if not accepted, falls back to `budget_tokens`, then to adding nothing); `off` adds nothing |
  | Qwen (address `dashscope.aliyuncs.com`, OpenAI protocol) | `off` / `low` / `medium` / `high` / `max` (since 2026-11-27 levels by thinking budget; before, only `off` / `on`) | `off`: `enable_thinking: false`; the others `enable_thinking: true` + `thinking_budget` 2048 / 8192 / 16384 / 32768 (the same as translation sends according to the settings); if the budget is not accepted, falls back to only enabling thinking |
  | DeepSeek (address `api.deepseek.com`, OpenAI protocol; also when no address is given) | `off` / `on` | `thinking: {type: disabled / enabled}` |
  | Qwen3 on other addresses (recognised by model name: contains `qwen3`, case-insensitive; names containing `instruct`, `thinking` or `coder` do not count; self-hosted or relayed, e.g. a custom `Qwen3.8-27B-Uncensored`; 2026-11-27). **Guessed** | `off` / `on` (self-hosted services accept only the switch, not a budget) | first sends `enable_thinking` and `chat_template_kwargs.enable_thinking` together (vLLM, SGLang, llama.cpp accept the latter); on 400 tries them separately, finally adds nothing |
  | Zhipu (`open.bigmodel.cn`) | `off` / `low` / `medium` / `high` / `max` | `reasoning_effort`; `off` is `thinking: {type: disabled}`, falling back to `low` where it cannot be turned off |
  | GPT (recognised by model name, both OpenAI Chat and Responses, also relayed `openai/gpt-5`) | o1 / o3 / o4: `low` / `medium` / `high`; GPT-5: `minimal` / `low` / `medium` / `high`; from GPT-5.1: `none` / `low` / `medium` / `high` / `xhigh` | Chat uses `reasoning_effort`, Responses `reasoning.effort` |
  | Others (unrecognised models, address not `api.openai.com`, both OpenAI Chat and Responses; on Responses also names containing qwen3; since 2026-11-27). **Guessed** | `off` / `on` (generic switch) | `on`: first sends `enable_thinking` and `chat_template_kwargs: {enable_thinking, thinking}` together; on 400 sends fewer of them, finally adds nothing; `off` additionally puts effort `none` first (Chat `reasoning_effort`, Responses `reasoning.effort`; Responses finally also tries it alone). Services generally ignore fields they do not recognise, so the switch has no effect if the model itself does not think or the service accepts none of these forms |
  | Unrecognised on `api.openai.com` (non-reasoning ones like `gpt-4o`) | no `configOptions` reported; the frontend does not show this field | sends according to the handshake's `thinking` |

- `currentValue` is the handshake's `thinking` (the setting's `auto` / `off` / `low` / `medium` / `high` / `max`) converted to a level, matching the fields actually sent for the first question:
  of the fields that setting tries in order, the first that matches a level is the one (Claude's `off` sends effort `low`, so `low` is reported; GPT-5's `off` tries
  `none` first and, if not accepted, `minimal`, so `minimal` is reported; `max` on models without `xhigh` is `high`). For DeepSeek, two-level Qwen3 and the generic switch, `off` is `off` and everything else `on`;
  DashScope uses the same names. **A level the user changed in the question window takes precedence** (2026-11-27, the user decided 「记住上次选的」 ("remember the last choice")): for each model connection (protocol, address, model name) the last chosen level is remembered,
  and is used when the next session is opened if it is still among this model's levels; the bridge gives the built-in agent `RETAIN_ASK_THINKING_FILE` (`<data directory>/ask/thinking-levels.json`), and reading and writing it happen on the agent side.
  Only the question level is remembered; the thinking depth in the settings (used for translation) is unchanged.
  `auto` follows the measured rules for tested models (claude-haiku-5-5 is `low`, qwen3.8-flash is `off`, glm-5.3-flash is `low`), adds nothing for others,
  and reports the provider's default level when no fields are added: Claude Opus 5.5 and Haiku 5.5 `medium`, other Claudes that think without fields `high`, Claudes that do not think without fields `off`;
  DashScope as `max` (on, unlimited budget), Qwen3 on other addresses and the generic switch as `on`; DeepSeek `on` for names containing `reasoner`, otherwise `off`; Zhipu `max`; GPT-5 and the o series `medium`, from GPT-5.1 `none`.
- `session/set_config_option`: `{"sessionId", "configId": "thought_level", "value": "<one of options>"}`. Changes only the thinking level of this session's **next question**
  (the question being answered is unaffected), without reopening the session, history unchanged; the result is the whole `{"configOptions": [...]}` (with `currentValue` set to the new one). After the level is changed, the fields for
  that level are sent according to the level table (if the provider returns 400, it falls back in the table's order, finally adding no thinking fields; since 2026-11-26 OpenAI Chat and Responses also fall back one by one like Anthropic).
- Errors (JSON-RPC errors): `value` not in `options` or not a string `-32602`; `configId` not `thought_level` (including `model`) `-32602`;
  session does not exist `-32002`. For unrecognised models (no `configOptions` reported), changing the level is always `-32602`.
- No `config_option_update` notification is sent (the level only changes when the client changes it, and the result already contains the whole set). The usage `_meta.retainpdf.usage` of `session/prompt` gains
  `thinking_level` (the level used for this question), and `thinking` (2026-11-27): `{"level": "on", "thought": false, "notice": "这一问没收到思考内容：这个服务可能不认思考开关，开不开都一样。"}` (notice: "No thinking content was received for this question: this service may not recognise the thinking switch; on or off makes no difference.").
  `thought` says whether this question really involved thinking (thinking content received, thinking tokens above 0, or `<think>` in the body); `notice` is present only when the level is guessed, the chosen level is not the non-thinking one,
  and the answer finished normally without thinking; the frontend shows it as-is under that answer. Models without reported `configOptions` have neither field.

### Built-in agents reading the book (since 2026-11-25, when the handshake carries `job_id`)

After the bridge has verified the job, it gives the agent four more things through environment variables: `RETAIN_ASK_JOB_ID` (the book), `RETAIN_ASK_DOCUMENT_ID` (the book number, for original page images),
`RETAIN_ASK_BACKEND_URL` (the backend's own loopback address; `127.0.0.1` when listening on `0.0.0.0`), `RETAIN_ASK_BACKEND_KEY` (the key for reading the book:
if there are AI-only keys `RUST_API_AGENT_KEYS`, the first after sorting; if none are configured, the one issued by the backend itself (2026-12-01); only if neither exists, the local master key; the model never sees it, and the requests are a few hard-coded read-only ones).
The book's blocks come from `GET /jobs/{job_id}/reader/regions` (the same as the reading page, with the same page numbers; since 2026-11-25 also registered for `agent`), fetched in the background as soon as the session opens.

**Material is given first, tools are always there, and the model decides whether to use them**: every question gets the same set of tools, and code does not remove tools based on what the question looks like; before the model is asked for the first time, code puts material
at the very start of the question (a section 「【RetainPDF 从书里取的……】」 ("[What RetainPDF took from the book …]")), so common questions are answered directly from the material without calling tools.

| This question | How it is recognised | Material code puts in first |
|---|---|---|
| With text: a passage or a word selected, or the frontend attached the source and translation of that block | `selection` / `source_text` / `translated_text` of `_meta.retainpdf.anchor` not empty, or the question is preceded by the frontend's 「我选中的这段：」 ("The passage I selected:"), 「这一块的原文：」 ("Source of this block:"), 「这一块的译文：」 ("Translation of this block:") | The frontend already attached that text; adds the section it is in and one block before and after on the same page (at most 500 characters per block); if the question says 「第 N 页」 ("page N"), that page too. If the book has not been fetched yet, waits at most 1.5 seconds; if it cannot be fetched, nothing is added |
| Without text: clicked on blank space, scanned page, question about the whole book, follow-up | None of the above | The page of the source, or the page named in the question (at most 6000 characters per page; with a block number, that block and three blocks before and after it on the same page); if that page has no text layer, a **page image** is attached |

The system prompt also contains the book's page count and table of contents (up to two levels). The prompt tells the model: if the question is about the passage itself, answer from the material; only call tools when the answer is clearly elsewhere (other pages, other chapters,
a definition elsewhere, how the word is used elsewhere in the book, the whole book); answer once it has searched, without first "having a look around".

In future the frontend can give the anchor directly in the `session/prompt` parameters (same format as the Q&A records), so the backend need not recognise it from the source passage:

```json
{"sessionId": "…", "prompt": […], "_meta": {"retainpdf": {"anchor": {"page": 5, "item_id": "p005-b0002", "selection": "选中的字",
  "source_text": "…", "translated_text": "…"}}}}
```

(`选中的字`: "the selected text".)

If not given, the page number and block number are recognised from the last line of the source the frontend writes, 「（RetainPDF 任务 <任务>，块 <块>，第 <页> 页）」 ("(RetainPDF job <job>, block <block>, page <page>)").

Tools (all read-only and coarse-grained, one call is enough):

| Tool | Parameters | What it does | Endpoint it reads |
|---|---|---|---|
| `read_pages` | `pages` (list of source page numbers, at most 5 pages), `side` (`both` default / `source` / `translated`) | The block number, type, source and translation of each block on these pages (headers, footers and page numbers excluded; at most 12000 characters per page, 24000 in total) | `reader/regions` |
| `search_book` | `query`, `limit` (default 6, at most 12) | Searches the source and translation of the whole book for text (case-insensitive; space-separated words must all be in the same block); each hit has the page number, the section it is in, and the whole block's source and translation (for long blocks, 600 / 500 characters around the hit), so usually no further reading is needed | `reader/regions` |
| `view_page` | `page`, `side` (`source` default / `translated`) | An image of one page (JPEG, width 1000, not given above 3.5 MB); scanned pages already have an image attached by code, so this is only for formulas or charts that cannot be read clearly | `GET /documents/{id}/files/pages/{page}.jpg`, `GET /jobs/{job_id}/files/pages/{page}.jpg` (translated pages by the job's own page numbers) |

- When the model calls tools, they are run one by one, each sending two `session/update`s, and the frontend draws tool cards as per ACP:

  ```json
  {"sessionUpdate": "tool_call", "toolCallId": "toolu_01…", "title": "读第 5、6 页", "kind": "read", "status": "in_progress",
   "rawInput": {"pages": [5, 6]}}
  {"sessionUpdate": "tool_call_update", "toolCallId": "toolu_01…", "status": "completed",
   "content": [{"type": "content", "content": {"type": "text", "text": "第 5 页 5 块，第 6 页 10 块"}}],
   "_meta": {"retainpdf": {"round": 1}}}
  ```

  (`读第 5、6 页`: "Read pages 5, 6"; `第 5 页 5 块，第 6 页 10 块`: "Page 5: 5 blocks, page 6: 10 blocks".)

  `kind`: `read_pages` is `read`, `search_book` is `search`, `view_page` is `fetch`. `title` is a sentence for humans (「读第 5、6 页」 ("Read pages 5, 6"),
  「在书里找「Hamiltonian」」 ("Search the book for 'Hamiltonian'"), 「看第 5 页的原文图」 ("View the source image of page 5")). `content` is only a one-line summary; the tool's full output goes only to the model. Tool errors (wrong page number,
  page not laid out yet, backend unreachable) are `status: failed`, with the error explanation handed back to the model, not a JSON-RPC error.
- After tool calls, the results are appended to the conversation and the model is asked again. Limits against runaway behaviour: at most 4 rounds, 4 calls per round (extra calls are not executed and the model is told); once reached, no more calls are allowed and it must answer from what it has read. An empty line separates what was said before the tool calls from the answer after them (both in `agent_message_chunk`).
- Stopping (`session/cancel`) takes effect immediately even while a tool is running: that tool's card becomes `failed` (「取消了」 ("cancelled")), and `stopReason: cancelled` is returned.
- `usage_update`: `used` is the context taken by the last round (input plus output); the tokens in `_meta.retainpdf.usage` are summed over all rounds (how much was spent), plus
  `rounds` (how many rounds the model was asked), `tool_calls` (how many tools were called), `context` (what code fetched: `kind` is `background` (with text) /
  `prefetch` (without text), `pages`, `blocks`, `item_id`, `images`, and milliseconds taken `ms`). For Anthropic a cache breakpoint is set on the last message of each round.
- The history carried into the next question is the question (together with the material code fetched) and the final answer; tool round trips are not carried.

## RetainPDF + pi (`retainpdf-pi`, since 2026-11-26)

The second built-in agent: like `retainpdf` it uses the model from the settings and the same handshake parameters (`model`, `base_url`, `api_protocol`, `thinking`, `credential_ref`,
`job_id`), and the book-reading endpoints, material, tools, prompts and 4-round limit are all the same; the difference is that the agent framework is the locally installed [pi](https://github.com/earendil-works/pi),
and the user can modify the extension under `backend/pi-agent/` (TS, no compilation needed). For the plan and tests see [RetainPDF plus pi](../../ops/planning/reader-ask/20261126-RetainPDF-Add-pi.md).

- **What must be installed**: local `pi-acp` and `pi` (`npm install -g @earendil-works/pi-coding-agent pi-acp`, requires Node ≥ 22.19; pi at least 1.1.0).
  "Installed or not" is judged the same way as for `pi-acp` in the local agent list. If not installed, `available: false`, `reason` says what is missing, and `install` gives the install command.
- **Gate**: it starts a Node program on the user's machine, so it has the same gate as local agents: single-user mode, the backend listening only on the local machine, the handshake's `Host` a local address, no proxy in between,
  and `RUST_API_LOCAL_AGENTS=0` not set; otherwise it is `available: false` in the list and the handshake gives `403`. Servers and Docker have only `retainpdf`.
  For now only macOS and Linux are supported. If the installation package does not include `backend/pi-agent`, `reason` says the extension was not found.
- **How it is started**: the bridge starts `pi-acp` with `PI_ACP_PI_COMMAND` pointing to the wrapper script `backend/pi-agent/bin/retainpdf-pi`; after pi-acp's arguments the script adds
  `--model retainpdf/<模型> --thinking <档位> --system-prompt ask_system.txt [--append-system-prompt <互动块的 L0>] [--append-system-prompt ask_tools.txt]
  -e extension/index.ts -nbt --tools read_pages,search_book,view_page,openui_spec,openui_check --no-mcp -ne -ns -np -nc -na --offline
  --session-dir <数据目录>/ask-pi/sessions` (placeholders: `<模型>` model, `<档位>` level, `<互动块的 L0>` the interactive blocks' L0, `<数据目录>` data directory). The extension additionally blocks every tool call other than these five. No bash, no file changes, does not read the user's `~/.pi`, `AGENTS.md`, skills or MCP.
- **Model**: each connection gets a private configuration directory (`<data directory>/ask-pi/connections/<number>/`, deleted when the connection ends): `models.json` contains only one provider, `retainpdf`
  (`api_protocol` → `openai-completions` / `openai-responses` / `anthropic-messages`; `/v1` stripped from Anthropic addresses; `apiKey` is
  `$RETAIN_ASK_API_KEY`, so the key exists only in the environment variable and is never written to disk); `settings.json` turns off cache keep-warm, install statistics and project trust; there is no `auth.json`.
  The thinking level when the session starts (`--thinking`): `low` / `medium` / `high` / `max` are passed through, `off` is passed through (Anthropic's `off` counts as `low`, as in `retainpdf`);
  when not given ("automatic"), Anthropic uses `low` and others `off`; if the model has no such level in pi, pi switches to the nearest level when starting the session (first upward, then downward).
- **Thinking level** (since 2026-11-26): pi-acp itself reports ACP `configOptions` and accepts `session/set_config_option`; the bridge relays them, changing only three things:
  it removes the option whose `category` (or `id`) is `model` and `models` in the result (pi-acp 0.0.35 reports the models pi can see, which is just our one);
  it strips the `Thinking: ` prefix pi-acp adds to the thinking levels' `name` (leaving only the level name); and it remembers the levels each session reported, so if the client sets a value not among them, or changes the model
  (`configId: "model"`, `session/set_model`), the bridge answers `-32602` directly without forwarding to pi-acp (pi would silently clamp an unknown level to the nearest one).
  The results of `session/new`, `session/load` and `session/set_config_option` and the `config_option_update` notifications are all handled this way; the old-style `modes`
  (`current_mode_update`) that pi-acp also sends are forwarded unchanged. The levels are pi's names (some of `off` / `minimal` / `low` / `medium` / `high` / `xhigh` / `max`);
  the `models.json` written by the bridge gives pi a per-model `thinkingLevelMap` so that it matches the `retainpdf` level table above: Claude is `low` / `medium` / `high` / [`xhigh`] / `max`
  (plus `off` for those that do not think without thinking fields); Qwen and DeepSeek are `off` / `high` (pi's `high` means on; for Qwen it is written as `enable_thinking`, without effort); GPT and others use pi's defaults
  (`off` / `minimal` / `low` / `medium` / `high`). Differences from `retainpdf`: for Qwen and DeepSeek the "on" level is called `high`, not `on`; GPT's levels are pi's defaults, not per model.
- **Where it differs from `retainpdf`** (behaviour of pi-acp 0.0.35): `loadSession: true` (sessions are stored in `<data directory>/ask-pi/sessions`, pi-acp's session mapping table in
  `<data directory>/ask-pi/home`); a tool card's `title` is the tool name (`read_pages`), `kind` is `other`; there is no `_meta.retainpdf.usage`,
  and `usage_update` has only `used` / `size`; it also sends `session_info_update` (title) and `available_commands_update` (pi-acp's slash commands);
  the bridge does not add `retainpdf mcp` (pi-acp does not pass `mcpServers` to pi; the extension reads the book itself).

## Sources in answers

Since 2026-11-30 (plan: [Sentence-precise sources in answers](../../ops/planning/reader-ask/20261130-Accurately%20citing%20the%20source%20of%20each%20sentence.md)). Agents reading the book through the control tree
(all three kinds, see [AI control tree](03-AI-Controlled%20Trees.md)) get source text with `⟨n⟩` before each sentence, and the end of the tool result teaches them how to write sources:

| Notation | Refers to |
|---|---|
| `[[p012-b0003#2]]` | sentence 2 of paragraph `p012-b0003` |
| `[[p012-b0003#2-4]]` | sentences 2 to 4 |
| `[[p012-b0003]]` | the whole paragraph (formulas, tables, figures and one-sentence paragraphs are cited this way) |

- The paragraph number is the block number in square brackets in the tool result; sentence numbers start at 1; several sources are written side by side.
- The frontend renders them as superscripts: on hover it uses [`reader/citations`](../12-Reading/01-Reading%20API.md#出处readercitations) to look up those sentences' source text, box on the page and translation, and clicking jumps there.
  If nothing is found (the model wrote a wrong number), it is shown as ordinary text.
- **The rule is in the prompts** (added 2026-11-30): the built-in agent's `ask_system.txt`, `ask_tools.txt` (pi reads the same file), and the instructions `retainpdf mcp` gives local agents all say
  「用到书的内容在句末写 `[[段号#句号]]`，不要只写（第 12 页）」 ("When using content from the book, write `[[paragraph#sentence]]` at the end of the sentence; do not write only (page 12)"). Previously it was only mentioned at the end of book-reading results, while the system prompt told it to write 「（第 12 页）」 ("(page 12)"), so the model followed the system prompt and wrote page numbers.
- **"Material given first" also carries sentence numbers**: the context the built-in agent and pi attach automatically before each question (「RetainPDF 从书里取的……」 ("What RetainPDF took from the book …")) is assembled by them, not through the control tree;
  in control mode they additionally fetch [`reader/sentences`](../12-Reading/01-Reading%20API.md#切句位置readersentences) (the sentence-split positions of each block's source text, one copy in the backend) to mark the source text with `⟨n⟩`,
  followed by the same sentence on how to write sources. If the positions cannot be fetched, nothing is marked, and answering works as before.
- Without a control session, falling back to the old tools, neither the book-reading results nor the attached context carry sentence numbers or the sentence on how to write sources; the prompts still tell it to write `[[paragraph number]]` (block numbers are always there).
- Answers are stored in the conversation record as-is; if the sentence-splitting rules get a new version later, the version will be recorded in the message (currently there is only `sentences.v1`).

## Interactive blocks in answers (OpenUI, since 2026-11-26)

Answers are Markdown as usual; where hands-on interaction is needed, an ```` ```openui-lang ```` code block is inserted (the frontend also accepts ```` ```openui ````), containing a
[OpenUI Lang](https://github.com/thesysdev/open-intelligent-ui) program, which the question window renders as an interactive interface (sliders, flashcards, charts, diagrams …).
**Always on**, no handshake parameter needed; the same for all three kinds of agent. Requirements: [Layered prompts for interactive blocks](../../ops/planning/reader-ask/20261126-Interactive-Block-Layered-Prompts.md);
backend implementation: [Interactive blocks backend implementation](../../ops/planning/reader-ask/20261126-Interactive-Block-Backend-Implementation.md).

**Layered instructions**: the frontend generates the two files in `contracts/openui/` from the component library (generated by the frontend, read-only for the backend). The `intro` of `ask-openui-prompt.v1.json` is
**L0** (about 450 tokens: when it is worth writing one, how to wrap it, fetch instructions first and check afterwards, a table of contents of the sections that can be fetched), **included in every session**; `sections` are 17 sections of instructions
that the model fetches by `id` with a tool. `ask-openui-library.v1.json` is the component library's JSON specification, used by the checker.

| Agent | Where L0 goes | The two tools |
|---|---|---|
| `retainpdf` (Python) | System prompt: `ask_system.txt` → L0 → the book-reading part when there is a book (fixed, uses the cache) | Alongside `read_pages` etc. (present even without a book) |
| `retainpdf-pi` | Same as above (the bridge writes L0 into `openui-intro.md` in the private configuration directory, and the wrapper script uses `--append-system-prompt`) | Registered by the extension (present even without a book), included in the `--tools` allowlist |
| Local agents | Appended after the `instructions` of the `retainpdf mcp` added to `session/new` | Two more tools in the same MCP (they do not call the backend) |

The two tools:

| Tool | Parameters | Returns |
|---|---|---|
| `openui_spec` | `sections`: list of section `id`s (a single string is also accepted) | The `text` of these sections concatenated in the given order (deduplicated, an empty line between sections); for unknown ids it returns 「不认识的段：…。可取的段：」 ("Unknown sections: …. Available sections:") plus each section's id, summary and approximate token count (if none are known, it is a tool error; if some are known, those are fetched, with a closing sentence saying which were not) |
| `openui_check` | `program`: the program inside the code block (without the fence; if a fence is included it is removed with a reminder) | No errors: 「没问题。」 ("No problems."); errors: 「有 N 处问题，改完再用 openui_check 检查一次：」 ("There are N problems; fix them and check again with openui_check:") followed by `number. [code] statementId: message` per item (at most 20). `code` comes from the parser's `meta.errors` (`unknown-component` with a list of available components, `missing-required`, `type-mismatch`, `unknown-function` …), plus four more: `incomplete` (not finished), `unresolved-reference` (uses an undefined name), `orphaned-statement` (defined but never referenced, cannot be rendered), `empty-program` |

- The checker is the backend's Node package `backend/openui-check` (`@openuidev/lang-core` **1.2.0**, `createParser(component library, "Col").parse(program).meta.errors`),
  command line `node bin/openui-check.mjs --library <component library>`: the program on stdin, one line of JSON `{ok, errors: [{code, statementId?, message}], statements, text}` on stdout;
  if it cannot run (component library unreadable, lang-core not installed), exit code 2 and `{ok: false, fatal}`.
- Telemetry: when starting it, `OPENUI_TELEMETRY_DISABLED=1` and `DO_NOT_TRACK=1` are always set and `OPENUI_RUNTIME_TELEMETRY_ENABLED` is removed (the script sets them again itself before loading lang-core).
  Dependencies are always installed with `npm ci --ignore-scripts` (lang-core's postinstall is install statistics).
- Limits: programs at most 40,000 characters, 15 seconds wait, at most 256 KB read from stdout. Missing Node, uninstalled dependencies, timeouts or malformed output all return an explanation to the model (a tool error,
  「这次没法检查……」 ("Cannot check this time …")), and the turn's answer proceeds as usual; problems found by the check do not count as tool errors (the card is `completed`).
- Per-question quota (against runaway behaviour, counted separately from book reading): `openui_spec` at most 2 times, `openui_check` at most 3 times; calls beyond that are not executed and get a one-line reply; book reading is still at most 4 rounds
  (a round in which a book-reading tool was called counts as one round), at most 9 rounds in total. The built-in Python agent and the pi extension behave the same; local agents manage it themselves.
  When the built-in Python agent's quota is used up and no more calls are allowed in the next round (also when the 4 book-reading rounds are used up), a sentence is appended after the last tool result: 「这一问调工具的额度用完了……
  互动块没通过检查就不要放进回答，用文字讲清楚」 ("The tool-call quota for this question is used up … do not put an interactive block that has not passed the check into the answer; explain it in words").
- Tool cards (`retainpdf`): `openui_spec`'s `title` is 「取互动块说明：core、components:inputs」 ("Fetch interactive-block instructions: core, components:inputs"), `kind: "read"`, with summary 「core、components:inputs（约 1874 token）」 ("core, components:inputs (about 1874 tokens)");
  `openui_check`'s `title` is 「检查互动块」 ("Check interactive block"), `kind: "other"`, with summary 「没问题」 ("No problems") or 「2 处问题：unknown-component、type-mismatch」 ("2 problems: unknown-component, type-mismatch").
- `_meta.retainpdf.usage` gains `openui` (only when interactive-block tools were called in this question): `spec_calls`, `sections` (which sections were fetched), `check_calls`,
  `check_problems` (how many checks failed), `refused` (calls over quota not executed). `rounds` and `tool_calls` are present even without a book.
- The history `retainpdf` carries into the next question does not include tool round trips: to write an interactive block again in the next question, the instructions must be fetched again (the quota is reset for each question).

**How the files are found**: the bridge looks them up via `RUST_API_OPENUI_DIR` (default `<project root>/contracts/openui`) and `RUST_API_OPENUI_CHECK_DIR` (default `<project root>/backend/openui-check`);
for Node it looks at `RUST_API_NODE_DIR` first, then `RETAINPDF_NODE_BIN` (in the desktop edition this points to the Electron binary, and the checker is started with `ELECTRON_RUN_AS_NODE=1`; added 2026-11-26), finally PATH; they are passed to the agent through environment variables: `RETAIN_OPENUI_PROMPT`, `RETAIN_OPENUI_LIBRARY`, `RETAIN_OPENUI_CHECK`,
`RETAIN_OPENUI_NODE` (not given if Node cannot be found; the agent then searches PATH itself). If the instructions file cannot be read (or is not v1), nothing is given, and answers have no interactive blocks as before.
The Docker image includes the two files and the checker with its dependencies installed (`/app/contracts/openui`, `/app/services/openui-check`).

## Q&A records: `/api/v1/documents/{document_id}/ask-threads`

> Since 2026-11-26 **kept read-only**: new Q&A goes into the global main conversation ([Main conversation and memory](02-Main%20Conversation%20and%20Memory.md)) and is no longer written here; old records are not migrated, and this group of endpoints is kept as it is.

Since 2026-11-25 (step 3, database v39). Each question is stored per book — a "?" on a page of the book: where it was asked (anchor), which agent was used, the ACP session number, and the Q&A.
Contract `ask-threads.v1` (`@retainpdf/contracts/ask-threads`). Deleted together with the book; not synced to other devices. Design:
[Step 3: Q&A records](../../ops/planning/reader-ask/20261125-Step-3-QA-History.md).

| Method | Address | Request | Returns |
|---|---|---|---|
| `GET` | `/documents/{document_id}/ask-threads` | — | `{threads: [question]}`, most recently changed first, **without the Q&A text** (for drawing the "?" and listing) |
| `POST` | `/documents/{document_id}/ask-threads` | `{agent_id, session_id?, anchor, messages?}` | One question with its Q&A |
| `GET` | `/documents/{document_id}/ask-threads/{thread_id}` | — | One question with its Q&A |
| `PATCH` | `/documents/{document_id}/ask-threads/{thread_id}` | `{agent_id?, session_id?, messages?}` | One question with its Q&A |
| `DELETE` | `/documents/{document_id}/ask-threads/{thread_id}` | — | `{thread_id, deleted: true}` |

All are signed and wrapped in `{code, message, data}`. Unknown fields in the request body give 400.

One question (an item in the list; reading, creating and changing return an additional `messages`):

```json
{
  "thread_id": "ask-20261125103000-a1b2c3",
  "document_id": "<书的编号>",
  "agent_id": "retainpdf",
  "session_id": "sess-1",
  "title": "这句是什么意思？",
  "anchor": {
    "pane": "translated", "page": 3, "item_id": "p3-b7",
    "selection": "选中的一句", "source_text": "Original paragraph.", "translated_text": "原文段落。",
    "section": "2 方法", "point": {"x": 0.1, "y": 0.42}
  },
  "message_count": 2,
  "created_at": "2026-11-25T10:30:00Z",
  "updated_at": "2026-11-25T10:30:00Z",
  "messages": [
    {"role": "user", "text": "这句是什么意思？", "thought": null, "usage": null},
    {"role": "assistant", "text": "意思是……", "thought": "先看上下文",
     "usage": {"model": "claude-haiku-5-5", "input_tokens": 1400, "output_tokens": 120, "cache_read_tokens": 1100}}
  ]
}
```

English rendering of the Chinese strings in the example: `<书的编号>` "<the book's number>", `这句是什么意思？` "What does this sentence mean?", `选中的一句` "the selected sentence", `原文段落。` "Original paragraph.", `2 方法` "2 Methods", `意思是……` "It means …", `先看上下文` "Look at the context first".

- The **anchor** corresponds one-to-one to the reader's `ReaderAskAnchor`, with field names changed to snake_case (`itemId` → `item_id`, `sourceText` → `source_text`,
  `translatedText` → `translated_text`). In requests only `pane` (`source` / `translated`) and `page` (from 1) are required; `item_id` and `point`,
  if absent, are given as `null` or omitted; the text fields, if absent, are given as an empty string, `null` or omitted. `point` is a fraction of the whole page, with `x` and `y` both in 0–1. Every key is present in responses.
- **Q&A**: `role` is `user` / `assistant`; `text` is the body (Markdown); `thought` is the thinking summary (whitespace only counts as none and returns `null`);
  `usage` is the usage object, stored as-is (the built-in agent's `_meta.retainpdf.usage` goes in directly), or `null` if there is none.
- The **title** is taken by the backend: the first question, with whitespace collapsed into one space, at most 80 characters; an empty string if nothing has been asked yet.
- **How to write**: after each answered turn, the frontend `PATCH`es the whole conversation once (`messages` replaces the old one entirely; resending the same content gives the same result). It is also fine to `POST`
  after the first turn is answered, with `messages` included. `session_id`: not given means unchanged, `null` or an empty string clears it; when changing agents or reopening the session, change `agent_id` along with it. Any change sets `updated_at` to now.
- **ACP session**: `session_id` is currently only recorded. When a question is reopened, the agent side starts a new session, and the frontend brings the recorded Q&A into the first question;
  `session/load` for the built-in agent will come later (`loadSession` is still `false`).
- **Deletion** (since 2026-11-26): when a question or a book is deleted, the session files of `retainpdf-pi` stored under `<data directory>/ask-pi/sessions/` (a second copy of the whole conversation)
  are deleted along with it by `session_id`: matched by the `id` in the session header on the first line of the session file (which is the `sessionId` returned by ACP `session/new`). If another question still records the same
  `session_id`, the file is kept; **questions without a recorded `session_id` cannot be matched, and their session files are kept** — to delete cleanly, write ACP's `sessionId`
  into `session_id` when creating a question or switching sessions. Other agents' sessions (local Claude Code, Codex) are stored on their own side, and the backend does not touch them.

Limits and errors:

| Case | Result |
|---|---|
| No such book; this question is not on this book (address of another book) | `404` |
| The book already has 500 questions | `409`, `error.details.reason = ask_thread_limit`, `details.limit = 500`: delete old ones first |
| A question with more than 200 Q&A messages; a body over 50000 characters or thinking over 20000 characters; body and thinking together over 1000000 bytes; usage not an object or over 4096 bytes as JSON | `400` |
| Unknown `pane`, `page` below 1, `point` outside 0–1; `agent_id` not 1–64 letters, digits, `-`, `_`, `.`; `session_id` or `item_id` too long (256, 200 characters) | `400` |
| Selected text in the anchor over 4000 characters, source or translation each over 8000 characters, section over 200 characters | Truncated, no error (it is only a source reference) |

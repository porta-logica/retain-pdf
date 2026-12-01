> English translation of [docs/ops/planning/reader-ask/20261126-ACP官方登记表.md](../../../../../../docs/ops/planning/reader-ask/20261126-ACP官方登记表.md). The Chinese original is authoritative.

## Proposal for Integrating "pi" Agent

**November 26, 2026.** User: "I suggest integrating 'pi' because it allows us to make modifications more easily."

The first part (using an official registry for the native agent) has been implemented in the `feat/acp-registry` branch. The second part (using "pi" as our own agent) is **a proposal and has not been finalized**.

### 1. Using an Official Registry for the Native Agent (Completed)

Previously, the registry in `registry.rs` hardcoded three agents (Claude Code, Codex, Gemini CLI). The ACP has an official registry: `https://cdn.agentclientprotocol.com/registry/v1/latest/registry.json`. As of November 26, 2026, it contains 46 agents, each with a `distribution` field:

*   `binary`: A compressed package for each platform, along with the command (`cmd`), parameters, and environment variables.
*   `npx`: An npm package, parameters, and environment variables.
*   `uvx`: A Python package, parameters, and environment variables.

#### Snapshot at Runtime (No Internet Connection)

*   A snapshot `backend/packages/retainpdf-providers/src/acp/registry-snapshot.json` is included during compilation using `include_str!`.
    *   The backend **does not fetch** the registry; it only uses the snapshot. This ensures that the commands executed are those that have been reviewed and are consistent, even when offline.
*   To update, use `python3 ops/development/update_acp_registry.py`. The script has a fixed format: agents are sorted by ID and key, with two spaces of indentation. Re-running the script with the same data produces no diff.
    *   `--from <file>`: Uses a previously downloaded file.
    *   `--check`: Only compares and exits with a code of 1 if there are changes.
    *   The script lists agents that can only be installed with `npx` and whose command name is not in the list, along with the corresponding `bin` from npm.
    *   Testing is performed using `ops/development/tests/test_update_acp_registry.py`. This script ensures that the generated snapshot matches the script's output.
*   The `acp/agents.json` file contains a manual list. The snapshot only includes the upstream information; our specific decisions are listed here:
    *   `aliases`: Maps registry IDs to external IDs.
    *   `names`: Modifies the display name (e.g., `claude-acp` is displayed as Claude Code).
    *   `featured`: Specifies the order of recommended agents.
    *   `hidden`: Lists agents that are not displayed and the reason for their exclusion.
    *   `bins`: Lists the command names after installing with `npx`.
    *   `requires`: Lists commands required on the PATH.
    *   The tests verify that the IDs listed in the manual list are present in the snapshot, and that any agent removed from the upstream registry will cause the update process to fail.

#### Defining "Installed"

An agent is considered installed if the corresponding command exists on the PATH. The search does not involve the shell. The following methods are tried in order, and the first one that works is used:

| Distribution | Command Origin |
|---|---|
| `binary` (compressed package for the platform) | `cmd` filename: `./dist-package/cursor-agent` → `cursor-agent` |
| `npx` | `bins` list. The registry may not specify the command name. As of November 26, 2026, 22 agents have been verified against the npm `bin`. Some packages have multiple commands, and the one with the same name as the package is selected (e.g., `@qwen-code/qwen-code` → `qwen`, `droid` → `droid`, `@github/copilot` → `copilot`). |
| `uvx` | Package name; the command name for `uvx` is the same as the package name. |

*   Platform names follow the registry format: `darwin-aarch64`, `linux-x86_64`, `linux-x86_64-musl`, `windows-x86_64`, etc.
*   Agents for which there is no binary package or for which the command name has not been verified with `npx` are not listed.
*   Parameters and environment variables are hardcoded in the snapshot and not provided by the client. For example, Factory Droid includes `DROID_DISABLE_AUTO_UPDATE=true`, and Qwen Code includes `qwen --acp --experimental-skills`.
*   `pi-acp` itself does not include `pi`; it requires `pi` (`@earendil-works/pi-coding-agent`) to be on the PATH. If `pi` is not available, an error message is displayed indicating what is missing.
*   **Downloads for `npx` and `uvx` are still performed locally.** This is due to the same reason as November 25, 2026: interrupted downloads can leave corrupted caches, leading to `spawn -88` errors.
*   If an agent is not installed, the following instructions are displayed:
    *   For agents that can be installed with `npm` or `uvx`, a single command is provided: `npm install -g <package>` or `uv tool install <package>`. The package name has the version number removed. If `pi` is not installed, the command includes `pi`.
    *   For agents that are only available as a binary package, there is no `install` command. The `install_url` provides the download link for the platform, and the `reason` explains that the user needs to "download, extract, and add X to the PATH (see the official website for details)."

#### Existing IDs Remain Functional

On November 26, 2026, the frontend was using `claude-code`, `codex`, and `gemini`. The external IDs remain unchanged:

| External ID | Registry ID |
|---|---|
| `claude-code` | `claude-acp` |
| `codex` | `codex-acp` |
| `gemini` | `gemini` (same on both sides) |

*   Other agents use the registry ID: `pi-acp`, `opencode`, `qwen-code`, etc.
*   The registry ID is also recognized during the handshake; both `/ai/agents/claude-acp/acp` and `/ai/agents/claude-code/acp` point to the same endpoint.
*   The listing only shows one entry with the `registry_id`.
*   Aliases must not conflict with other IDs and cannot be `retainpdf`. Tests ensure this.

#### Which Agents to List

Out of 46 agents, 42 are listed (for `darwin-aarch64`), and all are `kind: "local"`. The sorting order is: installed agents first, then by recommended order, and finally alphabetically.

The 10 recommended agents have `featured: true`: Claude Code, Codex, Gemini CLI, "pi", OpenCode, Qwen Code, Kimi Code, goose, GitHub Copilot, and Cursor.

The frontend can choose to expand only the recommended and installed agents, while keeping the others collapsed.

The 4 hidden agents have the `hidden` flag:

| ID | Reason |
|---|---|
| `agoragentic-acp` | Paid agent marketplace using USDC. Not for reading or writing code. Using it will incur charges. |
| `opencode-v2` | The old ID for OpenCode; it is the same as `opencode`. |
| `kimi` | Legacy version of Kimi CLI. The new version `kimi-code` is installed, and the command is also `kimi`, so listing both would be redundant. |
| `antigravity-acp` | The archive contains `agy_acp_server.par`, a service file, not a command to be added to the PATH. It is not possible to determine if it is installed. |

Listing only the recommended agents would result in a short list, but it would require constant maintenance. Listing all agents and allowing the frontend to control the visibility provides more flexibility.

### New Fields Added (Incremental)

The `AgentView` now includes the following fields, which were not present before:

*   `registry_id`
*   `description`
*   `version`: The version from the snapshot.
*   `homepage`: The official website; if no website exists, it is the code repository.
*   `license`
*   `distribution`: `binary`, `npx`, or `uvx`.
*   `install_url`
*   `featured`

The `ai-agents.v1` contract has been updated accordingly. The `client_name` has not changed.

### Security

The security measures remain the same. Native agents are only executed if all of the following conditions are met:

*   Single-machine mode.
*   The backend only listens on the local machine.
*   The `Host` in the handshake is the local address.
*   No proxy is used.
*   `RUST_API_LOCAL_AGENTS` is not set to 0.

Only agents that are present in the snapshot and not marked as `hidden` are executed. The client cannot modify the commands or parameters.

A new potential risk needs to be addressed: some commands in the registry have very common names (e.g., `bob`, `nova`, `kimi`). If another program with the same name exists on the PATH, it may be incorrectly identified as an installed agent. However, this only occurs when the user clicks on that agent, and the program executed is the user's own program on the PATH. Therefore, no additional restrictions are added.

### Local Testing (November 26, 2026, only performs `initialize` and `session/new`, no issues, no model calls)

| Agent | Local Version | `initialize` | `session/new` |
|---|---|---|---|
| `pi-acp 0.0.35 + pi 1.1.0` | `pi-acp` not globally installed, tested in a temporary directory | 2.2 seconds, `loadSession: true`, images work, MCP does not support http/sse | Successful, 1.6 seconds; 6 thinking levels (modes), 59 models |
| Claude Code (`claude-agent-acp 0.112.0`) | Installed | 0.4 seconds | Successful, 2.3 seconds |
| Qwen Code (`qwen --acp 0.26.1`) | Installed (Homebrew) | 1.4 seconds | Successful |
| OpenCode (`opencode acp 2.0.16`) | Installed | 1.0 second | Successful |
| Kimi Code (`kimi acp 0.34.0`) | Installed | 1.0 second | Successful |
| Gemini CLI (`gemini --acp 0.63.0`) | Installed | 7.3 seconds | **Failed**: Google states that this client no longer supports the personal version of Gemini Code Assist. You need to use a different API key or migrate to Antigravity. |
| Grok (`grok agent stdio`) | Installed | 3.8 seconds | **Failed**: Requires login (`authMethods: grok.com`). The bridge needs to support authentication like the `authenticate` method. |

A note about `pi-acp`: during `session/new`, it receives `mcpServers` but does not pass them to `pi`. Therefore, the `retainpdf mcp` from the bridge does not work with `pi`. To enable reading for `pi`, see the second part of this document.

## II. Proposal for Using "pi" as Our Own Agent (Proposal, Not Finalized)

### What is "pi"? (Information as of November 26, 2026, from npm package documentation and the `pi-acp` source code)

*   **Packages and Environment**
    *   The core package is `@earendil-works/pi-coding-agent` 1.6.1, MIT licensed, requires Node ≥ 22.19, and has the command name `pi`.
    *   The repository is `github.com/earendil-works/pi`, which redirects from the old `badlogic/pi-mono`. The deprecated package `@mariozechner/pi-coding-agent` is no longer supported.
    *   The adapter `pi-acp` 0.0.35, MIT, requires Node ≥ 20, and the repository is `github.com/svkozak/pi-acp`. It requires `pi` to be on the PATH and allows you to change the executable file using `PI_ACP_PI_COMMAND`.
*   **Design Philosophy**
    *   A minimal agent framework with only the `read`, `bash`, `edit`, and `write` tools by default.
    *   Functionality is extended through skills and packages. No sub-agents or plan mode.
    *   MCP 0.99 is provided as built-in extensions.
    *   **No sandbox, and no licensing required.**
*   **Extensions**
    *   Written as a TypeScript module: `export default function (pi) { ... }`. Loaded directly using `jiti`, no compilation required.
    *   Specified using `-e <path>` or placed in `~/.pi/agent/extensions/` or the project's `.pi/extensions/`.
    *   Registering tools: `pi.registerTool({name, label, description, parameters: Type.Object(...), execute(id, params, signal, onUpdate, ctx)})`, which returns `{content: [{type: "text", text}]}`.
    *   Event hooks: `tool_call` (can be intercepted), `before_agent_start`, `context`, `before_provider_request`, etc.
    *   Other: `registerCommand`; `ctx.ui.confirm/select` will be sent as requests to the host in RPC mode.
    *   Skills (`SKILL.md`), prompt templates, `--system-prompt`, and `--append-system-prompt` are also available.
*   **Tool Switches**
    *   `--tools a,b`: Whitelist.
    *   `--exclude-tools`: Exclude tools.
    *   `-nbt`: Disable built-in tools.
    *   `--no-mcp`: Disable MCP.
    *   `-ne`: Do not load automatically discovered extensions, but extensions specified with `-e` are still loaded.
    *   `-nc`: Do not read `AGENTS.md` or `CLAUDE.md`.
*   **Models**
    *   Includes many providers such as Anthropic, OpenAI, DeepSeek, OpenRouter, Moonshot, MiniMax, ZAI, and Qwen Token Plan.
    *   Custom interfaces are written in `<configuration directory>/models.json`: `baseUrl`, `api` (`openai-completions`, `openai-responses`, `anthropic-messages`, etc.), `apiKey` (can be an environment variable), and `models`.
    *   `PI_CODING_AGENT_DIR` can override the entire configuration directory, not touching the user's `~/.pi`.
    *   Command-line options include `--model provider/id` and `--thinking`.
    *   Note: The `auth.json` file has higher priority than `models.json` and environment variables. Do not place it in a private directory.
*   **Execution Modes**
    *   Interactive mode, `-p` for single use, `--mode json` for event streaming, `--mode rpc` (stdin/stdout JSONL: prompt, steer, abort, set_model, compact, etc.), and SDK (`createAgentSession`).
    *   Sessions are stored as JSONL trees in `~/.pi/agent/sessions/` by default. You can change the location using `--session-dir`, or keep them in memory using `--no-session`.
*   **How `pi-acp` Integrates with ACP**
    *   Starts a `pi --mode rpc --no-themes [--session file]` session for each agent. Environment variables are inherited.
    *   `agent_thought_chunk` is mapped to `thinking`; `tool_call` and `tool_call_update` are mapped to tool calls (`edit` includes diff). `usage_update` and `available_commands_update` are sent separately.
    *   `configOptions` maps to thinking levels.
    *   Supports `session/load`: maps `pi` sessions using `~/.pi/pi-acp/session-map.json`.
    *   Does not pass `mcpServers` to `pi`. No `fs/*` or `terminal/*` delegation.
    *   Only when an extension calls `ctx.ui.confirm/select` is it converted to `session/request_permission`.

### What "RetainPDF + pi" Can Do

**Files to be included:** A "pi" extension (TS, no compilation required) in the `backend/pi-agent/` directory.

*   `retainpdf-book.ts`: Registers three tools: `read_pages`, `search_book`, and `view_page`.
    *   The API for reading pages is the same as the built-in agent: `GET /jobs/{job_id}/reader/regions` and two page image URLs.
    *   The book, backend URL, and reading key are passed to the bridge through environment variables: `RETAIN_ASK_JOB_ID`, `RETAIN_ASK_DOCUMENT_ID`, `RETAIN_ASK_BACKEND_URL`, and `RETAIN_ASK_BACKEND_KEY`.
    *   The model does not have access to this information and cannot choose the URL.
*   "Materials First" uses the `before_agent_start` and `context` hooks to include nearby chunks at the beginning of the prompt.
*   The system prompt uses the prompt files from `backend/ask-agent` and appends them using `--append-system-prompt`.
*   A `models.json` template (see below) is also included. Users who want to customize the agent can modify the TS files or add skills in this directory.

**How the Bridge Starts It**
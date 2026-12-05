> English translation of [docs/core/frontend/backend-changes-handoff.md](../../../../../docs/core/frontend/backend-changes-handoff.md). The Chinese original is authoritative.

# Backend Changes Handover (to Frontend)

> Note: This document is a dated handover record. The old addresses mentioned herein have been completely removed (returning 404) as of 2026-10-18. Please refer to [Task Interface Classification](../../api/01-Jobs/04-Job%20Endpoint%20Categories.md) and [Download Overview](../../api/07-Artifact%20Downloads/01-Download%20Overview.md) for the new and old interfaces.
>
> The following sections describe changes related to Studio (`studio-bridge`, `embed=studio`, notes, and reading comprehension). These changes are historical: as of 2026-11-06, Studio no longer embeds RetainPDF, and the frontend embedding code has been removed. See [No Longer Supporting Studio](../../ops/planning/studio-workbench/20261106-Stop-Managing-Studio.md).

This document only records backend changes that **require frontend cooperation for implementation**: new endpoints, new fields, new error codes, and the specific files the frontend needs to modify. Backend-only improvements (e.g., transaction boundaries, timeouts) are not included here.

Changes are listed in reverse chronological order, with the most recent at the top.

---

## Reading Page Q&A: Agent-Reported Thought Level (feat/ask-thought-level)

2026-11-26. No changes added, only removed. See [Reading Page Q&A](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md) for details on "Thought Intensity: `configOptions` and `session/set_config_option`" for both RetainPDF and RetainPDF + pi. The handshake parameters and contracts (`ai-agents.v1`) remain unchanged (ACP messages are not included in the contract).

- For `retainpdf` and `retainpdf-pi`, the `session/new` response includes a `configOptions` field with a single item: `{id: "thought_level", category: "thought_level", type: "select", currentValue, options: [{value, name}]}`. The `options` array contains the actual levels available for that model, from weak to strong (color-coded for clarity). **There is no `category: "model"` item.** The model connection is still configured in the frontend settings. Switching models involves a new handshake and a new session.
- `currentValue` represents the selected level, converted from the handshake `thinking` value (the mapping is documented in the API).
- `session/set_config_option(configId: "thought_level", value)` only modifies the next question and updates the entire `configOptions` array. If `value` is not in the `options` array, it returns `-32602`.
- Models that are not Claude, GPT, DashScope, DeepSeek, or Zhipu will not return `configOptions`. The frontend, as currently implemented, will not display this field.

**No frontend changes are required:** The current implementation in `frontend/packages/ask/src/acp/adapter.ts` (receiving `configOptions`, opening a session, using `set_config_option` to set the last selected value, skipping values not in `options`, receiving `config_option_update`) is correct. Here are the key points to note:

| File | Current Implementation | Considerations |
|---|---|---|
| `frontend/packages/ask/src/acp/config.ts` (reading `configOptions`) | Recognizes `value`, `name`, and `description` | For `retainpdf-pi`, the options include `description: null` (provided by pi-acp, not modified). `retainpdf` options do not include `description`. |
| Same file / Remembering the last selected level | Stores a value by `id` | The names for different agent levels vary: Qwen and DeepSeek use "off" / "on" in `retainpdf` but "off" / "high" in `retainpdf-pi`. GPT-5 uses "minimal"… "high", and GPT-5.1 uses "none"… "xhigh". If a model switches and the value is not in the new `options`, it will be skipped (which is the current behavior). |
| Same file | Receives `config_option_update` | `retainpdf` does not send this event (the level only changes when modified on the frontend, and the entire `configOptions` is included in the result). `retainpdf-pi` sends this event every time the level is changed (the model item has been removed), in addition to the older `current_mode_update` (which can be ignored). |

---

## Retry: Discarded Checkpoints Trigger a Single Event (fix/regroup-followups)

2026-11-26. No changes added, only removed. See [Translation Events](../../api/04-翻译/07-翻译事件.md] for details on "Checkpoints cannot be reused" and "Translated pages are invalidated." **No frontend changes are required**: This is a regular progress event, and the `message` will be displayed as usual. To highlight that the translation is starting from the beginning, read `payload.observation.resume_checkpoint_discarded` (`source_attempt_id`, `reason`) instead of relying on the `message` keyword.

---

## Reading Page Q&A: Interactive Blocks in Answers, Backend Provides L0 and Two Tools for Three Agent Types (feat/ask-openui)

2026-11-26. No changes added, only removed. See [Reading Page Q&A](../../api/16-AI/01-阅读页提问.md] for details on "Interactive Blocks in Answers." The implementation details are in [Interactive Block Backend Implementation](../../ops/planning/reader-ask/20261126-Interactive-Block-Backend-Implementation.md). The interfaces, handshake parameters, and contracts have not changed. The frontend only reads the `contracts/openui/` files. **No frontend changes are required**: The built-in agents and the native agent (via `retainpdf mcp`) have L0 and the ```` ```openui-lang ```` code block will appear in the answer. The frontend already supports this.

### For the Desktop Application (`frontend/desktop`)

If not implemented: In the desktop application, if `contracts/openui/` is not found, the interactive blocks will not be displayed (no L0, no tools, the answer remains the same). If the files are found but there is no checker or Node, the `openui_spec` can be used, but `openui_check` will return "The checker is not available." The model description will be displayed as usual, and the checker will not be run.

| File | Old Implementation | New Implementation |
|---|---|---|
| `frontend/desktop/scripts/prepare-app.mjs` (next to the rpr engine section) | No changes | Copy `contracts/openui/ask-openui-prompt.v1.json` and `ask-openui-library.v1.json` from the repository to `path.join(outputBackendRoot, "contracts", "openui")`. |
| Same file | No changes | With the checker: In `backend/openui-check`, run `npm ci --omit=dev --ignore-scripts`. Add the environment variables `OPENUI_TELEMETRY_DISABLED=1` and `DO_NOT_TRACK=1`; **do not omit `--ignore-scripts`**. Copy the `bin/`, `lib/`, `node_modules/`, and `package.json` files to `path.join(outputBackendRoot, "openui-check")`, and then delete `node_modules/.bin` (same as the rpr engine). The dependencies are pure JavaScript (lang-core 1.2.0, ci-info, zod) and platform-independent. |
| `frontend/desktop/src/main/backend-env.js`'s `buildBackendEnv` | No changes | Add `RUST_API_OPENUI_DIR: path.join(backendRoot, "contracts", "openui")` and `RUST_API_OPENUI_CHECK_DIR: path.join(backendRoot, "openui-check")` (the project root in the desktop application is `backendRoot`, so the default location for the backend, `<project root>/backend/openui-check`, will not match. You must specify it explicitly). |
| Same file | (See the previous section, "Installing the Native Agent") | The same Node is used for the checker: First, check for `RUST_API_NODE_DIR`, then check for PATH. Any Node version ≥ 20 is acceptable. Small scripts that use Electron as a Node (e.g., `ELECTRON_RUN_AS_NODE=1 exec <Electron> "$@"`) can also be used. |

- Node (added 2026-11-26, fix/openui-node-fallback): The desktop application does not need a separate Node for the checker. The backend searches for Node in the order `RUST_API_NODE_DIR` → `RETAINPDF_NODE_BIN` (the desktop version already points to the Electron executable, and the rendering engine and Word export use the same variable). If the checker is being used, `ELECTRON_RUN_AS_NODE=1` is added to all three locations.

### Recommended Frontend Changes

| File | Old Implementation | New Implementation |
|---|---|---|
| Tool card in the question window (`frontend/packages/ask`) | Only the reading tool | Add two new cards: For `retainpdf`, the `title` is "Get Interactive Block Description: core, components:inputs" (`kind: "read"`) and "Check Interactive Block" (`kind: "other"`). The summary is "core, components:inputs (approximately 1874 tokens)", "No issues", and "2 issues: unknown-component, type-mismatch". For `retainpdf-pi`, the `title` is the tool name (`openui_spec` or `openui_check`). The native agent's name is determined by the agent itself (e.g., Claude Code is usually `mcp__retainpdf__openui_check`). The cards can be collapsed into a single line or hidden. |
| Usage row (optional) | None | `_meta.retainpdf.usage.openui`: `spec_calls`, `sections`, `check_calls`, `check_problems`, `refused` (this row only appears when interactive tools are used). |
| "Let it fix" | None | The parsing errors are sent as the next question as usual; the built-in agent recalculates the quota for descriptions and checks for each question (takes 2 descriptions and 3 checks), and the model will recalculate the description again for the next question. |

## Reading Page Q&A: Backend Installs Native Agents, Desktop Version Installs pi and Claude Code by Default (feat/acp-agent-install)

2026-11-26. No changes added, only removed. See [Reading Page Q&A](../../api/16-AI/01-阅读页提问.md] for details on "Installing Native Agents." The new interface `POST /api/v1/ai/agents/:agent_id/install` has `by(none)`, which will be changed to `by(web)` or `by(desktop)` after the frontend and desktop clients connect.

### For the Desktop Application (`frontend/desktop`)

| File | Old Implementation | New Implementation |
|---|---|---|
| `frontend/desktop/src/main/backend-env.js`'s `buildBackendEnv` | No changes | Add `RUST_API_ACP_DEFAULT_INSTALL: "1"`: After the backend starts, it will install the pi (including pi-acp) and Claude Code adapters into `<data directory>/acp-agents` (adapters already installed by the user will not be installed). This prevents the application from starting. |
| Same file | No changes | Add `RUST_API_NODE_DIR: <directory of the bundled Node>`: This is the directory containing the Node executable (the `bin/` directory for packaged Node versions on macOS/Linux, or the root directory containing `node.exe` and `npm.cmd` on Windows). If this variable is not set, the backend will use the Node executable in the PATH. If there is no Node in the PATH, the pi-acp adapter cannot be installed (`install_status.reason` will indicate that npm cannot be found). For macOS/Linux, the Claude Code adapter will use a compressed package. |
| Build script (`frontend/desktop/scripts/prepare-app.mjs`) | No changes | Copy `contracts/openui/ask-openui-prompt.v1.json` and `ask-openui-library.v1.json` from the repository to `path.join(outputBackendRoot, "contracts", "openui")`. |
| Same file | No changes | With the checker: In `backend/openui-check`, run `npm ci --omit=dev --ignore-scripts`. Add the environment variables `OPENUI_TELEMETRY_DISABLED=1` and `DO_NOT_TRACK=1`; **do not omit `--ignore-scripts`**. Copy the `bin/`, `lib/`, `node_modules/`, and `package.json` files to `path.join(outputBackendRoot, "openui-check")`, and then delete `node_modules/.bin` (same as the rpr engine). The dependencies are pure JavaScript (lang-core 1.2.0, ci-info, zod) and platform-independent. |
| Same file | No Node (Word export, rpr use Electron as Node) | Include a bundled version of the official Node (version **≥ 22.19**), which is required for pi 1.6.1. You can also use Electron as Node by placing a small script called `node` in the directory (which executes `ELECTRON_RUN_AS_NODE=1 exec <Electron> "$@"`) along with the npm package's `npm` file. |

- The backend will place this directory at the beginning of the PATH for subprocesses (the entry point for npm packages is `#!/usr/bin/env node`). The desktop shell does not need to modify the PATH.
- The first installation of pi + pi-acp takes approximately 170 MB (75 seconds on the native machine), and the Claude Code adapter is larger. The user's `~/.npm` directory is used for npm caching.
- On macOS, the backend uses a compressed package that does not have quarantine attributes, so it can be extracted and run.

### Recommended Frontend Changes

| File | Old Implementation | New Implementation |
|---|---|---|
| `frontend/web/src/features/reader/domain/ask-port.ts`'s `AgentRow` | No `install_status` | Add an optional `install_status: {state, managed, installable, method?, installed_version?, error?, reason?}`. `state` can be `missing`, `installing`, `installed`, or `failed`. |
| Same file, agents that are not installed | Displays "Install" (command) or `install_url` | If `install_status.installable` is true, display a "Install" button: `POST /api/v1/ai/agents/{id}/install` (no request body, returns 202/200, with `data` representing the new state of the agent). After this, poll `GET /ai/agents` every 2 seconds until `state` is no longer `installing`. If `installable` is false, display "Install" or `install_url` as before, and the `reason` can be displayed as a tooltip. |
| `frontend/packages/api` (client generation) | Only `listAiAgents` | The new interface has not been added to the contract, so the frontend needs to add its own name (e.g., `installAiAgent`) and then run `npm --prefix frontend/packages/api run generate:client`. |
| `frontend/web/src/platform/mock/ask-agent.ts` (optional) | No installation status | For demonstration purposes, you can add a `installable: true` property to an agent. |

- The installation interface has the same gatekeeping as installing a native agent: the page can only be accessed from the local network or through a proxy (returns 403 for other connections). Returns 404 for unknown agents, 400 for built-in agents, and 409 for backend agents that cannot be installed (`error.details.reason = "agent_not_installable"`, with the `message` indicating the reason).
- The status is only stored in the backend's memory: if the backend restarts, the installation process will be interrupted (and the partially installed components will be removed).

| File | Old Implementation | New Implementation |
|---|---|---|
| `frontend/web/src/features/reader/domain/ask-port.ts`: `toReaderAgents` | `const builtin = id === BUILTIN_AGENT_ID` | `const builtin = row.kind === "builtin"` (Both built-in agents use the "translation model from settings", require the model to be configured in settings; `acceptsImages` is also `true` for both) |
| Same as above: `openSession` | Only includes `builtinModelQuery()`, `credential_ref` (via `ensureAskCredential`), and `job_id` when `agentId === BUILTIN_AGENT_ID` | Determines if `kind === "builtin"` based on the row in the list (If the row isn't available in `openSession`, assume `agentId === "retainpdf" || agentId === "retainpdf-pi"`). Includes all three elements in all cases. |
| Same as above: `description` | Built-in agents have the description "Uses the translation model from settings" | `retainpdf-pi` can use the `description` provided by the backend ("Uses the translation model, the agent's core is the local pi installation...") or the description "Uses the translation model (pi)". |
| `frontend/web/tests/reader/reader-ask-port.test.mjs` (Optional) | Only `retainpdf` is a built-in agent | Add a `retainpdf-pi` entry and test that it also includes model configuration. |

Differences when connected compared to `retainpdf` (Behavior of `pi-acp 0.0.35`, draw the ACP diagram for the question window):

- The `title` of the tool card is the tool name (`read_pages`, `search_book`, `view_page`), and the `kind` is `other`. `rawInput` contains parameters provided by the model and can be concatenated manually as in the Python version (e.g., "Read pages 5 and 6").
- No `_meta.retainpdf.usage`: `usage_update` only contains `used` and `size`, the result of `session/prompt` only contains `stopReason`, and the usage row can only display the amount of context used.
- Includes `session_info_update` (session title, `pi-acp` takes the beginning of the question) and `available_commands_update` (`pi-acp` slash commands: `compact`, `export`, etc.), which are not displayed.
- `initialize` returns `loadSession: true` (the `pi` session exists in the backend `<data directory>/ask-pi/sessions`), and `session/load` can be used to "resume the conversation" later.
- If the model wants to use other tools (like bash), a card with `kind: "execute"` and a failure message ("Tool bash not found") will be displayed. This is a locked state, not an error.

---

## Reading Page Question: Local Agent Source Changed to ACP Official Registry (feat/acp-registry)

2026-11-26. Only additions, no removals. See the "[Reading Page Question](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md)" section "Which agents are available" and the [ACP Official Registry](../../ops/planning/reader-ask/20261126-ACP-Official-Registry.md) document. **The frontend does not need to be changed to use this.** `GET /api/v1/ai/agents` remains the same shape, the three IDs (`claude-code`, `codex`, `gemini`) are unchanged, but the number of local agents changes from 3 to 42 (pi, OpenCode, Qwen Code, Kimi Code, goose, Copilot, Cursor, etc.), with those installed listed first.

Frontend changes (recommended):

| File | Old Implementation | New Implementation |
|---|---|---|
| `frontend/web/src/features/reader/domain/ask-port.ts`: `AgentRow` | `{id, name, kind, available, reason, launch, install}` | Also includes optional fields: `registry_id`, `description` (one English sentence), `version`, `homepage`, `license`, `distribution` (`binary` / `npx` / `uvx`), `install_url`, `featured` |
| Same as above: Listing agents | List all agents | Since 42 agents is too long: Only expand the agents with `available` and `featured` (recommended top 10), and fold the rest into "More". |
| Same as above: Prompt for uninstalled agents | Display `install` (install command) | Only agents that are distributed as packages (goose, Cursor, OpenCode, etc.) do not have an `install` command. Provide an `install_url` (download link). The `reason` also includes "Download, unzip, and put X in PATH." `homepage` can be made a "description" link. |
| `frontend/web/src/platform/mock/ask-agent.ts` (Optional) | Three agents | In demo mode, add a `pi` agent, use `registry_id` and `featured` to test folding. |

- The handshake address remains the same, and the registry ID is also recognized (`/ai/agents/claude-acp/acp` is the same as `claude-code`). The frontend can continue to use the `id` from the list.
- Tested: Gemini CLI personal version returns `-32000` for `session/new` (Google has stopped the personal version of Code Assist, so you need to change the API key or migrate from Antigravity). Grok returns `Authentication required` (requires ACP authentication). These errors are handled in the same way, and the question window displays the `message` from the JSON-RPC error.
- `pi` (`pi-acp`) does not use the `retainpdf` MCP service from the bridge, so it cannot read books and only answers based on the text from the source.
- The statement "Local Claude Code / Codex / Gemini" in `docs/core/frontend/reader-ask.md` should be updated when the frontend is changed.

---

## Reading Page Question: Local Agent Reads the Document (feat/ask-agent-tools)

2026-11-25. Only additions, no removals. See the "[Reading Page Question](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md)" section "Local agent reads the document" and the [Local agent reads the document](../../ops/planning/reader-ask/20261125-Read-with-Built-in-Agent.md) document. The frontend does not need to be changed, and the local agent will only answer based on the text from the source, as before.

Frontend changes (`frontend/web/src/features/reader/domain/ask-port.ts` and the agent section):

| | Old Implementation | New Implementation |
|---|---|---|
| Connecting the local agent | `WS /api/v1/ai/agents/retainpdf/acp?api_key=…&model=…&base_url=…&api_protocol=…&thinking=…&credential_ref=…` | Add `&job_id=<reading page task number>` (use the same `merged-…` for the reading page, URL encode it). The local agent does not need to send this. |

- New handshake errors (HTTP, before upgrade): `400` for incorrect `job_id` characters, `404` if the task does not exist, `403` if it is not the user's task.
- After connecting, ACP tool cards are added: The code provides nearby materials to the model, and the model generally does not use tools when asking about the text itself. When asking about something in a different part of the book ("How is this word used in the book?", "What does page 30 say?", "What does the book say overall?"), the agent will read pages and search the book. Each tool call is a single `tool_call` (`title` such as "Read pages 5 and 6", "Search for 'Hamiltonian' in the book", `kind` is `read` / `search` / `fetch`, `status: in_progress`) and a single `tool_call_update` (`completed` / `failed`, `content` is a sentence summary). Draw it according to the ACP diagram and do not require permission (do not send `session/request_permission`).
- `usage_update` adds `rounds`, `tool_calls`, and `context` (`_meta.retainpdf.usage` automatically takes the pages and sections used) to the `_meta.retainpdf.usage`. The tokens are the sum of each round, and the question history is stored as is.
- Optional (future): Provide `_meta: {retainpdf: {anchor: {page, item_id, selection, source_text, translated_text}}}` in the parameters of `session/prompt` (the anchor format for the question history). If not provided, the agent will determine the source from the `anchorPreamble` (`frontend/packages/reader/src/ask/ask-context.ts`, before 2026-11-26, it was in `acp-adapter.ts`'s `anchorPromptBlocks`), so **tell the backend before changing the way the source is written**, or change it to provide the `_meta`.

---

## Reading Page Question: Question Records Stored on the Backend (feat/ask-records)

2026-11-25. New endpoint, only additions, no removals. See the "[Reading Page Question](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md)" section "Question records" and the `ask-threads.v1` contract (`@retainpdf/contracts/ask-threads`, src and dist have been generated). The "?" on the page can now be read from the backend, and is no longer only in memory:

| Method | Endpoint | Request Body | `data` Return Value |
|---|---|---|---|
| `GET` | `/api/v1/documents/{document_id}/ask-threads` | — | `AskThreadListView`: `{threads: AskThreadRecord[]}`, most recently modified first, without the question text |
| `POST` | `/api/v1/documents/{document_id}/ask-threads` | `CreateAskThreadInput`: `{agent_id, session_id?, anchor, messages?}` | `AskThreadView` |
| `GET` | `/api/v1/documents/{document_id}/ask-threads/{thread_id}` | — | `AskThreadView` |
| `PATCH` | `/api/v1/documents/{document_id}/ask-threads/{thread_id}` | `PatchAskThreadInput`: `{agent_id?, session_id?, messages?}` | `AskThreadView` |
| `DELETE` | `/api/v1/documents/{document_id}/ask-threads/{thread_id}` | — | `{thread_id, deleted: true}` |

- `AskThreadRecord`: `thread_id` (`ask-` prefix), `document_id`, `agent_id`, `session_id` (can be null), `title` (backend takes the first sentence of the question, maximum 80 characters), `anchor`, `message_count`, `created_at`, `updated_at`. `AskThreadView` also includes `messages: [{role, text, thought, usage}]` (`role` is `user` / `assistant`, `thought` and `usage` are null if not present; `usage` is stored as is, directly into `_meta.retainpdf.usage`).
- `anchor` is the `ReaderAskAnchor` with underscores: `{pane, page, item_id, selection, source_text, translated_text, section, point}` (`point` is `{x, y}` or null). In the request, only `pane` and `page` are required, and all keys are present in the return.
- Recommended approach (`packages/reader`'s `ReaderAskMarks`, web's `ask-port.ts`, frontend-defined): When opening a book, fetch the list and draw the "?"; after the first answer, `POST` (including `messages`); after each subsequent answer, `PATCH` the entire conversation once (replace `messages` with the entire new version, re-sending the same version is okay); click "?" to fetch it once to open; delete "?" by `DELETE`.
- When reopening, the agent has a new session: bring the recorded question and answer into the first question, get a new `sessionId`, and then `PATCH` the `session_id`. The `session/load` for the built-in agent will be implemented later.
- Errors: `404` if the book is not found or the question is not for this book; `409 ask_thread_limit` if there are 500 question records; `400` for incorrect fields or exceeding the limit (one question text is 50000 characters, one ask session is 200 messages / 1 MB).
- The contract **does not include `client_name`** (the frontend generation client has a drift check): When implementing the frontend, add `client_name` to the 5 endpoints in both contracts (`contracts/` and `backend/contracts/`), run `npm run generate` (contracts) and `npm run generate:client` in the same commit.

---

## Reading Page Question: Agent List and ACP Bridge (feat/acp-bridge)

2026-11-25. New endpoint, see [Reading Page Question](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md) and the `ai-agents.v1` contract (`@retainpdf/contracts/ai-agents`):

- `GET /api/v1/ai/agents`: Includes built-in agents and local agents, `available`, `reason`, `launch`, and `local_agents.enabled`. The contract **does not initially include `client_name`**: The frontend generation client has a drift check. When the frontend is implemented, add the name to the contract (e.g., `listAiAgents`) in both contracts (`contracts/` and `backend/contracts/`), run `npm run generate` (contracts) and `npm run generate:client` in the same commit.
- WebSocket `GET /api/v1/ai/agents/{agent_id}/acp?api_key=…`: Pass through the ACP request as is; for built-in agents, also include `model`, `base_url`, `api_protocol`, `thinking`, and `credential_ref`. HTTP errors (400 / 403 / 404) occur before the handshake; after connecting, agent exit code 1011.
- The built-in agent itself (Python `retainpdf_ask_agent`) is the second step, and connecting to `retainpdf` will immediately result in 1011.
- Local network sharing is blocked at `/api/v1/ai` (already added in `frontend/desktop/src/main/lan-share.js`).

---

## Reading Page Question: Table of Contents Agent (feat/toc-agent)

2026-11-25. Only additions, no removals. See the "[Translation Parameters](../../api/04-Translation/01-Translation%20Parameters.md)" section "Table of Contents Translation (`toc`"):

- The `TranslationInput` in the `create-job.v1` and `library-documents.v1` contracts, and the `PublicTranslationInput` in the `job-status.v1` contract, have an optional field `toc` (`agent` by default / `translate`). The `src` and `dist` of `@retainpdf/contracts` have been regenerated, and `CREATE_JOB_SECTION_FIELDS.translation` has been updated to include `toc`.
- If not submitted, it is treated as `agent`: The table of contents agent runs in parallel with regular translations, and the title of the table entry uses the same translated name as the corresponding document text. It is not displayed in the interface; a toggle switch will be added later to allow users to disable it. Submit `translate` if you want to use the translation.
- The request parameter returns `translation.toc` (for old jobs, returns `agent`).

---

## Prevent Duplicate Submissions: Redundant Check and `Idempotency-Key` Request Header (feat/job-idempotency)

2026-11-24. Only additions, no removals. See the "[Prevent Duplicate Submissions](../../api/00-Conventions/06-Idempotency.md)" and [Decision Record](../../ops/planning/api-reorg/20261124-prevent-duplicate-submissions.md):

- **Redundant checks for resuming and retrying new tasks (effective even without frontend changes):** `POST /jobs/{id}/actions/resume` (old name `rerun`), `retry-stage` (when creating a new task), and `resolve-ocr-ambiguity`. If a new task has already been resumed or retried, return `409` with `error.details.reason = "derived_job_active"` and `error.details.active_job_id` for the ID of that task. The `ActionBlockReason` in the contract `job-actions.v1` has been updated, and the `dist` of `@retainpdf/contracts` has been regenerated; the frontend generation client does not need to be changed. The `reason` branch in the frontend already handles unknown values as "status not allowed, see message", so it will not break if not changed (it will display the English message).
- **New request header `Idempotency-Key`** (behavior remains unchanged if not included): `POST /jobs`, `POST /documents/{id}/translate`, `/ocr`, `POST /jobs/{id}/actions/resume` (and `rerun`), `retry-stage`, and `resolve-ocr-ambiguity` accept this. If the same key is used for the same request for the second time, the original 2xx response is returned without executing the request, and the response header `Idempotent-Replayed: true` is included. If the request is still being processed, return `409 idempotency_key_in_flight`; if the same key is used with a different request body, return `409 idempotency_key_reused`; if the key is invalid, return `400`. The key is kept for 24 hours. CORS: The handshake headers are returned as is in single-machine mode, and all headers are exposed in local network forwarding (in `frontend/desktop/src/main/lan-share.js`); this header is forwarded as is.

Okay, here's the English translation of the provided Chinese text:

**Frontend Tasks:**

1.  In `frontend/packages/api/src/request.ts`, add `headers?: Record<string, string>` to the `RequestOptions` object, and include it when making requests with the `request()` function.
    (Old method: Only `signal`, `fetchImpl`, and `onError` were present. New method: Includes an additional `headers` property. The generated client functions do not need to be changed; they simply pass the entire `options` object.)

2.  Each time a user clicks "Translate / Continue / Retry," generate a unique UUID (`crypto.randomUUID()`) and include it in the `Idempotency-Key` header. **For the same click event, the network retry (including automatic retries after a timeout) should reuse the same `Idempotency-Key`.  For the next click, a new key should be used.**  The following code needs to be modified:
    *   `frontend/packages/api/src/jobs-submit.ts`: `createJob` (`POST /jobs`)
    *   `frontend/packages/api/src/documents.ts`: `translateDocument`, `ocrDocument`
    *   `frontend/packages/api/src/jobs-actions.ts`: `resumeJob`, `retryJobStage`, `resolveOcrAmbiguity`
    (Old method: `actions.resumeJob(apiPrefix, { job_id, body }, { onError: submitFailure() })`. New method: The calling code passes in a key: `{ onError: submitFailure(), headers: { "Idempotency-Key": key } }`. The key is generated at the button click (e.g., in `libraryController.resumeJob`), and the retry logic reuses the same key.)

3.  Display new 409 error reasons based on `error.details.reason` (do not parse the `message`):
    *   `derived_job_active`: "This task is already in the process of being continued/retried (task {active_job_id}). Please wait for it to finish or cancel it."  Provide a link to navigate to that task (in the book details view, this will navigate to the task and refresh the task list). The button should not be grayed out, and the `disabled_code` in `GET /actions` should not include this value.
    *   `idempotency_key_in_flight`: If a retry of the same click event encounters a situation where the first request hasn't been processed yet, simply resend it after a second or two using the **same key** without prompting the user.
    *   `idempotency_key_reused`: This is a bug in the frontend (the same key was used for different requests). Log the error and generate a new key. Display a generic "Submission failed. Please retry" message to the user.
    *   The response header `Idempotent-Replayed: true` only indicates that this is a replay of a previous request, and the result is the same as the first time; it should only be considered successful if the operation is processed correctly.

4.  Frontend testing: Add tests for `ActionBlockReason`. If the book details page has a table that displays text based on the `reason`, add the above three reasons.

**Frontend Implementation (Implemented in `feat/idempotent-submit` on 2026-11-25), with two differences from the suggestions:**

*   The key is not passed in from the button, but is generated by the `@retainpdf/api`'s 6 submission functions (`createJob`, `translateDocument`, `ocrDocument`, `resumeJob`, `retryJobStage`, `resolveOcrAmbiguity`) each time they are called (`src/idempotency.ts`'s `newIdempotencyKey()`). The frontend does not automatically retry, so each click corresponds to a single API call. The `RequestOptions` object includes `idempotencyKey?: string` instead of a generic `headers` object.
*   For `derived_job_active`, instead of prompting the user to "wait for it to finish," directly navigate to the task: The `platform/api/domains/jobs-actions.ts` endpoint replaces the 409 error with a response that points to the `active_job_id` (`already_active: true`). The book details page, task center, and task details page all navigate to the successful submission path and display the progress. The task details page displays the message: "There is already a task running from a resume action from here (ID), and you are being redirected." OCR ambiguity resolution in `ocr-ambiguity-recovery.ts` also follows the same task. The `HttpError` object includes `activeJobId`. If `active_job_id` is not present, a generic error message is returned (`describeActionError`).
*   For `idempotency_key_in_flight` / `idempotency_key_reused`, a new key is generated each time, and if it doesn't collide, it's considered a new request. Only a generic fallback message is displayed for `in_flight`.
*   Testing: `frontend/web/tests/platform/idempotent-submit.test.mjs`

---

## Unifying 400 Errors for Incorrect Request Body (fix/api-error-format)

(Implemented on 2026-11-24, **Frontend does not need to be changed** - see [Request Body Error Handling](ops/planning/api-reorg/20261124-请求体错误统一回400.md)):

*   **Incorrect request body type, missing required fields, or unrecognized enum values:** `422 UNPROCESSABLE_ENTITY` (top-level `42200`) → `400 BAD_REQUEST` (top-level `40000`). The `error.details.reason` remains unchanged, but the `message` is not.  This applies to all endpoints that use `ApiJson` to receive the request body (credentials, glossaries, editing individual translations, job actions, library, settings, etc.). Existing endpoints that already return 400 will now also include the `reason`: For example, invalid JSON (`invalid_json`) or unrecognized fields (`unknown_field`). See [Authentication and Errors - Incorrect Request Body (400)](api/00-约定/02-认证与错误.md#请求体写错400).
*   The frontend code (`frontend/`) has been reviewed, and no instances were found that specifically check for `422`, `42200`, or `UNPROCESSABLE_ENTITY`. For editing individual translations, if the **content** has not been validated, it still returns `422 TRANSLATION_REVISION_REJECTED` ( `frontend/packages/api/src/translation-debug.ts` uses `details.reason` to provide a human-readable explanation, and this functionality remains). The 422 errors in the tests (`tests/shared/translation-debug-client.test.mjs`, `tests/book-detail/edit-translation.test.mjs`, `tests/reader/reader-block-edit.test.mjs`, `tests/shared/document-ocr-client.test.mjs`) are either this error or mocked responses and are not affected.
*   **The top-level `code` behavior remains unchanged.** Most are numeric, while credentials, book metadata suggestions, previewing, editing individual translations, reusing OCR to create tasks, and account management use strings (see [Response Format - Top-Level Code Types](api/00-约定/01-响应格式.md#顶层-code-的类型)).  The frontend should only check `error.code` and `error.details.reason`, not the top-level `code` or its type. New errors added by the backend should have a numeric top-level `code`.

---

## Adding `failure_code` to Failure Briefs (feat/failure-brief-code)

(Implemented on 2026-11-24, only additions, **Frontend does not need to be changed**):

*   **The failure brief in the job list (`JobFailureBriefView`, `GET /jobs`, `GET /documents/{id}/jobs`'s `failure`) now includes an optional `failure_code`**, which has the same value as `failure.failure_code` in the task details. If there is no failure code or only old data is available, the entire key is omitted, and the value defaults to `unknown`. The contracts (`job-status.v1`, `library-documents.v1`) have been updated, and `@retainpdf/contracts` has been re-generated. The generated client code in `frontend/packages/api` does not need to be changed (the `generate:client:check` command should pass).
*   **The `auth_failed` failure code for regions not supported is changed to `upstream_region_unsupported`** (new task; existing tasks remain unchanged). The `failure_category` remains `auth`, `retryable=false`, `resume_from=translation`, `summary` is "The service provider does not support this translation service in the current region", and `recovery_hint` suggests changing the network or the service provider. The frontend currently displays this based on `category` and will not break (it will still display the "credentials rejected" message).

**Frontend Tasks (This is why the above changes were made):**

1.  `frontend/web/src/features/book-detail/domain/job-failure-model.ts`: The `failureAdvice` should first check for `brief.failure_code`. If found, use that advice. If not found, fall back to the advice based on `category`. Add the following two suggestions:
    *   `upstream_model_unavailable`: Title: "Translation model unavailable." Explanation: "The model name is incorrect, this key has not been activated for the model, or the endpoint URL is incorrect. Retrying without changes will not work. Go to settings to correct the model and continue from the translation stage. This will not re-OCR." `retryLikelyHelps: false`, `settingsAction: "Go to settings to change the model"`.
    *   `upstream_region_unsupported`: Title: "The service provider does not support this region." Explanation: "The service provider does not provide service to the region where the current network is located. Changing the key will not work. Change the network or choose a different translation service provider in the settings to continue from the translation stage." `retryLikelyHelps: false`, `settingsAction: "Go to settings to change the service provider"`.
    Add `failure_code?: string` to the hand-written `JobFailureBrief` type (`@/platform/contracts/library-payloads.js`) or switch to the generated `JobFailureBriefView`.
2.  Add the following to `frontend/web/src/features/editorial-room/domain/narration.ts`:
    *   `model_unavailable: "Model unavailable (incorrect name or not activated). Continue after correcting."`
    *   `region_unsupported: "The service provider does not support this region. Continue after changing the network or service provider."` (This was previously written in `fix/llm-request-codes`).

---

## Server-Side Version Headers and Security Headers (feat/api-response-headers)

(Implemented on 2026-11-24, **Frontend does not need to be changed** - see [Authentication and Errors - Version and Security Headers](api/00-约定/02-认证与错误.md#版本和安全响应头)):

*   **Each response includes `X-RetainPDF-Version`**, with the same value as the application version (e.g., `2026.11.23`) and the frontend's `APP_VERSION`. This header is included for all endpoints, error responses, and preflight requests. The `GET /health` endpoint now includes `version` (the same value) and `build` (the commit hash, which is `null` if unavailable) in the `data` field. The frontend may want to display a warning if the frontend and backend versions are inconsistent, which can be determined by reading this header and `APP_VERSION` in any API response (cross-origin reading is possible in single-page applications). Do not display the warning if either version is `0.0.0+unknown` or contains a `+` (development build). The decision to implement this and where to implement it is up to the frontend team.
*   **Each response includes `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`.**
*   **File downloads include `Content-Security-Policy: sandbox` (except for PDFs):** Directly opening tasks, books, pages, and glossary CSV files in the browser opens a sandboxed page (no scripts are executed). The frontend has been reviewed, and no instances were found where these files are opened directly in the browser: The PDF reader in the reader uses `pdf.js` to fetch ranges (`packages/reader/src/pdf/pdf-range-transport.ts`), Markdown images use `<img />` or fetch as blobs (`packages/reader/src/shared/content/markdown-images.ts`), and the only iframe is the reader (`reader.html` in `web/src/features/reader/ui/SoftReaderHost.tsx`), which is the frontend's own page and not an external URL. The "Open PDF translation" link in the details page opens a new tab with the PDF, and the PDF does not have the sandbox attribute.
*   The nginx Docker configuration adds `Content-Security-Policy: frame-ancestors 'self'` (restricts who can embed the page but not scripts or styles), `nosniff`, and `Referrer-Policy: same-origin` (does not send the page URL when clicking to external sites) to the page. The reader iframe is same-origin and is not affected. Embedding the Docker version of the page from other domains is blocked.

---

## Filling in Missing Rules (fix/api-rule-gaps)

(Implemented on 2026-11-24, see [Filling in Missing Rules](ops/planning/api-reorg/20261124-规矩漏网补齐.md).  **Frontend does not need to be changed**):

*   **New 409 error reasons:** If a hidden version is selected in `PUT /documents/{id}/translation-version`, the error includes `version_hidden`. If a directory is requested in `files/internal/{name}`, the response includes `artifact_is_directory` (this is rarely encountered). When retrying from the translation stage and a task changes, the 409 error now includes `job_active` / `stale_resolution`. The `frontend/web/src/platform/api/domains/jobs-actions.ts` file's `ACTION_CONFLICT_MESSAGES` already recognizes these. To provide a Chinese message for a hidden version, if a version switch error occurs, display "This version is hidden. Restore it first" if `error.details.reason === "version_hidden"`.
*   **400 errors for unrecognized parameters in query strings:**  File downloads (`/jobs/{id}/files/…`, `/documents/{id}/files/…`), `DELETE /jobs/{id}`, and `progress/stream`. The frontend already includes the recognized parameters (`download`, `dpi`, `width`, `watermark`, `version`, `include_job_dir`, `force`, `after_seq`).  `include_job_dir` (downloading a Markdown file with `?include_job_dir=true` in the `output/ocr.zip` URL) includes this parameter in the manifest, and the frontend is using it correctly. The backend has not been using this parameter, so it is being registered as a recognized parameter, and the behavior will not change. No frontend changes are needed.
*   **Edge-to-edge streaming errors send `event: error` first:** The data is a JSON error envelope (`code`, `message`, `error.code`, `error.details.reason`), then the stream ends. The current `frontend/packages/api/src/live-translation.ts` only recognizes `translation_units_committed` and ignores other events. After the stream ends, `use-live-translation.ts` will automatically reconnect, which is fine. To display the reason (e.g., if the task is deleted, do not reconnect), when `frame.event === "error"`, parse `JSON.parse(frame.data)` and throw a `LiveTranslationApiError` with `error.code` and `http_status`. For a 404 error, do not reconnect.
*   **Editorial event list:** The `limit` parameter is now required (default is 500). If the limit is exceeded, a 400 error is returned (the frontend does not pass the `limit` parameter, so it is not affected). The `JobEventsListView` type in the contracts now requires `limit`. The `@retainpdf/contracts` has been re-generated, and the generated client code in `frontend/packages/api` does not need to be changed (the `generate:client:check` command should pass).
*   **Error messages:** The `message` for `POST /jobs`, book `/translate`, and `/ocr` when the request body has the wrong type is changed from the serde original to `invalid job payload: request body does not match the expected schema`. For unrecognized fields, the message remains the same. The status code remains 400.

---

## New Metrics Endpoint, JSON Logging, and Access Log Switch (feat/request-metrics)

(Implemented on 2026-11-24, **Frontend does not need to be changed**):

*   A new endpoint `GET /metrics` (requires authentication, `admin` for multi-user, `by(ops)`) has been added. This endpoint returns Prometheus text format metrics, intended for monitoring. The frontend does not call this endpoint. See [Metrics Endpoint](api/08-调试诊断/04-运维指标.md).
*   New environment variables: `RUST_LOG_FORMAT=json` (each log entry is a JSON object) and `RUST_API_ACCESS_LOG=1` (each request has an access log). Both are disabled by default. These environment variables are not set when starting the backend in a desktop shell.
*   The `route-usage.json` file now includes `route_stats` for the new endpoint, but the `routes` array has not changed.

---

## Completing the Second Batch of Settings and Freezing Used Interfaces (feat/contracts-settings)

(Implemented on 2026-11-24. See [Completing the Second Batch of Settings and Freezing Used Interfaces](ops/planning/api-client-codegen/20261124-设置类第2批补完和在用接口冻结.md). **No behavioral changes to the API**, only contract additions and backend tests.)

*   **Frontend Task (Required):** Regenerate the client code using `npm --prefix frontend/packages/api run generate:client`. If this is not done, the frontend test `tests/contracts/api-client-codegen.test.mjs` will fail ("src/generated and contract endpoints do not match"). This will add 4 new files and 19 new functions:
    *   `src/generated/credentials.ts`: `listCredentials`, `createCredential`, `getCredential`, `updateCredential`, `deleteCredential`
    *   `src/generated/provider-probes.ts`: `validateMineruToken`, `validatePaddleToken`, `validateDeepSeekToken`, `queryDeepSeekBalance`
    *   `src/generated/platform-settings.ts`: `listFonts`, `getSyncStatus`, `updateSyncSettings`, `runSyncNow`, `testSyncTarget`, `getBackupStatus`, `createBackup`, `deleteBackup`, `restoreBackup`
    *   `src/generated/auth-session.ts`: `getAuthSession`
*   New type sub-paths: `credentials`, `/provider-probes`, `/platform-settings`, `/auth-session`, `/uploads`.
*   **Frontend Task (Optional, can be implemented in batches):** Implement the new functionality.

| File | Old Implementation | New Implementation |
|---|---|---|
| `frontend/packages/api/src/credentials.ts` | Manually wrote `credentialRequest` to call `listCredentials`, `createCredential`, and `updateCredential`. Types were also manually defined. | Generated corresponding functions. Types `CredentialListView`, `CredentialMutationView`, `CreateCredentialInput`, and `UpdateCredentialInput` are taken from `@retainpdf/contracts/credentials`.  Use `deleteCredential` (query `expected_revision`, `force`) to delete credentials. |
| `frontend/packages/api/src/providers.ts` | Used `submitJson` for `validateMineruToken` and 4 other functions, returning `any`. | Generated corresponding functions, returning `ProviderProbeView` / `DeepSeekBalanceView`. Used `signal` for `fetchTranslationProviderModels` to handle 30-second timeouts. |
| `frontend/packages/api/src/fonts.ts` | Manually wrote `listFonts` with compatibility for `{fonts: [...]}`. | Generated `listFonts` function, always returning an array (`FontListView = FontInfo[]`). |
| `frontend/packages/api/src/sync.ts` | Manually wrote `fetchSyncStatus`, `updateSyncSettings`, `runSyncNow`, and `testSyncTarget`. | Generated `getSyncStatus` (renamed) and the other three functions. Types: `SyncStatusView`, etc. |
| `frontend/packages/api/src/backups.ts` | Manually wrote `fetchBackupStatus`, `createBackup`, `restoreBackup`, and `deleteBackup`. `BackupStatus` lacked `last_restore`. | Generated `getBackupStatus` (renamed) and the other three functions. `BackupStatusView` includes `last_restore`. |
| `frontend/packages/api/src/auth.ts` | Used `request` for `fetchAuthSession`. | Generated `getAuthSession`. Preserves the pattern of "first ask without credentials" using `resolveAuthSession`. Only the request step is changed. |

- Functions not generated: `GET /health` (not under `/api/v1`; `platform-settings.v1` contract provides `HealthView` with optional `version` and `build`), `POST /uploads` (multipart, returns `UploadView` from `@retainpdf/contracts/uploads`), two file downloads (`files/output/*name`, `documents/:id/files/:name`, binary, use the same address).
- New frontend APIs must first be defined in a contract.  The `rust_api` test `in_use_endpoints_without_contract_only_shrink` checks the endpoint registry for endpoints registered with `by(web)` and `by(desktop)` (the list is only allowed to be reduced, and is currently empty).  The backend writes the contract when adding new endpoints, and the frontend regenerates the code.

---

## Translation Model Unavailable, Region Not Supported, Content Review Failed (fix/llm-request-codes)

2026-11-23. Added the remaining "retry failed" categories to the translation request layer. Details are in [failure structure](../../api/08-debugging-and-diagnostics/01-failure-structure.md#translation-request-model-unavailable-region-not-supported-content-review-failed). No fields are added or changed.

- **New `failure_code`: `upstream_model_unavailable`**:  Model name misspelled, Key not activated for that model, or incorrect endpoint address (any 404). Stops the translation process immediately. `failure_category=auth`, `retryable=false`, `resume_from=translation`. `summary`: "Translation model unavailable (HTTP 404): Model name misspelled, this Key not activated for this model, or incorrect endpoint address".  The backend provides `recovery_hint`. The frontend can use the existing rules to display it (`auth` category will display "Go to settings to change the Key").
- **Region Not Supported**: Remains `auth_failed`, but `summary`: "This translation service is not supported in your region", and `suggestion`: "Change your network or service provider."
- **Content Review Failed**: No task failure is generated. The original text is preserved (dead letter), and the task continues normally, counting as "N blocks preserved, not translated."
- The `summary` of `upstream_bad_request` now includes the actual HTTP status code (409, 413, 422, etc.) and the service provider's original message. Previously, it was fixed as "Upstream service rejected the request (400)."
- The editorial event `run_stopped.reason` may now include the new values `model_unavailable` and `region_unsupported`.

Frontend tasks:
1. `frontend/web/src/features/editorial-room/domain/narration.ts`: `STOP_REASON_TEXT`. Old values: `quota_exhausted`, `auth_failed`, `rate_limited`. New values: `model_unavailable: "Translation model unavailable (misspelled name or not activated). Can continue after fixing"`, `region_unsupported: "This service provider does not support the current region. Can continue after changing network or service provider."`. If not added, these values will be displayed in English.
2. `frontend/web/src/features/book-detail/domain/job-failure-model.ts`: `failureAdvice` only checks `BY_CATEGORY` by `category`. `upstream_model_unavailable` is categorized as `auth`. The title is "Credentials rejected", the button is "Go to settings to change Key", and the `summary` specifies that it is a model unavailable error. In the failure brief (`JobFailureBriefView`), there is no `failure_code`. To add a separate title for this type ("Translation model unavailable", "Go to settings to change model"), you need to add a field in the brief on the backend (tell the backend if desired - only add, don't change).

---

## Translation Failures Using the Rust Model Executor Also Include `upstream` (fix/executor-failure-upstream)

2026-11-23. User completes the gap left by feat/failure-upstream: When a task is bound to `translation.execution_connection` and the translation request goes through the Rust model executor, the `failure.upstream` for translation failures now exists, just like direct calls. It includes `{provider, http_status, code}` (`provider` is determined by the endpoint address, and is `custom` if not recognized). The fields and their location have not changed. **Frontend does not need to be changed**. Display it according to the existing directory search rules. If the executor does not receive a response from the upstream (connection failure, local timeout), there is no `upstream`.

---

## Detection API: Separate HTTP Status Codes and Vendor Business Codes, Distinguish 429 Between Rate Limiting and Insufficient Funds (fix/probe-status-codes)

2026-11-23. User: The detection API (`/providers/deepseek/validate-token`, `/providers/{mineru,paddle}/validate-token`, `/providers/deepseek/balance`, `/providers/translation/models`, `/providers/translation/ask`) previously included HTTP status codes in `provider_code`, and 429 was always treated as rate limiting, displaying "Available (currently rate limited)" for Key validation due to insufficient funds. Details are in [Provider validation API section 3.1](../../api/08-debugging-and-diagnostics/05-service-provider-validation.md).

Changes:
- **Added `http_status` (number or `null`):** The HTTP status code returned by the service provider, available for all six APIs. The `TranslationModelListView` and `TranslationModelAskView` in the contract `translation-providers.v1` now have this required field.
- **Changed the meaning of `provider_code`:** Now only contains the service provider's business code (e.g., DeepSea `"1113"`, OpenAI `"insufficient_quota"`, Baidian `"Arrearage"`, OpenCode `"Policy budget exceeded"`). If `null`, it means no business code is available. Previously, it was `"429"` or `"200"` representing HTTP status codes. The frontend (`frontend/`) and CLI do not read the `provider_code` for these APIs, so a new field was not created. This is an exception to the "only add, don't change" rule, and was agreed upon by the user on 2026-11-23. New fields should be created when the meaning of a field changes in the future.
- **Added `status` values:** For Key validation, add `quota_exceeded` (`ok: false`). For asking a model, add `insufficient_balance` and `quota_exceeded` (the enum `TranslationModelAskStatus` includes these two values). Insufficient funds business codes (e.g., DeepSea 1113 (429), OpenAI credit_balance_exhausted, Baidian Arrearage (400)) are now represented by the existing `insufficient_balance`; DeepSea 1311 (package does not include this model) and 1315 (incorrect Key type) are represented by `unauthorized`.  True rate limiting remains `rate_limited` + `ok: true`. The `status` for fetching the model list was not updated, but the `summary` was changed to a more specific reason.

Frontend tasks:
1. `frontend/web/src/features/ingest/domain/actions/submit/translation-probe.ts`, line 37:
   Old: `const CONFIG_FAILURES = ["unauthorized", "model_unavailable", "insufficient_balance", "invalid_input"]`.
   New: Add `"quota_exceeded"` - if not added, submitting a Key with insufficient quota will not display a prompt (the settings page will still display a red warning because `ok` is `false`).
2. The contract's `dist/` has already been regenerated; the `frontend/packages/api`'s `generate:client` only looks at the API manifest, and no APIs were added this time, so it does not need to be regenerated.
3. To display the status code in the debug panel, read `http_status`, and display `provider_code` as the vendor code (you can use it to look up the error code directory `GET /api/v1/providers/error-codes?provider=…&code=…`, see the next section).

---

## Local Environment Failure Codes, and Paddle's Daily Quota No Longer Said to Be Authentication Failure (fix/failure-fallback-classes)

2026-11-23. User passes the error code gap to the backend: Added categories for the "unidentified root cause" fallback cases. No fields are added or changed. Details are in [failure structure](../../api/08-debugging-and-diagnostics/01-failure-structure.md#local-environment-failure-codes-and-ocr-quota-exhausted).

New `failure_code` (all have `failure_category=environment`, `retryable=false`, `resume_from=null`):
`out_of_memory` (out of memory, #80), `runtime_environment_broken` (missing module / dependency / installation file, #7 #135 #143 #162), `path_too_long` (Windows path too long, #79 #81), `local_permission_denied` (local permissions, file locked, security software interference, #38).

Changes in wording:
- When PaddleOCR's daily page quota is exhausted (HTTP 403 + 12001), it is now changed from `auth_failed` (Python path) / `unknown` (Rust path) to `upstream_quota_exhausted`, and `summary`: "PaddleOCR has reached the daily page limit (12001)". The same applies to MinerU's daily quota (-60018/-60019).
- OCR worker import failure is no longer recognized as `render_failed`. Rendering failure requires evidence of the rendering stage.
- For `auth_failed`, the `suggestion` is provided by the service provider, and no longer tells PaddleOCR users to "check MinerU Token".
- When detecting a Paddle Token ( `POST /api/v1/providers/paddle/validate-token`) and encountering 12001, the `status` changes from `unauthorized` to `provider_error` (no longer says the Token is invalid).

Frontend tasks: No changes are required. The failure card still displays the `summary` and `recovery_hint`. If there are places that select an icon or color based on `failure_category`, a new value `environment` (local environment issue) is added. If not handled, it can be displayed using the default style.

## Service Provider Error Code Directory for Frontend Prompts (feat/provider-error-codes)

2026-11-23. User requests: "Collect all error codes from the documentation of these models and create a document, integrate it into the API, and make it easier for the frontend to provide prompts."  A new API `GET /api/v1/providers/error-codes` (signed, the frontend will connect with feat/error-diagnostics after 2026-11-23 and register it as `by(web)`), and a contract `provider-error-codes.v1` (`listProviderErrorCodes`, `ProviderErrorCodesQuery`, `ProviderErrorCatalogueView`). Details are in [Service Provider Error Code API](../../api/08-debugging-and-diagnostics/03-service-provider-error-codes.md). No fields are added or changed.

What is returned:
- `vendors[]`: 9 vendors (`paddle`, `mineru`, `glm_ocr`, `openai`, `anthropic`, `deepseek`, `zhipu`, `qwen`, `opencode`), each with `entries[]`:
  `code` (`null` if no code), `aliases`, `http_status`, `category`, `retryable`, `meaning_zh`, **`user_hint_zh` (prompt for the user)**, `source_url`, and `retainpdf_handling` (how we handle it; if `status` is `gap`, our classification and the official description do not match).
- `categories[]`: 16 categories, each with a general prompt `user_hint_zh` and corresponding `failure_codes`.
- `failure_codes[]`: All `failure_code` values, with `summary_zh`, `resume_from`, and `recovery_hint`.
- Filtering: `?kind=ocr|llm`, `?provider=`, `?code=` (exact match for code / aliases / id), `?http_status=`.  For unknown vendors, returns 200 + an empty `vendors` array.

How to map to a prompt: `upstream.provider` matches the vendor's `id` → first match `upstream.code` to `entries[].code` (then check `aliases`) → if not matched, match `upstream.http_status` to `entries[].http_status`. If the `provider` is `custom` / `null`, or if there is no `upstream`, the general prompt based on `failure_code` is displayed.
Three examples:

| Failure | `failure.provider` | `failure.upstream` |
|---|---|---|
| Translation 429 (OpenAI quota exhausted) | `translation` | `{"provider":"openai","http_status":429,"code":"insufficient_quota"}` |
| GLM-OCR out of balance | `glm_ocr` | `{"provider":"glm_ocr","http_status":429,"code":"1113"}` |
| Paddle daily quota exhausted (Rust path) | `paddle` | `{"provider":"paddle","http_status":403,"code":"12001"}` |

Frontend tasks:
1. `frontend/web/src/features/ingest/domain/actions/submit/translation-probe.ts`, line 37:
   Old: `const CONFIG_FAILURES = ["unauthorized", "model_unavailable", "insufficient_balance", "invalid_input"]`.
   New: Add `"quota_exceeded"` - if not added, submitting a Key with insufficient quota will not display a prompt (the settings page will still display a red warning because `ok` is `false`).
2. The contract's `dist/` has already been regenerated; the `frontend/packages/api`'s `generate:client` only looks at the API manifest, and no APIs were added this time, so it does not need to be regenerated.
3. To display the status code in the debug panel, read `http_status`, and display `provider_code` as the vendor code (you can use it to look up the error code directory `GET /api/v1/providers/error-codes?provider=…&code=…`, see the next section).

The backend has not yet implemented this (step 4, not implemented yet): Add `upstream: {provider, http_status, code}` to the failure information so that the translation stage can also accurately match the error code. Currently, the errors in the translation section only have the status code text (e.g., "HTTP 401"), and the vendor must be inferred from the endpoint address. Changes to the Python structured failures and the `JobFailureInfo` structure (19 places), as well as changes to the `job-status.v1` and `job-reports.v1` contracts are required, which is a significant amount of work. This will be done in a separate branch. Before that, the frontend can use the method in step 2 above to make up for the missing functionality.

## OCR Failure: `failure.provider` Field Clarification

Previously, the `failure.provider` field for OCR failures was a generic term `ocr` (reported by the Python OCR worker). Now, it represents the provider ID (`paddle`, `mineru`, `glm_ocr`, or `local`).  You no longer need to read `request_payload.ocr.provider`. The `provider` field, which was previously displayed as "ocr" in `job-failure-model.ts` and `diagnostics.ts`, will now be displayed as specific provider names like "glm_ocr".  The frontend team will determine whether to display the provider name in Chinese.

**Frontend Tasks:**

1.  **Updated DTOs:** The contract DTOs have been regenerated (`contracts/dist`).  The `JobFailureInfo`, `JobFailureBriefView`, and `JobDiagnosticsView` objects now include an optional `upstream` field. Run `generate:client` as usual to see if any changes are needed in the code that uses the generated request functions (`frontend/packages/api`).

2.  **Failure Card (`frontend/web/src/features/book-detail/domain/job-failure-model.ts`, `job-detail/domain/dialog/failure-recovery.ts`):** When `upstream` is present, use the rules mentioned above to determine the directory to search. Display the `user_hint_zh` field for the corresponding entry.  In `failure-recovery.ts`, instead of reading `ocr_provider_diagnostics.last_error` to get the `provider_code`, read `failure.upstream.code` (the old method will still work).

See the "Upstream Information" section in [Failure Structure](../../api/08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md) for more details.  The `upstream` field was not present before the translation executor model failure event.  It was added on 2026-11-23 (see the section above).

---

---

## "Waiting" Status for Provider Rate Limiting Progress

On 2026-11-23, when a user is being rate-limited, the progress indicator will display "Waiting for provider rate limit." This prevents the progress bar from appearing stuck. Only this new event is added; existing fields and events remain unchanged.

**Backend Changes:**

*   **Task Details (`GET /api/v1/jobs/{job_id}` and Task List (`include_live_stage`)):**  The `stage_snapshot` now includes an optional field called `upstream_wait`:
    *   This field appears when a translation or OCR request encounters a provider 429 (rate limit) / 529 (overload) / 503 (temporarily unavailable) error and is waiting.
    *   It will **not** appear if the request has completed (i.e., the `upstream_wait` field is `null`).
    *   The structure is `{provider, http_status, reason, code, retry_after_s, wait_source, attempt, max_attempts, started_at, until}`.
    *   The contract is `job-status.v1`, and the type is `UpstreamWaitView` (`@retainpdf/contracts/job-status` is regenerated).
    *   `provider` is the provider ID: `openai`, `anthropic`, `deepseek`, `zhipu`, `qwen`, `opencode`, or `custom`. For OCR, the values are `paddle`, `mineru`, and `glm_ocr`.
*   **Event Stream (`GET /api/v1/jobs/{job_id}/progress/events`):** A new progress event is added:
    *   `payload.observation.upstream_wait_transition` is either `started` (when the waiting begins, `payload.observation.upstream_wait` contains waiting information) or `ended` (when the waiting is over, `upstream_wait: null`).
    *   The progress numbers and `stage_detail` remain the same.
*   Even if dozens of requests are rate-limited simultaneously within the same stage, only one pair of events is generated. The fields related to `upstream_wait` remain present during the waiting period.

**Frontend Tasks (Recommended):**

1.  **Progress Bar and Book Shelf:** When `stage_snapshot.upstream_wait` is present, display "Waiting for provider rate limit" next to the progress bar. You can also include the provider name and a countdown timer (e.g., "DeepSeek rate limit, retrying in approximately 30 seconds"). The countdown value should be read from the `until` field. If the `until` field has passed, simply display "Waiting" instead of indicating a hang or failure.  For `reason=overloaded`, display "Provider busy". For `unavailable`, display "Provider temporarily unavailable." The display should revert to the original state when the field disappears.
2.  **Type Definitions:** Run `npm --prefix contracts run generate` in the backend branch (`contracts/dist` has been committed).  The frontend can use `JobStageSnapshotView.upstream_wait` without needing to manually create the event.
3.  **No Changes Required:** The progress bar and `stage_detail` should remain unchanged.

See [Query Task Details](../../api/01-Jobs/02-Get%20Job%20Details.md#服务商限流等待stage_snapshotupstream_wait) and [Event Overview](../../api/02-Progress%20Events/01-Event%20Overview.md#服务商限流等待事件2026-11-23) for more information.

---

---

## Model List Retrieval from Translation Interface with Image Input

On 2026-11-22, users requested "Add an API to allow sending images." The new API is `POST /api/v1/providers/translation/ask` (admin) and is defined in the contract `translation-providers.v1` (`askTranslationProviderModel`, `TranslationModelAskRequest`, `TranslationModelAskView`). See [Provider Validation API, Section 9](../../api/08-Debugging%20and%20Diagnostics/05-Provider%20Validation.md) for details. Only this API is added; no other changes are made.

**Frontend Tasks:**

1.  `npm --prefix frontend/packages/api run generate:client`:  The contract has been updated, so the `src/generated/translation-providers.ts` file needs to be regenerated (running `generate:client:check` will fail if it's not regenerated).
2.  The decision of whether to use this API in the UI (e.g., a "Test with Image" option in settings or a debug panel) is up to the frontend team. The image in the request body should be base64 encoded (without the `data:` prefix) and should not exceed 4 MB per image (maximum of 4 images).

---

---

## On-Demand Font and Typst Downloads

On 2026-11-22, it was decided that the installation package will no longer include the Source Han Serif font (approximately 33 MB compressed) and Typst (approximately 16 MB). Instead, they will be downloaded in the background on the first launch, cached in the data directory, and not redownloaded on upgrades.  The DroidSansFallback font will be used as a fallback if there is no internet connection.  The backend changes for this have already been implemented, but **the behavior will remain the same until the switch is enabled** (the package will still contain the fonts, and the status will be `bundled` until then).

**Backend Changes:**

*   `GET /api/v1/runtime-assets`: `{downloads_enabled, assets: [{id: "fonts"|"typst", title, version, state, bytes_done, bytes_total, source, error}]}`.  The `state` can be `bundled`, `ready`, `missing`, `downloading`, or `failed`.
*   `POST /api/v1/runtime-assets/download`:  This endpoint retries downloading any missing or failed assets and immediately returns the current status.
*   Neither of these endpoints is included in the contract and should be called directly.

**Frontend Tasks (Must wait for the packages to be released before deploying):**

1.  `frontend/desktop/src/main/backend-env.js`:
    *   Add `RETAIN_PDF_RUNTIME_ASSETS: "download"`.
    *   Only set `RETAIN_PDF_FONT_PATH` and `RETAIN_PDF_TITLE_BOLD_FONT_PATH` if the corresponding files exist in the package (if they point to non-existent files, the Python code will still use them and then report an error, but won't switch fonts).
    *   Do not hardcode `RETAIN_PDF_TYPST_FONT_FAMILY` to `Source Han Serif SC`; leave it unset (Python will automatically choose a font based on the availability of Source Han Serif, and will use `Droid Sans Fallback` if it's not available).
    *   Only set `TYPST_BIN` if the file exists (this is already the current behavior).
2.  `frontend/desktop/src/main/plugins/backend.js`, line 194:  Do not exit with an error if Typst is not present in the package.
3.  Packaging (`scripts/prepare-app.mjs`, workflow: remove the steps that download Typst):  Do not copy `SourceHanSerifSC-*.otf` and the `typst/` directory.  Keep `DroidSansFallbackFull.ttf` in the `backend/fonts/` directory.  Keep the `typst-packages` directory (it's small).
4.  Settings Page: Display the status and progress of each asset (`bytes_done / bytes_total`). If the status is `failed`, provide a "Retry Download" button (POST). If the status is `missing` or `failed`, display a message indicating that the generated PDF will temporarily use a fallback font.
5.  Test in Offline Mode: Install the application and translate a document without an internet connection. The PDF should still be generated (using the default font). After connecting to the internet, re-render the PDF to switch to the Source Han Serif font.

See [On-Demand Font and Typst Downloads](../../ops/planning/desktop-size/20261122-Download%20Fonts%20and%20Typst%20on%20Demand.md) for more information.

---

---

## Reading Page: Display Translated Table Text

On 2026-11-22, it was decided to enable the display of translated table text on the reading page. This is T4. When creating a task, select "translate" for `translation.tables`. The table agent translates the entire table.  The `GET /api/v1/jobs/{job_id}/reader/regions` endpoint has been updated as follows:

| Field          | Previous (Only Original Text) | Current (Full Table Translated) |
|----------------|-------------------------------|-----------------------------------|
| `status`       | `source_only`                | `translated`                       |
| `translated.text` | `null`                       | Translated table HTML (`<table>...`) |
| `markdown`     | Original table HTML            | Translated table HTML                |
| `source.*`, `translated.bbox`, `region_type`, `sub_type` | Unchanged                      | Unchanged (position uses the original) |

If table translation is disabled or the entire table is preserved (keep), the `source_only` status remains the same.  These fields have been added, but no new contract definitions were added. The translated text is now available for these sections.

**Frontend Tasks:**

1.  **Add a Toggle to the Task Creation Interface:** Add a toggle for `translation.tables` in the task creation interface (the previous instruction to "do not add this yet" is now obsolete). The toggle should have the values `keep` (default) and `translate`.  This functionality is already defined in the contracts (`create-job.v1` and `library-documents.v1` in the `translateDocument` function). The suggested text is: "Translate Tables (experimental): After translating the main text, translate each table individually. Only tables with text layers will be translated; you will be able to see the translated text on the reading page. Translating tables will consume more tokens (the evaluation set has approximately 55 tables, consuming about 3.1 million tokens; the usage counter will track this)."
2.  **Reading Page (`reader-blocks.ts`):** Use `translated.text` for the translated text in the table blocks. Since the table blocks already contain HTML, the display should work without modification.  Ensure that the translated table HTML is rendered correctly (not displayed as plain text, including the `<td>` tags).
3.  **Translated Table Text Remains in the PDF:** The table text will remain in the original language when the PDF is exported (this is handled by the T5 process). The translated table text will not be visible on the PDF view in the reading page, which is the expected behavior.
4.  **Table Translations Cannot Be "Edited" Yet:** Individual blocks can only be modified through the translation modification list. Table translations are not yet included in the modification list (individual cell modifications will be supported later). The "Edit" function for table blocks should not yet allow modifications to the translated text.

See [T4 Reading Page with Translated Table Text](../../ops/planning/table-translation/20261122-T4-Use-Table-Translations-in-Reader.md) for more information.

---

---

## Downloaded Translated PDFs, Side-by-Side PDFs, and Word Documents Default Watermark

On 2026-11-20, it was decided that translated PDFs, side-by-side PDFs, and Word documents will默认带水印. The watermark will be the "logo + RetainPDF" combination.  The URLs for ` /jobs/{id}/files/output/translated.pdf`, `side-by-side.pdf`, and `translated.docx` will default to returning versions with the watermark. Use `?watermark=0` to retrieve the original version. The download button will automatically include the watermark.

The frontend changes were implemented on 2026-11-20 (`fix/reader-no-watermark`): The `resolveReaderTranslatedPdfUrl` function now consistently adds `withoutExportWatermark` to the URL. The translated PDF displayed on the reading page and the side-by-side version also include `watermark=0`. The download menu uses the `currentArtifactUrls` from the dialog runtime-port, which does not include the `watermark=0` parameter by default. The download link on the book details page also doesn't include the parameter.

**Original Instructions:** The translated PDF loaded in the reading page also defaults to the `translated.pdf` version, which may display a watermark in the lower right corner.

*   `frontend/packages/reader/src/shared/data/resource-resolver.ts`: Add `watermark=0` to the end of the PDF URL ( `manifestCandidates` returns `pdf`, `translated_pdf`, or `result_pdf`, and also the fallback `jobOutputFilePath(job_id, "translated.pdf")`).  If the URL already contains a `?`, use `&` instead.
*   `frontend/desktop/src/main/plugins/backend.js`, line 194: The download menu ( `shared/state/downloads/resolve.ts` and `web/src/features/reader/domain/dialog/runtime-port.ts`) uses the same URL: add `watermark=0` for display and do not add it for download (to include the watermark).

**Frontend Optional Task:** Add a "Add Watermark to Export" toggle in the settings. When disabled, the download URL should include `watermark=0` (`book-detail/domain/artifact-resources.ts`: The old `?download=1` should become `?download=1&watermark=0` for the translated PDF entry. Use the backend-provided `pdfUrl` and append `watermark=0` to it).

See [Export Watermark](../../ops/planning/export-watermark/20261120-Export%20Watermarks.md) for more information.

---

## Adding Single Task Usage

On 2026-11-20, the single task usage information has been added back to the API.  Only new features are added; no existing features are modified. The contract `token-usage.v1` has been updated. The call function name is `getJobUsage`, and the returned object is `UsageSummaryView`, which has the same structure as the book usage (including `estimated_cost_usd` and `pricing`). The `scope` field now includes the value `"job"`. The `contracts/src` and `dist` files have been regenerated. The frontend needs to run `npm --prefix frontend/packages/api run generate:client` to generate the call function.

**Why:** The "104.2 million / approximately ¥15.58" displayed at the top of the progress page and the token usage for each node are the total usage for the book from `GET /documents/{id}/usage`. This book has been processed through 10 tasks, but only approximately 76 million tokens have been used in this task. The frontend needs to be updated:

*   The token usage and cost displayed at the top of the progress page for a single task, as well as the token usage for the translation and refinement nodes, should be replaced with the `getJobUsage(job_id)` function.
*   The nodes should be grouped by `by_stage[].group` ( `translation`, `preparation`, `refine`).
*   The refinement group ( `group = "refine"`) is currently associated with the layout node and should be moved to the refinement node. If there is no refinement node, it should not be displayed.
*   The total usage for the book ( `getDocumentUsage`) should still be available and labeled as "Total Book Usage."

The frontend changes have already been implemented (`fix/job-usage`, 2026-11-20):  `@retainpdf/api/usage` includes `fetchJobUsage`, and `features/usage` includes `useJobUsage`. The `ProcessingTabWithUsage` component now reads only the data for the current task (it no longer reads the placeholder codes). The details section now displays "Current Usage." The `processing-hud-model` no longer associates the refinement group with the layout node (the pipeline does not have a layout node, but it is still included in the total). The "Cost" in the overview now includes a footnote stating "Total for N tasks for the entire book, estimated based on pricing."

---

## Adding Provider Model List to Contract

On 2026-11-19, the provider model list has been added to the contract `contracts/translation-providers.v1`. The call function name is `listTranslationProviderModels`. The contract files (`contracts/src` and `dist`) have been regenerated. The frontend needs to run `npm --prefix frontend/packages/api run generate:client` to generate the call function, and the handwritten implementation can be removed.

---

## Retrieving Provider Model List from Translation Interface

On 2026-11-19, a new API has been added (only new features are added). See [Provider Validation API, Section 8](../../api/08-Debugging%20and%20Diagnostics/05-Provider%20Validation.md) for details.

*   `POST /api/v1/providers/translation/models`: The request body includes `base_url`, `api_key`, and `api_protocol` (inline key, not stored after use).
*   The response includes `{ok, status, summary, source: "provider", base_url, fetched_at, provider_code, provider_message, chat_models, models}`.
    *   `models` is an array of objects, each with `{id, display_name, owned_by, created, kind: "chat"|"other", price_provider, price_basis, price}`. The array is sorted by `id` and de-duplicated.
*   In the settings, "Pull from Provider" is the default setting, which only displays `kind = "chat"`. The "Show All" option displays all models. The `price` field is in the same format as `/usage/prices` and can be displayed directly without making another API call.
*   If `status = "unsupported"`, display the message "This provider does not support listing models; please enter them manually." If `unauthorized`, display "Invalid API Key."

---

## Checking Prices and Estimates

On 2026-11-19, new APIs and fields have been added (only new features are added). See [Model Usage](../../api/11-Usage/01-Model%20Usage.md#估价) for details.

| API                                      | Purpose                                                                  |
|------------------------------------------|--------------------------------------------------------------------------|
| `POST /api/v1/usage/prices` (`lookupModelPrices`) | Price per million tokens (in USD) for each candidate model in the dropdown |
| `GET /api/v1/documents/{id}/usage/estimate?base_url=&model=` (`estimateDocumentUsage`) | Estimated cost to re-translate a book with a specific model  |
| `GET /api/v1/usage/estimate?base_url=&model=&pages=` (`estimateLibraryUsage`) | Estimated cost to translate a book from the library based on the average price per page |
| `pricing.usd_cny` in usage summaries and price lookups | 1 USD = 7.16 CNY (hardcoded value; the frontend does not need to calculate this) |

*   The contract `token-usage.v1` has been updated with new APIs and types (`PriceLookupView`, `UsageEstimateView`, etc.). The `contracts/src` and `dist` files have been regenerated. The frontend needs to run `npm --prefix frontend/packages/api run generate:client` to generate the call functions.
*   The price estimation is performed on the backend: Caching, tiering, and rules for DeepSeek availability are only located in one place on the backend. The frontend only displays `low_cny` to `high_cny`.
*   If `basis = "none"` (no comparable usage data is available), the estimated cost is not displayed. If `low_usd` is `null`, it means that the price for the model could not be retrieved.

---

## Two Rounds of Review for Humanities Texts

On 2026-11-19, it was decided to split the review process for humanities and social sciences texts into two rounds.  No changes are required on the frontend. For humanities and social sciences texts, each page of the second round of review will be handled by two different editors: one editor will focus on meaning, and the other will focus on writing style.  The editorial event pair (`review_started` / `review_done`) remains the same ( `tickets`, `applied`, and `rejected` are for the combined two rounds).  For the first round, the explanation starts with "Proofreading (mis-translation / omission / addition / deviation in tone / incorrect numbers or terminology)". For the second round, the explanation starts with "Editing (writing style)". Both the "Editor Model" ( `reviewer_*`) are used for both rounds. If using a flash model, the first round might correct sentences more aggressively; the frontend should recommend pairing it with a claude-haiku-5-5 tier model in the prompt.

---

## Editorial Events: Information about the Tools Used

On 2026-11-19, a new field `tool_call` has been added to the editorial events (`GET /jobs/:id/progress/editorial`). This field is only present when the translation agent used a read-only tool.

This is all the information provided.

- `page`, `role` (currently only `translator`);
- `tool`: `search_book` (searches the entire book for the original text) / `lookup_term` (looks up terms in the glossary);
- `query`: the word being searched, up to 80 characters;
- `found`: number of occurrences found / number of entries found;
- `error`: only present when an error occurs, such as when the number of attempts for the current page has been exhausted.

Multiple calls to tools on the same page are counted as a single `translate_call` and do not result in additional `translate_call` events. The tool usage functionality is not yet available in the official workflow (it's currently being tested in the `agent_lab`), so the current tasks will not generate this event. Unknown event types should be skipped as usual. The format is described in `docs/api/02-进度事件/03-编辑部事件.md`.

Frontend tasks (optional): The editor screen should recognize `tool_call` events and display them as, for example, "Search Book: coroner (3 occurrences)" or "Lookup Term: inquest (not found)".

---

## Translation Version Switching (feat/translation-versions)

2026-11-18. Only adds functionality, does not modify existing code: The reading entry behavior remains the same as before for the old frontend that does not transmit the `version` (user has not selected a version = automatic, retrieves the latest version page by page). Contract `library-documents.v1` adds three endpoints and several types (`contracts/src` and `dist` have been regenerated):

- `GET /api/v1/documents/{id}/translation-versions[?include_hidden=true]` → `TranslationVersionsView`:
  `current_version_id` (null = automatic), `has_newer` (if a version is selected and there are newer versions available, displays "Newer version available"), `versions` (from oldest to newest).
  Each version has: `name` (for display), `label` (user-defined), `origin`, `base_version_id`, `created_at`, `status`, `page_ranges`, `whole_book`,
  `engine`, `model`, `reviewer_model`, `edited_blocks` (number of blocks manually edited), `hidden`, `is_current`.
- `PUT /api/v1/documents/{id}/translation-version` `{ "version_id": "tv-…" | null }`: switches versions; `null` returns to automatic; hidden versions return a 409 error.
- `PATCH /api/v1/documents/{id}/translation-versions/{version_id}` `{ "label"?: string, "hidden"?: boolean }`: renames (empty string clears the label), hides, or recovers a version.
- `GET /api/v1/documents/{id}/reading?version=<id|auto>`: the response includes the `version_id` (null = automatic). If no `version` is provided, the current version is used.

Frontend tasks:

- `web/src/features/reader/domain/resolve-reading-target.ts`: `resolveReadingJobId` now calls `/reading`; include the `version` parameter when switching versions (or use `PUT` to change the current version and then call `/reading` as before; both are acceptable, but the latter will remember the user's selection).
- Add a version dropdown to the book details / reading page: list the `versions` (`name` + `created_at`, display "Edited N times" if `edited_blocks > 0`, display "Translating" if `status=running`), with "Automatic (Latest)" as the first option (`version_id: null`); display "Newer version available" when `has_newer` is true. Place rename and hide/unhide options in the dropdown's more menu.
- Only the selected pages of a version (the book library's "Translate this book" includes the page number) are translated; when reading, the other pages automatically use the source version; the frontend does not need to combine them.
- Manually edited translations still use `/jobs/{job_id}/translations/...` (edits are made within the task for that version); merged reading tasks are still read-only.

---

## Agent Rewriting Can Use a Dedicated Editing Model (feat/agent-rewrite-pass)

2026-11-18. No changes to the interface fields. When `engine=agent`, the existing `reviewer_model`, `reviewer_base_url`, `reviewer_api_key` / `reviewer_credential_ref`, `reviewer_api_protocol`, `reviewer_thinking` in the task creation will be used: for humanities and social sciences, and for popular reading materials, entire pages are rewritten by the "editor" (including changes to writing style); for理工类 (science and engineering), errors are still corrected. When a review model (with a different name than the translation model) is provided, the editor/reviewer use it; the full read and initial translation still use the translation model.

Frontend tasks (optional, it's okay not to implement; the editor will default to the translation model):

- When selecting "Agent Rewriting" in the translation options, provide an optional "Editing Model": service provider and model name, submitted as `reviewer_*`. Proven combinations: initial translation with qwen3.8-flash + editing with claude-haiku-5-5, which is more natural than using only qwen and more efficient than using only Haiku.
- "Editor" screen: editor rewriting events are the same as review events (`review_started` / `review_done`) (`applied` indicates how many blocks were changed); the modification history of each block starts with "Editor (Writing Style)" or "Editor (Meaning)".

---

## Term Page Displays Terms from the Agent (feat/agent-terms-dataset)

2026-11-18. Agent tasks (`engine=agent`) skip pre-translation preparation and do not have `term-base.v1.json`; `terms` and `term_conflicts` are always empty. The data fetching interface `GET /api/v1/jobs/{job_id}/data/{dataset}` has added two datasets (contract `job-data.v1` registration, no new interface): reads the agent's glossary `translated/agent/run/glossary.json`:

- `agent_terms`: terms. Fields: `id`, `source`, `target`, `category` (`term` term / `keep` keep the original text / `abbr` abbreviation / `name` proper nouns, etc.),
  `status` (`candidate` candidate / `approved` approved / `locked` user-provided), `scope`, `chapters`, `note`, `first_seen_page` (page label, string),
  `first_seen_quote`, `votes` (for candidates, number of times each translation is reported), `version`. `category`, `status`, `source`, and `id` can be used for filtering.
- `agent_term_tickets`: ambiguities (the same word reported with different translations in the table, which are not automatically unified). Fields: `term`, `source`, `current`, `proposed`,
  `page_label`, `quote`, `why`, common fields: `item_id`, `reader_item_id`, `page` (derived from block number).

Frontend tasks:

- `web/src/features/book-detail/ui/tabs/BookDetailTermsTab.tsx`: Currently uses `load(jobId, "terms", …)` and `load(job_id, "term_conflicts", …)`.
  If `terms` is unavailable (`available=false`) but `agent_terms` is available, read `agent_terms` instead (`limit: 1000`; no `frequency`, can be sorted by `source`), and read `agent_term_tickets` for the conflicts section. Alternatively, read both and display them together - a task will only have one of these.
- `web/src/features/book-detail/domain/terms-model.ts`: fields correspond to `treatment` → `category`, `review_status` → `status`; agent entries do not have `kind`, `origin`, `level`, `annotate`, `frequency`, `conflict_candidates` (candidates are in `votes`).
- Legacy tasks are not affected; there are two new entries in the `GET /data` directory; if an agent is not running, `available=false`.

---

## Translation Agent No Longer Only Supports Anthropic Protocol (feat/agent-openai-protocol)

2026-11-18. When creating a task, `translation.engine=agent` with `api_protocol=openai` / `openai_responses` will no longer return a 400 error (previously, it would return `translation.engine=agent requires translation.api_protocol=anthropic`). The fields and values have not changed; only the description of `engine` in the contract has been updated.

Frontend tasks:

- `web/src/features/ingest/domain/workflow/payload.ts`: The `agentEngineAvailable(apiProtocol)` function previously wrote `return apiProtocol === "anthropic";`, change it to not check the protocol (directly `true`, or delete this function); the comment above "agent is only available under the anthropic protocol (otherwise the backend returns 400)" should also be changed.
- `web/src/features/ingest/ui/components/TranslationOptionsPanel.tsx`: The text "The translation agent only supports interfaces in Anthropic format..." is no longer needed.
- No changes are required for the old frontend; it will simply not allow the agent to be selected when using the OpenAI protocol.

See [agent supports OpenAI protocol](../../ops/planning/translation-agent/20261118-Connecting%20an%20Agent%20to%20the%20OpenAI%20Protocol.md) for the reasons and implementation details.

---

## Add `translation.tables` When Creating a Task (feat/table-agent)

2026-11-14. Table translation T3: Add `tables` to the `translation` section when creating a task; `keep` (default, behavior remains the same) / `translate`; submitting any other value returns a 400 error. The `request.translation` section in the task details also includes `tables`. The contract `create-job.v1`, `job-status.v1`, and `library-documents.v1` (the request body of `translateDocument`) have been updated; `contracts/src` and `dist` have been regenerated.

Frontend tasks: Currently, **no action is required**: if you don't submit anything, it defaults to `keep`. The reading page and PDF do not yet use the translated tables (T4, T5), so do not add the switch to the interface yet. If you need to regenerate `frontend/packages/api/src/generated/`, only this optional field will be added.

---

## Delete Three Unused Interfaces (chore/api-delete-batch2)

2026-11-14. `GET /api/v1/jobs/{job_id}/reports/usage`, `GET /api/v1/jobs/{job_id}/reports/quality/items`, and `GET /api/v1/jobs/{job_id}/reader/regions/{item_id}` have been deleted and now return a 404 error. The contracts for `getJobUsage` (`token-usage.v1`), `listQualityItems` and `QualityItem*` (from `job-reports.v1`), and `getReaderRegion` (`reader-data.v1`) have also been deleted. The `UsageSummaryView.scope` will no longer be `job`, but this value is temporarily retained in the contract: `features/usage/domain/usage-view-model.ts` checks `scope === "job"`, so the frontend should delete this check and inform the backend, and then remove this value from the contract.

Frontend tasks: Regenerate `frontend/packages/api/src/generated/` (otherwise the consistency tests will fail); the hand-written `QualityItem`, `QualityItemsView`, `QualityItemKind` in `frontend/packages/api/src/quality.ts`, and the references to them in `web/src/platform/api/domains/quality.ts` and `mocks/quality.ts` can be deleted. See [second batch of deleted interfaces](../../ops/planning/api-reorg/20261114-second-batch-of-interface-removals.md) for the reasons.

---

## OCR Stage Reflects the Status of the Child Task (fix/ocr-stage-from-child)

2026-11-02. No changes to the fields, but the meaning of the values has been corrected: When the OCR task is delegated to a child task (`<task>-ocr`), the `stages.ocr.state` reflects the status of the child task and does not follow the order of the stages.

| Situation | Previously | Now |
|---|---|---|
| OCR and translation are running in parallel (GLM-OCR), and the translation has started, but OCR is still running | `completed` | `in_progress` |
| Translation fails, and the OCR child task also fails or is canceled (e.g., stops during a restart) | `completed` | `failed` |
| Translation fails, but the OCR child task has already succeeded | `completed` | `completed` (no change) |

The `translationOcrStatus` in `features/library/domain/translation-ocr-reuse.ts` currently checks `stages.ocr.state`, so no changes are needed to prevent picking up OCR tasks that are not yet complete (previously, it would pick up tasks that were not complete, and the backend would return `OCR_JOB_NOT_SUCCEEDED`, and the interface would display "Existing OCR products are temporarily unavailable for reuse"); check the "progress" page: when running in parallel, the OCR stage previously displayed the total number of pages using `ocr_stream`; now, `stages.ocr.state` is also `in_progress`, so confirm that the display does not conflict.

---

## The "AI" Button on the Reading Page Opens the AI in Studio (feat/studio-bridge-ask-ai)

2026-11-02. Only adds functionality, does not modify the contract: The Studio feature `StudioFeature` adds `"ask-ai"`; the new message `ask-ai` (RetainPDF → Studio, only three fields: `protocol`, `v`, `type`, no other fields are allowed). When placed in Studio, only Studio's AI is used.

| Location | Currently | To be changed to |
|---|---|---|
| The "AI" button on the reading page | Opens RetainPDF's own agent terminal | If a handshake has been established and `hello.features` includes `ask-ai`: first immediately send the current `reading` (without debouncing), then send `ask-ai`; do not open your own terminal; if Studio does not list `ask-ai`, it will behave as before.

---

## Inform Studio About the Current Reading Position (feat/studio-bridge-reading)

2026-11-02. Only adds functionality, does not modify the contract: Studio only uses Studio's own AI, which uses read-only interfaces (`/api/v1/documents`, `/search`, `/documents/:id/reading`, `/jobs/:id/reader/regions(/:item_id)`), but lacks information about which book and page the user is currently reading.

Message: `{protocol, v: 1, type: "reading", job_id, document_id, title, page_idx, page_count}`, all five fields are required:

- `job_id`: string (required) or `null`; `document_id`, `title`: the same as in `quote` and `open-notes`;
- `page_idx`: integer starting from 0 (the same as `page_idx` in the `navigate` and reading page URLs) or `null`; `page_count`: integer ≥ 1 or `null`;
- When leaving the reading page (returning to the home page or details page), send a message where all five fields are `null`.

| Location | Currently | To be changed to |
|---|---|---|
| After receiving `hello` | — | When `embed=studio`, record the origin, change the color, and return `ready` (`features` lists the implemented features: `theme`, `navigate`, `quote`); when receiving `theme`, change the color (but do not change your own stored settings); when receiving `navigate`, open `reader.html?job_id=&page_idx=&block_id=&embed=studio` |
| Reading page (after handshake) | — | Send a `reading` message once when entering the reading page; send another `reading` message after each page turn (with debouncing) |
| Leaving the reading page | — | Send a `reading` message where all five fields are `null` |

---

## Summon Notes (Studio) (feat/studio-bridge-notes)

2026-11-01. This section continues from the previous one. Only adds functionality, does not modify the contract. See [Connecting Books and Notes](../../ops/planning/studio-workbench/20261101-Connect-Books-and-Notes.md) for the implementation and division of labor.

| Location | Currently | To be changed to |
|---|---|---|
| After receiving `hello` | Record the origin, change the color, and return `ready` | In addition to recording the origin and changing the color, also record `hello.features` (optional, if not present, assume only `quote` is available); in the `ready` message, add `notes` (only when the features below are implemented) |
| Reading page toolbar (new "Notes" button) | — | Display the "Notes" button only when a handshake has been established and `hello.features` includes `open-notes`; when the "Notes" button is clicked, send `open-notes` (`job_id`, `document_id`, `title`, and the same set as in `quote`); when the notes are open, send `close-notes` |
| After receiving `notes` (new) | — | Display "Notes" as "open" when a `open-notes` message has been received; the `title` can be used as a prompt (e.g., "Notes: Book Title") |

When Studio receives `open-notes`, it will open the notes for that book in a new iframe on the left side of the reading page, and the reading page iframe will narrow accordingly; the reading page must be able to adjust its width.

---

## Contracts: `contracts/reader-data.v1.schema.json` with endpoint `getReaderRegion`. The frontend only needs to regenerate `frontend/packages/api/src/generated` (the "src/generated" directory and the contract endpoint table must match before this is marked as complete), and merge the backend branch into `main`.

---

## Translation Agent Editorial Event and Translation Coverage with Engine (feat/agent-editorial-events)

2026-10-30. These are new additions; existing fields and addresses remain unchanged. See the documentation for [Editorial Event Interface](../../ops/planning/translation-agent/20261030-Editorial%20Event%20Interface.md) for implementation details. The interface description is available at [Editorial Events](../../api/02-Progress%20Events/03-Editorial%20Events.md).

| Area | What's New | Frontend Usage |
|---|---|---|
| `GET /api/v1/documents/{document_id}/translation-coverage`'s `jobs[]` (`CoverageJobView`) | `engine`: `"legacy"` / `"agent"` (legacy tasks and pure OCR tasks are `"legacy"`); `has_editorial_events`: Indicates the presence of editorial events. | The translation station displays "Translation Agent · Model Name". The "Editorial" section is displayed only when `has_editorial_events` is true. |
| `GET /api/v1/jobs/{job_id}/progress/editorial?after=&limit=` | New endpoint: `{ events, next_after, has_more }`. The `events` field contains the editorial events from `editorial.v1`. For legacy tasks, this is an empty list. | Polls every few seconds with the last `next_after` value for tasks in progress. When `has_more` is true, fetch more immediately. After the translation is complete, fetch the entire sequence starting with `after=0` for replay. If `next_after` is less than the provided `after` value, fetch the entire sequence starting from 0. |

Contracts: `contracts/library-documents.v1.schema.json` (two new fields in `CoverageJobView`), `contracts/job-events.v2.schema.json` (endpoint `listEditorialEvents`, types `EditorialEventsQuery`, `EditorialEventListView`, `EditorialEvent`).

The format of the events and the frontend parser (`frontend/web/src/features/editorial-room/domain/events.ts`) are consistent. Other details: `page` indicates the current page being processed (starting from 1). For a full read request, `page` is 0. `run_started` now includes `resumed` (the number of pages completed during a resumed run). A new `run_started` event is added when resuming.  `page_done.statuses` always has four keys.

---

## Removing Old Library Shelf Addresses: The GET endpoints for the library list, library deletion, and collection workspace are being removed (refactor/drop-library-shelf-old-routes)

2026-10-22. These changes were made after branches `frontend/refactor/library-shelf-to-jobs` and `fix/collection-workspace-post` were merged into `main` (commit 16d13071). See the documentation for [Removing Old Library Shelf Addresses](../../ops/planning/api-reorg/20261022-remove-old-bookshelf-URLs.md) for details, what was removed, and usage data.

### What Changed

| Endpoint | Old Behavior | New Behavior | Frontend Replacement |
|---|---|---|---|
| `GET /api/v1/library/books` (with or without `job_ids`) | Returns a list of bookshelves (frozen). | Returns a 404. | `GET /api/v1/jobs?job_ids=…&limit=…` ( `limit` must be between 1 and 500, inclusive, for batch requests). |
| `DELETE /api/v1/library/books/{job_id}` | Returns a 404 for OCR tasks, otherwise an old address. | Returns a 404. The task cannot be deleted. | `DELETE /api/v1/jobs/{job_id}` |
| `GET /api/v1/library/books/{job_id}` | Returns a 404 after 2026-10-19. | Returns a 404 (no methods remain on this path). | `GET /api/v1/jobs/{job_id}` |
| `GET /api/v1/collections/{collection_id}/agent-workspace` | Returns an old address with the same behavior as the POST endpoint. | Returns a 405 (a POST endpoint also exists on this path). The data is not persisted to disk. | `POST` to the same path. |

Contracts: `contracts/library-books.v1.schema.json` (filename and `$id` remain unchanged) removes `LibraryBookListView`, `LibraryBookListItemView`, `LibraryBookDetailView`, `ListLibraryBooksQuery`, and `ArtifactDisplayItemView` (only used for single book details). The `job-status` contract is not affected. The three bookshelf endpoints are also removed. The following are retained: `JobListView`, `JobListItemView`, `JobFailureBriefView`, `JobProgressView` (job list types), `LibraryDeleteResultView` (used by `@retainpdf/api`'s `deleteJob`), `LibraryDeleteQuery`, and `ListJobsQuery`. The generated types in `@retainpdf/contracts/library-books` are also removed.

### What the Frontend Needs to Do

No changes are required: The backend verified before the removal that the following directories (`frontend/` including the `dist` build artifacts), `backend/ai`, `backend/cli`, and desktop scripts do not call these endpoints.  Only `LibraryDeleteResultView` is exported from `frontend/packages/api/src/types.ts`. The frontend contract tests read `JobListItemView`, `JobFailureBriefView`, `JobProgressView`, `JobStageSnapshotView`, and the two enumerations, which are still available.

Optional (this is only mentioned in comments and does not affect runtime): The text "book shelf frozen / no longer called" in `frontend/packages/api/src/jobs.ts:127`, `frontend/web/scripts/frontend-homepage-smoke.py:24`, and `frontend/packages/api/README.md:13` can be changed to "removed".

---

## 0000000000. Removing Remaining Book Tags and `/assets` Endpoints

Branch `chore/drop-tags-and-assets` (2026-10-19). This corresponds to library audit A2, B11, and B12. The decisions and rationale are detailed in [Removing Remaining Tags and Asset Endpoints](../../ops/planning/api-reorg/20261019-remove-tag-remnants-and-asset-interface.md).

### What Changed

1. `POST /api/v1/assets` and `GET /api/v1/assets/:asset_id` are removed (return 404). These are not called by the frontend and do not require changes.
2. The backend no longer supports tags: The `tag` parameter and the `tags` field in the results of the AI's `list_documents` tool are removed. The book PATCH description in the API directory is changed to "title and reading status." The `tag=` and `tags[]` entries in `library-api.md` are removed, along with `tags?`. **The behavior of the API has not changed:** The `tag` in the book list and the `tags` in the PATCH request are still silently ignored.

### What the Frontend Needs to Do

The frontend has already been updated in the `refactor/drop-document-tags` branch (which has not yet been merged). Here is a reference:

| File | Old Code | New Code |
|---|---|---|
| `frontend/packages/api/src/documents.ts` | `DocumentListQuery.tag` (sets `params.set("tag", …)` when not null) | Removed. `GET /documents` only sends `limit`, `offset`, `reading_status`, `collection_id`, and `q`. |
| `frontend/web/src/features/library/domain/documents/update-document.ts` | Sends `tags` to the PATCH request and populates the card when `payload.tags !== undefined` | Removed. `PATCH /documents/:id` only sends `title` and `reading_status`. |
| `frontend/web/src/features/library/ui/page/LibraryFilterMenu.tsx` | Filters by `item.tags` (always null) | Remove tag filtering. |

### Future Considerations

After the frontend and AI stop sending the tag parameter (after the `refactor/drop-document-tags` branch is merged into `main`), the backend will add `deny_unknown_fields` to the parameters for the book list query (`ListDocumentsQuery`) and the request body for the PATCH request (`PatchDocumentInput`). Sending `tag` or `tags` or any other unrecognized fields will result in a 400 error. This step will not be implemented in this release.

---

## 00000000. Freezing Book Shelves: Changing single task deletion to `DELETE /jobs/{job_id}`, changing the book list to `GET /jobs?job_ids=`

Branch `refactor/library-books-freeze` (2026-10-19). This corresponds to library interface audit A1. See [Freezing Book Shelves and Deleting Tasks to New Addresses](../../ops/planning/api-reorg/20261019-freeze-bookshelf-and-new-task-deletion-URL.md) for details and the new endpoint description. See [Deleting Tasks](../../api/01-Jobs/05-Delete%20a%20Job.md) for more information.

### Backend Changes (only additions, no modifications; frontend can currently use without changes)

1. A new `DELETE /api/v1/jobs/{job_id}` endpoint is added (with an optional `?force=true` parameter). This deletes the task and its `{job_id}-ocr` child task, but keeps the book.  The response is the same as deleting a book (including `deleted`, `job_id`, `removed_paths`, `removed_child_jobs`), and the 409 / `job_has_dependents` / `force` rules are the same. The only difference is: **OCR tasks can now be deleted**, and if a single OCR child task `P-ocr` is deleted while its parent task `P` is still present, a 409 + `job_has_dependences` error is returned.
2. `DELETE /api/v1/library/books/{job_id}` is now an old address (marked as such in the API documentation) and returns a 404. (Removed on 2026-10-22, see the previous section).
3. `GET /api/v1/library/books/{job_id]` is removed (not called by the frontend, AI, or CLI). Since a DELETE endpoint also exists on this path, a 405 error is returned.
4. `GET /api/v1/library/books` is frozen and no longer includes any fields.  This endpoint will be removed after the frontend changes in the next section. (Removed on 2026-10-22).
5. The `LibraryBookDetailView` definition in the `library-books.v1` contract is temporarily retained (marked as deprecated) because the frontend still references it (see the next section). (Removed on 2026-10-22).

### Frontend Changes

1. `frontend/packages/api/src/library-books.ts`'s `fetchLibraryBookList` (called from: `features/library/domain/documents/shape-documents-with-books.ts:60` and `features/collections/domain/controller.ts:67`):
    - Old: `GET library/books?limit=n&offset=0&job_ids=a,b`
    - New: `GET jobs?job_ids=a,b&limit=n&include_live_stage=true` (`limit` must be between 1 and 500, inclusive; requests for lists exceeding 500 items must be made in batches).  The response is a `JobListView`: `items[]` is the list of tasks, the `display_name` is used for the title (no `title` field), the stage and progress are in `items[].stage_snapshot` (`stage`, `stage_detail`, `progress`).  `has_more` indicates whether there are more pages.  `/jobs` includes OCR tasks, and the code in `shape-documents-with-books.ts:70-85` to "fetch each individually with `GET /jobs/:id` if not found" will likely not be needed (but can be kept as a fallback).
    - Mock: `frontend/web/src/platform/mock/index.ts:90`'s `synthesizeMockBook` should now generate data based on the shape of `/jobs?job_ids=`.
2. `frontend/packages/api/src/library-books.ts`'s `deleteLibraryBook` (called from: `features/library/domain/recent-jobs/actions.ts:75`, which only runs if the card does not have a `document_id`, see `documents/delete-actions.ts:76`):
    - Old: `DELETE library/books/{id}` (`?force=true`)
    - New: `DELETE jobs/{id}` (`?force=true`). The response shape and error handling (including `error.details.reason`) remain the same. `stripOcrSuffix` can be kept: deleting a parent task is the correct behavior when deleting a `-ocr` child task.
3. The pagination for recent tasks `features/library/domain/recent-jobs/loader.ts:85` (`fetchLibraryBookList` option) → `recent-jobs/library-books-resource.ts:29` → `recent-jobs/pagination.ts:81`:  When `fetchJobList` is not available, the bookshelf list is used as a fallback. The bookshelf list does not provide `has_more`, so you have to guess based on "short pages." This should be changed to only use `fetchJobList` (`GET /jobs`), which includes `has_more`. Remove the fallback to the bookshelf list and the `fetchLibraryBookList` option (already available in `app/home/composition/create-runtime-features.ts:196`).
4. Contract types: The exported `LibraryBookDetailView` in `frontend/packages/api/src/types.ts:19` and the "LibraryBookDetailView fields exist in contract" test in `frontend/web/tests/contracts/library-books-contract.test.mjs:66` should be removed. After removing these, inform the backend so that they can remove the definition and the marked-as-removed endpoint from `contracts/library-books.v1.schema.json`.
5. After the frontend changes in 1 and 3 are complete, inform the backend so that they can remove the bookshelf list and the `DELETE /api/v1/library/books/{id}` old address.

**Completed:** The frontend changes in 1-4 have been merged into `main` (commit 16d13071), and the backend removed the bookshelf list, `DELETE /api/v1/library/books/{id}` old address, `LibraryBookDetailView`, and the marked-as-removed endpoint on 2026-10-22 (part of `refactor/drop-library-shelf-old-routes`, see the top section).

---

## 00000000. Cleaning up Remaining Book Tags and Removing `/assets` Endpoints

Branch `chore/drop-tags-and-assets` (2026-10-19). This corresponds to library audit A2, B11, and B12. The decisions and rationale are detailed in [Removing Remaining Tags and Asset Endpoints](../../ops/planning/api-reorg/20261019-remove-tag-remnants-and-asset-interface.md).

### What Changed

1. `POST /api/v1/assets` and `GET /api/v1/assets/:asset_id` are removed (return 404).  These are not called by the frontend and require no changes.
2. The backend no longer supports tags: The `tag` parameter is removed from the `list_documents` tool in AI, and the `tags` field is removed from the results. The PATCH description for books is changed to "title and reading status." The `tag=`, `tags[]`, and `tags?` entries are removed from `library-api.md`. **The behavior of the API has not changed:** The `tag` in the book list and the `tags` in the PATCH request are still silently ignored.

### What the Frontend Needs to Do

The frontend has already been updated in the `refactor/drop-document-tags` branch (which has not yet been merged).  Here is a reference:

| File | Old Code | New Code |
|---|---|---|
| `frontend/packages/api/src/documents.ts` | `DocumentListQuery.tag` (sets `params.set("tag", …)` when not null) | Removed. `GET /documents` only sends `limit`, `offset`, `reading_status`, `collection_id`, and `q`. |
| `frontend/web/src/features/library/domain/documents/update-document.ts` | Sends `tags` to the PATCH request and populates the card when `payload.tags !== undefined` | Removed. `PATCH /documents/:id` only sends `title` and `reading_status`. |
| `frontend/web/src/features/library/ui/page/LibraryFilterMenu.tsx` | Filters by `item.tags` (always null) | Remove tag filtering. |

1.  **Original files and reports** (`/jobs/{id}/files/output|pages|internal/…`, `reader/markdown`, `reports/translation|translation-qa|layout-fit|refine`, `translations/{item}` and revision history / rewrites / re-translations): When a task exists but the output is not yet available, return a `404` error with `error.details.reason = "not_ready"`. The `message` should be standardized to `<name> not ready` (e.g., `translated.pdf not ready`), without the task ID. This is a 404 error with the addition of the `reason` and a change in wording.
2.  **Task does not exist:** Return a `404` error with `error.details` as an empty object (`{}`) and the `message` as `job not found: …`.
3.  **Status code changes:** Only three endpoints have changed status codes:
    *   `files/output/all.zip`: When a task fails, change from `409 job is not finished successfully` to `404 not_ready all.zip not ready`.
    *   `GET /jobs/{id}/translations`: Change from `404` to `200 OK` with an empty list when no translation list is available.
    *   `reports/quality`, `reports/quality/items`, `data`, `data/{dataset}`: When a task has no output directory (pending), change from `404 job has no output directory` to `200 OK` with `null` values, empty lists, and `available: false`.
4.  **Reader endpoints** (`/jobs/{id}`, `files`, `reader/regions`, `reader/metadata`, `reader/markdown`, `files/output/ocr.md`, `ocr/images/…`, `translated.pdf`, `/documents/{id}/files/source.pdf`, `/documents/{id}/reading`, `progress/layout`, `progress/pages/{page}`, `ai/board`): The status codes for these endpoints **remain unchanged**. However, for `reader/markdown`, `ocr.md`, `ocr/images/…`, and `translated.pdf`, the `reason: "not_ready"` is added when the output is not available. The `error.code` for `LIVE_TRANSLATION_LAYOUT_NOT_READY` (409) and `LIVE_TRANSLATION_PAGE_NOT_COMMITTED` (404) remains unchanged.

### **Frontend changes**

*   `frontend/packages/reader/src/hooks/reader-session/session-load-plan.ts`: The `isStaleDocumentJobFailure` function.
    *   Old code: `input.status === 404 && !input.jobId && …`. This incorrectly treats a 404 error when fetching the translated PDF as a "lost task".
    *   New code: Add `&& input.reason !== "not_ready"`. The `session-assets.ts` file (around line 458) now passes `error.details.reason` from the error object. The thrown error must include the `reason` from the response body. This change is not necessary because these endpoints already return 404 errors.
*   `frontend/packages/api/src/translation-debug.ts` (optional): The `fetchTranslationDiagnostics` and `fetchTranslationItem` functions currently return a generic "Job not found: …" message for 404 errors. This can be changed to "Not ready" if `reason === "not_ready"` and "Job not found" if `reason` is not present. The `fetchTranslationItems` function's branch that changes `404 → empty list` will only be executed when the task does not exist, so no changes are required.
*   `all.zip`: The frontend does not currently check for the 409 status code, so no changes are needed. The quality card and data fetching for pending tasks will change from error messages to empty states, but no changes are needed.
*   Only check for `error.details.reason` to determine if something is "not ready". Do not match the English `message` (the wording has changed: `pdf not ready: <id>` instead of `translated.pdf not ready`, `markdown not found: <id>` instead of `markdown not ready`, `refine report not found: <id>` instead of `refine report not ready`, etc.).

---

## 000000. Deleting tasks must consider other tasks: Force delete should first be canceled, tasks that are referenced cannot be deleted directly, deleting a task should clear the full-text index.

Branch: `fix/force-delete-stops-runner` (2026-10-19). Corresponds to audit items 1-#5, 2-#1/#2/#4.

### **Changes**

1.  `DELETE /library/books/{job_id}?force=true` and `DELETE /documents/{document_id}?force=true`: Before deleting, tasks that are pending or running are first put on the same path as `POST /jobs/{job_id}/actions/cancel` (register cancellation + terminate worker process), and then the directory can be deleted. Previously, a force delete would not cancel the task or kill the process, which would continue to consume OCR/model resources, and the runner would write the deleted task back into the database (creating ghost tasks without a `document_id`). Now, when a row does not exist, the runner will not insert it (CAS), and when the runner detects that a row is missing, it will terminate the worker. The response shape remains unchanged.
2.  **New 409 reason: `job_has_dependents`**: When deleting a task with `DELETE /library/books/{job_id}`, if other tasks are using the output of that task (e.g., `request_payload.source.artifact_job_id` points to it, as in "re-rendering with a different font"), return a `409` error with `error.details.reason = "job_has_dependents"`. The `message` will list the IDs of the dependent tasks, and nothing will be deleted. If the `?force=true` flag is used, the deletion will still be allowed (the caller explicitly wants to delete it). When deleting an entire book with `DELETE /documents/{id}`, any dependent tasks are within the scope of the deletion, so they are not affected. Tasks that re-render themselves are not considered dependents.
3.  When deleting a task, also clear the corresponding entry in the full-text index (`blocks_fts`), and then rebuild the index for the remaining successful tasks in the book. Deleted tasks will no longer be found in searches.

### **Frontend changes**

**No code changes are required** (the frontend does not pass the `force` flag; deleting a book uses `DELETE /documents/{id}`, which will not encounter `job_has_dependents`). If the frontend uses the single task deletion endpoint (`DELETE /jobs/{job_id}` in the future, or `DELETE /library/books/{job_id}` on the bookshelf, which will be removed on 2026-10-22), it should display a message "First delete the tasks that depend on it" (with the IDs in the message) when `reason === "job_has_dependents"`, and should not automatically add the `force` flag.

---

## 0000. All requests with unknown fields in the request body will return 400.

Branch: `fix/unknown-fields-400` (2026-10-19). All requests that use `ApiJson` to read the request body and have the `deny_unknown_fields` property set to `true` (e.g., invitation codes, agent sessions, translation revision PATCH, retry-stage, resolve-ocr-ambiguity, etc.) will now return a `400 BAD_REQUEST` error instead of a `422 UNPROCESSABLE_ENTITY` when encountering unknown fields. The `message` will be in the format ``unknown field `x`, expected one of ... in the request body`` (only the field name is included, not the value). If the field type is incorrect, a field is missing, or an enum value is not recognized, a `422` error will still be returned. No frontend changes are required because the frontend does not check for `422` errors.

## 0000. Task operations rejected: All `409` errors due to disallowed state will now include `error.details.reason`.

Branch: `fix/actions-409-reasons` (2026-10-19). Corresponds to audit items B1, B8. See [Error convention](../../api/00-Conventions/02-Authentication%20and%20Errors.md) for details.

### **Changes**

1.  **Status codes**: If the current state of a task or artifact does not allow the requested operation, return `409`. If the request itself is malformed, return `400`. Previously, `retry-stage` (for OCR, translation, and rendering, including re-rendering) and `resume`/`rerun` returned `400` when the task was running or the artifact was not available. Now, these operations will return `409`. The following cases still return `400`: unsupported `mode`, `refine` object placed in the wrong stage, `create_new_job=false` used for OCR/translation, `create_new_job=true` used for refine, invalid `overrides`, or unknown fields in the request body.
2.  **Stable reasons**: Each task operation that returns a `409` error now includes `error.details.reason` (the other parts of the response remain unchanged):

| `reason` | When | Endpoint |
|---|---|---|
| `job_active` | Task is pending or running; first cancel it | `retry-stage` (all stages), `resume`/`rerun`, `resolve-ocr-ambiguity` |
| `job_not_active` | Task is being canceled but is not running | `cancel` |
| `artifacts_missing` | Required artifacts or source are not available | `retry-stage`, `resume`/`rerun` |
| `translations_not_owned` | Refining a task that renders the translation of another task | `retry-stage refine` |
| `ambiguous_ocr_dispatch` | OCR dispatch result is uncertain: use `resolve-ocr-ambiguity` (bind the receipt or accept the risk of duplicates), do not retry the translation | `retry-stage` (OCR), `resume`/`rerun` |
| `ambiguous_translation_request` | Translation request result is uncertain: confirm and retry translation with `accept_duplicate_risk` | `retry-stage` (translation), `resume`/`rerun` |
| `request_journal_corrupt` | Translation request journal is corrupted, cannot be fixed | `retry-stage` (translation), `resume`/`rerun` |
| `model_executor_unsupported` | Rust model executor is bound, but this old path does not support it | `retry-stage`, `resume`/`rerun` |
| `stale_resolution` | OCR ambiguity `resolution_revision` is outdated or has been processed by another request | `resolve-ocr-ambiguity` |
| `no_ocr_dispatch` | No OCR ambiguity can be processed (not failed or canceled, or no dispatch record) | `resolve-ocr-ambiguity` |
| `ocr_dispatch_unsupported` | The provider/operation does not support binding a receipt | `resolve-ocr-ambiguity` |

The `reason` will only be added and never changed. If an unknown value is encountered, it will be treated as a "disallowed state" and the `message` will be used.
3.  **GET requests**: The same values are now added to the `GET /jobs/:id/actions` endpoint. A `disabled_code` is added to each stage (if `disabled_reason` is empty, it is `null`). `GET /jobs/:id/actions/resume` now includes a `reason_code` (if the task can be resumed, the value is `null`).
4.  **`retry-stage` and `resolve-ocr-ambiguity` request bodies**: If unknown fields are present in the request body, a `400` error is returned (the `message` is in the format ``unknown field `createNewJob`, expected one of ...``). The backend has verified that the available fields are `stage`, `mode`, `create_new_job`, `overrides`, `ambiguous_request_policy`, and `refine`.
5.  When the translation request journal is corrupted (`request_journal_corrupt`), the `can_retry` flag for translation in `GET actions` is now `false` (previously it was `true`, and clicking it would result in a 409 error).

### **Frontend changes**

*   `frontend/web/src/features/job-detail/domain/dialog/resume-actions.ts` and `page/resume.ts`: Currently, these files use regular expressions to match `409` and the English message "translation request outcome is ambiguous". This should be changed to read the `error.details.reason` from the error object. The same applies to OCR ambiguity, which should use the value `ambiguous_ocr_dispatch`.  For OCR ambiguity, use the `resolve-ocr-ambiguity` action instead of the "Accept duplicate risk" action. These changes are not necessary because the messages have not changed, and the old code will still match.
*   When checking if a task is "running", use `reason === "job_active"` instead of checking the `message`.
*   OCR ambiguity can now be detected in the default book/translation tasks (previously, OCR dispatch records were only available for child tasks named `<id>-ocr`). The `GET /jobs/{id}/reports/failure` endpoint will now return a value for `ocr_ambiguity` for these tasks, and `retry-stage` (OCR) and `rerun` will return `409 reason=ambiguous_ocr_dispatch`. `resolve-ocr-ambiguity` is available for these tasks. If the submission fails (timeout, disconnection), or the process is restarted before the receipt is written, the dispatch record will become ambiguous. No frontend changes are needed; pages that currently provide an entry point for handling OCR ambiguity will now show that entry point for these tasks.
*   Do not include unknown fields in the request body for `retryJobStage` (e.g., book metadata). Otherwise, a `400` error will be returned. The backend has verified that the only available fields are `stage`, `mode`, `create_new_job`, `overrides`, `ambiguous_request_policy`, and `refine`.
*   The branch that previously returned a `400` error when the task was running or the artifact was not available is now changed to return a `409` error.

---

## 0000. Requests with unknown fields in the request body will return 400.

Branch: `fix/unknown-fields-400` (2026-10-19). All requests that use `ApiJson` to read the request body and have the `deny_unknown_fields` property set to `true` (e.g., invitation codes, agent sessions, translation revision PATCH, retry-stage, resolve-ocr-ambiguity, etc.) will now return a `400 BAD_REQUEST` error instead of a `422 UNPROCESSABLE_ENTITY` when encountering unknown fields. The `message` will be in the format ``unknown field `x`, expected one of ... in the request body`` (only the field name is included, not the value). If the field type is incorrect, a field is missing, or an enum value is not recognized, a `422` error will still be returned. No frontend changes are required because the frontend does not check for `422` errors.

## 0000. Task operations rejected: All `409` errors due to disallowed state will now include `error.details.reason`.

Branch: `fix/actions-409-reasons` (2026-10-19). Corresponds to audit items B1, B8. See [Error convention](../../api/00-Conventions/02-Authentication%20and%20Errors.md) for details.

### **Changes**

1.  **Status codes**: If the current state of a task or artifact does not allow the requested operation, return `409`. If the request itself is malformed, return `400`. Previously, `retry-stage` (for OCR, translation, and rendering, including re-rendering) and `resume`/`rerun` returned `400` when the task was running or the artifact was not available. Now, these operations will return `409`. The following cases still return `400`: unsupported `mode`, `refine` object placed in the wrong stage, `create_new_job=false` used for OCR/translation, `create_new_job=true` used for refine, invalid `overrides`, or unknown fields in the request body.
2.  **Stable reasons**: Each task operation that returns a `409` error now includes `error.details.reason` (the other parts of the response remain unchanged):

| `reason` | When | Endpoint |
|---|---|---|
| `job_active` | Task is pending or running; first cancel it | `retry-stage` (all stages), `resume`/`rerun`, `resolve-ocr-ambiguity` |
| `job_not_active` | Task is being canceled but is not running | `cancel` |
| `artifacts_missing` | Required artifacts or source are not available | `retry-stage`, `resume`/`rerun` |
| `translations_not_owned` | Refining a task that renders the translation of another task | `retry-stage refine` |
| `ambiguous_ocr_dispatch` | OCR dispatch result is uncertain: use `resolve-ocr-ambiguity` (bind the receipt or accept the risk of duplicates), do not retry the translation | `retry-stage` (OCR), `resume`/`rerun` |
| `ambiguous_translation_request` | Translation request result is uncertain: confirm and retry translation with `accept_duplicate_risk` | `retry-stage` (translation), `resume`/`rerun` |
| `request_journal_corrupt` | Translation request journal is corrupted, cannot be fixed | `retry-stage` (translation), `resume`/`rerun` |
| `model_executor_unsupported` | Rust model executor is bound, but this old path does not support it | `retry-stage`, `resume`/`rerun` |
| `stale_resolution` | OCR ambiguity `resolution_revision` is outdated or has been processed by another request | `resolve-ocr-ambiguity` |
| `no_ocr_dispatch` | No OCR ambiguity can be processed (not failed or canceled, or no dispatch record) | `resolve-ocr-ambiguity` |
| `ocr_dispatch_unsupported` | The provider/operation does not support binding a receipt | `resolve-ocr-ambiguity` |

The `reason` will only be added and never changed. If an unknown value is encountered, it will be treated as a "disallowed state" and the `message` will be used.
3.  **GET requests**: The same values are now added to the `GET /jobs/:id/actions` endpoint. A `disabled_code` is added to each stage (if `disabled_reason` is empty, it is `null`). `GET /jobs/:id/actions/resume` now includes a `reason_code` (if the task can be resumed, the value is `null`).
4.  **`retry-stage` and `resolve-ocr-ambiguity` request bodies**: If unknown fields are present in the request body, a `400` error is returned (the `message` is in the format ``unknown field `createNewJob`, expected one of ...``). The backend has verified that the available fields are `stage`, `mode`, `create_new_job`, `overrides`, `ambiguous_request_policy`, and `refine`.
5.  When the translation request journal is corrupted (`request_journal_corrupt`), the `can_retry` flag for translation in `GET actions` is now `false` (previously it was `true`, and clicking it would result in a 409 error).

### **Frontend changes**

*   `frontend/web/src/features/job-detail/domain/dialog/resume-actions.ts` and `page/resume.ts`: Currently, these files use regular expressions to match `409` and the English message "translation request outcome is ambiguous". This should be changed to read the `error.details.reason` from the error object. The same applies to OCR ambiguity, which should use the value `ambiguous_ocr_dispatch`.  For OCR ambiguity, use the `resolve-ocr-ambiguity` action instead of the "Accept duplicate risk" action. These changes are not necessary because the messages have not changed, and the old code will still match.
*   When checking if a task is "running", use `reason === "job_active"` instead of checking the `message`.
*   OCR ambiguity can now be detected in the default book/translation tasks (previously, OCR dispatch records were only available for child tasks named `<id>-ocr`). The `GET /jobs/{id}/reports/failure` endpoint will now return a value for `ocr_ambiguity` for these tasks, and `retry-stage` (OCR) and `rerun` will return `409 reason=ambiguous_ocr_dispatch`. `resolve-ocr-ambiguity` is available for these tasks. If the submission fails (timeout, disconnection), or the process is restarted before the receipt is written, the dispatch record will become ambiguous. No frontend changes are needed; pages that currently provide an entry point for handling OCR ambiguity will now show that entry point for these tasks.
*   Do not include unknown fields in the request body for `retryJobStage` (e.g., book metadata). Otherwise, a `400` error will be returned. The backend has verified that the only available fields are `stage`, `mode`, `create_new_job`, `overrides`, `ambiguous_request_policy`, and `refine`.
*   The branch that previously returned a `400` error when the task was running or the artifact was not available is now changed to return a `409` error.

---

## 0000. The canonical name for resuming a task is `actions/resume`, and the task view now includes `actions.resume`.

Branch: `refactor/actions-resume-canonical` (2026-10-19). No code changes required.

*   `POST /api/v1/jobs/:job_id/actions/rerun` and `actions/resume` have always been the same processing function, but the old endpoint is now marked as deprecated in the registration table. The old endpoint will continue to work, but it is recommended to use the new endpoint.
*   The task view now includes `actions.resume`: `{enabled, method: "POST", path: ".../actions/resume", url}`. The `enabled` and `rerun` properties have the same value. The `actions.rerun` property will be retained for now, but will be removed after the frontend stops using it.
*   The contract: `contracts/job-status.v1.schema.json` now includes the required `resume` property.
*   Frontend changes: The frontend code that reads `actions.rerun.url`, `actions.rerun.enabled`, and calls `rerunJob` should be updated to use `actions.resume` instead. After the frontend stops using `rerun`, the old endpoint and `actions.rerun` will be removed from the backend.

**Don't use `stages.*.progress` for post-completion review**—it only reflects an instantaneous snapshot of the currently active stage. It goes back to `null` when a stage finishes. This is intentional: `stages` answers "how is it now?", `stage_history` answers "how was it then?", two different questions, two different places.

Another approach (backfilling `stages.*.progress`) was rejected: that would show failed tasks as "translation: 30/50", looking like they are still running when they actually failed at 60%. The frontend would have to read both `state` to determine if the number represents a live or dead process.

### Event Structure

```jsonc
{ "display_stage": "ocr",              // Stage affiliation: ocr / translation / render
  "stage": "ocr_result_ready",         // Sub-stage (15 in the entire process)
  "substage": "done",
  "lane": "main",                      // main / diagnostic / background
  "stage_detail": "Paddle is parsing the file, page 4/4",   // Chinese, can be displayed directly
  "provider": "paddle", "provider_stage": "done",
  "progress": { "unit": "step", "current": 4, "total": 4, "percent": 100.0 },
  "elapsed_ms": 0,
  "raw": { "source_kind": "ocr_child" } }              // Child task event merged into parent stream
```

Sub-stages for each stage:

| Stage | Sub-stage |
|---|---|
| OCR | `ocr_submitting` → `ocr_upload` → `ocr_processing` → `ocr_result_ready` → `normalizing` |
| Translation | `translating` → `translate` → `continuation_review` → `page_policies` → `garbled_repair` |
| Rendering | `rendering` → `render_prepare` → `render_preprocess` → `render` |

### Corrected Behavior Without Code Changes

- **`stage_history` order correction.** Previously, it was `translating → finished → rendering → failed`—"finished" was in front of "rendering", making it impossible to draw a timeline in order. Now it's `translating → rendering → finished`. If you previously wrote bypass logic for this out-of-order sequence, you can remove it.
- **Inconsistent progress text is resolved.** Previously, "progress 100% · starting translation" would appear (the number comes from a durable checkpoint, while the text is the stage entry phrase), but now both are from the same source.
- **Rendering stage no longer carries the translation's progress.** When the archive was first launched, rendering and finished would carry the translation's "59/59" (which is the number of text blocks, not pages). This has been fixed.

### One Remaining Inconsistency

`stages.render.progress` often leaves a "2/3" remnant after the task is finished, while OCR/translation is `null`. This is a remnant from `background_snapshots` and not the actual rendering progress. **Always use `stage_history` for post-completion reviews** to avoid this.

---

## 0.5 Reading View: Segmented Markdown Reading using HTTP Range, No New Endpoints

Backend submission: `perf(api): markdown raw content now streamed as a file, supporting HTTP Range`

### Conclusion

The proposed `/markdown/metadata` and `/markdown/chunks` endpoints **will not be implemented**. Instead, use the existing `GET /api/v1/jobs/:job_id/markdown?raw=true` + standard HTTP `Range`.

The backend API already has 113 endpoints, and a single markdown resource consumes 3 of them. Adding two custom endpoints to do something that HTTP already defines is not worth it.

### Why Not Implement the Metadata Endpoint

Every field in it is already available in `artifacts.markdown` in the job detail:

| Proposed `MarkdownMetadataView` | Existing Location |
|---|---|
| `ready` | `artifacts.markdown.ready` |
| `total_bytes` | `artifacts.markdown.size_bytes` |
| `raw_path` / `raw_url` | `artifacts.markdown.raw_path` / `raw_url` |
| `images_base_path` / `images_base_url` | Same field |
| `chunks_path` | No longer needed |

Also, the denominator of `Content-Range: bytes 0-262143/620000` is the total number of bytes, which is obtained on the first request without even needing a pre-check.

### Why Not Implement the Chunks Endpoint

`stream_file` already implements full Range functionality (parsing headers, `206`, `Content-Range`, `Accept-Ranges`, seek + streaming). It's just that the markdown path didn't use it—it previously read the entire file into memory and returned it. Now it's integrated, and the previous full read-in is also fixed (the largest `full.md` is 620 KB).

Your reason for rejecting Range is that "splitting by bytes can split a line or multi-byte character in the middle, making it more complicated for the frontend to assemble lines." This doesn't apply in the browser: `TextDecoder(..., { stream: true })` is designed for cross-chunk sequences and is a built-in capability. The line boundary issue does require the frontend to handle it, but it's only a few lines of code.

### How the Frontend Should Use It

```js
const res = await fetch(rawUrl, {
  headers: { ...apiHeaders, Range: `bytes=${offset}-${offset + WINDOW - 1}` },
});
// 206; Content-Range: bytes <start>-<end>/<total>
const total = Number(res.headers.get("Content-Range").split("/")[1]);
const etag = res.headers.get("ETag");
```

Two things you must do yourself:

1. **Character boundaries:** Use a **single** `TextDecoder` for the entire reading process: `decoder.decode(bytes, { stream: true })` each time. **Do not** decode each chunk separately—that will cause garbled characters on cross-chunk multi-byte characters.
2. **Line boundaries:** A chunk might end in the middle of a line, splitting code blocks/table rows/formulas. Leave the remainder after the last `\n` and append it to the beginning of the next chunk for rendering.

**Version Detection:** Compare the `ETag` of each chunk (size + mtime). The main text is written entirely in one go by the pipeline, so there is currently no path that will modify it in place (re-runs/retries for queued or running tasks create new jobs; re-runs for rendering only modify the `rendered/` PDF), so the offset is stable in practice—but that's a property of the job's lifecycle, not something this endpoint guarantees. If the `ETag` changes, start from 0, otherwise, you'll get a mix of two versions, and it will happen silently. You can also use `If-Range`.

### A Few Reminders

- Images are still original relative paths in the main text (`images/...`), use `images_base_url` to resolve them. **Reuse `frontend/packages/domain/src/job/artifacts.ts`'s `resolveMarkdownAssetUrl` instead of rewriting it in a new layer**—the `while (rel.startsWith("images/"))` on line 281 is removing the double prefix (`images_base_url` already ends with `/images/`, while the main text writes `images/x.png`), missing it will result in a 404.
- Behavior remains unchanged when not using `Range`: `200` + entire file, existing callers are unaffected.
- `/markdown/document` will be preserved. But after moving the reader, it will only be used by the job-detail page, but it is valuable in two places: returning the entire main text twice (raw text + rewritten image links), and `walkdir` traversing the entire `images` directory to stat + guess the mime type for each file. **If the job-detail side can also switch to `?raw=true`, this endpoint can be removed**, reducing the markdown endpoints from 3 to 2. Whether to do it or not is up to you; the backend is ready to cooperate.

---

## 2. Favorites Blocking Deletion → Structured 409 + Clear Favorites Endpoint

> Superseded: Favorites feature will be completely removed by 2026-09, `DELETE_BLOCKED_BY_FAVORITES` and the clear favorites endpoint have already been removed on the backend (`chore/drop-favorites-errors`), and the code handling it on the frontend, including the batch delete "delete favorites along with" confirmation, have also been removed (`refactor/drop-favorites-leftovers`). Deletion now only returns 409 when there are queued or running tasks, see [Library API](library-api.md) for "deletion protection". The original record is preserved below.

Backend submission: `feat(library): Return a structured 409 when favorites block deletion, and provide an endpoint to clear favorites.`

### What Changed

When deleting a document (`DELETE /api/v1/documents/:document_id`) or deleting a library book (`DELETE /api/v1/library/books/:job_id`), if the document/book is a favorite, the 409 response body has changed from "a single Chinese sentence message" to a structured error with `error.code` and `error.details`.

Two new endpoints have also been added to clear favorites in one go.

### What the Frontend Needs to Do

**Don't extract numbers from the message using regular expressions.** The sentence will change with the wording and languages.

```jsonc
{
  "code": "DELETE_BLOCKED_BY_FAVORITES",
  "message": "document is referenced by 2 favorite(s); remove the favorites first",
  "error": {
    "code": "DELETE_BLOCKED_BY_FAVORITES",
    "http_status": 409,
    "details": {
      "scope": "document",              // or "job"
      "document_id": "6f1c…",           // job_id for scope=job
      "favorite_count": 2,
      "clear_favorites_path": "/api/v1/documents/6f1c…/favorites"
    }
  }
}
```

For both document-level and run-level deletions, **use the same error code**. This is because the frontend needs to do the same thing:

> Read `favorite_count` → Prompt the user: "This document has N favorites. Do you want to delete them all?"
> → After confirmation: `DELETE clear_favorites_path` → Retry the original deletion.

`DELETE clear_favorites_path` returns `{"data": {"deleted_count": N}}`.

Several edge cases:

- Idempotent: If the target exists but has no favorites, return `deleted_count: 0`, not an error.
- If the target does not exist, return **404**, do not confuse it with the previous case.
- `force=true` **does not bypass** the favorites protection; it only bypasses "cannot delete tasks that are running".
- Clearing favorites for a run will also clear favorites for related child tasks (because the deletion that unlocks it will also delete child tasks), so clearing it once is enough, and you won't get "retry and still 409".

See [Library Data Layer API](./library-api.md#two-boundary-cases-that-must-be-handled) for more details.

---

## 3. New `no_output_timeout_seconds` (Idle Timeout)

Backend submission: `fix(jobs): Added a timeout limit to worker output termination` followed by the idle timeout submission.

### What Changed

A new field, `no_output_timeout_seconds`, has been added to the `runtime` block when submitting a task:

```jsonc
"runtime": {
  "timeout_seconds": 1800,
  "no_output_timeout_seconds": 0    // New, 0 = disabled (default)
}
```

`timeout_seconds` is the overall execution limit and must be set to the worst-case scenario—it's normal for a large book to take hours to translate.  The problem was that a task that got stuck after writing just the first line would have to wait for those hours before being discovered.

`no_output_timeout_seconds` independently monitors whether the worker is still active: it resets the timer every time a line of stdout is received. It triggers only when the worker is completely silent.

Both will be marked as `failed` / `process_timeout` (the same handling), but the `stage_detail` is different:

| Trigger | `stage_detail` |
|---|---|
| `timeout_seconds` | `provider timeout` (the `normalizing` stage is `normalization timeout`) |
| `no_output_timeout_seconds` | `no output for {N}s` |

**This distinction is for the user to see**: The former requires adjusting the threshold or reducing concurrency, while the latter indicates that the upstream may not be sending a response.
If the frontend has a display or wording mapping for failure reasons, `no output for {N}s` needs a corresponding statement.

Negative numbers will be rejected with a 400 (`no_output_timeout_seconds must be zero (disabled) or a positive integer`); both 0 and positive numbers are allowed.

### What the Frontend Needs to Do

**No code changes are required.** However, you need to know the sequence:

When canceling an OCR task in the `normalizing` stage, the backend used to skip process termination and let it finish. As a result, the user would cancel the task, but it would still show as running until it naturally finished. Now, all cancellations terminate the process. Therefore, **immediately after canceling, you may still see a `running` status once**, because the client is polling for a state change.

If the current implementation is "cancel successful → immediately assume canceled → stop polling", there will be an inconsistency; you should continue to poll until the status actually becomes `canceled`. This inconsistency existed before the change (but was worse), just that the window is now shorter.

See [Resuming, Canceling, and OCR Ambiguity](../../api/06-Stage%20Operations/03-Resume,%20Cancel,%20and%20OCR%20Ambiguity.md) for details.

---

## Restarting After Translation Auto-Resume: Check Request Logs First (fix/translation-resume-journal-gate)

### What Changed

When the API/jobsd restarts, translation tasks that were running previously were automatically resumed, and the resuming Python would resend the in-flight requests that had not yet completed (potentially causing duplicate charges). Manual retries required user confirmation. Now, if there are requests in the request logs that have been sent but have no final state, the task will no longer be automatically resumed and will fail with `failure_code = translation_request_ambiguous`. If there are no logs or the logs are clean, it will still be automatically resumed.

### What the Frontend Needs to Do

**No code changes are required.**  When recovering from a database restore, the page needs to be refreshed, and the task list will display the state after the reconciliation. The task that failed due to this issue will have a new `failure_code`, and the existing failure popup will display the `summary` (the `failure_code` is a new value, but the frontend should handle "unknown value" by displaying `summary`). The retry button should work the same as before based on `retryable` and `GET actions`.

---

## Database Recovery: Account for Discrepancies, Set Auto-Resume Count Limit (fix/recover-after-restore-and-crash-loop)

### What Changed

1. **Database Recovery** (`POST /api/v1/backups/{id}/restore`): Tasks that were queued or running during the backup process are now restored to a state where the old PID is cleared, and they are immediately reconciled based on the restart rules: tasks with breakpoints will return to `queued` for automatic resumption, while tasks without breakpoints will fail (`failure_code = worker_process_missing`). The jobsd's health check takes over the task running in the jobsd, and it takes approximately 2.5 minutes. The request and response of the interface have not changed.
2. **Auto-Resume Count Limit:** If a translation task has been automatically resumed three times without any new progress, it will not be resumed a fourth time and will fail with `failure_code = auto_resume_limit_exceeded` (`failure_category=internal`, `retryable=true`, `resume_from=null`). The `summary` will indicate "automatic resume exceeded the limit, likely due to runtime crash," and the `recovery_hint` will suggest checking the logs and manually retrying.

### What the Frontend Needs to Do

**No code changes are required.** When recovering from a database restore, the entire page needs to be refreshed, and the task list will display the reconciled state. The `auto_resume_limit_exceeded` is a new `failure_code` value, and the existing failure popup should display the `summary` and `recovery_hint` (the frontend should prioritize the backend's `recovery_hint` over the generic one), and the retry button should behave the same as before based on `retryable` and `GET actions`.

See [Failure Structure](../../api/08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md) and [Database Backup](../../api/10-Backups/01-Database%20Backups.md) for more details.

---

## Book Image Freshness and Merged Reading with Reason (fix/library-media-freshness)

Date: 2026-10-19. The decision and rationale can be found in [Book Library Media Freshness and Merged Reading](../../ops/planning/api-reorg/20261019-library-media-freshness-and-merged-reading.md).

### What Changed

1. **Document Cover, Thumbnail, and Page Images** (`/documents/{id}/files/cover.jpg`, `thumbnail.jpg`, `pages/{page}.jpg`): After a document version change (submitted via Agent document operations), the images are re-rendered based on the new document content (previously, the cover, thumbnail, and page images were always from the old version). The response headers are now consistently set to `Cache-Control: private, max-age=0, must-revalidate` (previously, the cover and thumbnail had `private, max-age=86400`, and the page images had `private, max-age=31536000, immutable`). The `ETag` and `Last-Modified` values remain unchanged, and no 304 responses are returned. The URL remains the same.
2. **Merged Reading Virtual Task IDs** (`/documents/{id}/reading` returns `merged-<book>-<fingerprint>`): The merged reading directory is now cleaned up only when it hasn't been accessed for over a day (previously, it was cleaned up based on creation time, even if the document was being actively read). When an old ID is used to request a reading session, it now returns a `404` with a `message` of `job not found: merged-…` and an additional `error.details.reason = "merged_reading_expired"`. A standard, non-merged task that doesn't exist still returns a `404` without a `reason`.
3. **Translation Coverage** (`/documents/{id}/translation-coverage`): The number of pages reported now matches the number of pages in the original PDF document. Only older data (where the number of pages was not explicitly recorded) will be affected: the `page_count` and `segments` fields will now reflect the actual number of pages.

### Frontend Changes

- For items 1 and 3, **no code changes are required**.
- For item 2, this is optional (if not changed, the current behavior of displaying a loading failure will continue). The relevant code is in `frontend/packages/reader/src/hooks/reader-session/session-assets.ts`, specifically in the `load()` catch block (around line 455, before and after the `isStaleDocumentJobFailure` check). The old code would return a `404` only when the "book link" was missing or there was no explicit job, and would directly `failBoot` for explicit "merged-…" jobs. The new code adds a branch: if `status === 404` and `reason === "merged_reading_expired"` and `sessionJobId.startsWith("merged-")`, it extracts the book ID from the `sessionJobId` (the first 64 hexadecimal characters after "merged-"), calls `fetchDocumentReading(apiPrefix, documentId)` (in `frontend/packages/api/src/documents.ts:213`), and re-opens the reader with the new `job_id` (similar to how `ReaderNavigation.tsx` uses `buildReaderPageUrl(jobId, anchor)`). If a new `job_id` cannot be obtained (`null`), it falls back to reading the original document as a regular book. In `session-load-plan.ts`, a pure function `isExpiredMergedReading({ status, reason, sessionJobId })` can be added alongside `isStaleDocumentJobFailure` for easier testing.

## Library List Pagination and Unknown Fields (fix/library-paging-and-unknown-fields)

2026-10-22. The decision to coordinate with the calling party is documented in [Library List Pagination and Unknown Fields](../../ops/planning/api-reorg/20261022-library-list-pagination-and-unknown-fields.md).

### Changes

1. `GET /documents` now includes `limit`, `offset`, and `has_more` (present even when a `job_id` is provided, with `has_more` always being `false`). `GET /search` and `GET /documents/{id}/metadata-suggestions` now include `limit` and `has_more`. Existing fields remain unchanged.
2. For cases where the `limit` exceeds the allowed range, a `400` error is now returned (previously, this was a silent error). The allowed limits are: `/documents`: 1 to 500, `/search` and metadata suggestions: 1 to 100.
3. The `/documents` endpoint now has a secondary sort key: `document_id DESC`. This ensures that books added in the same second are not duplicated or skipped during pagination.
4. The `has_more` value for `GET /documents/{id}/jobs` is now determined by taking one more item. The `total` value remains unchanged.
5. Any unknown fields now return a `400` error: this applies to query parameters for `GET /documents`, `/search`, metadata suggestion lists, and the list of tasks for a book; also for the request body of `PATCH /documents/{id}`, `POST /collections`, `PATCH /collections/{id}` (including `parent_id`), `POST /collections/{id}/documents`, and the query parameters of `DELETE /documents/{id}`. The error message is `unknown field \`x\`, expected ... in the query string`. The `/library/books` endpoint is frozen and will not be tightened (as of 2026-10-22, it will be completely removed).

### Frontend Changes

No code changes are required: The parameters currently sent by the frontend (as reviewed in `main`, `refactor/library-shelf-to-jobs`, and `fix/collection-workspace-post`) do not trigger the new `400` error, and the largest `limit=500` (for collections pages) is within the allowed range.

| File | Current | Potential Change |
|---|---|---|
| `frontend/web/src/features/library/domain/documents/document-library-source.ts` | `hasMore = offset + documents.length < total` | Read `payload.has_more` (results will be the same) |
| `frontend/web/src/features/library/domain/documents/job-actions.ts:81` | `fetchDocumentJobs(API_PREFIX, id)` with a fixed `limit=50, offset=0`, showing only the first 50 tasks | Implement pagination based on `has_more` |
| `frontend/packages/api/src/documents.ts` | `DocumentListView` does not include `has_more` | Add `has_more: boolean`; for `fetchDocumentMetadataSuggestions`, only retrieve `suggestions` (no other changes needed) |

## Library Contracts (contracts/library-documents-v1)

2026-10-22. The proposed solution is documented in [Library Contracts](../../ops/planning/api-reorg/20261022-library-contract.md).

### Changes

1. A new contract (`contracts/library-documents.v1.schema.json`) has been created, and the generated TypeScript types are now imported from `@retainpdf/contracts/library-documents`. The following records, views, and inputs have been defined: `DocumentRecord`, `DocumentListView`, `PatchDocumentInput`, `DeleteDocumentQuery`, `DocumentDeleteResultView`, `DocumentReadingView`, `TranslationCoverageView`, `CoverageSegment`, `CoverageJobView`, `DocumentFilesView`, `DocumentMetadataSuggestionView`, `SearchQuery`, `SearchResultView`, `BlockSearchHit`, `CollectionRecord`, `CollectionListView`, `CreateCollectionInput`, `PatchCollectionInput`, `AddCollectionDocumentsInput`, `CollectionDeleteResultView`, and `CollectionDocumentRemoveResultView`. The API behavior remains unchanged; this change primarily involves documenting the existing behavior and using Rust tests to ensure consistency.
2. The `library-books.v1` specification has been updated to remove the deprecated `POST /library/books/batch-delete` endpoint and the associated types (`LibraryBatchDeleteInput` and `LibraryBatchDeleteResultView`), which were not used by the frontend (`git grep` has confirmed this in the main branch and both frontend branches). The `LibraryBookDetailView` remains in place and will be removed when the frontend stops using it (planned for 2026-10-22, see the first section).

### Frontend Changes

No code changes are required. The existing hand-written types can be gradually replaced with the types generated from the contract (using `import type { … } from "@retainpdf/contracts/library-documents"` in `frontend/packages/api` and `frontend/web`, which already depend on `@retainpdf/contracts`).

| File | Current (Hand-written) | Change To |
|---|---|---|
| `frontend/packages/api/src/documents.ts` | `DocumentRecord = Record<string, any> & {…}` | `DocumentRecord` |
| Same | `DocumentListView` (without `has_more`) | `DocumentListView` |
| Same | `DocumentMetadataEvidence`, `DocumentTitleCandidate`, `DocumentMetadataSuggestion` | `DocumentMetadataEvidenceView`, `DocumentTitleCandidateView`, `DocumentMetadataSuggestionView` |
| Same | `CreateDocumentMetadataSuggestionInput`, `ApplyDocumentMetadataSuggestionInput` | Same name |
| Same | `DocumentReadingView` | Same name |
| Same | `TranslationCoverageSegment`, `TranslationCoverageJob`, `TranslationCoverageView` | `CoverageSegment`, `CoverageJobView`, `TranslationCoverageView` (`note`, `kept_origin_blocks`, `kept_origin_blocks_supplied`, `failure_summary`, and `error_head` are always provided by the backend and can be removed from the optional properties) |
| `frontend/packages/api/src/collections.ts` | Six functions return `Promise<any>` | `CollectionListView`, `CollectionRecord` (for create, update, and add book), `CollectionDeleteResultView`, `CollectionDocumentRemoveResultView` |
| `frontend/packages/api/src/search.ts` | `searchLibrary` returns `Promise<any>` | `SearchResultView` |
| `frontend/web/src/features/collections/domain/controller.ts:17` | `CollectionRecord` (with many optional fields) | `CollectionRecord` |
| `frontend/web/src/features/library/ui/island/index.ts:25` | `LibrarySearchHit` | Can be derived from `BlockSearchHit` |

Note:

- The `DocumentRecord.active_version_id` field is not present when the field is absent, so it's optional in the type definition. The `authors_json`, `year`, `doi`, and `last_opened_at` fields have no functionality (they are always `"[]"`, `null`, `""`, and `null`, respectively) and should not be displayed.
- The `PatchDocumentInput.reading_status` and `DocumentRecord.reading_status` fields are `"unread" | "reading" | "done"`, and the `title_source` field is `"filename" | "pdf_metadata" | "ocr" | "user"` (the hand-written type includes an extra `"ai"` value, which is not supported by the backend).
- When a collection is deleted, the API returns `{ deleted: true }`, and when a book is removed from a collection, the API returns `{ removed: true }`. These are two different shapes of the same Rust type and are now separated into two distinct types in the contract.

---

## OCR Provider Options: Client and Server Separation (fix/ocr-server-owned-options)

2026-10-22. The audit A2 guidelines and user decisions are documented in [OCR Provider Options: Client and Server Separation](../../ops/planning/api-reorg/20261022-separate-OCR-provider-options-for-client-and-server.md).

| Location | Previously | Now | Frontend Changes |
|---|---|---|---|
| `POST /api/v1/jobs`, `/documents/{id}/translate`, `/ocr`, `retry-stage`: `overrides.ocr.options` | `ocr.options.command` and `raw_provider` were directly merged into the server configuration, and the `command` was executed by the pipeline. | `400` error: `ocr.options.<key> is server-owned; …` | No changes: The frontend does not send `ocr.options`. It only sends `provider`, `credential_ref`/token, `model_version`, `language`, `page_ranges`, and Paddle's `paddle_api_url`. |
| `GET /api/v1/providers/ocr`: `options.<key>` | No `client_settable` property; `local.command` and `raw_provider` provided the default values in the configuration. | Each option now has a `client_settable` property (only added); if `false`, the `default` value is always `null`. | No changes: The frontend uses a hardcoded `platform/config/providers.ts` file and does not call this endpoint. It can be updated to use it in the future; the contract is in `@retainpdf/contracts/ocr-providers`. Options with `client_settable: false` should not be made into input fields. |
| `frontend/web/scripts/frontend-status-smoke.mjs`: `--ocr-options` | Allowed passing `{"command": …}` to run local OCR. | Returns a `400` error if `command`/`raw_provider` is present. | The smoke test script, when running local OCR, should configure the backend with `RETAIN_LOCAL_OCR_COMMAND` (or `ocr_providers.json`) instead of passing `command`/`raw_provider`. The `--ocr-options` flag should only be used for client-configurable options (e.g., Paddle's `{"transport":"official_cli"}`). The help text "local requires a configured command" can be updated to say "local commands are configured on the backend." |

## Credential Handling: No Plaintext, Credential API Rules, and `/ready` Envelope (fix/credentials-no-plaintext)

2026-10-22. The approach and tradeoffs are documented in [Credentials: No Plaintext and Internal APIs](../../ops/planning/api-reorg/20261022-never-return-credentials-in-plaintext-and-internal-interfaces.md).

### Changes

| Endpoint | Previously | Now |
|---|---|---|
| `GET /api/v1/credentials?include_values=true` | Returns `200` with each credential including the `secret` in plaintext. | Returns `400` (``unknown field `include_values` … in the query string``).  Without the `include_values` parameter, it returns `200` as before, but no endpoint returns the `secret` field. |
| `GET /api/v1/credentials` with other query parameters | Parameters are ignored. | Returns `400`. |
| `PUT /api/v1/credentials/{credential_ref}` with a different `kind` | The credential type is changed. | Returns `400`. The credential is not modified. If the same `kind` is provided (case and whitespace are considered), the request proceeds as normal. |
| Credential `409` errors | `error.details` is `{}`. | Adds a `reason` property: `credential_in_use`, `credential_revision_conflict`, `credential_vault_revision_conflict`. The top-level `code` and `error.code` remain unchanged. |
| `GET /ready` when not ready | Returns `code: 0` and `message: "ok"`. | Returns `code: 50300` and `message: "not ready"`, with an additional `error` object (`SERVICE_UNAVAILABLE`). The `data` object remains unchanged. |
| `GET /health` when task count cannot be read | `queue_depth` and `running_jobs` are `0`. | Returns `null` (normally, these values are numbers). |
| `POST /api/v1/internal/model/jobs/{job_id}/capability` | A capability token for the model executor is sent. | Returns `404`. This endpoint has been removed. The frontend does not call it. |

### Frontend Changes

No functional changes are required:  A `git grep` search confirms that the frontend does not use the `include_values` parameter (the `createCredentialVault` function is not called and was not referenced in 2026-09-16), and the `kind` parameter sent in `PUT` requests is the same as before.  The `/ready` endpoint is only checked for the status code.  The following dead code can be removed:

| File | Current | Change To |
|---|---|---|
| `frontend/packages/api/src/credentials.ts:16` | `CredentialMetadata` includes `secret?: string`. | Remove the `secret?: string` property (the backend will no longer provide it). |
| `frontend/packages/api/src/credentials.ts:81-82` | `listCredentials(apiPrefix, { includeValues = false } = {})` includes `?include_values=true` when `includeValues` is true. | `listCredentials(apiPrefix)` without any parameters (passing parameters will result in a `400` error). |
| `frontend/packages/api/dist/credentials.{js,d.ts}` | Build artifacts from the above. | Rebuild. |
| `frontend/web/tests/credentials/mineru.test.mjs:171`, `frontend/web/tests/home/credentials-dialog-component.test.mjs:315` | Comments mention `?include_values=true`. | Change the comment to "this parameter is no longer supported by the backend." |

Two additional decisions are left to the frontend team:

- The settings page states "The key only exists in this browser," but inline keys used when creating tasks are imported into the credential store by the backend. The tasks remain on the server (the timing of this import can be found in [Credentials](../../api/14-Credentials/01-Credentials.md#建任务时内联的密钥)). Should a "clear server-stored key" option be added to the settings page (which would involve `GET /credentials` and `DELETE /credentials/{credential_ref}`)?
- The `409` errors for credentials can now be branched based on the `error.details.reason` property. The existing code in `frontend/packages/api/src/credentials.ts:75` for reading the top-level `code` will continue to work.

## Single-Mode Origin Checks (fix/single-mode-origin-checks)

2026-10-22. The audit third section 6 describes the user decision to "tighten" the checks. The rules are documented in [API Total Entry Point 1.1](../api/index.md#11-单机模式的来源和主机), and the solution is documented in [Single-Mode Origin and Host Checks](../../ops/planning/api-reorg/20261022-single-machine-origin-and-host-validation.md).

### Changes

| Endpoint | Previously | Now |
|---|---|---|
| POST /api/v1/jobs, /documents/{id}/translate, /ocr, retry-stage | `overrides.ocr.options` could contain `ocr.options.command` or `raw_provider`. | Returns a `400` error. |
| GET /api/v1/providers/ocr | No `client_settable` property. `local.command` and `raw_provider` provided default values. | Each option now has a `client_settable` property (only added). If `false`, the `default` value is always `null`. |
| frontend/web/scripts/frontend-status-smoke.mjs `--ocr-options` | Allowed passing `{"command": …}` to run local OCR. | Returns a `400` error if `command`/`raw_provider` is present. |
| GET /ready | When not ready, returned `code: 0` and `message: "ok"`. | Returns `code: 50300` and `message: "not ready"`, with an additional `error` object (`SERVICE_UNAVAILABLE`). The `data` object remains unchanged. |
| GET /health | When task count could not be read, `queue_depth` and `running_jobs` were `0`. | Returns `null` (normally, these values are numbers). |
| POST /api/v1/internal/model/jobs/{job_id}/capability | Sent a capability token for the model executor. | Returns `404`. This endpoint has been removed. The frontend does not call it. |

### Frontend Changes

No functional changes are required. A `git grep` search confirms that the frontend does not call any endpoint that will trigger the new `400` error, and the largest `limit=500` (for collection pages) is within the allowed range.

| Area | Previously | Currently |
|---|---|---|
| Single CORS | `CorsLayer::permissive()`: Returns `Access-Control-Allow-Origin: *` for any origin. | Only returns CORS headers for: localhost (`127.0.0.0/8`, `[::1]`, any port), pages on the same host as the API but with different ports, and origins listed in the `RUST_API_ALLOWED_ORIGINS` environment variable. Returns the origin itself (not `*`), and includes `Vary: origin`. Requests from other origins are still processed, but no CORS headers are returned (no 403). `null` and `file://` origins are not allowed. |
| Preflight Requests | All preflight requests were allowed. | Preflight requests now return the expected CORS headers for the method and request headers (e.g., `X-API-Key`, `Content-Type`, `Range`). |
| CORS-Enabled Response Headers | All headers (`*`) were exposed. | Remains the same: all headers are exposed (`Content-Disposition`, `Content-Range`, `ETag`, `Accept-Ranges`, `Content-Length`, etc.). `Allow-Credentials` is not included because the frontend does not currently send credentials. |
| WebSocket Endpoint `ws(s)://…/api/v1/ai/terminal` | Only the API key is checked. | If the `Origin` header is present and not in the allowed list, a HTTP 403 error is returned (`error.code = "FORBIDDEN"`). Requests without an `Origin` header (e.g., from the command line) still only check the API key. |
| AI Service `/v1/fx/terminal` (41100) | Only the API key is checked. | Requests with an `Origin` header are rejected. The frontend always uses the first CORS rule, so the `Origin` header is not sent to this endpoint. |
| `Host` Header | Not checked. | When the backend listens on a loopback address (default for development, desktop version), if the `Host` header is not `localhost`, an IP address, or a hostname listed in `RUST_API_ALLOWED_HOSTS`, a `403 request host is not allowed` error is returned (including for `/health`). When listening on a non-loopback address (e.g., Docker, development stack with a different API key), the `Host` header is checked against the allowed list. |

### Verified Calling Environments (No Changes Required)

*   **Development Stack:** Page at `http://127.0.0.1:40001` / `http://localhost:40001` → API at `:41000`. This is a loopback origin. Pages and the API are on the same host, but with different ports, and both are allowed. The `serve_same_origin.py` script forwards requests, and the backend receives `Host: 127.0.0.1:41000` and the page's `Origin`. The request is forwarded as-is. If the origin is not in the allowed list, only the CORS headers are omitted, and the browser treats it as the same origin (no impact). WebSocket connections still directly connect to `apiBase`.
*   **Desktop Gateway:** Page at `http://127.0.0.1:<gateway_port>`. The `/api/*` path is forwarded, and the `Host` header is removed and replaced by Node with `127.0.0.1:<backend_port>`. WebSocket connections directly connect to `apiBase` (`http://127.0.0.1:<backend_port>`) with an `Origin` header of `http://127.0.0.1:<gateway_port>`. This is a loopback origin and is allowed. Readiness and health checks are enabled on `http://127.0.0.1:<port>/health`.
*   **Docker:** The NGINX web container uses same-origin proxying. The `Host` header is forwarded as-is using `Host $http_host`. The backend listens on `0.0.0.0` and does not check the `Host` header. Container health checks are available at `http://127.0.0.1:41000/ready` and `http://127.0.0.1/health`.
*   **AI Service, `retainpdf-agent`, CLI:** The default `apiBase` and the probes used by `dev.sh` / `dev_stack.py` all use `127.0.0.1`. IP addresses are allowed.

### Desktop Shell Fallback to `file://` (Implemented in `fix/desktop-gateway-origin`)

When the gateway fails to start, the desktop shell falls back to serving a `file://` page. (Tested with Electron 44.4.3): In this case, `fetch` does not include an `Origin` header and does not send a preflight request. It falls back to the "no `Origin`" behavior, which only checks the API key. However, WebSocket handshakes include an `Origin: file://` header, which is rejected by the backend (`file://` and `null` origins are not allowed). The frontend has implemented a fix in `fix/desktop-gateway-origin`: if the gateway port is unavailable, it falls back to port 0. When falling back to `file://`, it uses `session.webRequest.onBeforeSendHeaders` to change the `Origin` header to `http://127.0.0.1` for requests to the local `apiBase`.

### Other

*   Comment on line 89 in `frontend/packages/api/src/internal/runtime.ts` incorrectly states "current backend is `CorsLayer::permissive()`". This should be updated. It does not affect behavior.

## Provider Key Validation: Timeouts, Redirects, Unknown Fields (fix/provider-probes)

2026-10-22. See [Provider Probing and Usage](../../ops/planning/api-reorg/20261022-provider-probing-and-usage.md) for the solution and [Provider Validation API](../../api/08-Debugging%20and%20Diagnostics/05-Provider%20Validation.md) for interface details.

### Changes

| Endpoint | Previously | Currently |
|---|---|---|
| `POST /providers/mineru/validate-token` | Invalid, expired, or timed-out tokens returned `provider_error` ("Failed to complete MinerU validation, please try again"). | Differentiated errors: `unauthorized`, `expired`, `network_error`. The provider returns a 3xx redirect, which is treated as `redirected`. |
| `POST /providers/{mineru,paddle}/validate-token` | 120-second timeout (Paddle had 3 retries), frontend gave up after 30 seconds. | All four endpoints share a 20-second timeout (`RUST_API_PROVIDER_PROBE_TIMEOUT_SECS`), with no retries. |
| Four validation endpoints | Followed redirects (the key was passed to the redirect target). | Do not follow redirects. Return `status: "redirected"` and `ok: false`. |
| Four validation endpoints | Ignored unrecognized fields in the request body. | Return a 400 error with a `message` containing the field name. |
| Four validation endpoints (single machine) | Returned a 400 error if `base_url` was `127.0.0.1`, `localhost`, or an internal IP address. | Now correctly detects these addresses. Multi-user environments remain unchanged. |
| Four validation endpoints | `provider_message` was not truncated. | Limited to 500 characters, with `…` appended if it exceeds the limit. |
| `GET /usage` and other usage endpoints | A malformed timestamp in the ledger could cause a 500 error. | The malformed row is still included in the total count, but not in the `by_month` breakdown. |

### Frontend Changes

No code changes are required. The fields and addresses have not changed. The following fields are recognized: `mineru_token`, `paddle_token`, `base_url`, `api_key`, `base_url`, `model`, `api_protocol`, and `api_key`, `base_url` (for balance).

*   The `status` field now includes the value `redirected`. Display this in the summary section.
*   Optionally, update the comments in `frontend/packages/api/src/providers.ts:4-6` to reflect that the backend timeout variable is now called `RUST_API_PROVIDER_PROBE_TIMEOUT_SECS` (20 seconds, shared by all four endpoints; the old name `RUST_API_DEEPSEEK_PROBE_TIMEOUT_SECS` is no longer used).
*   Once contracts are available (`provider-probe.v1`), replace the `Promise<any>` types for the four functions with the contract type. This has not been implemented yet.

## Backup and Sync: Detached from Requests, 409 with Reason, `last_restore` (fix/backup-sync-detached)

2026-10-22. See [Backup and Sync Detached from Requests](../../ops/planning/api-reorg/20261022-backup-restore-and-sync-outside-the-request.md) for the solution.

### Changes

1.  `GET /api/v1/backups` (and the `status` field in the restore and delete responses) now includes `last_restore`: the result of the most recent restore attempt (regardless of success or failure). If no restore has been attempted or the service has been restarted, it is `null`. Fields: `backup_id`, `ok`, `safety_backup` (can be `null`), `reason`, `error`, `started_at`, `finished_at`. If a restore request is interrupted (e.g., the user closes the settings page), the restore still completes, and this information is used to display the result after a refresh.
2.  `409` errors when restoring a backup now include `error.details.reason`: `restore_blocked` (a task is running), `backup_damaged`, or `backup_newer`. **Bad backups and backups from newer versions are now returned as 409 instead of 400.** The `409` error for when `POST /sync/run` is disabled now includes `sync_disabled` or `sync_not_configured`. The `message` for `sync_not_configured` has been updated to "Sync is enabled, but the sync location has not been configured."
3.  Unknown fields in the request body of `PUT /api/v1/sync` and `POST /api/v1/sync/test` now return a 400 error (previously ignored). `PUT /sync` requests that fail validation do not change any data.
4.  `POST /sync/test` now returns a conclusion faster: each request takes 10 seconds with no retries, for a total of 60 seconds. Timed-out requests return an `error` with the message "Test connection timeout: No result within 60 seconds."
5.  If an immediate backup request is interrupted, the `running` status reverts to `false` (previously, it remained `true`, disabling the "Initiate Backup" button).

### Frontend Changes

No code changes are required. The following has been verified:

*   `frontend/packages/api/src/backups.ts:38-50` and `sync.ts:76-88` only read the `message` in the `readEnvelope` function and do not check the status code. After the change from 400 to 409, the error message remains the same ("This backup is corrupted and cannot be restored: …", "This backup is from a newer version of the program…"). `frontend/web/tests/backup/backup-panel.test.mjs:62` already simulates a 409 response.
*   The `PUT /sync` requests sent by `SyncSettingsPanel.tsx` (`save({ folder, transport })`, `save({ device_name })`, `save({ enabled })`, `davPayload()`) and the `POST /sync/test` request (`davPayload()`) only include known fields. The CLI also only sends known fields (`backend/cli/src/cmd/sync.rs`).

Optional changes:

| File | Current | Possible Change |
|---|---|---|
| `frontend/packages/api/src/backups.ts` `BackupStatus` | Does not include `last_restore` | Add `last_restore: { backup_id: string; ok: boolean; safety_backup: string | null; reason: string | null; error: string | null; started_at: string; finished_at: string } | null` |
| Same as above | The restore request fails (network interruption) only displays an error. | After a refresh, check `last_restore`: If `ok` is true, display a message indicating that the restore was successful and show the `safety_backup` information. If it failed, display the `error` information. |

## Glossary: Rerun Uses Current Table, `PUT` Preserves Missing Fields, Remove Import (fix/glossaries-rerun-and-put)

2026-10-22. See [Glossary Rerun and Complete Replacement](../../ops/planning/api-reorg/20261022-rerun-glossary-and-replace-entire-file.md) for the solution. The interface behavior has not changed.

### Changes (Frontend Remains Functional Without Changes)

1.  When rerunning or re-trying a phase, new tasks are parsed using the **current** glossary, including any inline entries. The old table for the original task is deleted (409), and a `glossary_missing` error is returned (previously 404). The `glossary_disabled` 409 has been removed.
2.  Missing `description`, `source_lang`, `target_lang`, and `enabled` fields in a `PUT /glossaries/:id` request are preserved with their original values (previously, they were cleared, and `enabled` was reset to `true`). The `name` and `entries` fields are still required, and missing them will return a 422 error. The optional `expected_updated_at` field will return a 409 error with the `glossary_changed` reason if the glossary has been modified elsewhere. A `PUT` request for a deleted glossary returns a 404 (it will not be recreated).
3.  If the `translation.glossary_id` field points to a non-existent or disabled glossary when creating a task, a 400 error is returned (previously, a 404 was returned for a non-existent glossary, and a disabled glossary was still used). The dropdown has already been filtered to exclude deleted glossaries. Disabled glossaries are still listed in the dropdown, but selecting them will now return a 400 error.
4.  Duplicate keys are now identified as (original term, context) instead of just the original term. Exact duplicates, including different cases, are now included. The `parse-csv` response now includes `duplicate_count`.
5.  The CSV parser now includes row numbers in error messages (e.g., `row 3: …`). It can now parse tab-separated text (e.g., from Excel). Exported files include a BOM, and the `Content-Disposition` header. Cells starting with `= + - @` have a single quote added before them.
6.  Unrecognized `level`/`match_mode` fields in JSON glossary entries return a 400 error. Invalid regular expressions also return a 400 error. The `context` field is limited to 500 characters. The frontend only sends valid values, so it is not affected.
7.  `GET /glossaries` now returns a 400 error for unrecognized query parameters. An empty query string (`?q=`) no longer returns an empty list. The frontend does not send any query parameters, so it is not affected.
8.  The `POST /api/v1/glossaries/import` endpoint has been removed (not used by the frontend).

### Frontend Changes

| File | Current | Possible Change |
|---|---|---|
| `frontend/web/src/features/glossaries/domain/glossaries-store.ts:44-50` | `GlossaryEntryRow` does not include `context` | Add `context: string` |
| Same as above `:135-143` ( `normalizeEntryForRow`) | The `context` field is dropped when reading details | `context: entry.context || ""` |
| Same as above `:171` ( `readEditorPayload`) | `context: ""` is hardcoded | `context: \`${row.context || ""}\`.trim()` (the editor can initially hide this column, but the value should be preserved when saving) |
| `frontend/web/src/features/ingest/domain/workflow/glossary-options.ts:47` | The `fetchGlossaries(apiPrefix)` function fetches all glossaries | The dropdown should only list enabled glossaries: `GET /glossaries?enabled=true` (add an optional query parameter to `frontend/packages/api/src/glossaries.ts:6`'s `fetchGlossaries` function) |
| `frontend/web/src/features/glossaries/ui/GlossaryImportPanel.tsx:21` | Placeholder: `Original Term, Translation, Type, Match Mode, Notes` (if no header row, the backend parses it as `Original Term, Translation, Notes`, treating the third column as notes) | Change to `Original Term, Translation, Notes`, or add a prompt: "Write the header row: Original Term, Translation, Type, Match Mode, Notes" |
| `frontend/web/src/features/glossaries/domain/controller.ts:192` (optional) | `PUT` requests without the version | Include the `updated_at` field from the details to as the `expected_updated_at`. If a 409 error occurs and the `reason` is "glossary_changed", display a message: "The glossary has been modified elsewhere; please refresh the page before making changes." |
| Rerun/retry failure messages (optional) | Only display the `message` | If `reason === "glossary_missing"`, display the message: "The glossary has been deleted; please select a different glossary and try again." |

## Phase 1a: Add `client_name` to Existing Endpoints (contracts/client-names-phase1a)

2026-10-22. The decision and list are in [Add `client_name` to Existing Endpoints](../../ops/planning/api-reorg/20261022-add-function-names-to-contract-phase-1a.md). The interface behavior has not changed.

## Phase 1a: Frontend Manifest

1.  The frontend manifest (version 1a) contains 16 entries, all listed with the `client_name`. The `transport` is set to `"json"`. These include: `listJobs`, `getJob` (job-status), `createJob` (create-job), `deleteJob` (library-books), `listJobDatasets`, `getJobDataset` (job-data), `listJobEvents` (job-events.v2), `listJobFiles`, `getLiveLayout`, `getLivePage`, `getReaderMarkdown`, `getReaderMetadata`, `getReaderRegions` (reader-data), `getUsageSummary`, `getDocumentUsage`, and `getJobUsage` (token-usage).
2.  The `GET /api/v1/jobs` endpoint, originally present in `library-books.v1`, is removed. This removes the need for naming it (and prevents duplication). The `JobListView` and `ListJobsQuery` components no longer export from `@retainpdf/contracts/library-books`. The generator uses `client_name` to determine endpoints and avoids generating duplicate entries.
3.  `progress/pages/:page` is zero-indexed and corresponds to the `page_idx` returned.
4.  The `query` parameter for `getJobDataset` was previously a descriptive text that caused the generator to throw errors. It is now a typed `JobDatasetQuery` from `@retainpdf/contracts/job-data`.  The fields `fields`, `group_by`, `sort`, `offset`, and `limit` are named. Other keys are used for equality filtering (indexed signature: `string | number | boolean | undefined`), allowing direct transmission of objects like `{ group_by: "reader_item_id", limit: 1000 }`.

| Action                                   | Location                                    |
| ---------------------------------------- | ------------------------------------------- |
| Replace handwritten task, reader, and usage requests with generated functions | `frontend/packages/api/src/` in files related to jobs, reader, and usage |
| (Optional) Change the type imports for `JobListView` and `ListJobsQuery` from `@retainpdf/contracts/job-status` (allowing the backend to remove the duplicate `GET /jobs` in `library-books.v1`) | Locations in `frontend/` that import from `@retainpdf/contracts/library-books` |

## Phase 1b: Job Actions and Reports (contracts/phase1b-job-actions-reports)

2026-10-22. See [Contract Phase 1b: Job Actions and Reports](../../ops/planning/api-reorg/20261022-Contract-Phase-1b-Job-Actions-and-Reports.md). The API behavior remains the same; this phase adds contracts. Translations of article entries and book translations/OCR/task lists are in a separate branch.

1.  Two new contracts are imported from new sub-paths:

    | Import                             | Endpoint (`client_name`)           | Main Type(s)                                                                 |
    | ---------------------------------- | --------------------------------- | ---------------------------------------------------------------------------- |
    | `@retainpdf/contracts/job-actions` | `listJobActions` (`GET actions`), `cancelJob` (`POST actions/cancel`), `resolveOcrAmbiguity`, `getResumePlan` (`GET actions/resume`), `resumeJob` (`POST actions/resume`), `retryJobStage` | `StageActionsView`, `StageRetryActionView`, `LastRefineView`, `JobResumePlanView`, `JobSubmissionView`, `RetryStageRequest`, `RetryStageSubmissionView`, `ResumeJobInput`, `OcrAmbiguityResolutionRequest`, `OcrAmbiguityResolutionView`, `ActionBlockReason` |
    | `@retainpdf/contracts/job-reports`  | `getFailureReport` (`GET reports/failure`), `getQualityReport` (`GET reports/quality`), `listQualityItems` (`GET reports/quality/items`), `getTranslationReport` (`GET reports/translation`) | `JobDiagnosticsView`, `OcrAmbiguityView`, `QualitySummaryView`, `QualityItemsQuery`, `QualityItemsView`, `QualityItem`, `TranslationDiagnosticsView` |

    The original schema is located at `@retainpdf/contracts/job-actions.v1.schema.json` and `job-reports.v1.schema.json`.

2.  Error codes (the full text is in the `note` section of each endpoint):
    *   Rejections always return 409. The `error.details.reason` contains the value of `ActionBlockReason`. Do not parse the text; use the value from the branch.
        *   `job_not_active` for cancellations.
        *   `job_active`, `artifacts_missing`, `model_executor_unsupported`, `ambiguous_ocr_dispatch`, `request_journal_corrupt`, `ambiguous_translation_request`, `stale_resolution` for resuming.
        *   `translations_not_owned` is added for retries.
        *   OCR ambiguity handling includes `job_active`, `no_ocr_dispatch`, `stale_resolution`, and `ocr_dispatch_unsupported`.
    *   400 errors for incorrect requests (unrecognized fields, incorrect `retry-stage` stage, incorrect `create_new_job` / `refine` combinations, incorrect `quality/items` `kind` and `limit`).
    *   404 for missing translation reports (`error.details.reason=not_ready`). Other report endpoints return 200, with `null` or an empty list for the missing section.
    *   402 (PAGE\_QUOTA\_EXCEEDED) is returned when resuming, retrying, or handling OCR ambiguities in multi-user mode when there are insufficient page quotas for a new task. `error.code=PAGE_QUOTA_EXCEEDED`.

3.  Notes on when to pay attention when replacing handwritten types with generated types (in `frontend/packages/api/src/`):

    | File            | Current Handwritten                                 | Contract                                                                        |
    | ---------------- | -------------------------------------------------- | ------------------------------------------------------------------------------- |
    | `jobs-actions.ts` | `JobStageRetryActionView`: `reason`, `disabled_reason`, `will_reuse`, `will_rerun`, `danger` are optional | All are required; `action` is `null` when a retry is not possible; added `disabled_code` (`ActionBlockReason \| null`); `action.body` is `RetryStageRequest` |
    | `jobs-actions.ts` | `LastRefineView`: `mode`, `escalated_count`, `escalated` are optional | All are required (empty string/0/empty array for older reports); |
    | `jobs-actions.ts` | `JobDiagnosticsView`: only `failure_code` and `ocr_ambiguity` are present, with the rest as `[key: string]: unknown` | All fields are present; `render_diagnostics` and `translation_request_recovery` cause the entire key to not appear if missing |
    | `jobs-actions.ts` | `fetchResumePlan`, `resumeJob`, `cancelJob`, `retryJobStage` return `any` | `JobResumePlanView`, `JobSubmissionView`, `JobSubmissionView`, `RetryStageSubmissionView` |
    | `jobs-actions.ts` | `resumeJob` body is `Record<string, unknown>`      | `ResumeJobInput`: only four key fields for `overrides.translation`; 400 for anything else |
    | `quality.ts`      | `QualitySummaryView.layout.min_scale`, `min_final_font_size` are `number`; `refine.qa_before`, `qa_after` are required | `number \| null`; `QaSnapshot \| null` |
    | `quality.ts`      | `QualityItem.page` is `number`, `translation_item_id` and `reason` are optional | `page` is `number \| null`; `translation_item_id` and `reason` are required; `scale` and other similar fields can be `null`; added `attempts` |
    | `quality.ts`      | `QualityItemsView` does not have `has_more`          | Has `has_more`                                                                  |
    | `translation-debug.ts` | `fetchTranslationDiagnostics` returns `any`       | `TranslationDiagnosticsView` (`summary` is a pipeline diagnostic file, `{[k]: JsonValue}`); the contract does not expand it |

4.  Parameters sent by clients are now defined in the contracts: `cancelJob` sends `{}` (the backend doesn't read the request body); `resumeJob` defaults to sending `{}`; `retryJobStage` sends only `stage`, `mode`, `create_new_job`, `overrides`, `ambiguous_request_policy`, and `refine`; `resolveOcrAmbiguity` sends `resolution` and `resolution_revision` along with the response fields; `fetchQualityItems` sends `kind`, `offset`, `limit`, and optionally `page` and `severity`.

## Phase 1b: Translations and Book Tasks in Contracts (contracts/phase1b-translations-documents)

2026-10-22. See [Contract Phase 1b: Translations and Book Tasks](../../ops/planning/api-reorg/20261022-Contract-Phase-1b-Translations-and-Book-Tasks.md). The API behavior remains the same; this phase adds contracts and types.

| Function Name      | Method, Endpoint                         | Type Import                               | Returns                       | Request                                  |
| -------------------- | ---------------------------------------- | ----------------------------------------- | ----------------------------- | ----------------------------------------- |
| `listTranslationItems` | `GET /api/v1/jobs/:job_id/translations` | `@retainpdf/contracts/translation-revisions` | `TranslationDebugListView`    | Query: `ListTranslationItemsQuery`        |
| `getTranslationItem`   | `GET /api/v1/jobs/:job_id/translations/:item_id` | Same as above                              | `TranslationDebugItemView`    | —                                         |
| `replayTranslationItem` | `POST /api/v1/jobs/:job_id/translations/:item_id/replay` | Same as above                              | `TranslationReplayView`       | No request body                         |
| `listDocumentJobs`      | `GET /api/v1/documents/:document_id/jobs` | `@retainpdf/contracts/library-documents`    | `DocumentJobListView`         | Query: `ListDocumentJobsQuery` (only recognizes `limit` and `offset`) |
| `translateDocument`    | `POST /api/v1/documents/:document_id/translate` | Same as above                              | `JobSubmissionView`           | `CreateJobInput`                          |
| `ocrDocument`          | `POST /api/v1/documents/:document_id/ocr`   | Same as above                              | `JobSubmissionView`           | `CreateJobInput`                          |

Important notes:

1.  **402 Page Quota (only in multi-user mode):** `{"code": "PAGE_QUOTA_EXCEEDED", "message": "Not enough page quota: …", "error": {"code": "PAGE_QUOTA_EXCEEDED", "http_status": 402, "details": {"required_pages": 3, "balance": 2}}}`. The top-level `code` is a string, not a number. Use `error.code` to recognize it (this is how `pageQuotaErrorFromPayload` currently works). No tasks are created on rejection.
2.  OCR reuse errors (404 `OCR_JOB_NOT_FOUND`; 409 `OCR_JOB_NOT_SUCCEEDED`, `OCR_ARTIFACT_NOT_REUSABLE`, `OCR_ARTIFACT_MISSING`, `OCR_PAGE_COVERAGE_MISMATCH`) also have a top-level string `code`. There are also `reason` and `can_fallback_to_ocr` fields, which are present in both the top-level and `error.details` (already read in both `documentRequestError`).
3.  `CreateJobInput` is the same as in `@retainpdf/contracts/create-job` (copied verbatim; tests are locked). The types can be used interchangeably.
4.  `JobSubmissionView` does not have `document_id` (the fallback `result.document_id || documentId` in `use-book-detail-*.ts` should remain). `sibling_job_ids` only appear when a translation is split into multiple tasks. Book task list entries are `JobListItemView` (same as `GET /jobs`) and **do not** have `ocr_reused`. The optional `DocumentJobSummary.ocr_reused` field is only available in the result, not in the list.
5.  The translation item list is 200 (empty list) when the task has not yet produced a translation list. 404 indicates that the task does not exist (`fetchTranslationItems` can remove the fallback to an empty list, but the decision to keep or remove it should be made by the frontend). For individual items and replaying, 404 with `error.details.reason = "not_ready"` indicates that the list has not yet been generated. `item` and `payload` are the original entries and the output from the development script, and are open objects. Replaying runs the model synchronously for a maximum of 300 seconds. Failures (script errors, timeouts) return 500; model invocation errors still return 200, with `payload.replay_error` containing the reason. Merged virtual tasks (`merged-…`) return 409 `TRANSLATION_REVISION_CONFLICT` and `reason: read_only_job` when replayed.
6.  After the generator merges the code, new files will be generated in `src/generated/`: `translation-revisions.ts` (3 functions) and `library-documents.ts` (3 functions).

| Action                                   | Location                                    |
| ---------------------------------------- | ------------------------------------------- |
| Replace handwritten functions with generated ones, keeping thin wrappers for Chinese errors and 404 fallbacks | `frontend/packages/api/src/translation-debug.ts`, `documents.ts` (`fetchDocumentJobs`, `translateDocument`, `ocrDocument`) |
| Replace handwritten `DocumentJobSubmissionView`, `DocumentJobsView`, and `DocumentJobSummary` with contract types | `frontend/packages/api/src/documents.ts` |

## Phase 1b: Add `include_live_stage` to Task List Contract (contracts/list-jobs-include-live-stage)

2026-10-23. See [Add `include_live_stage` to Task List Contract](../../ops/planning/api-reorg/20261023-Add-include-live-stage-to-Task-List-Contract.md). API behavior remains the same.

*   `include_live_stage?: boolean` is added to the `ListJobsQuery` in `job-status.v1` and `library-books.v1`: `false` only reads the task summary from the library, without importing event history; omitting or setting to `true` retrieves the complete live stage.
*   The frontend needs to: regenerate `frontend/packages/api/src/generated`; the wide-type variable used to bypass redundant property checks when calling `listJobs` for recent and task center tasks can be removed and replaced with a direct transmission of `{ ..., include_live_stage: false }`.

## Remove Duplicate Task List from `library-books.v1` (contracts/library-books-drop-duplicate-list-jobs)

2026-10-23. See [Remove Duplicate Task List from `library-books`](../../ops/planning/api-reorg/20261023-Remove-Duplicate-Task-List-from-library-books.md). API behavior remains the same.

*   Only `DELETE /api/v1/jobs/:job_id` (`deleteJob`) remains in `library-books.v1`. `LibraryDeleteQuery` and `LibraryDeleteResultView` are exported from `@retainpdf/contracts/library-books`. `JobListView`, `JobListItemView`, `JobFailureBriefView`, `JobProgressView`, and `ListJobsQuery` are imported from `@retainpdf/contracts/job-status`. No regeneration of `src/generated` is required (that entry did not have a `client_name` anyway).
*   The frontend needs to update two tests that currently read the `contracts/library-books.v1.schema.json` task list definitions to read `contracts/job-status.v1.schema.json` instead:
    *   `frontend/web/tests/contracts/library-books-contract.test.mjs`: Change `CONTRACT_PATH` to import `JobProgressView`, `JobStatusKind`, `WorkflowKind`, `JobListItemView`, and `JobStageSnapshotView`.
    *   `frontend/web/tests/contracts/job-failure-brief-contract.test.mjs`: Change `SCHEMA` to import `JobFailureBriefView`.
*   After making the changes, notify the backend to remove the 14 task list definitions from `library-books.v1.schema.json`. Only `LibraryDeleteQuery` and `LibraryDeleteResultView` should remain in the `definitions` section. `contracts/tests/job-definitions-parity.test.mjs` should be removed. The assertion no longer copies these definitions.
*   After the frontend has made the changes, the generated TS files will not change, so no action is required on the frontend.

## Disk Space Guard: Reject New Uploads and Tasks When Disk Space is Low (fix/disk-space-guard)

2026-10-24. See [Disk Space Limit](../../ops/planning/backend-review/20261024-Disk-Space-Limit.md). Only the addition, not modification.

- When the remaining disk space in the directory where data is stored is below the threshold (`RUST_API_MIN_FREE_DISK_MB`, default 1024 MiB), the `POST /uploads` endpoint and all job creation entry points (`POST /jobs`, book translation and OCR, retries, resuming) will return a `503` error. The `error.details.reason` will be "insufficient_storage", and the `message` will be an English message indicating the lack of free disk space, including the amount of space remaining and the required amount. No message is returned when the request is rejected.
- The `GET /health` endpoint's `data` section now includes a `disk` object: `{ free_bytes: number | null, min_free_bytes: number, low: boolean }`. The `/ready` endpoint no longer returns a `503` error due to low disk space.
- The frontend can optionally display a message indicating "Insufficient disk space. Delete some tasks and try again" when `reason === "insufficient_storage"`, instead of parsing the `message`. A notification can also be displayed on the main page or a settings page based on the `disk.low` value from the `/health` endpoint. Currently, these errors are displayed using a generic error message.

## Job Queueing: First-Come, First-Served with a Limit (fix/job-queue-fifo)

2026-10-24. Decision: See [First-Come, First-Served Job Queueing with a Limit](../../ops/planning/backend-review/20261024-FIFO%20Queueing%20and%20Queue%20Limits.md). No changes implemented.

- Jobs in the queue are now processed in the order they are submitted (previously, the first available slot was filled). The API endpoint remains unchanged.
- When the number of queued jobs (`RUST_API_MAX_QUEUED_JOBS`, default 1000) reaches the limit, all job creation entry points (`POST /jobs`, book translation and OCR, retries, resuming) will return a `429` error. The `error.code` will be "TOO_MANY_REQUESTS", `error.details.reason` will be "queue_full", and the `message` will be an English message indicating the number of jobs waiting and the limit. No message is returned when the request is rejected.
- The frontend can optionally display a message indicating "Too many jobs in the queue. Wait for some jobs to complete and try again" when `reason === "queue_full"`, instead of parsing the `message`. Batch submission can be paused when this error is encountered. Currently, these errors are displayed using a generic error message. This error is rarely encountered with normal usage (dozens or hundreds of books).

## Restoring from Backup: Uploads and Job Creation Temporarily Blocked (fix/restore-in-progress-gate)

2026-10-28. Decision: See [Preventing Uploads and Job Creation During Database Backup](../../ops/planning/backend-review/20261028-Block%20Task%20Creation%20and%20Uploads%20During%20Backup%20Restoration.md). No changes implemented.

- During the database backup process, the `POST /uploads` endpoint and all job creation entry points (`POST /jobs`, book translation and OCR, retries, resuming) will return a `409` error. The `error.code` will be "CONFLICT", `error.details.reason` will be "restore_in_progress", and the `message` will be an English message indicating that a database backup is in progress. No message is returned when the request is rejected.
- The frontend can optionally display a message indicating "A database backup is in progress. Please try again in a moment" when `reason === "restore_in_progress"`, instead of parsing the `message`. Batch uploads can wait until the `running` status in the `GET /backups` endpoint returns to `false` before continuing. Currently, these errors are displayed using a generic error message. This error is rarely encountered during normal usage, as it requires a queue and running tasks.

## Glossaries: New Contracts (contracts/glossaries-v1)

2026-10-29. Decision: See [Glossary Contracts](../../ops/planning/api-client-codegen/20261029-Settings%20Phase%202%20Batch%201%20-%20Glossary%20Contract.md). Adding only, no changes.

- A new contract `contracts/glossaries.v1.schema.json` has been added, located in the npm sub-path `@retainpdf/contracts/glossaries`. All 7 endpoints now include the `client_name` field:
  `listGlossaries` (`GET /glossaries`, using `ListGlossariesQuery`), `createGlossary`, `getGlossary`, `updateGlossary`, `deleteGlossary` (all returning `GlossaryDetailView`), `exportGlossaryCsv` (`transport: binary`, a direct CSV file), and `parseGlossaryCsv` (returning `GlossaryCsvParseView`).
- These endpoints are consistent with the 7 hand-written addresses and methods in `frontend/packages/api/src/glossaries.ts`. The hand-written code returns `any`, while the generated code provides type information. The names are not identical:
  `fetchGlossaries` and `fetchGlossary` in the hand-written code are `listGlossaries` and `getGlossary` in the contract, respectively. The other 5 are named the same. `deleteGlossary` returns the deleted record (`GlossaryDetailView`), and `parseGlossaryCsv` returns a response object including `duplicate_count` (the number of duplicate rows discarded).
- The frontend can regenerate the `src/generated` folder and replace the 7 hand-written requests in `glossaries.ts` (including the address construction in `glossaries-store.ts`).

## Full-Text Search: Adding Document Page Number (document_page)

2026-11-03. Discovered during Studio session checks: For books with segmented translation, the `page_idx` in the search results (`GET /api/v1/search`) corresponds to the local page number of the task that created the index, while the merged task in `GET /documents/{id}/reading` uses the page number of the entire book. This can lead to the user landing on a different page than expected ("Search for page N → Read the book starting from page N").

- A new field `document_page` (starting from 1, the page number of the entire book; `null` if the task record cannot be read) has been added. Existing fields remain unchanged. The `library-documents.v1` contract's `BlockSearchHit` now includes this field (required, can be `null`), and the generated DTO has been updated.
- The frontend can optionally use `document_page - 1` when navigating from a search result to the book reading view. When directly opening a hit's `job_id`, the original `page_idx` should still be used.

## Studio Navigation: Adding `document_id` to `NavigateMessage` (studio-bridge.v1)

2026-11-03. Decision: See [Book Navigation](../../ops/planning/studio-workbench/20261103-Navigate-by-Book.md). Only adding, no changes.

- The `NavigateMessage` now includes an optional `document_id` field, and the `Feature` includes `navigate-document`. `job_id` remains required (used when a book cannot be found).
- The frontend (reading page, `frontend/web/src/platform/studio-bridge/`) needs to:
  1. Add `navigate-document` to the `features` array in the `ready` message (after implementing the next step, as Studio will only send `document_id` after receiving this).
  2. When receiving a `navigate` message with `document_id`, call `GET /api/v1/documents/:document_id/reading` to obtain the `job_id`. If the `job_id` is `null` or the request fails, open the job using the `job_id` in the message. `page_idx` and `block_id` remain the same: tasks opened from a book use the page numbering of the entire book and do not require conversion.
- If `navigate-document` is not added, nothing changes: Studio will only send the `job_id`.

## Removing RetainPDF's Own AI (2026-11-03)

2026-11-03. Decision: See [Removing RetainPDF's Own AI](../../ops/planning/frontend-migration/20261103-RetainPDF%20Shouldn't%20Have%20Its%20Own%20AI.md): Only Studio's (`frontend/studio`) AI will be used in the product. The backend will remove RetainPDF's own AI service and its associated APIs. The frontend will no longer call these APIs as of 2026-11-03. This involves removing the APIs, not just adding or modifying them; the addresses listed below now return `404`.

- **Removed APIs:**
  - `/api/v1/ai/*`: `POST /ai/ask`, `GET|PUT /ai/runtime-config`, `/ai/conversations…` (list, create, read, update, delete, `fork`, `messages`, `operations`, `calculations`), `/ai/operations/:operation_id…` (read, `run`, `retry`, `cancel`, `commit`, `candidate.pdf`), `/ai/calculations/:calculation_id…` (read, `artifacts/:artifact_id`), assistant terminal WebSocket `GET /ai/terminal`.
  - `/api/v1/internal/agent/*` (capability tokens, document operations, calculations, runtime sessions).
  - Drawing board `GET /api/v1/jobs/:job_id/ai/board`, `GET /api/v1/jobs/:job_id/ai/board/:name` (job type changes from 9 to 8 categories, with `ai` removed).
  - Agent workspace for collections `POST /api/v1/collections/:id/agent-workspace` (deleting a collection also clears `<data_root>/collections/<id>/`).
  - Agent versions for books `GET /api/v1/documents/:id/agent-versions`.
- **Removed contracts** (`contracts/` and `backend/contracts/`, including the sub-path in `@retainpdf/contracts`): `ai-ask.v1`, `ai-conversations.v1`, `agent-calculation.v1`, `public-document-operation.v1`, `runtime-config.v1`. `frontend/web/tests/contracts/library-books-contract.test.mjs` and `job-status-contract.test.mjs` mention `ai-ask` and `ai-conversations` in comments, but these are just comments.
- **Existing fields in health checks remain:** The `ai_service` key in `GET /health` remains with a fixed value of `"disabled"`; the `components.ai_service` in `GET /ready` remains fixed at `{ "required": false, "status": "not_required" }`, and the `reasons` will no longer include `ai_service_not_healthy`. The frontend does not need to change anything related to these keys.
- **The following are not removed:** Translation models, credentials, model executors (`/api/v1/internal/model/jobs/...`), translation agents, `retainpdf-agent` executable, `retainpdf-pipeline diagnose-failure`; records for conversations, document operations, and calculations in the database are also retained (there are no interfaces to read or write them). When deleting credentials, the `secrets/ai-runtime.json` file will no longer be checked.
- **Desktop shell changes are required** (related to the frontend session, no changes to the backend in `frontend/`):
  1. `frontend/desktop/src/main/plugins/backend.js`: Remove `startRetainpdfAiService` and the two calls to it (when reusing the external backend, and when `RUST_API_AI_SUPERVISE` is not `1`), `AI_SERVICE_PORT = 41100`, `aiServicePort` / `aiServiceRoot`, and the code that stops the AI on exit. Replace "Rust API and AI service are starting" in the startup progress with a new message. The `rust_api` will no longer recognize `RUST_API_AI_SUPERVISE` and will not try to start the AI service.
  2. `frontend/desktop/src/main/backend-env.js`: Remove `RUST_API_AI_*` (`RUST_API_AI_SERVICE_BASE`, `RUST_API_AI_HOST`, `RUST_API_AI_PORT`, `RUST_API_AI_SUPERVISE`) and `RETAIN_AI_*` (`RETAIN_AI_HOST`, `RETAIN_AI_PORT`, `RETAIN_AI_API_KEYS`, `RETAIN_AI_RUST_API_KEY`, `RETAIN_AI_RUST_API_BASE`, `RETAIN_AI_DATA_ROOT`, `RETAIN_AI_FX_AGENT_CLI_COMMAND`), and the values for `RETAIN_AI_LLM_MODEL`, `RETAIN_AI_LLM_BASE_URL`, `RETAIN_AI_LLM_API_KEY`, and `RETAIN_AI_MAX_TOOL_ROUNDS` from the `assistant` section in the settings. The backend no longer reads these variables, so removing them will not cause errors, although they will no longer be used.
  3. `frontend/desktop/scripts/prepare-app.mjs`: Remove the code that copies `backend/ai` to `app/backend/ai_service`. This code will now directly report a "missing ai_service at…" error, preventing the desktop build.
  4. `frontend/desktop/scripts/report-package-size.mjs`: Remove the `app/backend/ai_service` entry.
  5. `frontend/desktop/requirements-ai-service.txt`: This file will no longer be generated by `backend/ai`, and the desktop build (build-desktop-packages.yml) will no longer `pip install -r` it. The file can be deleted.

## Removing the Command-Line `retainpdf-agent` (2026-11-03)

Users have decided to remove the command-line `retainpdf-agent` (used by the RetainPDF AI terminal to call local interfaces). This agent relies on the Agent Capability Token authentication that was removed when the AI was removed. Translation, the translation agent, the pipeline, and Studio will no longer use it. See the previous section for the list of items that are not removed.

- The backend removes `backend/api/src/bin/retainpdf-agent.rs`. The Docker image no longer includes it. The macOS desktop build checks no longer require `bin/retainpdf-agent`.
- The frontend needs to make the following changes (to the desktop shell): `frontend/desktop/scripts/prepare-app.mjs` (remove the code that resolves and copies the binary), the `resolveAgentBinary` and the `agentBinaryBundled` fields in the manifest, and `scripts/run-local.mjs` (remove it from the `requiredBackendBinaries` array). The `cargo build --workspace --bins` command no longer produces this binary, so an error will occur if it is not removed, preventing the build. This change must be merged with the previous change.

## OCR Provider Capabilities and Limits Read from the API (2026-11-12, P1b Plugin)

The `GET /api/v1/providers/ocr` endpoint now includes 4 new fields for each OCR service provider (contract `ocr-providers.v1`, no changes implemented):

| New Field | Corresponding hand-coded value in `frontend/web/src/platform/config/providers.ts` |
|---|---|
| `limits.max_pages` (0 = unlimited, already overridden by environment variables) | `maxPages` |
| `limits.max_file_bytes` (0 = unlimited) | `maxBytes` |
| `docs_url` | `docsUrl` |
| `streams_pages`: `always` / `never` / `chunked_upload` | (Not used in the frontend; used to indicate "OCR and translation in parallel") |
| `shares_translation_key_host`: `open.bigmodel.cn` for GLM-OCR | (The frontend logic for using a self-hosted translation key can be used as a reference) |

The frontend needs to update `providers.ts` to read the `maxPages`, `maxBytes`, and `docsUrl` values from this endpoint instead of hardcoding them.
PaddleOCR returns `max_file_bytes = 104857600` (100MB) and `limits.chunked_upload_exempt = true`: For entire book translation tasks (OCR followed by translation), the file size is not checked (the backend will no longer block this from 2026-11-12; previously, files larger than 100MB would prevent job creation). For pure OCR tasks, and when a self-hosted service address is specified or `transport=official_cli` is used, the file size is limited to 100MB. The frontend's `maxBytes: 0` is correct for entire book translations, but needs to be 100MB for pure OCR tasks.

Frontend tasks (not urgent): Remove the fallback mechanism `actions.rerun?.enabled ?? artifactActions.rerun?.enabled` from `frontend/packages/domain/src/job/actions.ts`, leaving only `resume`. After removing it, inform the backend, which will then remove the `actions.rerun` field. See [Removing the old "rerun" functionality](../../ops/planning/api-reorg/20261125-remove-old-resume-name-rerun.md).

Frontend has caught up ( `chore/drop-rerun-fallback`, 2026-11-25): `resolveJobActions` now only looks at `actions.resume` (and `artifacts.actions.resume`), and no longer reads `actions.rerun`. Demo mode job data has also been updated to use `actions.resume`. The backend can now remove the `actions.rerun` field.

## Third Batch of API Deletions (2026-11-25, `chore/api-delete-batch3`)

The following APIs have been removed: `POST /fonts/upload`, `GET /jobs/{job_id}/data` (dataset catalog, `listJobDatasets`), `GET /jobs/{job_id}/reports/translation-qa`, `reports/layout-fit`, and `reports/refine`. These were not used by the frontend. See [Third Batch of API Deletions](../../ops/planning/api-reorg/20261125-Third%20Batch%20of%20API%20Removals.md).

Frontend tasks:
1. Regenerate request functions: The `listJobDatasets` function in `frontend/packages/api/src/generated/job-data.ts` will disappear (but `getJobDataset` remains). Do not regenerate this function. The check "src/generated is consistent with the contract endpoint table" will turn red. The contract `job-data.v1` has removed `JobDataCatalogView`, `JobDataDatasetInfo`, and `JobDataFieldInfo`.
2. Optional: The `/api/v1/fonts/upload` endpoint and its associated test can be removed from the interceptor list in `frontend/desktop/src/main/lan-share.js` (intercepting a non-existent endpoint is harmless).

Frontend has caught up (`chore/api-client-regen-batch3`, 2026-11-25): Both tasks have been completed. The `generate:client` command regenerated `job-data.ts`. The manually written files `frontend/packages/api/src/job-data.ts`, `web/src/platform/api/domains/job-data.ts`, and `mocks/job-data.ts` have had their exports and references to `JobDataCatalogView` removed. The `/api/v1/fonts/upload` endpoint has been removed from the interceptor list in `lan-share.js` and `lan-share.test.mjs`.

## Revised Translation API Can Now Include Previously Read Text (2026-11-25, `feat/revision-expected-text`)

The `PATCH /jobs/{job_id}/translations/{item_id}` request now includes an optional field called `expected_translated_text`. This will prevent a 409 `text_mismatch` error (when `current_translated_text` is present). This is intended for use by agents, and the frontend edit box should not include this field. **No frontend changes are required.** To comprehensively cover all scenarios for `REVISION_REASON_MESSAGES`, you can add the following message: `text_mismatch: "This translation has recently been modified elsewhere. Please re-open it for editing."`. The contract `translation-revisions.v1` has been regenerated.

## Shutting Down Workers and Handling In-Flight Requests (2026-11-26, `fix/shutdown-inflight`)

Backend state management, step 0, Z1. When the desktop application exits, the jobsd service now stops its own workers (previously, these workers would become orphaned and continue consuming resources). The translation service now waits for a maximum of 2 seconds for in-flight requests to complete and write their final state before exiting. Requests that fail to connect are marked as `failed_not_sent` and are not counted as results pending confirmation. This reduces the number of tasks that require user confirmation after a shutdown or network outage, making the `translation_request_ambiguous` state less frequent. **No frontend changes are required:** There are no new fields or states (the "pending confirmation" state is part of step 1), and the 10-second shutdown timeout for the backend provided to the desktop shell remains unchanged (`frontend/desktop/src/main/graceful-stop.js`). The backend completes most requests within approximately 7 seconds.
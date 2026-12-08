> English translation of [docs/ops/planning/reader-ask/20261129-AI控制树.md](../../../../../../docs/ops/planning/reader-ask/20261129-AI控制树.md). The Chinese original is authoritative.

# AI Control Tree: Three Types of Agents Using the Same Set of Tools (2026-11-29, Proposal, Awaiting User Input)

## Origin

A user asked, "It seems like the backend ACP tools are not unified? Different AIs don't seem to be using the same set of tools." They posted a response from OpenCode, stating that it "doesn't know which book it's reading."
The response included directory paths related to job and internal states like "all 125 completed." After reviewing the virtual tree design (documented in `docs/ai-tools.md`, `docs/plans/ai-capability-acceptance.md`, and `docs/apps-design.md` under "Application Data and AI Control Plane"), the user suggested, "We can also use a virtual tree approach and write a proposal."

## Current Status

Three sets of tools have been written, but they are different:

| | `retainpdf` (Python) | `retainpdf-pi` (Pi extension) | Local Agent (Claude Code, Codex, OpenCode, etc.) |
|---|---|---|---|
| Tool Location | `backend/ask-agent/retainpdf_ask_agent/tools.py`, `memory.py`, `openui.py` | `backend/pi-agent/extension/book.ts`, `memory.ts`, `openui.ts` (copied from Python) | `retainpdf mcp`: `backend/cli/src/cmd/mcp.rs`, `mcp_openui.rs` |
| Reading | `read_pages`, `search_book` | Same as left | **None**, it's instructed to read from the `<data directory>/books/` directory itself. |
| Page View | `view_page` | `view_page` | `view_page` |
| Memory | `remember`, `search_memories` | Same as left | **None** |
| Translation | None | None | `revise_translation` |
| Interaction Blocks | `openui_spec`, `openui_check` | Same as left | Same as left |
| Knows Which Book is Being Read | `job_id` is passed via environment variable ( `book_env` in `acp/mod.rs`) | Same as left | **Unknown**: `book_env` is only provided to the two built-in agents. |
| Working Directory | Book folder | Book folder | Book folder; if `data/books` doesn't exist, it defaults to the entire `data/` directory ( `books_dir` in `acp/mod.rs`); this is how it works for the local agent. |

The "identical phrases for the model" across the three sets of tools are due to testing. Changes in one place require changes in all three.
The missing features in the local agent are not intentional. The MCP version was initially written to read from the agent's own folder, but the built-in agents were later modified to read from an endpoint, and MCP did not keep up.

## How `retain-note` is implemented

- The model is given only four fixed tools: `list(path)`, `read(path)`, `write(path, value)`, and `invoke(id, args)`.
- What can be done is attached to a **virtual path tree** (similar to Linux `/proc` and `/sys`):
- Status nodes can be `read`; writable nodes can be `write`; the values are validated according to a schema.
- Action nodes provide an operation ID and parameter schema, which are invoked using `invoke`.
- Each module declares its own nodes, which are registered in a central registry (`CapabilityRegistry`). The registry manages versions, startup/shutdown, validation, authorization, confirmation, auditing, and revocation.
- Pi directly calls the registry within the process. Claude Code and Codex automatically provide an MCP service when a session is started, which connects to the same running registry.
- All parties see the same nodes, versions, and permissions.
- The host determines the permissions based on "which entry point was used for this session" (read-only for remote access, sensitive writes require desktop confirmation), and the model cannot expand these permissions regardless of what is written in its parameters.
- The main content of notes is not placed in the tree; reading and writing pages still use fixed operations (`read_page`, `search_passages`, etc.), and the tree manages the state, switches, and actions.

Benefits:
- The tool definitions are always fixed; adding or removing capabilities only involves adding or removing nodes in the tree.
- Even clients that read the tool list only once during session startup (like Claude Code and Codex) can discover new capabilities later.
- The tool definitions at the beginning of the prompt remain unchanged, so the cache for the provider prefix always remains valid.
- Regardless of how many capabilities there are, the context does not become bloated because it uses a layered `list` approach, and parameters are only viewed when they are needed.
- Validation, authorization, and auditing are only written once, and no entry point can bypass them.
- Adding a new entry point only requires four forwarding operations.

## Our Approach

### 1. A Single Tree on the Backend, Three Types of Agents are Thin Forwarders

The registry and all nodes are written only once on the backend (Rust), and are attached to four endpoints:

```text
POST /api/v1/ai/control/list {path} → Sub-nodes of this level
POST /api/v1/ai/control/read {path} → The value of the node
POST /api/v1/ai/control/write {path, value} → Modify the value (validation, authorization, auditing)
POST /api/v1/ai/control/invoke {id, args} → Invoke the action
GET /api/v1/ai/control/tools → Tool definitions registered by the agent (see point 3 below)
```

- They are all marked with `by(agent)`, and can be called using a dedicated AI key (`RUST_API_AGENT_KEYS`).
- The three types of agents only perform forwarding:
- The built-in Python agent: the implementation for reading and memory in `tools.py` and `memory.py` is removed, and replaced with calls to these endpoints.
- Pi extension: `book.ts` and `memory.ts` are also replaced with calls to these endpoints.
- `retainpdf mcp`: `tools/list` and `tools/call` are forwarded to these endpoints.
- The "three are identical in one version" is no longer reliant on tests, because there is only one.

### 2. Which book is read for this session is bound by the bridge, and the model cannot change it

- Each time a WebSocket connection is established, the backend registers a **control session**: a random token is generated and linked to the handshake's `job_id`, book ID, conversation ID, entry point (which agent), and permissions.
- The token is passed to the agent process via the environment variable `RETAINPDF_CONTROL_SESSION`. The local agent receives the token through the `session/new` endpoint and includes it in the `env` of the `retainpdf mcp`.
- When calling the control endpoint, this token must be included. `/book/...` refers to the book associated with that session; sessions without a book will not have a `/book` endpoint.
- When the connection is broken, the token is invalidated. The token only exists in memory and is lost when the backend restarts, along with the WebSocket connection.
- The model does not recognize other `job_id` values or permissions specified in the model parameters (consistent with the AUTH-01 of retain-note).
- The working directory for the local agent is changed to a temporary directory for each session (the bridge already has a `scratch_dir`), instead of defaulting to the entire `data/` directory.
- The documentation for `retainpdf mcp` is updated to "use these tools to read," and no longer mentions the book folder.

### 3. Common reading tools as "shortcuts" for tree actions

retain-note places the main text outside the tree and uses it as a fixed tool because reading is the most frequently used action when asking questions. Fixed tools are easier for the model to use and reduce the number of `list` calls.
We follow this思路, but without creating a separate document:

- Reading, searching for books, viewing page images, and memorization are all **action nodes** in the tree (`book.read_pages`, `book.search`, etc.).
- The most frequently used of these are provided to the model as fixed tool names (`read_pages`, `search_book`, `view_page`, `remember`, `search_memories`).
- These are simply aliases for `invoke("book.read_pages", …)`, with the name, description, and parameter schema derived from the action node's definition.
- `GET /ai/control/tools` returns the definitions of "four control tools + shortcuts." Each type of agent retrieves this information once when starting a session and registers it accordingly. All calls are then passed to `invoke`.
- The tool card titles that users see (currently `tool_title` in `tools.py`, e.g., "Read page 12", "Search for '...' in the book") are also defined by the node declarations, and the `title` is returned with the result of `invoke`, ensuring that the cards display human-readable text.

The shortcuts and their descriptions are currently defined in the `TOOL_SPECS` section of `tools.py` and will be moved to the backend without modification.

### 4. The first-generation tree

```text
/book Reads: Book title, page number, original language, translation language, table of contents (currently, "overview" is displayed in the system prompt).
/book/read-pages Action: book.read_pages {pages, side} Shortcut: read_pages
/book/search Action: book.search {query, limit} Shortcut: search_book
/book/page-image Action: book.page_image {page, side} Shortcut: view_page
/book/revise-translation Action: book.revise_translation {item_id, new_text, expected_old_text} Write
/memories Reads: The number of memories associated with this book and user, recent entries.
/memories/remember Action: memories.remember {...} Shortcut: remember
/memories/search Action: memories.search {query, ...} Shortcut: search_memories
/settings/thinking Reads: The thinking level for this session (read-only, the level is changed in the question window).
/jobs/current Reads: A summary of the job status for this book (whether it is translated, how many sections, how many failures; no path is provided).

- The implementation of these nodes currently uses the endpoints available in the three tools (e.g., `/jobs/{id}/reader/regions`, page images, `/ai/memories`, `/jobs/{id}/translations/{item}`).
These will be moved to the backend and directly call the service layer, eliminating the HTTP overhead.
- The truncation limits for `read_pages` and `search_book`, page number conversions, and passing characters to the model are all handled in `tools.py` ( `book.ts` is a copy of this).
- The interactive blocks (`openui_spec`, `openui_check`) will remain unchanged in the first phase: The checker currently runs as a Node on the agent side and does not go through the backend.
In the second phase, we will consider whether to move them to `/openui/spec` and `/openui/check` as separate actions (the backend already knows where the Node is located, `RUST_API_NODE_DIR`).
- "Providing context first" (selected characters, the section they are in, one block before and after, currently implemented as `background` / `prefetch` in `tools.py`) is not a tool and will remain in the built-in agent in the first phase.
Currently, the local agent only has the few lines of text attached to the question in the frontend; in the second phase, we will consider having the bridge add the same context before the `session/prompt` ( `_meta.retainpdf.selection` already has this capability).

### 5. Registry
```

- Each node declaration: path, type (state/action), operation ID, version, read/write level, schema for parameters and values, description, card title template, whether to include a shortcut, whether to include a book.
- During registration:
- The path must be unique, and directories and leaf nodes must not conflict.
- The operation ID must be unique.
- Path segments must only contain lowercase letters, numbers, and hyphens, and the first character must be a letter.
- Path rules follow the retain-note guidelines:
- Empty segments, trailing slashes, ".", "..", backslashes, control characters, and percent-encoded characters are rejected, returning `invalid_input`.
- Paths that are merged but not linked return `unavailable`.
- Each call checks permissions based on the control session, validates parameters based on the schema, and then executes. Any failures have no side effects.
- Auditing: Each `write` and `invoke` operation records the request ID, timestamp, control session entry point, operation ID, version, and result (success/failure/error).
Parameters and the body of the result are not recorded and are written to `data/ai/control-audit.jsonl`, which is rotated based on size. Reads are not recorded.
- The registry is located in the application layer of the rust_api. It aggregates nodes for jobs, libraries, and several domains, and is higher than any individual domain. Each domain provides its own node declarations in the facade.
The specific directory and whether to register it in `check_architecture.py` are determined by the architecture during implementation.

### 6. Entry Points and Permissions (Phase 1)

| Entry Point | Read | Write (Modify Translation, Memorize) |
|---|---|---|
| `retainpdf`, `retainpdf-pi` (built-in) | Yes | Can memorize; can modify (previously, this tool was not available, but it is now included) |
| Local agent (via `retainpdf mcp`) | Yes | Same as above |
| `retainpdf mcp` without a control session (user starts Claude Code in the terminal) | Can only `list` and `read` nodes without books | No |

Modifications to the translation follow the current `revise_translation` rules: Includes the old translation, and if it has been modified, it is rejected. `source: "agent"`. Before modification, the user must be clearly informed.
Whether to use a confirmation pop-up in the question window, similar to retain-note, is pending decision 3.

## Phased Rollout

1. **Backend Tree and Endpoints:**
- Registry, four control endpoints, `tools`, control session (bridge registration, tokens, disconnection invalidation), auditing;
- Nodes for Phase 1 (point 4);
- Endpoint documentation in `docs/api/16-AI/`, internal design in `docs/core/api/`; endpoint snapshot in `routes.txt` (re-generated).
- The three types of agents will remain unchanged for now, with new and old versions coexisting.
2. **Replace Three Types of Agents with Thin Forwarders:**
- Start by replacing `retainpdf mcp`. The local agent will benefit the most: It will have reading and memorization capabilities, will know which book is being read, and the working directory will no longer be `data/`.
- Then replace the built-in Python agent and the pi extension, and remove duplicate implementations in `tools.py`, `book.ts`, and `memory.*`.
- Change the "three identical words" test to "verify that the tool definitions received by the three types of agents are the same as the backend `tools`".
3. **Add More to the Tree:** Interactive blocks, "material first" for the local agent, glossary (`/glossaries/...`), job list, question window settings.
Future plugins will also be added here.

Each iteration focuses on a specific branch. Code changes are merged only after all tests in the pull request pass (indicated by all tests being green). Changes to `ask-agent`, `pi-agent`, and `retainpdf mcp` each trigger their respective tests (see CLAUDE.md).

Acceptance testing of the real model (Haiku or qwen3.8-flash) is performed once per iteration, with a prompt to the user beforehand.

## Acceptance Criteria

| ID | Description | Pass Condition |
|-------|-----------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| TREE-01 | Registers a blank book and mounts the first-stage node; performs `list /`, `list /book`, and `read /book` operations; includes one session with a book and one without. | Sub-nodes, sorting, versions, and read/write levels are correct; a session without a book should not display `/book`. |
| TREE-02 | Handles non-standard paths, unmounted paths, incorrect parameter types, and requests with more than 5 pages. | Returns `invalid_input`, `unavailable`, `invalid_input`, and `invalid_input` respectively; no unintended side effects. |
| AUTH-01 | Uses a token from session A to read pages for a book B specified in the parameters; the token is used after a connection is dropped; attempts to modify text without a token. | Only reads from book A; returns a 401 error after disconnection; writes without a token are rejected, and the corresponding function is not executed. |
| CLIENT-01 | Uses the same book with Python, pi, and Claude Code (via `retainpdf mcp`), each starting once; lists tools, reads the same page (`read_pages`), and searches for the same word (`search_book`). | The tool names, descriptions, and parameter schemas on all three sides are identical; the results are identical. |
| CARD-01 | Calls `read_pages` and `invoke("book.read_pages")` using three types of agents. | The tool cards in the question window all display "Read page N". |
| AUDIT-01 | Successfully modifies one translation; one is rejected due to an outdated translation; one is rejected due to insufficient permissions. | The audit log contains three entries, including request ID, entry point, operation, and result; it does not include the translated text or keys. |
| LIVE-01 (Real model, prompt user first) | Uses OpenCode or Claude Code to ask "What does this page say?" about a book. | Does not access `data/`; uses `read_pages` or `search_book` to read the book; the response does not contain job directory paths. |

## Decisions for User Input

1. **Should common reading tools be provided as shortcuts (point 3) or only four control tools?** I suggest providing shortcuts: Reading is the most common use case, reducing the number of `list` commands makes the model easier to use; they are just aliases, and the underlying definition remains the same.
2. **Should the two built-in agents also be able to modify translations this time?** I suggest allowing it: The tools are unified, so there's no reason to restrict this ability to only the local agent.
3. **Should a confirmation prompt be displayed in the question window when modifying translations** (like with sensitive writes in retain-note)? If a prompt is required, the frontend needs to add a confirmation dialog; in the first iteration, we can simply "inform the user beforehand".
4. **Should the local agent still be able to use its own file tools to read files in the books folder** (Markdown exported by `retainpdf books export`, suitable for `grep` across the entire book)? I suggest not including this in the first iteration: The working directory will be changed to an empty temporary directory, and reading will only be done through tools; in the future, if `grep` is required across the entire book, a `/book/export` action can be added.

## First Iteration Implementation (2026-11-29, feat/ai-control-tree)

Implement as described above. The following are deviations from the plan:

- `/book` is the directory, and book information is at `/book/overview` (page count, table of contents). The status summary of the job is at `/book/status` (page count, block count, number of blocks with translations), and there is no `/jobs/current`.
Directories and files on the path cannot have the same name, following the retain-note rules.
- `/settings/thinking` is not implemented: The thinking level of the local agent is managed by itself, and the control session is unaware of it.
- Under `/memories`, there are only two actions, and there is no status node for "number of entries" or "most recent entries".
- All calls that do not control the session will return 401 (the design states "only list and read nodes that do not require a session"): In the first phase, there are no nodes that are useful without a session, so they are not implemented.
- When modifying a translation, the initial check is only to determine "whether this block is in this book." Incorrect old translations are submitted to the modification translation step (which recognizes both display format and placeholder format, making it easier to accidentally reject them).
If the translation is incorrect, it will still return `failed` and the current translation.
- When merge books (using `merged-…`), the modified translation will be associated with the session's job ID, which may be rejected (`translations_owned_by_another_job`). In the second phase, we will consider whether to find the correct job for each block.

The endpoint is described in [AI Control Tree](../../../api/16-AI/03-AI-Controlled%20Trees.md). Reading, searching, and the built-in agent all have the same name, so we use the corresponding test cases from
`backend/packages/retainpdf-library/tests/fixtures/ai_control/book_cases.json` (run once for each of Rust and Python).

## Second Phase Implementation (2026-11-29, feat/ai-control-clients)

All three types of agents are now forwarding requests. The bridge provides the session token before forwarding. If the token is not provided (or the backend is too old and the tool definition cannot be retrieved), the previous method is used.

- `retainpdf mcp`: The tools are listed according to `GET /ai/control/tools`. The call is forwarded to `/ai/control/*`. The image URL is retrieved from the address in the result. A description is added at the beginning:
"The book was determined by RetainPDF..." The rest of the description remains the same (the part about the old `revise_translation` is no longer applicable). If the user starts Claude Code in the terminal without a token, it will still use `revise_translation` and `view_page`.
- Built-in Python agent (`control.py`): The tool definition is retrieved from the backend. The tool card initially uses the local title, and the result contains the title from the control tree (`tool_call_update` has an extra `title` field). The quota for reading (4 rounds) and the quota for memories are calculated within the agent. The four control tools count as four rounds of reading.
- pi extension (`control.ts`): The pi extension must register the tools when it is loaded. If the backend cannot be accessed, the definition is hardcoded as a snapshot `control_tools.json` and tested for correctness.

The following have not been changed: "Provide materials first" remains in the two built-in agents (`tools.py` and `book.ts`). The reading logic in these files is therefore still present, and it is the same as the logic in the control tree, and is verified using the corresponding test cases.
For the local agent to read a book, the frontend must include `?job_id=` when connecting to the bridge (this is passed to the frontend).

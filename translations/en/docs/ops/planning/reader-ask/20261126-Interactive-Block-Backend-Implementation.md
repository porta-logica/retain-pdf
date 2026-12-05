> English translation of [docs/ops/planning/reader-ask/20261126-互动块后端实现.md](../../../../../../docs/ops/planning/reader-ask/20261126-互动块后端实现.md). The Chinese original is authoritative.

# Backend Implementation of Interactive Blocks in Responses (Layered Prompts and Two Tools)

2026-11-26, branch `feat/ask-openui`. This document outlines the backend implementation of interactive blocks in responses, aligning with the frontend specifications detailed in [Interactive Blocks (OpenUI) and Layered Prompts](20261126-Interactive-Block-Layered-Prompts.md). It explains the design choices and rationale behind the implementation. The user has requested three specific changes (communicated through the frontend): always enable the feature, remove Image and YouTube components from the component library (leaving HtmlView), and have the layered prompts designed and implemented on the backend. The usage of the interface can be found in the "Interactive Blocks in Responses" section of [Asking Questions on the Reading Page](../../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md).

## Layering

| Layer | Content | When to Include in Context |
|---|---|---|
| L0 | `ask-openui-prompt.v1.json`'s `intro` (approximately 450 tokens): When is it worth writing, how to package it, `openui_spec` before `openui_check`, a catalog of selectable sections. | Included in every session, within the system prompt, and remains unchanged (cached). |
| L1 | 17 sections from `sections` (`core`, six component groups, six function categories, `rules`, three examples), retrieved by the model using `openui_spec` by ID. | Retrieved by the model when it needs to create an interactive block, fetching all necessary sections at once. |
| Check | Run `openui_check` with the official parser. | After writing and before including in the response. |

- **L0 is read from the specification file at runtime** and not copied elsewhere in the repository (to avoid drift with the frontend-generated content): The Python agent reads the file specified by `RETAIN_OPENUI_PROMPT`.
  The `pi` retrieves it and writes it to the connection's private configuration directory. `retainpdf mcp` reads the same file. If the specification file is not found, or if the `version` is not 1, the feature is disabled (no L0, no tools), and the response proceeds as normal.
- **The order of the system prompt** (the two built-in prompts are the same): `ask_system.txt` → L0 → `ask_tools.txt` (with instructions on how to use the tools) → catalog (as a separate system message).
  The first three sections are the same for each session, allowing Anthropic's cache and OpenAI-compatible service providers' prefix cache to be hit. The `ask_system.txt` and `ask_tools.txt` files have not been modified, so the SHA snapshot does not need to be re-pinned. The content of L0 is determined by the frontend's tests (the re-generation and submission process).
- Local agent: L0 is placed after the `instructions` in `retainpdf mcp` (Claude Code and Codex include the MCP instructions in the system prompt).

## Two Tools (Same Semantics for Three Agent Types)

| Tool | Parameters | Response |
|---|---|---|
| `openui_spec` | `sections: string[]` (accepts a single string as well) | Concatenates the `text` of the specified sections in the given order (deduplicated, with a blank line between sections). If none of the sections are recognized: "Tool error: `Unknown sections: x`. Selectable sections: " followed by each section's ID, description, and approximate token count. If some sections are recognized: returns the concatenated text, followed by the sentence " (Unknown sections: ..., not included. Selectable sections: ...)." |
| `openui_check` | `program: string` (without fences; if fences are included, they are removed, and a reminder is provided). | "No issues." or "There are N issues. After making corrections, run `openui_check` again: " followed by a list of issues, each with the format "index. [code] statementId: message" (maximum of 20 issues). |

- The checker is a backend Node package: **`backend/openui-check/`**. The `package.json` pins `@openuidev/lang-core` to **1.2.0** (consistent with the specification file's `sources`), and includes a `package-lock.json`. `bin/openui-check.mjs` is the command-line entry point (receives the program via stdin, outputs a JSON object to stdout, uses the `--library` flag to provide the component library, and uses `root` to extract `Col` from the component library files). `lib/check.mjs` contains the actual checking logic (`createParser(schema, "Col").parse(program).meta.errors`). **The text that is returned to the model is constructed here** (in the `text` field of the JSON object).
  The same text is passed to the three agent types, with the exact wording preserved. Each agent type includes a fallback sentence: "The checker is unavailable / timed out / output is incorrect."
- In addition to `meta.errors`, the `meta` from the same parsing process is used to supplement four types of parser errors, even though they may not be visually rendered: `incomplete` (unclosed parentheses or quotes), `unresolved-reference` (use of an undefined name), `orphaned-statement` (defined but not referenced - not visually rendered as per the specification), and `empty-program` (no statements recognized, e.g., written in natural language).
- **Telemetry:** The `lang-core` package, when running in Node, has sampling telemetry disabled by default (requires `OPENUI_RUNTIME_TELEMETRY_ENABLED=1`).  The three locations where the checker is invoked (Python, `pi` extension, and `retainpdf mcp`) explicitly set `OPENUI_TELEMETRY_DISABLED=1` and `DO_NOT_TRACK=1`, and remove `OPENUI_RUNTIME_TELEMETRY_ENABLED`.  The script also sets these variables again before importing `lang-core` (because `lang-core` is dynamically imported, and the value is checked in the subprocess). **Dependencies are installed using `npm ci --ignore-scripts`** (the `postinstall` script for `lang-core` is for installation statistics).
- **Limits:** The program has a maximum length of 40,000 characters (the caller checks this first and does not start a process if it exceeds the limit), waits for 15 seconds (and is terminated if the timeout is reached), and reads a maximum of 256 KB from stdout. If the Node process is not available, dependencies are not installed, the component library cannot be read, a timeout occurs, or the output is not in JSON format, a message explaining the issue is returned to the model (tool error: "An error occurred while checking: Please carefully review the instructions provided for `openui_spec`, write a simpler version, or do not use the interactive block and answer with text."). The entire round of interaction proceeds normally.
  **An error from `openui_check` does *not* constitute a tool error** (the ACP card is marked as `completed`), and the issue is included in the result.

## How the Three Agent Types Connect

| Agent | L0 | Tools | How `openui_check` is Run |
|---|---|---|---|
| `retainpdf` (`backend/ask-agent`) | `server.py`'s `_system_prompt`: followed by `ask_system.txt` | `openui.py`'s `OpenUiTools`, alongside `BookTools` (available even without a book) | Starts a subprocess: `node openui-check.mjs` (uses the standard library `subprocess`; the core only uses standard libraries). |
| `retainpdf-pi` (`backend/pi-agent`) | The bridge writes `<private configuration directory>/openui-intro.md`, wrapping the script with `--append-system-prompt` (placed before `ask_tools.txt`). | Registered in `extension/openui.ts` (available even without a book); uses the `--tools` whitelist and extension locks, including these two tools. | Starts a subprocess; Node is `RETAIN_OPENUI_NODE` (used for the `pi` version if not specified). |
| Local agent | After `retainpdf mcp`'s `instructions` | The same two tools are available in the same MCP (in `backend/cli/src/cmd/mcp_openui.rs`), without calling the backend or using a key. | Starts a subprocess. |

- **Why the `pi` agent reuses the same Node package and does not directly import `lang-core` into the extension:** The `pi-agent` does not have a `node_modules` directory (the `pi` uses `jiti` to directly load extensions written in TS). Importing directly would require installing a separate dependency and lockfile. Reusing the package ensures that there is only one copy of the checking code and the text sent to the model. The telemetry variables are only set in the subprocess, not in the `pi` process's environment. This allows for direct termination of the process in case of a timeout. The tradeoff is that a new Node process is started for each check (approximately 0.2 seconds locally), which is negligible compared to the time taken for a round with the model.
- **The core Python code only uses the standard library:** `openui.py` only uses `json`, `subprocess`, `threading`, and `shutil`, and is placed in the core alongside `tools.py` which uses `urllib`. The environment variables are read in `openui_tools_from_env` (entry point: `__main__.py`). The core's standard library tests have passed.
- `retainpdf mcp` only enables the interactive block if the bridge provides `RETAIN_OPENUI_*` variables: An `retainpdf mcp` configured by the user in the terminal will not be visible or functional in the reading page, and should not be included.

## Finding the Files and Node

- **Bridge** (`retainpdf-providers`'s `acp/openui.rs`): The specification file directory is `RUST_API_OPENUI_DIR` (defaults to `<project root>/contracts/openui`); the checker package directory is `RUST_API_OPENUI_CHECK_DIR` (defaults to `<project root>/backend/openui-check`). The `rust_api` creates an `AcpConfig` when it's initialized, but the directories are not defined there.
  The Node and installed dependencies are the same as for the other systems: `RUST_API_NODE_DIR` (`bin/node` or a directory containing `node`); if not found, `RETAIN_OPENUI_NODE` is not used; the Python version and `retainpdf mcp` search the PATH; the `pi` uses its own Node.
- **Environment variables passed to the agent:** `RETAIN_OPENUI_PROMPT`, `RETAIN_OPENUI_LIBRARY`, `RETAIN_OPENUI_CHECK`, `RETAIN_OPENUI_NODE`; `pi` also has `RETAIN_PI_OPENUI_INTRO`.
  The built-in agents have these variables in their process environment. The local agent has these variables added to the `env` array in `session/new`'s `retainpdf mcp` (after the AI-specific keys).
- **Development environment:** The files are located in `contracts/openui/` at the root of the repository. To install the checker's dependencies, run `npm ci --ignore-scripts --prefix backend/openui-check` (if the installation fails, the error message "The checker is unavailable" will be returned).
- **Standalone backend source package:** The package includes the entire `contracts/` and `backend/` directories. The `build_source_archive.py` script includes the specification files and the checker's `package.json`, `lockfile`, and entry point.
  The `node_modules` directory is not included in the source package; it is installed during the build process.
- **Docker** (`Dockerfile.app`): A new stage `openuicheck` builds the checker (using the build machine architecture, `npm ci --omit=dev --ignore-scripts`), copies it to `/app/services/openui-check`, copies the specification files to `/app/contracts/openui`, sets `RUST_API_OPENUI_DIR` and `RUST_API_OPENUI_CHECK_DIR`, and uses the Node image that is already present at `/usr/local/bin/node`. The `release-docker.yml` file's trigger paths include `contracts/openui/**` and `backend/openui-check/**`.
- **Desktop application** (`frontend/desktop`): The application must include the specification files and the checker (including `node_modules`), set the environment variables, and document these changes in [handover document](../../../core/frontend/backend-changes-handoff.md). If the files are not included, the desktop application will not have interactive blocks (but it will not produce an error).
- **CI** (`tests.yml`): Node is pre-installed, the checker's dependencies are installed using `npm ci --ignore-scripts`, and the checker's tests are run, followed by tests for `ask-agent` and `pi-agent` (the checker tests are not skipped).

## Limit on Uncontrolled Behavior

The original Python agent limited the user to a maximum of 4 rounds of tool calls (with a maximum of 4 tools per round). This limit is **separate** for the two tools provided for interactive blocks:

| Tool | Maximum Calls | How it's Counted |
|---|---|---|
| Reading (e.g., `read_pages`, `search_book`, `view_page`) | 4 rounds | A call to a reading tool in a round counts as one round (as before). |
| `openui_spec` | 2 calls | Counts each call. |
| `openui_check` | 3 calls | Counts each call. |
| Total Rounds | 9 rounds (4 + 2 + 3) | Fallback limit |

Reasoning:

- The normal path for creating an interactive block involves "fetching the specification once → checking → correcting once and checking again," which takes 2 or 3 rounds. If this path is included in the 4 rounds for reading, the user will run out of rounds before being able to fix errors in the interactive block, or the interactive block will consume the reading quota. By counting them separately, each side is not affected by the other.
- The `openui_spec` tool is allowed to be called twice: once to fetch the complete specification as required, and once as a safety net. The `openui_check` tool is allowed to be called 3 times: once for the initial check, and twice for subsequent checks after making corrections.
- If a tool is used up, that call is not executed, and a message is returned ("This turn has exceeded the limit of 3 `openui_check` calls. The interactive block will not be executed this time. If there are still errors, simplify the interactive block or do not use it, and answer with text."). The remaining calls are executed as usual. If all tools are used up or the total number of rounds reaches 9, the next round sets `tool_choice = none`, and the response proceeds based on the existing information. The maximum of 4 tools per round still applies. The tool list remains unchanged (cached).
- In the round where `tool_choice = none` is set, a sentence is added after the results of the last tool: "The quota for using tools in this turn has been used up. No more tools can be used. Here is the final answer..." (the same sentence is used if the reading tool quota is used up). In the initial testing with `qwen3.8-flash`, the model was able to repeatedly write "Emit. 发. Now." to try to use the tools even after the limit was reached, up to the output limit (130 seconds). Adding this sentence prevented this behavior. This sentence is appended after the tool results, not as a separate user message, so the order of messages in the three protocols remains unchanged.
- The `pi` extension has the same quota limits (`RoundGuard`: reading counts as "rounds with reading tools called", `openui_spec` and `openui_check` count as calls), and if the total number of rounds exceeds 9 + 2, the turn is ended. The local agent's round limit is managed by itself.
- The Python agent does not pass the history of tool calls into the next turn (this has always been the case), so the user needs to fetch the specification again to create an interactive block in the next turn. The quota is reset for each turn, which is sufficient.
  This is different from the behavior where the "fetched sections are kept in the conversation and cached in subsequent rounds" (which applies to the `pi` and local agents).

## What Can Be Seen in the Usage Statistics

`_meta.retainpdf.usage.openui` (only available when interactive block tools are used in a turn): `spec_calls`, `sections` (which sections were fetched), `check_calls`, `check_problems` (how many times the check failed), `refused` (the number of calls that were not executed due to exceeding the limit). Even when no book is used, but the interactive block tools are used, the `rounds` and `tool_calls` are recorded.

## Test Results (2026-11-26, Python agent, actual model)

Without a book (a small excerpt of user-written text is provided in the prompt, so the book is not needed), a new session is started for each prompt. Four suitable interactive prompts (index exponential decay formula with a slider, four concepts for flashcards, Newton's method of convergence, and a comparison chart of three sorting algorithms) and four simple prompts (what does this sentence mean, is this translation correct, what is ħ, summarize this paragraph).
In the first round, the interactive feature is enabled and disabled for each of the four prompts (to see how much time and tokens it takes). In the second round, the interactive feature is enabled and run only with the two changes mentioned above. The model used is `claude-haiku-5-5` (Anthropic) and `qwen3.8-flash` (DashScope, OpenAI compatible). Finally, the code blocks in the responses are re-checked using the checker.

**claude-haiku-5-5** (two rounds, 24 prompts with the feature enabled):

- For the 12 suitable interactive prompts: **The specification is fetched only once for each prompt**, fetching `core` and related groups (1 to 4 groups): for flashcards, `core` and `components:play`; for the slider, `core`, `components:inputs`, `components:text`, `functions:builtin`, and `functions:numbers`, for a total of approximately 1.2k to 3.4k tokens; then the check is performed. 10 out of 12 prompts passed the check on the first attempt, and 2 prompts failed the check (component parameters). After one correction, both prompts passed the check.
  **All 12 interactive blocks passed the check.**
- For the 12 simple prompts: **No interactive blocks or tools were used.**
- The additional time taken: for the simple prompts, the input is approximately 1.8k tokens longer (L0 and the two tools), and the output is approximately 2.1k to 2.3k tokens (due to caching), taking 0 to 1 second longer. For the interactive prompts, the input is 110k to 250k tokens (with 90k to 190k tokens being cached), and the output is 0 to 2.5k tokens longer, taking 11 to 25 seconds longer (with the feature disabled, it takes 4 to 10 seconds).

**qwen3.8-flash:**

- For the suitable interactive prompts: The specification was fetched multiple times (once per turn, 5 to 9 sections), and the check often failed. In the second round of 8 prompts, 2 out of 2 flashcard prompts passed on the first attempt, and 2 out of 2 slider prompts passed on the third attempt. The 4 Newton's method and sorting comparison prompts failed on all 3 attempts.
- In the first round, for the Newton's method prompt, the check failed 3 times, and the prompt was blocked by `tool_choice = none`. The user repeatedly wrote "Emit. 发. Now." in the body of the response to try to use the tools, up to the output limit of 130 seconds. For the sorting comparison prompt, the failing check blocks were included in the response. Therefore, the following sentence was added to the second round (see "Limit on Uncontrolled Behavior"): for the 8 prompts in the second round, only the "is this translation correct" prompt was used with the specification, and once the check passed, the interactive block was included (1 time). The other 6 prompts did not use any tools. The L0 was generated by the frontend and has not been modified.
- For the 12 simple prompts in the first round, 2 prompts (ħ and summarize) also used interactive blocks. Therefore, the following sentence was added to the `openui_spec` tool instructions: "Use interactive blocks only when the interactive interface is clearly better than text; for questions like explaining a sentence, checking a translation, summarizing, and concept questions, use text responses and do not fetch the specification" (this sentence is the same for all three locations): in the 8 prompts in the second round, only the "is this translation correct" prompt used the specification (once), and the check passed, so the interactive block was included (1 time). The other 6 prompts did not use any tools. The L0 was generated by the frontend and has not been modified.
- The additional time taken for the simple prompts is approximately 1.3k tokens (with 1k tokens being cached), with almost no change in time. For the interactive prompts, the input is 130k to 570k tokens, and the time taken is 11 to 66 seconds (with the feature disabled, it takes 5 to 22 seconds).

Conclusion: The Haiku model follows the layered design (fetch the specification first, fetch only the necessary sections, check, correct), and the simple prompts are answered with text. The Qwen model struggled, and the checker and quota limits prevented it from going off track. Failing blocks were not included in the responses.
The quota (2 fetches, 3 checks) is more than sufficient for the Haiku model, while it is just enough for the Qwen model.

## Things Not Yet Implemented, To Be Addressed Later

- Testing the local agent (Claude Code fetching the specification and checking using `retainpdf mcp`) has not been performed with a real model. Unit tests exist for the connection (MCP tools, calling, and instructions).
- For the desktop application, the specification files and checker (including `node_modules`) must be included, and the environment variables must be set. The changes must be documented in the [handover document](../../../core/frontend/backend-changes-handoff.md). If these are not done, the desktop application will not have interactive blocks, but it will not produce an error.
- When the specification file is updated to v2 (frontend changes format): All three locations must recognize only `version: 1`. If `version: 2` is detected, the interactive block feature will be disabled, requiring a corresponding change.
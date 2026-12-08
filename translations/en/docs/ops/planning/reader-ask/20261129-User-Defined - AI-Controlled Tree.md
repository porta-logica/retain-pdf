> English translation of [docs/ops/planning/reader-ask/20261129-用户定：AI控制树.md](../../../../../../docs/ops/planning/reader-ask/20261129-用户定：AI控制树.md). The Chinese original is authoritative.

# User Defined: AI Control for Books (2026-11-29)

Following up on the "User Defined" section for [AI Control for Books](20261129-AI-Controlled%20Trees.md). The user's original comments:

> 1. Use shortcuts.
> 2. Must be editable.
> 3. Editing requires user confirmation, but the option to disable confirmation should be available.
> 4. Defer this feature for now.

## 1. Create Shortcuts for Common Reading Tools

As per point 3 of the plan: `read_pages`, `search_book`, `view_page`, `remember`, and `search_memories` are aliases for action nodes in the tree, and should be provided to the model along with the four control tools.
The definitions should be written only once in the backend and retrieved via `GET /api/v1/ai/control/tools`.

## 2. All Three Types of Agents Can Edit Translations

The `book.revise_translation` function is available to all three types of agents, including the built-in `retainpdf` and `retainpdf-pi` (previously only available for local agents via `retainpdf mcp`).
The rules remain the same:
- If the original translation has been modified, the request will be rejected.
- `source: "agent"`.
- Before making any changes, the agent must clearly explain to the user what will be changed and why.

## 3. Editing Translations Defaults to Requiring User Confirmation, But Can Be Configured to Disable Confirmation

**By default, user confirmation is required for each edit.** Confirmation is handled in the backend, and is the same for all three types of agents. The agent does not directly prompt the user:

1. The agent calls `invoke("book.revise_translation", …)` (or another action marked as requiring confirmation). The backend validates the parameters and checks the original translation. If there is a mismatch, the request is rejected without bothering the user.
2. The backend suspends this call and passes it to the bridge associated with this control session. The bridge uses the ACP `session/request_permission` to send a request to the browser:
- The title of the tool card should read "Edit the translation of page 12".
- The content should display the original translation and the new translation.
- The options should be: "Edit" (`allow_once`), "Never ask again" (`allow_always`), and "Reject" (`reject_once`).
3. When the user clicks an option, the bridge sends the result back to the backend:
- "Edit": The edit is performed.
- "Reject": The agent receives a message indicating that the user did not approve the modification.
- "Timeout" (if no action is taken for more than 10 minutes): The request is treated as a rejection.
4. The `invoke` call on the agent side only returns when the process is complete.
5. The "Never ask again" option is stored in the user's settings. After this setting is enabled, these types of actions are executed directly without prompting.

**Toggle for Disabling Confirmation:** Add a setting "Require confirmation before editing translations" ( `/api/v1/ai/ask-settings`) with a default value of "on".
- When disabled, confirmation prompts are suppressed, and the edit is performed directly.
- All actions are logged, including the entry point, operation, and result.
- As before, edits can be reverted in the reader view, using the translation's modification history and `source: "agent"`.

For `retainpdf mcp` (when the user initiates Claude Code within their terminal), which does not have a browser for prompting, all editing actions are rejected.

**Frontend Requirements:** (After the backend has completed its work, this information is included in the handoff record):
- When receiving `session/request_permission`, if the `toolCallId` was initiated by the bridge (and not directly by the agent), display a separate confirmation card instead of adding buttons to the agent's tool card.
- Add the "Require confirmation before editing translations" toggle to the settings panel.

## 4. Postpone the Book Folder Feature for Now

First Release (Unchanged): The working directory of this agent, the description of `retainpdf mcp` including the phrase "read from the books folder," and the command `retainpdf books export` remain unchanged.

Only one sentence has been added at the beginning of the documentation: "Use `read_pages` and `search_book` to read this book."

The issue of the working directory defaulting to the entire `data/` directory (which doesn't exist on this system) will be addressed later.

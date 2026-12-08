> English translation of [docs/api/16-AI/03-AI控制树.md](../../../../../docs/api/16-AI/03-AI控制树.md). The Chinese original is authoritative.

# AI Control Tree: Tools Shared by Three Types of Agents

Starting November 29, 2026 (Phase 1). The three types of agents (the built-in `retainpdf` and `retainpdf-pi`, and the local agent using `retainpdf mcp`) previously had their own sets of tools.
Now, they all use the tools provided by the backend. The backend only provides one set of tools, and the agents simply forward the requests. The design is described in [AI Control Tree](../../ops/planning/reader-ask/20261129-AI-Controlled%20Trees.md), and the user-defined configurations are located in [User Configuration: AI Control Tree](../../ops/planning/reader-ask/20261129-User-Defined%20-%20AI-Controlled%20Tree.md).

In Phase 2 (on the same day), all three types of agents will be updated to use forwarding: The bridge provides the control session token, and the tool definitions are accessed via `GET /ai/control/tools` (the `pi` agent registers the tools during extension loading, and the definitions are hardcoded in the backend's snapshot `backend/packages/retainpdf-library/tests/fixtures/ai_control/control_tools.json` for testing purposes). All calls are made to `/ai/control/*`:

| Agent | Forwarding Location | Behavior When No Token or Tool Definition is Available |
|---|---|---|
| `retainpdf` (Python) | `backend/ask-agent/retainpdf_ask_agent/control.py` | Uses its own `tools.py` and `memory.py` as before. |
| `retainpdf-pi` | `backend/pi-agent/extension/control.ts` | Uses its own `book.ts` and `memory.ts` as before. |
| Local Agent (`retainpdf mcp`) | `backend/cli/src/cmd/mcp.rs`'s `call_control` | Uses `revise_translation` and `view_page` (which is what the user invokes in the terminal). |

The "materials first" approach (the directory in the system prompt, and the context retrieved before each question) remains in the built-in agents and has not been moved to the control tree. The local agent needs to bridge the book, and when connecting to the bridge, the request must include `?job_id=` (as specified in the handover documentation).

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/ai/control/tools` | Retrieves the tool definitions registered for the agent: four control tools + shortcuts. Does not require a control session. |
| `POST` | `/ai/control/list` | `{path?}`: Lists nodes under a specified path. The default path is `/`. |
| `POST` | `/ai/control/read` | Reads a {path}: Reads the state of a node. |
| `POST` | `/ai/control/write` | `{path, value}`: Modifies the state of a node (currently, no AI can modify anything, and it will return `not_writable`). |
| `POST` | `/ai/control/invoke` | `{id, args?, turn?}`: Invokes an action. |

The endpoint prefixes `/api/v1` are omitted. All endpoints are `closed` (disabled in multi-user environments) and require an AI-specific key.

## Control Session

In addition to the `tools` endpoint, all requests must include the header `X-RetainPDF-Control-Session: <token>`. If this header is missing or invalid, the request will return a `401` error.

- The token is provided by the ACP bridge: For each connection to `/ai/agents/{agent_id}/acp`, a control session is registered, associating it with the agent, the book (the handshake `?job_id=`), and the conversation (`?conversation_id=`). All agents are associated. Previously, only the two built-in agents were supported.
- The bridge places the token in the `RETAINPDF_CONTROL_SESSION` environment variable of the agent process; for local agents, it's placed in the `env` section of `session/new` for the `retainpdf mcp`.
- The token is invalidated when the connection is broken. The token only exists in backend memory and is invalidated if the backend restarts.
- Which book to read and where to store the memory are determined by the control session. The request does not specify this, and it does not recognize the `job_id` (the request body uses `deny_unknown_fields`).

## Return

All four responses have the same structure (wrapped in `{code, message, data}`). Even if the parameters are incorrect or the book is not available, the response is 200, with `is_error: true`, allowing the model to correct itself:

```json
{
"text": "=== 第 8 页（2 块）===\n[p008-b0001] 标题（1 级）\noriginal：…\ntranslation：…",
"is_error": false,
"summary": "第 8 页 2 块",
"title": "读第 8 页",
"value": null,
"image": null,
"meta": null
}
```

| Field | Description |
|---|---|
| `text` | Provided to the model as is. |
| `is_error` | Indicates whether an error occurred. |
| `code` | Present only in case of an error: `invalid_input` (incorrect path or parameters), `unavailable` (the node is not available, or it cannot be used in this session, such as when a book is missing), `not_writable`, `rejected` (the user has not agreed), `failed` (an execution error occurred, such as when the old translation does not match). |
| `summary` | A sentence for the user to see (tool card). |
| `title` | The title of the tool card (e.g., "Read page 8", "Edit the translation on page 12"). |
| `value` | The value of `read`, the sub-item of `list` (a structured item). |
| `image` | `{path, mime}`: Where to get the page image. The calling party retrieves it using its own key via a `GET` request, and it is sent to the model along with the `text`. |
| `meta` | Placed in the `_meta.retainpdf` section of the ACP `tool_call_update` (the `{"memory": {...}}` for `remember`). |

Fields with no value do not appear.

## The First-Generation Tree

| Path | Type | Operation ID | Shortcut | Description |
|---|---|---|---|---|
| `/book/overview` | Status | `book.overview` | | Page numbers and table of contents up to two levels. |
| `/book/status` | Status | `book.status` | | `{pages, blocks, translated_blocks}`; The number of PDF pages may be different from the number of pages with recognized text; in that case, use `pdf_pages`. The original text is also considered. |
| `/book/read-pages` | Action | `book.read_pages` | `read_pages` | Reads a specified number of pages at a time. |
| `/book/search` | Action | `book.search` | `search_book` | Searches for text within the entire book. |
| `/book/page-image` | Action | `book.page_image` | `view_page` | Displays an image of a single page (returns `image.path`). |
| `/book/revise-translation` | Action, Write, Requires confirmation | `book.revise_translation` | | Modifies a section of translation text. `{item_id, new_text, expected_old_text, reason?}` |
| `/memories/remember` | Action, Write | `memories.remember` | `remember` | Records a memory. |
| `/memories/search` | Action | `memories.search` | `search_memories` | Searches memories and conversation summaries. |
| `/settings/memory` | Status | `settings.memory` | | `{memory_enabled}` |
| `/settings/confirm-edits` | Status | `settings.confirm_edits` | | `{confirm_agent_edits}` |

- Conversations without a book will not have a `/book` entry. Path segments must only contain lowercase letters, numbers, and hyphens, and must start with a lowercase letter. Empty segments, trailing slashes, periods, ".." sequences, and percent-encoded characters will all result in an "invalid_input" error.
- The names, descriptions, and parameters of shortcuts, as well as the names of the built-in agents, must be identical to the previous `read_pages`, `search_book`, `view_page`, `remember`, and `search_memories`.
- The characters provided to the model must also be the same (the `book_cases.json` file in `backend/packages/retainpdf-library/tests/fixtures/ai_control/` is run on both sides to ensure consistency).
- **Original text marked by sentence delimiters** (2026-11-30): For `read_pages` and `search_book`, the original text provided to the model should be marked with `⟨n⟩` at the beginning of each sentence in paragraphs consisting of more than two sentences (formulas, tables, figures, and code blocks are not marked).
The result should then be followed by the sentence "How should the source be cited?" (`CITE_HINT`: `[[paragraph number#sentence number]]`, see [question about reading page](01-Ask%20Questions%20on%20the%20Reading%20Page.md#回答里的出处)).
This marking is only done in the control tree; the fixture file (`book_cases.json`) used for comparison with Python does not include sentence delimiters, and `Book::with_sentences` is only enabled for this purpose.
- **Only a portion of the book is recognized** (2026-11-30): The control tree knows the total number of pages in the original PDF. If the number of pages with recognized text is less than the total number of pages, the first sentence in `/book/overview` will state:
"This book has a total of N pages, with text recognized and readable on pages a–b; the remaining pages have not yet been recognized... do not say that this book only has these few pages." The `/book/status` endpoint includes the `pdf_pages` field.
If `read_pages` attempts to read an unrecognized page, it will return "Page N has not yet had its text recognized... you can view the original image using `view_page`; to read the text, you must first translate this page" (previously, it would say "Page N does not exist").
When a built-in agent or the pi is active, the phrase "this book" in the system prompt directly refers to the information in `/book/overview` (if it cannot be retrieved, it will use its own internal information).
- The `id` in `invoke` can be either the operation ID or the name of the shortcut. `turn` is the origin of this question (the calling party retrieves it from ACP `_meta.retainpdf.selection`, not from the model).
Currently, only `{page}`: `remember` records the page where the source is located.

## Translated text requires user confirmation

`book.revise_translation`:

1. First, check if this section exists in the book. If it doesn't, return `invalid_input` directly without disturbing the user.
2. With the "Ask me before translation" setting ( `/ai/ask-settings`, `confirm_agent_edits`) enabled (default): the backend passes this call to the corresponding bridge.
The bridge sends a `session/update` message to the browser ( `tool_call`, `kind: edit`, with the content being a `diff`: `path` specifies the block number, old translation → new translation),
and then sends a `session/request_permission` message asking about this card:
- The ID is `retainpdf-control-N`;
- Options: `allow_once` ( "Edit"), `allow_always` ( "Never ask again"), `reject_once` ( "Do not edit").
3. The browser's response is received by the bridge and not forwarded to the agent. Subsequently, a `tool_call_update` message is sent: "completed" if approved, "failed" if disapproved.
- "Edit": Proceed with the edit as usual.
- "Never ask again": Edit and disable `confirm_agent_edits`.
- "Do not edit": Cancel ( `outcome: cancelled`), client `session/cancel`, connection lost, or no interaction for 10 minutes: return `rejected` without writing anything.
The `invoke` function only returns at this point.
4. Editing a translation follows the same path as `PATCH /jobs/{job_id}/translations/{item_id}` ( `source: "agent"`, `expected_translated_text` is the old translation),
and if it's modified during this process, it returns `failed` with the current translation in the `text` field.

Each editing or memory action is logged as a single audit entry: `<data directory>/ai/control-audit.jsonl`, which is rotated to `.jsonl.1` when it exceeds 4 MB.
The log includes timestamp, request ID, agent, book, operation ID, version, and result, but not the parameters or body.

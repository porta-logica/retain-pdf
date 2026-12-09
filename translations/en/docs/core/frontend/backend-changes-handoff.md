> English translation of [docs/core/frontend/backend-changes-handoff.md](../../../../../docs/core/frontend/backend-changes-handoff.md). The Chinese original is authoritative.

# Backend changes handoff (for the frontend)

> Note: this is a dated handoff record. The old addresses mentioned in it were all removed on 2026-10-18 (they return 404); for the old/new mapping see [job endpoint categories](../../api/01-Jobs/04-Job%20Endpoint%20Categories.md) and [download overview](../../api/07-Artifact%20Downloads/01-Download%20Overview.md).
>
> The sections about Studio (`studio-bridge`, `embed=studio`, clip to notes, reading position……) are history: on 2026-11-06 Studio stopped embedding RetainPDF and the frontend's embedding code was deleted,
> see [No longer looking after Studio](../../ops/planning/studio-workbench/20261106-Stop-Managing-Studio.md).

This document only records backend changes that **need the frontend's cooperation to take effect**: new endpoints, new fields, new error codes, and
exactly which frontend file has to change. Pure backend hardening (transaction boundaries, timeout cleanup and the like) is not recorded here.

Sorted by backend commit, newest first.

---

## AI control tree, phase 1: confirmation card for translation edits, "Ask me before editing translations" (feat/ai-control-tree)

> Frontend has wired it up (2026-11-29, `feat/ask-control-tree`, merged into main as 923cacb21): the local agent connects to the bridge with `job_id` and `conversation_id`; the confirmation card compares the old and new translation character by character; "Memory and settings" got "Ask me before editing translations".

2026-11-29, additive only, see [AI control tree](../../api/16-AI/03-AI-Controlled%20Trees.md), plan [AI control tree](../../ops/planning/reader-ask/20261129-AI-Controlled%20Trees.md),
[User decision: AI control tree](../../ops/planning/reader-ask/20261129-User-Defined%20-%20AI-Controlled%20Tree.md). Phase 1 is backend only; the three kinds of agent have not yet switched to the new tools, so the items below are only used once the agents switch over in phase 2, but they can be wired up already.
Contract `ask-conversations.v1`: `AskSettingsRecord` and `PatchAskSettingsInput` gained `confirm_agent_edits` (optional key; the backend always returns it).

| File | Now | Change to |
|---|---|---|
| `openSession` in `frontend/web/src/features/reader/domain/ask-port.ts` | The local agent connects to the bridge without `job_id` ("the local agent goes through retainpdf mcp, not needed") | The local agent also sends `?job_id=` (same as the built-in one; pass `merged-…` as is too): the bridge uses it to bind the book to this connection's control session, so the local agent can read the book being read. `conversation_id` can be sent along too (the source of memories) |
| `frontend/packages/ask/src/acp/permissions.ts` and where tool cards are drawn | Permission requests are drawn on the existing tool card by `toolCallId` | When the bridge asks the user on behalf of the control tree, it first sends a `session/update` `tool_call` (`toolCallId` is `retainpdf-control-N`, `kind: edit`, `content` is a `diff`: `path` holds the block id, `oldText` the old translation, `newText` the new translation), then sends `session/request_permission` about it, so with the current code it is drawn on this card; please check that the diff content renders. Three options: `allow_once` 「改」 ("Edit"), `allow_always` 「以后都不用问」 ("Don't ask again"), `reject_once` 「不改」 ("Don't edit"); answer as usual (`{outcome: {outcome: "selected", optionId}}`); the bridge takes the answer itself and does not forward it to the agent, then sends a `tool_call_update` (`completed` / `failed`) |
| Ask settings (next to the memory panel, `settings` / `setEnabled` in `ask-conversations-port.ts`) | Only "Let the AI use memory" | Add a toggle 「改译文前问我」 ("Ask me before editing translations"): `confirm_agent_edits` of `GET /ai/ask-settings`, changed with `PATCH {"confirm_agent_edits": bool}`. When the user clicks "Don't ask again" the backend turns it off, and settings must let them turn it back on. The fake settings in `frontend/web/src/platform/mock/ask-conversations.ts` can add this key |

## Body text of the translated PDF one step lighter (feat/pdf-font-weight-300)

2026-11-28: the user looked at samples at 400/380/360/340/300 and chose 300. Only the downloaded translated PDF changes: body text uses a static 300 instance cut from the Source Han Serif variable font
(`resources/fonts/RetainPDFSerifSC-W300.otf`; the OFL reserves the name "Source", so the modified cut is named RetainPDF Serif SC),
and the regular text in tables is the same; bold is unchanged. No endpoint change.

| File | Now | Change to |
|---|---|---|
| Fonts of the HTML page | The cluster `font` is usually `SourceHanSerifSC-Regular` | Re-rendered books will have `RetainPDFSerifSC-W300`. This `key` in the manifest's `fonts[]` gives a subset of the regular face (`weight` 400); just match by `key`, don't hard-code font names |
| Desktop | — | Desktop fonts are downloaded on demand (the npm package in `runtime_assets.json`). Font package 2.4.0 includes this lighter face (feat/runtime-fonts-w300, asset version `2.003R-w300`); the desktop app downloads the new package automatically at startup (about 58 MB) and uses the regular face until it has finished; no frontend change needed |

## Reader page loads only the original PDF: the layout states which original text to erase, tables go into the layout (feat/reader-layout-erase-tables)

2026-11-28, additive only. Items 1 and 2 of the frontend plan `docs/ops/planning/reader-redesign/20261128-阅读页只加载原文PDF.md`; endpoint in
[Reader endpoints](../../api/12-Reading/01-Reading%20API.md) "Layout from the typesetting engine". Contract `reader-data.v1`: the manifest gains `features`, each page entry gains `tables`,
the page gains `erase` and `tables` (new definitions `ReaderLayoutPaint`, `ReaderLayoutTable`). The engine was synced to the commit where table layout also carries fonts and formula SVGs.

| File | Now | Change to |
|---|---|---|
| Renderer for the HTML page / translation pane | Background image (`background`) → `covers` → text; tables are the original | When the manifest's `features` contains `erase`, don't download the background image: original page → `erase` → `covers` → each table's `cover`, `rules` → text of the body and tables (table blocks are drawn like body blocks, same fonts and formula SVGs). With empty `features` (layouts stored earlier) keep using the background image |
| Search, hover boxes | Only look at `blocks` | Table text is in `tables[].blocks` (block `id` is `<table block id>:r<row>c<column>`) and must be included |

## Reader page HTML page: draw from the typesetting engine's layout (feat/reader-layout, feat/reader-layout-fonts)

2026-11-28, additive only. Frontend requirement `docs/ops/planning/reader-redesign/20261128-HTML页照排版结果画-后端需求.md`, endpoint in
[Reader endpoints](../../api/12-Reading/01-Reading%20API.md) "Layout from the typesetting engine". Contract `reader-data.v1` gained `ReaderLayoutView`, `ReaderLayoutPage` and others.
The new endpoints have no `client_name`: add it when the frontend wires them up, together with generating the client, by running `npm --prefix frontend/packages/api run generate:client`.

| File | Now | Change to |
|---|---|---|
| Renderer of the HTML page | In development reads `?render_layout=<manifest>` | Read `GET /jobs/{id}/reader/layout`, fetch per page from `…/pages/{page_idx}`; draw `background` first (null means use the original page), then `covers`, then text; fonts come from the manifest's `fonts` (cluster `font` matches `key`), formulas are pasted from `…/reader/layout/<svg>`; when `available: false` and there is `generate`, show a "Generate HTML layout" button |
| Python dependencies of the desktop installer (`frontend/desktop/requirements-desktop-*.txt`, generated by `sync_backend_python_requirements.py`) | No fontTools, brotli | **Now included** (user decision 2026-11-28): the script gained `DESKTOP_PIPELINE_EXTRAS = ("reader-fonts",)`, the three desktop lists gained `brotli==1.2.1`, `fonttools==4.68.0` (about 5 MB), so the desktop app also has per-book font subsets. Desktop `scan-ocr` is not decided yet and not included |

## Reader page ask: thinking levels get names users understand, the last choice is remembered, report whether it really thought (feat/ask-thinking-levels)

2026-11-27, additive only. User: 「自带的 ai 对话为什么只有两个开和关的思考模式？太诡异了」 ("Why does the built-in AI chat only have two thinking modes, on and off? Too weird"), 「思考部分让后端去搞」 ("Let the backend handle the thinking part"). See "Thinking strength" in [Reader page ask](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md).
Handshake parameters and contracts are unchanged (ACP messages are not in the contracts).

- `options[].name` in `configOptions` is the English name shown to users (Off / On / Minimal / Low / Medium / High / XHigh / Max, capitalized; user: 「思考不要用中文!」 ("No Chinese for thinking!")),
  and this option's `name` is `Thinking`; there is a new `options[].description` (a one-sentence Chinese explanation of speed and cost), and the option itself also gained `description`. The frontend code that temporarily substitutes Chinese can go; display what is reported.
- DashScope's Qwen goes from two levels to five: `off` / `low` / `medium` / `high` / `max` (by thinking budget). Self-hosted Qwen3 and unrecognized models keep two levels.
- Remembering the last choice: when the user changes the level in the ask window, the backend records it per model connection, and next time a session opens `currentValue` is that level (the thinking depth in settings is unchanged). The frontend code that, after opening a session,
  uses `set_config_option` to restore the last choice still works; no conflict.
- After each answer, `_meta.retainpdf.usage.thinking`: `{level, thought, notice?}`. `thought` says whether this question really involved thinking; **when `notice` is present, please show it verbatim under that answer**
  (the model was guessed from the level to have thinking enabled, but no thinking content arrived, e.g. a self-hosted Qwen3 service that ignores the switch).

| File | Now | Change to |
|---|---|---|
| Thinking level of the ask window (where `thought_level` is drawn in `frontend/packages/ask`) | When `name` equals `value`, substitute Chinese | Show the reported `name`; `description` can go in a tooltip; the option's own `description` too |
| Usage under the answer (where `_meta.retainpdf.usage` is read) | Ignores `thinking` | If there is `usage.thinking.notice`, show this sentence under the answer (small grey text is enough) |

## Reader page ask: one question carries several sources (feat/ask-extra-selections)

2026-11-27, additive only, see "Messages" in [Main conversation and memory](../../api/16-AI/02-Main%20Conversation%20and%20Memory.md). Item 2 of the frontend handoff (`docs/ops/planning/reader-ask/20261127-提问窗七处改进.md` "Handed to the backend"):
the additional passages from "Add another passage" used to exist only in the text sent to the agent (`AskContext.extra`) and never made it into the message, so only the first one got a "?" on the book page, and they were lost on reopening or editing the question.
Contract `ask-conversations.v1`: both `AskConversationMessageInput` and `AskConversationMessageRecord` gained `extra_selections` (database v46).

| File | Now | Change to |
|---|---|---|
| The question in appending a round (`POST /api/v1/ai/ask-conversations/{id}/messages`) | Only carries the first `selection` | Put the others in order into `extra_selections: AskSelectionInput[]` (at most 4, written like `selection`); the first stays as `selection`. Only questions may carry it, a `selection` must be present, and those with a `document_id` must be the same book, otherwise `400`. **Old backends don't accept this field (400); merge frontend and backend together** |
| Drawing "?" on the book (`GET /api/v1/documents/{id}/ask-messages`), reopening a conversation, editing a question | Only uses `selection` / `page` | Each question gained `extra_selections: AskSelectionRecord[]` (`[]` if none); draw a "?" for each too, and restore them when editing a question. Sorting by page uses the first one's page |

## Reader page ask: main conversation per book (feat/ask-main-per-book)

2026-11-27, additive only (frontend has wired it up: `feat/ask-main-per-book-web`, fetching the main conversation with this book's `document_id`, clearing the window on switching books), see "Main conversation per book" in [Main conversation and memory](../../api/16-AI/02-Main%20Conversation%20and%20Memory.md), decision [Main conversation per book](../../ops/planning/reader-ask/20261127-Main%20Dialogue%20Organized%20by%20Book%20Chapters.md).
User feedback: 「主对话串了，好几个 pdf 打开都是同一个聊天框」 ("The main conversations got mixed up; several PDFs open the same chat box"); decided: one main conversation per book, user-level memory stays shared. Contract `ask-conversations.v1`:
`getMainAskConversation` gained an optional request body `EnsureAskMainConversationInput {document_id?}`, and `ListAskConversationsQuery` gained `document_id`.

| File | Now | Change to |
|---|---|---|
| Fetching the main conversation when opening the ask window (`POST /api/v1/ai/ask-conversations/main`) | No request body; all books share one | Inside a book send `{"document_id": "<this book>"}` to fetch or create this book's open main conversation; outside a book (or if you don't want per-book) send nothing as before and get the global one. **Old backends don't accept `document_id` (unknown request-body fields give 400); merge frontend and backend together** |
| Archive, "Archive and start a new main conversation" | Archives the global one | Archives this book's main conversation; fetching again gives this book a new one; other books are unaffected. `409 ask_main_conversation_open` is now per book |
| History / archive list (`GET /api/v1/ai/ask-conversations`) | Filter by `kind`, `status`, `parent_id` | To see only this book, add `document_id=<book>` (main conversations belonging to this book, side conversations opened in this book); main conversations returned have `document_id` saying which book they belong to (`null` is the global one) |
| Old data after upgrading | — | The former global main conversation is split by book: what was asked in each book goes into that book's main conversation, and what has no book stays in the global one (nothing for the frontend to do) |

## Reader page ask: messages record the agent session, deleting a conversation clears pi session files (fix/ask-conversation-pi-sessions)

2026-11-27, additive only. Found by the frontend on a real machine: after deleting a conversation, `retainpdf-pi`'s session files were still there.

| File | Now | Change to |
|---|---|---|
| Appending a round (`POST /api/v1/ai/ask-conversations/{id}/messages`) | No session | Both question and answer carry `session_id`: the `sessionId` of the ACP session used for this round (the one returned by `session/new`). When a conversation is deleted the backend uses it to delete pi's session files; without it they can't be deleted. Sending it for all agents is fine; for those without session files nothing happens |

## Reader page ask: editing a question already sent (feat/ask-edit-message)

2026-11-26, additive only, see "Editing a question already sent" in [Main conversation and memory](../../api/16-AI/02-Main%20Conversation%20and%20Memory.md). User decision: everything after it is voided and asking restarts from here.
Contract `ask-conversations.v1` gained fields and one endpoint (no `client_name`).

| File | Now | Change to |
|---|---|---|
| Questions in the main conversation (edit button) | None | Click "Edit", change it and submit: first `POST /api/v1/ai/ask-conversations/{id}/messages/{message_id}/supersede`, then open a new session (the context the built-in agent fetches no longer includes the voided ones) and ask with the edited question; when answered append a round as usual, with the question carrying `edited_from: <the one that was edited>` |
| Message list | Draws every message | Messages gained `superseded_at` and `edited_from`: those whose `superseded_at` is not null are collapsed into 「已改写，点开看原来的」 ("Rewritten, click to see the original"); questions with a value in `edited_from` can be marked "Edited". The paginated `compactions` contain only the effective compaction points |
| "?" on the book | Unchanged | No change: the backend no longer returns voided questions |

## RetainPDF + pi also has memory and earlier context (feat/pi-ask-memory)

2026-11-26, additive only, see "How to use RetainPDF + pi" in [Main conversation and memory](../../api/16-AI/02-Main%20Conversation%20and%20Memory.md). Contracts unchanged.

| File | Now | Change to |
|---|---|---|
| Reader page ask handshake (connecting `retainpdf-pi`) | Only `retainpdf` gets `conversation_id` | `retainpdf-pi` also gets `conversation_id`; with it, it fetches the earlier context itself (summary + last few rounds + memory), so the frontend must no longer stitch earlier rounds into text and send them. pi-acp's `initialize` has no `_meta.retainpdf`; identify it by agent id |
| Each question | `retainpdf` uses `_meta.retainpdf.selection` | `retainpdf-pi` doesn't receive `_meta`: keep writing the readable source passage before the question (「（RetainPDF 任务 …，第 N 页）」 ("(RetainPDF job …, page N)")) |
| "Remembered (undo)" | Looks at `_meta.retainpdf.memory` of `tool_call_update` | `retainpdf-pi`'s cards don't have this: after each question is answered, `GET /api/v1/ai/memories?source_conversation_id=<conversation>&created_after=<time this question started>`; if anything comes back draw 「已记住：……（撤销）」 ("Remembered: …… (undo)") and put the ids into `memory_ids` of the appended answer. Tool names are the same (`remember`, `search_memories`) |

## Reader page ask, phase 2: compacting the main conversation, backend writes side-conversation conclusions (feat/ask-compaction)

2026-11-26, additive only, see "Compaction" in [Main conversation and memory](../../api/16-AI/02-Main%20Conversation%20and%20Memory.md). Contract `ask-conversations.v1` only gains fields and two endpoints (no `client_name`).
User decision: the database is the master copy; compactions and side-conversation conclusions are both generated by the **backend** with the model in settings, regardless of which agent is in use.

| File | Now | Change to |
|---|---|---|
| `frontend/web/src/features/reader/domain/ask-port.ts` (appending a round) | Only looks at `messages` | The response gained `compaction_due`: when it is `true` and a model is set in settings, fire off `POST /api/v1/ai/ask-conversations/{id}/compactions` with body `{connection: {model, base_url, api_protocol, thinking, credential_ref}}` (same set as the built-in agent's handshake). No need to wait for it; on failure (`409 ask_compaction_nothing` / `ask_compaction_stale`, `502 ask_summarize_failed`) try again next time |
| Message list | Only messages | The paginated response gained `compactions: [{compaction_id, covers_to_seq, created_at}]` (all compaction points): after the message with `seq == covers_to_seq` draw 「之前的已压缩，点开看原文」 ("Earlier messages compacted, click to see the original"); to read the summary text use `GET …/compactions`; the original is still in the message pages |
| "End" a side conversation | Frontend supplies `summary` | Can switch to supplying only `summarize_with` (the same `connection` as above); the backend summarizes it into a card and fills it in; if `summary` is given it is still used. The backend has to wait for the model (up to 180 seconds), so the button needs an in-progress state; on `502 ask_summarize_failed` the side conversation is not ended and you can retry or let the user write it |
| Context for local agents | `context.text` | No change: after compaction, `text` contains an extra section 「【之前对话的摘要】」 ("[Summary of the earlier conversation]"), and `summary`, `summary_covers_to_seq` are also in the structured fields |

## Reader page ask: global main conversation, side conversations, memory (feat/ask-main-conversation)

2026-11-26, additive only, see [Main conversation and memory](../../api/16-AI/02-Main%20Conversation%20and%20Memory.md), plan [Main conversation, side conversations and memory](../../ops/planning/reader-ask/20261126-Main%20Dialogue,%20Sub-dialogue,%20and%20Memory.md).
New contract `ask-conversations.v1` (`@retainpdf/contracts/ask-conversations`; the endpoints have no `client_name` yet: add it when the frontend wires them up, together with generating the client).
The old per-book ask records `/documents/{id}/ask-threads` stay as they are, **kept read-only** (not migrated); new Q&A is no longer written there.

User decisions (2026-11-26): the backend database is the master copy of conversations, the agent only answers; one global main conversation (not split by book), each message records which book it belongs to; when a side conversation ends its conclusion goes back into the main conversation;
memory has a user level (always included) and a book level (fetched per book); when the agent remembers something the answer shows "Remembered (undo)"; selecting on the reader page **pops up nothing**; the main window reads the current selection only when a question is sent.

| File | Now | Change to |
|---|---|---|
| `frontend/web/src/features/reader/domain/ask-port.ts` | Ask records per book: `listAskThreads(documentId)`, create thread, after every answered round `PATCH` the whole thing | When opening the ask window `POST /ai/ask-conversations/main` to get the main conversation, `GET …/{id}/messages?limit=` to read history (scrolling up uses the first message's `seq` as `before_seq`); after every answered round `POST …/{id}/messages` with question and answer together; the question carries `selection` (next row), `document_id`, `agent_id`, `client_message_id` (safe to retry), the answer carries `thought`, `usage` and the `memory_ids` "remembered" in this round |
| `frontend/packages/reader/src/ask/ask-context.ts` (`anchorPreamble`), `AskContext` in `contract.ts` | The source is a passage of text, sent once before the first question of a new session | Keep sending that text (local agents only understand text); in addition put the structured source `{document_id, job_id, translation_version, pane, page, item_ids, selected_text, section?, source_text?, translated_text?, prefix?, suffix?}` into `_meta.retainpdf.selection` of `session/prompt` (only `page` is required; the frontend maps the selection to block ids). When the built-in agent's `initialize` reports `agentCapabilities._meta.retainpdf.selection`, the text can be omitted |
| `frontend/packages/ask/src/acp/adapter.ts` (stitches earlier rounds into 「我：…你：…」 ("Me: … You: …") when opening a new session) | Stitches text for every new session | Built-in agents: the handshake also sends `conversation_id` (the id of the main or side conversation); if it reports `agentCapabilities._meta.retainpdf.conversation`, **stop stitching** (it fetches memory and the last few rounds from the backend itself). Local agents: `GET /ai/ask-conversations/{id}/context?document_id=<book>` and put the returned `text` (memory + last few rounds) before the first question of the new session |
| Tool cards in the ask window | Drawn per ACP | When `_meta.retainpdf.memory` of `tool_call_update` has a value (`{id, scope, text, category, document_id, created, replaced}`), draw a small strip 「已记住：……（撤销）」 ("Remembered: …… (undo)"); undo calls `DELETE /ai/memories/{id}` (the old memory it replaced is restored); `created: false` means it was already remembered, draw no undo |
| Side conversations (new) | — | Clicking "Dig deeper" on an answer → `POST /ai/ask-conversations` `{parent_id, forked_from_message_id, title, document_id}`, title-bar breadcrumb "Main conversation › title"; ending → `POST …/{id}/close` `{summary}` (in phase 1 the frontend supplies the summary, e.g. by having the current agent summarize in one sentence; in phase 2 the backend generates it), back to the main conversation, and the returned `card` (`role: side_summary`) is drawn as a summary card that can be expanded to view the side conversation (`GET …/{side_id}/messages`) |
| "?" on book pages | `listAskThreads` | Additionally fetch `GET /documents/{id}/ask-messages` (questions in all conversations that belong to this book and have a page number); the old `ask-threads` can still be drawn and opened |
| Memory panel (new) | — | `GET /ai/memories?scope=&document_id=&q=&status=`, `PATCH /ai/memories/{id}`, `DELETE …`; the user adds their own with `POST /ai/memories` (`origin` defaults to `user`) |
| "Let the AI use memory" in settings (new, user decision 11-26) | — | The toggle reads `memory_enabled` from `GET /ai/ask-settings` (on by default) and changes it with `PATCH /ai/ask-settings` `{memory_enabled}`. Stored in the backend database, **do not** put it in browser settings. When it is off, the backend and built-in agents stop reading and remembering on their own; the frontend only needs to say on the memory panel 「AI 现在用不到这些记忆」 ("The AI can't use these memories right now"); memories already recorded can still be viewed, edited and deleted |
| "Delete" for the main conversation (user decision 11-26) | — | The UI only offers "Archive and start a new main conversation" (`PATCH …/{id}` `{status: "archived"}` then `POST …/main`); only archived main conversations get "Delete". Deleting an open main conversation gets `409 ask_main_conversation_open` from the backend. Side conversations can be deleted any time |

- "Remembered" by local agents only comes in phase 3 (via `retainpdf mcp`); then the frontend fills them in after each answered round with `GET /ai/memories?source_conversation_id=…&created_after=…`.
- New errors: `409 ask_conversation_not_open` (appending to an ended side conversation), `409 ask_main_conversation_open` (reopening an old main conversation while another is open; deleting an open main conversation),
  `409 ask_memory_limit`, `409 ask_memory_deleted`, `409 ask_memory_disabled` (agent records a memory while "Let the AI use memory" is off), `409 ask_conversation_limit`. In multi-user mode these endpoints return `404` (global data has no owner).
- Compaction (summaries and compaction points when the main conversation gets too long) comes in phase 2; then `summary` of the context endpoint has a value and message pages carry compaction points.

## Clearing pi sessions when deleting asks and books: ask records must carry `session_id` (fix/derived-follow-edits)

2026-11-26, additive only, see "Delete" in the ask-records section of [Reader page ask](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md). When a single ask or a book is deleted, the backend uses the ask record's
`session_id` to delete the session files `retainpdf-pi` keeps under `<data directory>/ask-pi/sessions/` (a second copy of the whole conversation). **At present the frontend sends no
`session_id` when creating or updating ask records, so they are all empty in the database and this cleanup matches nothing**: session files only ever accumulate. Endpoints and contracts are unchanged (`session_id` has always been optional).

| File | Now | Change to |
|---|---|---|
| `askThreadsPort.create` / `update` in `frontend/web/src/features/reader/domain/ask-port.ts` | `{agent_id, anchor, messages}` / `{agent_id?, messages}` | Add `session_id`: the `sessionId` returned by ACP `session/new` (if the same ask switched sessions, send the new one) |
| The two places in `frontend/packages/reader/src/ask/use-ask-threads.ts` that call `threads.create` / `threads.update` | Only pass `agentId`, `anchor`, `messages` | Pass the current session's `sessionId` to the port as well (add an optional `sessionId` to the port's input type) |

Sending it for other agents (`retainpdf`, local Claude Code, Codex) is fine: the backend only matches by session header inside pi's session directory and touches nothing that doesn't match.

---

## Reader page ask: built-in agents report thinking levels, changeable within the session (feat/ask-thought-level)

2026-11-26, additive only, see "Thinking strength: `configOptions` and `session/set_config_option`" in [Reader page ask](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md)
and "Thinking strength" under "RetainPDF + pi". Handshake parameters and contract `ai-agents.v1` are unchanged (ACP messages are not in the contract).

- The `session/new` results of both `retainpdf` and `retainpdf-pi` carry `configOptions` with a single item `{id: "thought_level", category: "thought_level", type: "select", currentValue, options: [{value, name}]}`;
  `options` are the levels this model actually has, from weakest to strongest (colouring by position works out exactly). **There is no `category: "model"` item**; the model is still the connection stored in the frontend's composed settings, and switching models reopens the session with new handshake parameters.
- `currentValue` is the level the handshake's `thinking` maps to (the mapping is in the endpoint docs and matches the requests actually sent).
- `session/set_config_option(configId: "thought_level", value)` only changes the next question and returns the whole `configOptions`; a `value` not in `options` returns `-32602`.
- Unrecognized models (not Claude or GPT, and not a DashScope, DeepSeek or Zhipu address): since 2026-11-27, those whose address is not `api.openai.com` (both OpenAI Chat and Responses count) report the generic `off` / `on` (on Chat, names containing qwen3 use the Qwen3 switch), and the frontend draws them as a toggle without changes; unrecognized ones on `api.openai.com` (`gpt-4o`) still report no `configOptions`, and the frontend doesn't show this field.

**No frontend change needed**: the current code in `frontend/packages/ask/src/acp/adapter.ts` (receives `configOptions`, after opening a session uses `set_config_option` to restore the last choice,
skips values not in `options`, receives `config_option_update`) matches exactly. Points to watch:

| File | Now | Note |
|---|---|---|
| `frontend/packages/ask/src/acp/config.ts` (reads `configOptions`) | Understands `value` / `name` / `description` | `retainpdf-pi`'s options carry `description: null` (from pi-acp; the bridge doesn't remove it); `retainpdf`'s have no `description` |
| Same / where the last chosen level is remembered | Remembers one value per `id` | Level names differ between the two agents and between models: Qwen and DeepSeek are `off` / `on` in `retainpdf` but `off` / `high` in `retainpdf-pi`; GPT-5 is `minimal`…`high`, from GPT-5.1 on it is `none`…`xhigh`. After switching models, skip a value not in the new `options` (as now) |
| Same | Receives `config_option_update` | `retainpdf` doesn't send it (the level only changes when the frontend changes it, and the result already has the whole set); `retainpdf-pi` sends one on every change (with the model item removed), plus the older `current_mode_update`, which can be ignored |

---

## On retry, discarding the checkpoint produces an event (fix/regroup-followups)

2026-11-26, additive only, see "The checkpoint can't be reused, already translated pages are discarded" in [Translation events](../../api/04-Translation/07-Translation%20Events.md). **Works without frontend changes**:
it is an ordinary progress event and its `message` is displayed as usual. To highlight "this run translated from scratch", read `payload.observation.resume_checkpoint_discarded`
(`source_attempt_id`, `reason`); don't decide by keywords in `message`.

---

## Reader page ask: interactive blocks in answers, the backend gives all three kinds of agent L0 and two tools (feat/ask-openui)

2026-11-26, additive only, see "Interactive blocks in answers" in [Reader page ask](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md), plan
[Interactive blocks backend implementation](../../ops/planning/reader-ask/20261126-Interactive-Block-Backend-Implementation.md). Endpoints, handshake parameters and contracts are unchanged; the two files in `contracts/openui/` are still generated by the frontend and only read by the backend.
**Works without frontend changes**: the system prompts of the two built-in agents and of local agents (via `retainpdf mcp`) include L0, and answers will contain ```` ```openui-lang ```` code blocks, which the frontend already renders.

### What the desktop app (`frontend/desktop`) has to do

If nothing is done: in the desktop app `contracts/openui/` can't be found, so interactive blocks are off entirely (no L0, no tools, answers as before); if the description files are found but there is no checker or Node,
`openui_spec` works, `openui_check` returns 「检查器用不了」 ("The checker is unavailable"), and the model writes by the description without checking.

| File | Old | New |
|---|---|---|
| `frontend/desktop/scripts/prepare-app.mjs` (next to the part that copies the rpr engine) | Not bundled | Copy the repository's `contracts/openui/ask-openui-prompt.v1.json` and `ask-openui-library.v1.json` to `path.join(outputBackendRoot, "contracts", "openui")` |
| Same | Not bundled | Bundle the checker: in `backend/openui-check` run `npm ci --omit=dev --ignore-scripts` (add environment variables `OPENUI_TELEMETRY_DISABLED=1`, `DO_NOT_TRACK=1`; **`--ignore-scripts` must not be omitted**, lang-core's postinstall is install telemetry), copy `bin/`, `lib/`, `node_modules/`, `package.json` to `path.join(outputBackendRoot, "openui-check")`, then delete `node_modules/.bin` (same as the rpr engine, so that signature traversal doesn't hit broken links). The dependencies are all pure JS (lang-core 1.2.0, ci-info, zod) and platform-independent |
| `buildBackendEnv` in `frontend/desktop/src/main/backend-env.js` | None | Add `RUST_API_OPENUI_DIR: path.join(backendRoot, "contracts", "openui")`, `RUST_API_OPENUI_CHECK_DIR: path.join(backendRoot, "openui-check")` (the desktop app's project root is `backendRoot`, so the backend's default location `<project root>/backend/openui-check` doesn't match and must be given explicitly) |
| Same | (`RUST_API_NODE_DIR`, see the earlier section "Installing local agents") | The checker uses the same Node: first `RUST_API_NODE_DIR`, then PATH. Node ≥ 20 is enough. A small script that uses Electron as node (`ELECTRON_RUN_AS_NODE=1 exec <Electron> "$@"`) also works |

- Node (added 2026-11-26, fix/openui-node-fallback): the desktop app doesn't need to bundle a separate Node for the checker. The backend looks for node in the order `RUST_API_NODE_DIR` → `RETAINPDF_NODE_BIN` (the desktop app already points it at the Electron binary; the typesetting engine and Word export use the same variable) → PATH; all three places that start the checker set `ELECTRON_RUN_AS_NODE=1`.

### What the frontend pages have to do (optional)

| File | Old | New |
|---|---|---|
| Tool cards in the ask window (`frontend/packages/ask`) | Only book-reading tools | Two more kinds of card: for `retainpdf` the `title` is 「取互动块说明：core、components:inputs」 ("Fetch interactive block description: core, components:inputs") (`kind: "read"`) and 「检查互动块」 ("Check interactive block") (`kind: "other"`), with summaries 「core、components:inputs（约 1874 token）」 ("core, components:inputs (about 1874 tokens)"), 「没问题」 ("No problems"), 「2 处问题：unknown-component、type-mismatch」 ("2 problems: unknown-component, type-mismatch"); for `retainpdf-pi` the `title` is the tool name `openui_spec` / `openui_check`; for local agents it is up to them (Claude Code usually `mcp__retainpdf__openui_check`). They can be collapsed to one line or hidden |
| The usage line (optional) | — | `_meta.retainpdf.usage.openui`: `spec_calls`, `sections`, `check_calls`, `check_problems`, `refused` (only present when this question called the interactive block tools) |
| "Let it fix it" | — | As before, just send the parse errors back as the next question; the built-in agents' quotas for fetching descriptions and checking are reset per question (2 fetches, 3 checks), and in the next question the model fetches the description again and fixes it |

## Display-formula numbers in scans: small CPU model recognizes crops (feat/formula-number-ocr-crop)

2026-11-26, additive only, plan [Small model for formula numbers in scans](../../ops/planning/ocr-normalization/20261126-Small-Model-for-Equation-Numbering-in-Scans.md).
`content.formula_number.source` in document.v1 gains a value `ocr_crop`, plus two optional fields `repaired` and `repaired_from` (see
"Display-formula numbers" in `backend/pipeline/retainpdf_pipeline/ocr/document_schema/README.md`). **No web frontend change needed** (it doesn't read this field yet).

The new dependencies `rapidocr==3.10.0`, `onnxruntime==1.32.0` are the extra `retainpdf-pipeline[scan-ocr]`: installed in the backend workspace (development environment, CI, Docker);
the desktop dependency lists are generated by `sync_backend_python_requirements.py` from required dependencies only, and **did not change this time**. The desktop app runs without them: this step is skipped,
`derived.formula_numbers.ocr_crop.skipped = "ocr_engine_unavailable"`, and normalization and translation proceed as usual (`ops/release/desktop_python_check.py` already registers `rapidocr`
as an optional import). When the desktop app is to use this feature:

| File | Old | New |
|---|---|---|
| The three `frontend/desktop/requirements-desktop-*.txt` targets in `.github/scripts/sync_backend_python_requirements.py` | `_render_requirements(pipeline_runtime, …)` | Use `docker_runtime` like Docker (required + the `scan-ocr` extra) and rerun the script to generate |
| The generated `frontend/desktop/requirements-desktop-{posix,windows,macos}.txt` | Ends at `urllib3==2.5.0` | Two more lines `onnxruntime==1.32.0`, `rapidocr==3.10.0` (pip also pulls in numpy, opencv-python-headless, shapely, pyclipper, omegaconf, PyYAML, tqdm, colorlog, six, protobuf, flatbuffers) |

Size (of these new packages):

| Platform | Wheels (download) | Installed |
|---|---|---|
| macOS arm64 | about 100 MB (onnxruntime 22.5, opencv 25.8, rapidocr 27.3, numpy 5.5–15) | measured locally about 215 MB (onnxruntime 80, cv2 67, rapidocr 32 including 31 MB of models, numpy 24, shapely 5) |
| Linux x86_64 | about 138 MB (opencv 63.7, onnxruntime 27.8, rapidocr 27.3, numpy 16.9) | measured about 350 MB (unpacking manylinux_2_28 wheels) |
| Windows x64 | about 106 MB (opencv 47.8, rapidocr 27.3, onnxruntime 16.7, numpy 12.6) | not measured, estimated around 250 MB |

Watch out for:

- onnxruntime 1.32.0 has **no macOS x86_64 (Intel) wheel**; the macOS wheels of opencv-python-headless 5.1.0.95 require **macOS 15** or later.
  For the desktop app to support Intel Macs or older macOS, it has to pin opencv 4.x separately for desktop (rapidocr needs ≥ 4.5.1.48) and not install onnxruntime on Intel (this step is skipped).
- The Linux installer only installs manylinux wheels (`--only-binary=:all:`): all the above have manylinux_2_28 wheels, so the glibc baseline check (2.28) should pass; not tested.
- The models are the ones bundled in the rapidocr package (PP-OCRv6 small detection + recognition, about 31 MB), not downloaded from the network, so nothing extra to package.

---

## Reader page ask: the backend installs local agents, the desktop app installs pi and Claude Code by default (feat/acp-agent-install)

2026-11-26, additive only, see "Installing local agents" in [Reader page ask](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md), plan
[Installing local agents by default](../../ops/planning/reader-ask/20261126-Install-Local-Agent-by-Default.md). **Works without frontend changes**: the list shape is unchanged,
there is only an extra `install_status`; in the recommended list Google Antigravity (`antigravity-acp`) replaces Gemini CLI (`gemini` is still listed, but no longer `featured`).
The new endpoint `POST /api/v1/ai/agents/:agent_id/install` is registered as `by(none)`; once the frontend and desktop wire it up, change it to `by(web)` / `by(desktop)`.

### What the desktop app (`frontend/desktop`) has to do

| File | Old | New |
|---|---|---|
| `buildBackendEnv` in `frontend/desktop/src/main/backend-env.js` | None | Add `RUST_API_ACP_DEFAULT_INSTALL: "1"`: after starting, the backend installs pi (with pi-acp) and the Claude Code adapter into `<data directory>/acp-agents/` in the background (skipping ones the user already has on PATH), without blocking startup |
| Same | None | Add `RUST_API_NODE_DIR: <directory of the bundled Node>`: the level holding `node` and `npm` (on macOS / Linux the `bin/` of the Node distribution, on Windows the root holding `node.exe`, `npm.cmd`; the backend also accepts the distribution root). When unset the backend uses npm on PATH; if there is none on PATH either, pi-acp can't be installed (`install_status.reason` says npm can't be found), and the Claude Code adapter switches to the archive on macOS / Linux |
| Packaging script (around `frontend/desktop/scripts/prepare-app.mjs`) | No Node bundled (Word export and rpr use Electron as node) | Bundle an official Node, **≥ 22.19** (required by pi 1.6.1), placed in the resources directory per platform. To save space you can also use Electron as node: put a small script named `node` in the directory (`ELECTRON_RUN_AS_NODE=1 exec <Electron> "$@"`) plus the `npm` from an npm package; on Windows npm's `.cmd` wrapper finds node differently, so not recommended |

- When the backend starts npm and the managed npm packages, it puts this directory first on the child process PATH (the npm packages' entry points are `#!/usr/bin/env node`), so the desktop shell doesn't need to change PATH.
- The first install of pi + pi-acp is about 170 MB (75 seconds on this machine); the Claude Code adapter is larger; npm uses the user's `~/.npm` cache.
- On macOS, archives the backend downloads with reqwest carry no quarantine attribute, so they run right after unpacking.

### What the frontend pages have to do (recommended)

| File | Old | New |
|---|---|---|
| `AgentRow` in `frontend/web/src/features/reader/domain/ask-port.ts` | No `install_status` | Additional optional `install_status: {state, managed, installable, method?, installed_version?, error?, reason?}`; `state` is `missing` / `installing` / `installed` / `failed` |
| Same, agents not installed | Show `install` (terminal command) or `install_url` | When `install_status.installable` is true, show an "Install" button: `POST /api/v1/ai/agents/{id}/install` (no request body, returns 202 / 200, `data` is this agent's new state), then `GET /ai/agents` about every 2 seconds until `state` is no longer `installing`; on `failed` show `error`, clicking again is allowed; when `installable` is false, show `install` / `install_url` as before, and `reason` can be a tooltip |
| `frontend/packages/api` (generated client) | Only `listAiAgents` | The new endpoint has no `client_name` in the contract; the frontend adds its own name (e.g. `installAiAgent`) and then runs `npm --prefix frontend/packages/api run generate:client` |
| `frontend/web/src/platform/mock/ask-agent.ts` (optional) | No install status | In demo mode one agent can carry `installable: true` to try the button |

- The install endpoint has the same gate as starting local agents: only pages opened at a local address can install (LAN sharing and going through a proxy get 403); multi-user and servers always get 403.
  Unknown agents get 404, built-in ones 400, and ones the backend can't install 409 (`error.details.reason = "agent_not_installable"`, `message` gives the reason).
- The status lives only in backend memory: after a backend restart, an install in progress stops (the next install cleans up the leftovers) and failure reasons are gone.

## Reader page ask: second built-in agent "RetainPDF + pi" (feat/pi-agent)

2026-11-26, additive only, see "RetainPDF + pi" in [Reader page ask](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md), plan
[RetainPDF plus pi](../../ops/planning/reader-ask/20261126-RetainPDF-Add-pi.md). The second row of `GET /api/v1/ai/agents` is new:
`{"id": "retainpdf-pi", "name": "RetainPDF + pi", "kind": "builtin", …}`: it uses the model in settings, and the agent is the locally installed pi (plus our book-reading extension).
Only usable within the local-agent gate (single machine, opened locally); without pi-acp / pi installed it is `available: false`, with `reason` and `install` as for local agents.

**Without frontend changes**: this row shows up in the list, but the frontend currently only sends model configuration for `id === "retainpdf"`, so clicking it makes the handshake lack `model` / `credential_ref` and returns `400`.

What the frontend has to change:

| File | Old | New |
|---|---|---|
| `toReaderAgents` in `frontend/web/src/features/reader/domain/ask-port.ts` | `const builtin = id === BUILTIN_AGENT_ID` | `const builtin = row.kind === "builtin"` (both built-in ones "use the translation model in settings" and both need a model configured in settings; `acceptsImages` is `true` for both) |
| Same, `openSession` | Only when `agentId === BUILTIN_AGENT_ID` does it send `builtinModelQuery()`, `credential_ref` (`ensureAskCredential`), `job_id` | Decide by `kind === "builtin"` of this row in the list (if `openSession` can't get the row, it can for now recognize `agentId === "retainpdf" \|\| agentId === "retainpdf-pi"`), and send all three |
| Same, `description` | Built-in ones say 「用设置里的翻译模型」 ("Uses the translation model in settings") | `retainpdf-pi` can use the `description` from the backend (「用设置里的模型，agent 骨架是本机装的 pi……」 ("Uses the model in settings; the agent framework is the locally installed pi……")), or say 「用设置里的翻译模型（pi）」 ("Uses the translation model in settings (pi)") |
| `frontend/web/tests/reader/reader-ask-port.test.mjs` (optional) | Only `retainpdf` as builtin | Add a `retainpdf-pi` row and test that it also sends model configuration |

Differences from `retainpdf` once connected (behaviour of pi-acp 0.0.35; the ask window just draws per ACP):

- The tool card's `title` is the tool name (`read_pages`, `search_book`, `view_page`), `kind` is `other`; `rawInput` holds the parameters the model gave, from which you can build "Read pages 5 and 6" yourself as the Python version does.
- No `_meta.retainpdf.usage`: `usage_update` only has `used` / `size`, the `session/prompt` result only has `stopReason`, so the usage line can only show how much context is used.
- Extra `session_info_update` (session title, taken by pi-acp from the beginning of the question) and `available_commands_update` (pi-acp's slash commands: `compact`, `export`……), which needn't be shown.
- `initialize` returns `loadSession: true` (pi's sessions live in the backend's `<data directory>/ask-pi/sessions`); a future "reopen and keep asking" can use `session/load`.
- If the model tries to call other tools (bash and the like) you will see a failed card with `kind: "execute"` (「Tool bash not found」); that is the lockdown, not an error.

---

## Reader page ask: local agents now come from the official ACP registry (feat/acp-registry)

2026-11-26, additive only, see "Which agents are available" in [Reader page ask](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md), plan
[Official ACP registry](../../ops/planning/reader-ask/20261126-ACP-Official-Registry.md). **Works without frontend changes**: `GET /api/v1/ai/agents` keeps its shape,
the three ids `claude-code`, `codex`, `gemini` are unchanged, only the local agents go from 3 to 42 (pi, OpenCode, Qwen Code, Kimi Code, goose, Copilot, Cursor……),
with installed ones first.

What the frontend should change (recommended):

| File | Old | New |
|---|---|---|
| `AgentRow` in `frontend/web/src/features/reader/domain/ask-port.ts` | `{id, name, kind, available, reason, launch, install}` | Additional optional `registry_id`, `description` (one English sentence), `version`, `homepage`, `license`, `distribution` (`binary` / `npx` / `uvx`), `install_url`, `featured` |
| Same, listing agents | List all | 42 is too long: only expand the `available` and `featured` ones (10 recommended), and fold the other uninstalled ones into "More" |
| Same, hint for uninstalled ones | Show `install` (install command) | Agents distributed only as archives (goose, Cursor, OpenCode……) have no `install`; they give `install_url` (download address); `reason` also says 「下载……解压，把 X 放进 PATH」 ("Download …… unpack, put X on PATH"). `homepage` can become a "Docs" link |
| `frontend/web/src/platform/mock/ask-agent.ts` (optional) | Three agents | Demo mode can add pi and use `registry_id`, `featured` to try the folding |

- The handshake address is unchanged; registry ids are accepted too (`/ai/agents/claude-acp/acp` equals `claude-code`), the frontend just keeps using the `id` from the list.
- Tested: Gemini CLI personal edition returns `-32000` on `session/new` (Google stopped personal Code Assist; switch to an API key or migrate to Antigravity); Grok returns
  `Authentication required` (needs ACP's `authenticate`). The bridge passes both errors through as is; the ask window should just display the JSON-RPC error's `message`.
- pi (`pi-acp`) doesn't accept the `retainpdf` MCP service the bridge adds, so it can't read the book and answers only from the source passage.
- The wording "local Claude Code / Codex / Gemini" in `docs/core/frontend/reader-ask.md` should be updated by the frontend when it makes these changes.

---

## Reader page ask: the built-in agent reads the book itself (feat/ask-agent-tools)

2026-11-25, additive only, see "The built-in agent reads the book" in [Reader page ask](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md), plan
[Built-in agent reads the book](../../ops/planning/reader-ask/20261125-Read-with-Built-in-Agent.md). Without frontend changes, the built-in agent answers only from the source passage as before.

What the frontend has to change (the part of `frontend/web/src/features/reader/domain/ask-port.ts` that connects to agents):

| | Old | New |
|---|---|---|
| Connecting the built-in agent | `WS /api/v1/ai/agents/retainpdf/acp?api_key=…&model=…&base_url=…&api_protocol=…&thinking=…&credential_ref=…` | Also add `&job_id=<the reader page's job id>` (the one used to open the reader page; pass merged reading's `merged-…` as is; URL-encode it). Local agents don't need it |

- New handshake errors (before the upgrade, HTTP): wrong characters in `job_id` `400`, no such job `404`, not your own in multi-user mode `403`.
- Once connected there are ACP tool cards: the code has already given the model the nearby material, so questions about the passage itself usually call no tools; when asking about other parts of the book (「书里别处怎么用这个词」 ("How is this word used elsewhere in the book"),
  「第 30 页讲什么」 ("What is page 30 about"), 「全书讲什么」 ("What is the whole book about")) the agent reads pages and searches the book. Each tool gets one
  `tool_call` (`title` such as 「读第 5、6 页」 ("Read pages 5 and 6"), 「在书里找「Hamiltonian」」 ("Search the book for 'Hamiltonian'"), `kind` is `read` / `search` / `fetch`, `status: in_progress`)
  and one `tool_call_update` (`completed` / `failed`, `content` is a one-sentence summary). Just draw per ACP; no permission needed (no `session/request_permission` is sent).
- `_meta.retainpdf.usage` of `usage_update` gained `rounds`, `tool_calls`, `context` (which pages and how many blocks the code fetched automatically);
  tokens are summed over rounds; ask records store it as is.
- Optional (later): put `_meta: {retainpdf: {anchor: {page, item_id, selection, source_text, translated_text}}}` in the `session/prompt` parameters
  (the anchor format of ask records). Without it, the agent recognizes the source from what `anchorPreamble` writes (`frontend/packages/reader/src/ask/ask-context.ts`; before 2026-11-26 it was `anchorPromptBlocks` in `acp-adapter.ts`) (the last line 「（RetainPDF 任务 …，块 …，第 … 页）」 ("(RetainPDF job …, block …, page …)") and
  「我选中的这段：」 ("The passage I selected:"), 「这一块的原文：」 ("Original text of this block:"), 「这一块的译文：」 ("Translation of this block:")), so **tell the backend before changing how that source passage is written**, or switch to sending `_meta` first.

---

## Reader page ask: ask records stored in the backend (feat/ask-records)

2026-11-25, new endpoints, additive only, see "Ask records" in [Reader page ask](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md) and contract `ask-threads.v1`
(`@retainpdf/contracts/ask-threads`, src and dist generated). The "?" on book pages can now be read from the backend instead of living only in memory:

| Method | Address | Request body | Returned `data` |
|---|---|---|---|
| `GET` | `/api/v1/documents/{document_id}/ask-threads` | — | `AskThreadListView`: `{threads: AskThreadRecord[]}`, most recently changed first, without the Q&A text |
| `POST` | `/api/v1/documents/{document_id}/ask-threads` | `CreateAskThreadInput`: `{agent_id, session_id?, anchor, messages?}` | `AskThreadView` |
| `GET` | `/api/v1/documents/{document_id}/ask-threads/{thread_id}` | — | `AskThreadView` |
| `PATCH` | `/api/v1/documents/{document_id}/ask-threads/{thread_id}` | `PatchAskThreadInput`: `{agent_id?, session_id?, messages?}` | `AskThreadView` |
| `DELETE` | `/api/v1/documents/{document_id}/ask-threads/{thread_id}` | — | `{thread_id, deleted: true}` |

- `AskThreadRecord`: `thread_id` (starts with `ask-`), `document_id`, `agent_id`, `session_id` (may be null), `title` (the backend takes the first question sentence, at most 80 characters),
  `anchor`, `message_count`, `created_at`, `updated_at`. `AskThreadView` additionally has `messages: [{role, text, thought, usage}]`
  (`role` is `user` / `assistant`; `thought`, `usage` are null if absent; `usage` is stored as is, just put `_meta.retainpdf.usage` there).
- `anchor` is `ReaderAskAnchor` with underscores: `{pane, page, item_id, selection, source_text, translated_text, section, point}`
  (`point` is `{x, y}` or null). In requests only `pane` and `page` are required; responses have every key.
- Suggested wiring (`ReaderAskMarks` in `packages/reader`, `ask-port.ts` in web; the frontend decides): on opening a book `GET` the list and draw "?"; after the first round is answered `POST`
  (with `messages`); after each later answered round `PATCH` the whole conversation once (`messages` replaced wholesale; resending the same set is fine); clicking "?" does one `GET` and opens it; deleting "?" is `DELETE`.
- On reopening, the agent side is a new session: bring the recorded Q&A into the first question, get the new `sessionId`, then `PATCH` `session_id`. `session/load` for the built-in agent comes later.
- Errors: book missing, or this ask not on this book: 404; the book already has 500 asks: 409 `ask_thread_limit`; wrong fields or too long (50000 characters per message text, 200 messages / 1 MB per ask): 400.
- The contract **has no `client_name`** (the frontend's generated client has a drift check): when the frontend wires it up, add
  `client_name` to the 5 endpoints in both contracts (`contracts/`, `backend/contracts/`) (e.g. `listAskThreads`, `createAskThread`, `getAskThread`, `patchAskThread`, `deleteAskThread`), run `npm run generate` (contracts)
  and `npm run generate:client`, in the same commit.

---

## Reader page ask: agent list and ACP bridge (feat/acp-bridge)

2026-11-25, new endpoints, see [Reader page ask](../../api/16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md) and contract `ai-agents.v1` (`@retainpdf/contracts/ai-agents`):

- `GET /api/v1/ai/agents`: built-in + local agents, `available`, `reason`, `launch`; `local_agents.enabled`. The contract **has no `client_name` for now**:
  the generated client (`frontend/packages/api`) has a drift check, and if the backend added the name the frontend tests would go red. When the frontend wires it up, add `client_name` in the contract (e.g. `listAiAgents`),
  change both contracts (`contracts/`, `backend/contracts/`) together, run `npm run generate` (contracts) and `npm run generate:client`, in the same commit.
- WebSocket `GET /api/v1/ai/agents/{agent_id}/acp?api_key=…`: ACP passed through as is; built-in agents additionally take `model`, `base_url`, `api_protocol`,
  `thinking`, `credential_ref`. Failures before the handshake are HTTP errors (400 / 403 / 404); after connecting, agent exit closes with code 1011.
- The built-in agent itself (Python `retainpdf_ask_agent`) is step 2; until it is merged, connecting to `retainpdf` immediately gives 1011.
- Desktop LAN sharing blocks `/api/v1/ai` (already added by frontend feat/reader-ask).

---

## TOC agent: `translation.toc` when creating jobs (feat/toc-agent)

2026-11-25, additive only, **no frontend change needed**, see "TOC translation (`toc`)" in [Translation parameters](../../api/04-Translation/01-Translation%20Parameters.md):

- `TranslationInput` in contracts `create-job.v1` / `library-documents.v1` and `PublicTranslationInput` in `job-status.v1` gain an optional field
  `toc` (`agent` default / `translate`); src and dist of `@retainpdf/contracts` were regenerated, and `CREATE_JOB_SECTION_FIELDS.translation` gained `toc`.
- Not submitted means `agent`: the TOC agent runs alongside the normal translation, and TOC entries and body headings with the same name get the same translation. No need to put it in the UI; for a future switch to let users turn it off, submit `translate`.
- The request parameters echoed in job details show `translation.toc` (old jobs echo `agent`).

---

## Preventing duplicate submissions: duplicate check on resume, `Idempotency-Key` request header (feat/job-idempotency)

2026-11-24, additive only, see [Preventing duplicate submissions](../../api/00-Conventions/06-Idempotency.md) and
[decision record](../../ops/planning/api-reorg/20261124-prevent-duplicate-submissions.md):

- **Duplicate check when resume or retry produces a new job (takes effect without frontend changes)**: `POST /jobs/{id}/actions/resume` (old name `rerun`), `retry-stage` (when it produces a new job),
  `resolve-ocr-ambiguity`: if this job has already been resumed / retried into a new job that is still queued or running, they return `409`,
  `error.details.reason = "derived_job_active"`, and `error.details.active_job_id` is that job's id. `ActionBlockReason` in contract `job-actions.v1`
  gained this value, and the dist of `@retainpdf/contracts` was regenerated; the generated client in `frontend/packages/api` doesn't change.
  The frontend's `reason` branch already treats unknown values as "state not allowed, see message", so nothing breaks without changes (the English message is shown).
- **New request header `Idempotency-Key`** (behaviour completely unchanged without it): accepted by `POST /jobs`, `POST /documents/{id}/translate`, `/ocr`,
  `POST /jobs/{id}/actions/resume` (and `rerun`), `retry-stage`, `resolve-ocr-ambiguity`. When the same request arrives a second time with the same key,
  it is not executed again; the first 2xx result is returned as is with response header `Idempotent-Replayed: true`; if the previous one is still being processed, `409 idempotency_key_in_flight`;
  same key with a different request body, `409 idempotency_key_reused`; invalid key, `400`. Records are kept for 24 hours. CORS: in single-machine mode request headers are echoed and all response headers exposed,
  no change needed; desktop LAN forwarding (`frontend/desktop/src/main/lan-share.js`) only strips a few fixed headers and forwards this one as usual.

What the frontend has to do:
1. Add `headers?: Record<string, string>` to `RequestOptions` in `frontend/packages/api/src/request.ts`, and merge it in when `request()` sends
   (old: only `signal`, `fetchImpl`, `onError`; new: an extra `headers`; the generated client functions don't change, they pass `options` down as is).
2. Generate a UUID (`crypto.randomUUID()`) each time the user clicks "Translate / Resume / Retry" and put it in `Idempotency-Key`; **network retries of the same click
   (including automatic resends after a timeout) reuse the same one**, the next click gets a new one. Entry points to change:
   - `createJob` (`POST /jobs`) in `frontend/packages/api/src/jobs-submit.ts`;
   - `translateDocument`, `ocrDocument` in `frontend/packages/api/src/documents.ts`;
   - `resumeJob`, `retryJobStage`, `resolveOcrAmbiguity` in `frontend/packages/api/src/jobs-actions.ts`.
   Old: `actions.resumeJob(apiPrefix, { job_id, body }, { onError: submitFailure() })`; new: the caller passes in a key,
   `{ onError: submitFailure(), headers: { "Idempotency-Key": key } }`. The key is generated where the button is clicked (e.g. `libraryController.resumeJob` and the like),
   and retry logic resends with the same key.
3. How to show the new 409 reasons (branch on `error.details.reason`, don't parse message):
   - `derived_job_active`: 「这个任务已经在续跑 / 重试中（任务 {active_job_id}），等它结束或先取消它。」 ("This job is already being resumed / retried (job {active_job_id}); wait for it to finish or cancel it first.") Give a link to that job
     (in book details that means switching to that job and refreshing the job list). The button needn't be greyed out; `disabled_code` of `GET /actions` won't contain this value.
   - `idempotency_key_in_flight`: a resend of the same click ran into the first one still being processed; wait a second or two and send again with the **same key**; no need to tell the user.
   - `idempotency_key_reused`: the frontend's own bug (the same key sent with different requests); log it and use a new key; show the user the generic 「提交失败，请重试」 ("Submission failed, please retry").
   - The response header `Idempotent-Replayed: true` only tells you it was a replay; the result is the same as the first time, treat it as success.
4. Frontend tests: no test pins `ActionBlockReason`; if book details has a table of texts per reason (`job-failure-model.ts` and the like), add the three values above.

The frontend has caught up (`feat/idempotent-submit`, 2026-11-25), with two differences from the suggestions above:
- The key isn't passed in from the button; the 6 submit functions of `@retainpdf/api` (`createJob`, `translateDocument`, `ocrDocument`, `resumeJob`,
  `retryJobStage`, `resolveOcrAmbiguity`) generate it themselves on each call (`newIdempotencyKey()` in `src/idempotency.ts`): the frontend has no automatic resends,
  so one call is one click. `RequestOptions` gained `idempotencyKey?: string`, not a generic `headers`.
  `crypto.randomUUID` only exists in a secure context (not when opened over LAN at `http://192.168.x.x`); it falls back to building a UUID v4 from `getRandomValues`.
- `derived_job_active` doesn't say "wait for it to finish" but switches straight to that job: the web's `platform/api/domains/jobs-actions.ts` turns this 409 from resume / retry
  into a receipt pointing at `active_job_id` (`already_active: true`), and book details, the job center and job details all switch over and follow progress the same way as a successful submission;
  the job-details notice says 「已经有一个从这里续跑出来的任务在跑（编号），正在跳转」 ("A job resumed from here is already running (id), redirecting"). OCR ambiguity handling in `ocr-ambiguity-recovery.ts` follows that job the same way.
  `HttpError` gained `activeJobId`. Without `active_job_id` it falls back to the notice text (`describeActionError`).
- `idempotency_key_in_flight` / `idempotency_key_reused` can't happen with a fresh key every time; `in_flight` only keeps a fallback sentence.
- Tests: `frontend/web/tests/platform/idempotent-submit.test.mjs`.

---

## Malformed request bodies uniformly return 400, use of the top-level `code` (fix/api-error-format)

2026-11-24, **no frontend change needed**, see [Request body errors uniformly return 400](../../ops/planning/api-reorg/20261124-standardize-invalid-request-bodies-to-return-400.md):

- **Wrong request-body types, missing required fields, unknown enum values: `422 UNPROCESSABLE_ENTITY` (top-level `42200`) → `400 BAD_REQUEST` (top-level `40000`)**,
  `error.details.reason = "schema_mismatch"`, `message` unchanged. This applies to every endpoint that receives its body with `ApiJson` (credentials, glossaries, editing a single translation,
  job actions, library, settings……). The two kinds that were already 400 also gain a reason: not JSON `invalid_json`, unknown field `unknown_field`.
  See [Authentication and errors · Malformed request body (400)](../../api/00-Conventions/02-Authentication%20and%20Errors.md#请求体写错400).
- `frontend/` was checked: nowhere in the source decides by `422`, `42200` or `UNPROCESSABLE_ENTITY`. A single translation edit whose **content** fails the check is still
  `422 TRANSLATION_REVISION_REJECTED` (`frontend/packages/api/src/translation-debug.ts` explains it in plain words by `details.reason`, which still works);
  the 422s in tests (`tests/shared/translation-debug-client.test.mjs`, `tests/book-detail/edit-translation.test.mjs`,
  `tests/reader/reader-block-edit.test.mjs`, `tests/shared/document-ocr-client.test.mjs`) are either this one or self-made fake responses, unaffected.
- **Existing behaviour of the top-level `code` is unchanged**: mostly numbers; credentials, book metadata suggestions, live translation view, single translation edits, creating jobs reusing OCR, and accounts use strings
  (list in [Response format · Types of the top-level code](../../api/00-Conventions/01-Response%20Format.md#顶层-code-的类型)). From now on, frontend branching should only look at
  `error.code` and `error.details.reason`, not the top-level `code` or its type; errors the backend adds in future always have a numeric top-level `code`.

---

## Failure brief carries `failure_code`, unsupported region gets its own code (feat/failure-brief-code)

2026-11-24, additive only, see [Failure brief carries the failure code](../../ops/planning/error-codes/20261124-Include%20Error%20Codes%20in%20Failure%20Summaries.md):

- **The failure brief in job lists (`JobFailureBriefView`, `failure` of `GET /jobs`, `GET /documents/{id}/jobs`) gains an optional `failure_code`**,
  the same value as `failure.failure_code` in job details; when there is no failure code, or only the fallback `unknown` from old data, the key is absent entirely. Contracts
  `job-status.v1`, `library-documents.v1` are changed and the dist of `@retainpdf/contracts` regenerated; the generated client in `frontend/packages/api` doesn't change
  (`generate:client:check` is green).
- **The failure code for an unsupported region changes from `auth_failed` to `upstream_region_unsupported`** (new jobs; old job records unchanged). `failure_category` is still
  `auth`, `retryable=false`, `resume_from=translation`, `summary` 「所在地区不支持这个翻译服务商」 ("This translation provider doesn't support your region"), `recovery_hint` says to switch network or provider, switching Key doesn't help.
  The frontend currently displays by `category`, so nothing breaks without changes (still the "credentials rejected" wording).

What the frontend has to do (this change is for these two):
1. `frontend/web/src/features/book-detail/domain/job-failure-model.ts`: `failureAdvice` first looks up `brief.failure_code` in a table and uses it if found;
   otherwise it falls back to looking up `BY_CATEGORY` by `category`. Two suggested entries:
   - `upstream_model_unavailable`: title 「翻译模型不可用」 ("Translation model unavailable"), explanation 「模型名写错、这个 Key 没开通该模型，或接口地址写错，原样重试没用。去设置里改好模型后从翻译继续，不会重做 OCR。」 ("The model name is wrong, this Key doesn't have the model enabled, or the endpoint address is wrong; retrying unchanged won't help. Fix the model in settings and continue from translation; OCR won't be redone."), `retryLikelyHelps: false`, `settingsAction: "去设置改模型"` ("Change the model in settings");
   - `upstream_region_unsupported`: title 「服务商不支持当前地区」 ("Provider doesn't support your current region"), explanation 「服务商不向当前网络所在的地区提供服务，换 Key 没用。换网络或在设置里换一个翻译服务商后，从翻译继续。」 ("The provider doesn't serve the region your current network is in; switching Key won't help. Switch network or choose another translation provider in settings, then continue from translation."), `retryLikelyHelps: false`, `settingsAction: "去设置换服务商"` ("Switch provider in settings").
   Add `failure_code?: string` to the hand-written `JobFailureBrief` type (`@/platform/contracts/library-payloads.js`), or switch to the generated `JobFailureBriefView`.
2. Add to `STOP_REASON_TEXT` in `frontend/web/src/features/editorial-room/domain/narration.ts`
   `model_unavailable: "模型不可用（名字写错或没开通），改好后可以接着跑"` ("Model unavailable (wrong name or not enabled); fix it and you can continue"),
   `region_unsupported: "服务商不支持当前地区，换网络或换服务商后可以接着跑"` ("Provider doesn't support the current region; switch network or provider and you can continue") (the previous section fix/llm-request-codes already wrote this; do them together this time).

---

## Server version header, security response headers (feat/api-response-headers)

2026-11-24, additive only, **no frontend change needed**, details in [Authentication and errors · Version and security response headers](../../api/00-Conventions/02-Authentication%20and%20Errors.md#版本和安全响应头):

- **Every response carries `X-RetainPDF-Version`** (both ports, errors and preflights too); the value is the application version (like `2026.11.23`; if not injected at build time it is
  `0.0.0+unknown`), from the same source as the frontend's `APP_VERSION` (`RETAIN_PDF_VERSION`). The `data` of `GET /health` gains `version` (same value) and
  `build` (commit hash, `null` if unavailable). Under Docker the web image and backend image may be upgraded differently; if the frontend later wants to warn "web and backend versions differ",
  it can read this header on any API response and compare with `APP_VERSION` (readable cross-origin in single-machine mode too, CORS exposes all headers); don't warn when either side is `0.0.0+unknown`
  or a development version containing `+`. Whether and where to do it is up to the frontend.
- **Every response carries `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`**.
- **File outputs carry `Content-Security-Policy: sandbox`, except PDFs**: job and book files, page previews and glossary CSVs open as sandboxed pages when opened directly in the browser
  (no scripts run). Frontend was checked: the reader's PDF is fetched in ranges with pdf.js (`packages/reader/src/pdf/pdf-range-transport.ts`), Markdown images use
  `<img>` / fetch into a blob (`packages/reader/src/shared/content/markdown-images.ts`), and the only iframe is the reader layer `reader.html`
  (`web/src/features/reader/ui/SoftReaderHost.tsx`, the frontend's own page, not an API address); none are affected. New-tab links in the details page such as "Open translated PDF"
  open PDFs, which have no sandbox, so the built-in viewer displays them as usual.
- Docker's nginx adds `Content-Security-Policy: frame-ancestors 'self'` to pages (only restricts who may embed, not scripts or styles), nosniff,
  `Referrer-Policy: same-origin` (clicking to external sites doesn't send the page address). The reader-layer iframe is same-origin and unaffected; other domains embedding the Docker pages are blocked.

---

## Closing gaps in the rules (fix/api-rule-gaps)

2026-11-24, see [Closing gaps in the rules](../../ops/planning/api-reorg/20261124-fill-in-missed-rules.md). **No frontend change needed**; everything below is optional:

- **New 409 reasons**: `PUT /documents/{id}/translation-version` choosing a hidden version carries `version_hidden`; `files/internal/{name}` being a directory carries
  `artifact_is_directory` (not normally hit). The 409 when the job changed while "Retry from the translation stage" was filling in OCR artifacts now carries `job_active` / `stale_resolution`;
  `ACTION_CONFLICT_MESSAGES` in `frontend/web/src/platform/api/domains/jobs-actions.ts` already knows both. To give hidden versions a Chinese message,
  when switching versions fails with `error.details.reason === "version_hidden"` show 「这个版本已隐藏，先恢复再选」 ("This version is hidden; restore it before choosing it").
- **Unknown query-string parameters give 400**: file outputs (`/jobs/{id}/files/…`, `/documents/{id}/files/…`), `DELETE /jobs/{id}`, `progress/stream`.
  Checked that everything the frontend currently sends is accepted (`download`, `dpi`, `width`, `watermark`, `version`, `include_job_dir`, `force`, `after_seq`).
  `include_job_dir`: "Download Markdown" (`resolveJobMarkdownBundleAction` in `frontend/packages/domain/src/job/actions.ts`,
  `resolveManifestArtifactUrl` in `artifacts.ts`) adds `?include_job_dir=true` to `output/ocr.zip`; it is in the file manifest,
  and a frontend session confirmed it is still used; the backend never looked at it, now registers it as a known parameter, behaviour unchanged. No frontend change.
- **Errors in the live-translation stream first send `event: error`**: data is the error-envelope JSON (`code`, `message`, `error.code`, `error.details.reason`), then the stream ends.
  The current `frontend/packages/api/src/live-translation.ts` only recognizes `translation_units_committed` and skips other events; after the stream ends
  `use-live-translation.ts` reconnects as before, so nothing goes wrong. To show the reason (e.g. stop reconnecting if the job was deleted): after `parseSseFrame`,
  when `frame.event === "error"`, `JSON.parse(frame.data)` and throw a `LiveTranslationApiError` carrying `error.code` / `http_status`;
  on `404` stop reconnecting.
- **Editorial events**: the response gains `limit` (default 500); `limit` out of range gives 400 (the frontend doesn't send `limit`, unaffected). `EditorialEventListView` in contract `job-events.v2`
  gained a required `limit`, the dist of `@retainpdf/contracts` was regenerated, and the generated client in `frontend/packages/api` doesn't change
  (`generate:client:check` is green).
- **Error text**: when field types are wrong for `POST /jobs` and a book's `/translate`, `/ocr`, `message` changes from serde's original text to
  `invalid job payload: request body does not match the expected schema` (unknown fields still name the field); the status code is still 400.

---

## Ops metrics `GET /metrics`, JSON logs, access-log switch (feat/request-metrics)

2026-11-24, additive only, **no frontend change needed**:

- New endpoint `GET /metrics` (needs a Key, `admin` in multi-user mode, `by(ops)`): Prometheus text format, for monitoring to scrape; the frontend doesn't call it.
  See [Ops metrics](../../api/08-Debugging%20and%20Diagnostics/04-Operational%20Metrics.md).
- New environment variables `RUST_LOG_FORMAT=json` (one JSON object per log line) and `RUST_API_ACCESS_LOG=1` (one access-log line per request); the defaults are as before.
  The desktop shell needn't set them when starting the backend.
- The endpoint usage file `route-usage.json` gained `route_stats`; `routes` is unchanged.

---

## Settings batch 2 completed: credentials, provider validation, fonts, sync, backups, login status, uploads into contracts (feat/contracts-settings)

2026-11-24. Decision in [Settings batch 2 completed and in-use endpoints frozen](../../ops/planning/api-client-codegen/20261124-Finish%20Settings%20Phase%202%20Batch%201%20and%20Freeze%20APIs%20in%20Use.md).
**Endpoint behaviour is unchanged**; only contracts and backend tests were added.

- **What the frontend has to do (required)**: regenerate the client with `npm --prefix frontend/packages/api run generate:client`. Without regenerating, the frontend test
  `tests/contracts/api-client-codegen.test.mjs` "src/generated matches the contract endpoint table" is red. It adds 4 files and 19 functions:
  - `src/generated/credentials.ts`: `listCredentials`, `createCredential`, `getCredential`, `updateCredential`, `deleteCredential`;
  - `src/generated/provider-probes.ts`: `validateMineruToken`, `validatePaddleToken`, `validateDeepSeekToken`, `queryDeepSeekBalance`;
  - `src/generated/platform-settings.ts`: `listFonts`, `getSyncStatus`, `updateSyncSettings`, `runSyncNow`, `testSyncTarget`,
    `getBackupStatus`, `createBackup`, `deleteBackup`, `restoreBackup`;
  - `src/generated/auth-session.ts`: `getAuthSession`.
- New type subpaths: `@retainpdf/contracts/credentials`, `/provider-probes`, `/platform-settings`, `/auth-session`, `/uploads`.
- **What the frontend can do (switch one group at a time; nothing breaks if not switched)**:

  | File | Old | New |
  |---|---|---|
  | `frontend/packages/api/src/credentials.ts` | Hand-written `credentialRequest` sends `listCredentials`, `createCredential`, `updateCredential`; types hand-written | The generated functions of the same name; types `CredentialListView`, `CredentialMutationView`, `CreateCredentialInput`, `UpdateCredentialInput` from `@retainpdf/contracts/credentials`; to delete credentials use `deleteCredential` (query `expected_revision`, `force`) |
  | `frontend/packages/api/src/providers.ts` | `validateMineruToken` and 3 others use `submitJson`, returning `any` | The generated functions of the same name, returning `ProviderProbeView` / `DeepSeekBalanceView`; for the 30-second timeout use `signal` as `fetchTranslationProviderModels` does |
  | `frontend/packages/api/src/fonts.ts` | `listFonts` hand-written, compatible with `{fonts: [...]}` | The generated `listFonts`; the backend has always returned an array (`FontListView = FontInfo[]`) |
  | `frontend/packages/api/src/sync.ts` | `fetchSyncStatus`, `updateSyncSettings`, `runSyncNow`, `testSyncTarget` hand-written | The generated `getSyncStatus` (renamed) and the other 3 functions of the same name; types `SyncStatusView` etc. |
  | `frontend/packages/api/src/backups.ts` | `fetchBackupStatus`, `createBackup`, `restoreBackup`, `deleteBackup` hand-written; the hand-written `BackupStatus` has no `last_restore` | The generated `getBackupStatus` (renamed) and the other 3; `BackupStatusView` has `last_restore` |
  | `frontend/packages/api/src/auth.ts` | `fetchAuthSession` uses its own `request` | The generated `getAuthSession`; note it must keep the mode switch of "ask once without credentials first" (`resolveAuthSession`), only the request step changes |

- No function is generated for: `GET /health` (not under `/api/v1`; contract `platform-settings.v1` has the response type `HealthView`, with optional `version`, `build`,
  added by branch feat/api-response-headers), `POST /uploads` (multipart, response type `UploadView` in `@retainpdf/contracts/uploads`),
  the two file downloads (`files/output/*name`, `documents/:id/files/:name`, `binary`, still used by address).
- New endpoints the frontend will call must go into a contract first: the new rust_api test `in_use_endpoints_without_contract_only_shrink` checks that all `by(web)` and
  `by(desktop)` endpoints in the endpoint registry are in the contract endpoint tables (the list may only shrink; it is empty now). The backend writes the contract along with new endpoints, and the frontend regenerates as before.

---

## Translation model unavailable, region unsupported, content moderation failed (fix/llm-request-codes)

2026-11-23: the translation request layer fills in the remaining kinds of "retrying won't help"; details in
[Failure structure](../../api/08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md#翻译请求的模型不可用地区不支持内容审核). Additive only; not a single field changed:

- **New `failure_code` `upstream_model_unavailable`**: model name wrong, Key doesn't have the model enabled, endpoint address wrong (any 404). The whole translation stops at the first rejection,
  `failure_category=auth`, `retryable=false`, `resume_from=translation`, `summary` 「翻译模型不可用（HTTP 404）：模型名写错、这个 Key
  没开通该模型，或接口地址写错」 ("Translation model unavailable (HTTP 404): the model name is wrong, this Key doesn't have the model enabled, or the endpoint address is wrong"), `recovery_hint` supplied by the backend. Displaying by the existing rules works (the `auth` category gives "Change Key in settings").
- **Region unsupported** is still `auth_failed`, but `summary` is 「所在地区不支持这个翻译服务商」 ("This translation provider doesn't support your region") and `suggestion` says to switch network or provider.
- **Content moderation failed** doesn't produce a job failure: that block keeps the original text (dead letter), the job completes as usual and it counts towards "N blocks kept in the original, not translated".
- `summary` of `upstream_bad_request` now carries the actual status code (409, 413, 422……) and the provider's own words; previously it was always 「上游服务拒绝请求（400）」 ("Upstream service rejected the request (400)").
- Editorial event `run_stopped.reason` (why the translation agent stopped) may have two new values `model_unavailable`, `region_unsupported`.

What the frontend can do (nothing breaks without it; the wording is just less precise):
1. `STOP_REASON_TEXT` in `frontend/web/src/features/editorial-room/domain/narration.ts`: the old one has only the three `quota_exhausted`, `auth_failed`,
   `rate_limited`; add `model_unavailable: "模型不可用（名字写错或没开通），改好后可以接着跑"` ("Model unavailable (wrong name or not enabled); fix it and you can continue"),
   `region_unsupported: "服务商不支持当前地区，换网络或换服务商后可以接着跑"` ("Provider doesn't support the current region; switch network or provider and you can continue"). Without them, these two values are shown as raw English.
2. `failureAdvice` in `frontend/web/src/features/book-detail/domain/job-failure-model.ts` only looks up `BY_CATEGORY` by `category`;
   `upstream_model_unavailable` falls into `auth`, with title 「凭据被拒」 ("Credentials rejected") and button 「去设置换 Key」 ("Change Key in settings"), and the `summary` below says it is model unavailable.
   The failure brief (`JobFailureBriefView`) has no `failure_code`; to give this kind its own title (「翻译模型不可用」 ("Translation model unavailable"), 「去设置改模型」 ("Change the model in settings")) the backend would need to
   add a field to the brief; if you want it, tell the backend (additive only).

---

## Translation failures via the Rust model executor also carry `upstream` (fix/executor-failure-upstream)

2026-11-23, user decision to close the gap left by feat/failure-upstream: when a job is bound to `translation.execution_connection` and translation requests go through the Rust model executor,
`failure.upstream` of translation failures used to be missing; now, as with direct connections, it has `{provider, http_status, code}` (`provider` recognized by endpoint address, `custom` if unrecognized).
Fields and where they appear are unchanged, **no frontend change needed**; display by the existing catalogue lookup rules. Failures where the executor received no upstream response (can't connect, local timeout) still have no `upstream`.

---

## Probe endpoints: HTTP status code and vendor business code separated, 429 distinguishes rate limiting from unpaid balance (fix/probe-status-codes)

2026-11-23, user decision: the probe endpoints (`/providers/deepseek/validate-token`, `/providers/{mineru,paddle}/validate-token`,
`/providers/deepseek/balance`, `/providers/translation/models`, `/providers/translation/ask`) used to stuff the HTTP status code into `provider_code`,
and treated every 429 as rate limiting: a Key in arrears was shown as 「可用（当前被限流）」 ("Usable (currently rate-limited)"). Details in [Provider validation endpoints, section 3.1](../../api/08-Debugging%20and%20Diagnostics/05-Provider%20Validation.md).

What changed:
- **Added** `http_status` (number or `null`): the HTTP status code returned by the provider, on all six endpoints. `TranslationModelListView` and `TranslationModelAskView` in contract `translation-providers.v1`
  gained this required field.
- **Changed meaning** of `provider_code`: only holds the provider's own business code (Zhipu `"1113"`, OpenAI `"insufficient_quota"`, Bailian `"Arrearage"`, OpenCode
  `"Policy budget exceeded"`), `null` if none; previously it held HTTP status codes like `"429"`, `"200"`. Checked that neither the frontend (`frontend/`) nor the CLI reads
  `provider_code` from these endpoints (`provider_code` in job failures is a different thing and untouched), so no new field was created. This is an exception to "additive only", agreed by the user on 2026-11-23; future changes of a field's meaning still get a new field.
- **Added `status` values**: Key validation gains `quota_exceeded` (`ok: false`, quota or spending cap); asking the model gains `insufficient_balance`, `quota_exceeded`
  (the enum of contract `TranslationModelAskStatus` gained two values). Arrears business codes (Zhipu 1113 with 429, OpenAI credit_balance_exhausted, Bailian
  Arrearage with 400……) now fall into the existing `insufficient_balance`; Zhipu 1311 (plan doesn't include this model) and 1315 (wrong Key type) fall into `unauthorized`.
  Real rate limiting is still `rate_limited` + `ok: true`. Fetching the model list gained no `status` value; only `summary` now gives the specific reason.

What the frontend has to do:
1. `frontend/web/src/features/ingest/domain/actions/submit/translation-probe.ts` line 37:
   old `const CONFIG_FAILURES = ["unauthorized", "model_unavailable", "insufficient_balance", "invalid_input"]`,
   new: add `"quota_exceeded"`; without it a Key whose quota is used up gets no warning on submission (the settings page still shows red text, because `ok` is `false`).
2. The contract's `dist/` has already been regenerated; `generate:client` of `frontend/packages/api` only looks at the endpoint list, and no endpoint was added this time, so no regeneration needed.
3. If the debug panel shows status codes, switch to reading `http_status`, and show `provider_code` as the vendor code (it can be used to look up the error-code catalogue `GET /api/v1/providers/error-codes?provider=…&code=…`, see the next section).

---

## Local-environment failure codes, Paddle's daily quota no longer called an authentication failure (fix/failure-fallback-classes)

2026-11-23, the user handed the error-code gaps to the backend: the fallback cases of 「暂未识别出明确根因」 ("no clear root cause identified yet") got classifications. Additive only, not a single field changed; details in
[Failure structure](../../api/08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md#本机环境类失败码与-ocr-额度用完).

New `failure_code`s (all four `failure_category=environment`, `retryable=false`, `resume_from=null`; `summary` and `recovery_hint` supplied by the backend):
`out_of_memory` (out of memory, #80), `runtime_environment_broken` (missing module / dependency library / install file, #7 #135 #143 #162),
`path_too_long` (Windows path too long, #79 #81), `local_permission_denied` (local permissions, file in use, blocked by security software, #38).

Wording changed:
- PaddleOCR's daily page quota used up (HTTP 403 + 12001) changes from `auth_failed` (Python path) / `unknown` (Rust path) to `upstream_quota_exhausted`,
  `summary` 「PaddleOCR 今日解析页数额度已用完（12001）」 ("PaddleOCR's daily page-parsing quota is used up (12001)"); MinerU's daily quota (-60018/-60019) likewise changes from `unknown` to this code.
- OCR worker crashes during import are no longer recognized as `render_failed`; the text fallback for render failures requires evidence from the render stage.
- The `suggestion` for `auth_failed` is given per provider; PaddleOCR users are no longer told 「检查 MinerU Token」 ("Check the MinerU token").
- Paddle token probing (`POST /api/v1/providers/paddle/validate-token`) hitting 12001 changes `status` from `unauthorized` to `provider_error` (no longer says the token is invalid).

What the frontend has to do: nothing. The failure card shows `summary` and `recovery_hint` as before; if something picks icons or colours by `failure_category`, there is a new value `environment`
(a local environment problem; changing Key or waiting won't help); showing it in the default style if unhandled is fine too.

## Provider error-code catalogue for failure hints (feat/provider-error-codes)

2026-11-23, the user wanted 「把这些模型的文档的错误码全部爬取下来，然后做成文档，接入 api，方便后面的前端提示」 ("scrape all the error codes from these models' docs, turn them into documentation, wire it into the API, to make frontend hints easier later"). New endpoint
`GET /api/v1/providers/error-codes` (signed; after frontend feat/error-diagnostics wired it up, the registration was changed to `by(web)` on 2026-11-23), contract `provider-error-codes.v1`
(`listProviderErrorCodes`, `ProviderErrorCodesQuery`, `ProviderErrorCatalogueView`); details in
[Provider error-code endpoint](../../api/08-Debugging%20and%20Diagnostics/03-Provider%20Error%20Codes.md), per-vendor tables in [Provider error codes](../../reference/error-codes/README.md).
Additive only; not a single job-failure field changed.

What it returns:
- `vendors[]`: 9 vendors (`paddle`, `mineru`, `glm_ocr`, `openai`, `anthropic`, `deepseek`, `zhipu`, `qwen`, `opencode`), each with `entries[]`:
  `code` (`null` when there is no code), `aliases`, `http_status`, `category`, `retryable`, `meaning_zh`, **`user_hint_zh` (hint for the user)**, `source_url`,
  and `retainpdf_handling` (how we handle it; `status` of `gap` means our classification disagrees with the official description).
- `categories[]`: 16 broad categories, each with a generic hint `user_hint_zh` and the corresponding `failure_codes`.
- `failure_codes[]`: all `failure_code`s, with `summary_zh`, `resume_from`, `recovery_hint`.
- Filters: `?kind=ocr|llm`, `?provider=`, `?code=` (exact match on code / aliases / id), `?http_status=`. Unknown vendors give 200 + empty `vendors`.

How to map a job failure to a hint (possible with existing fields):
1. OCR stage: the vendor id is `request_payload.ocr.provider` in job details (`paddle` / `mineru` / `glm_ocr`; the `provider` in the failure is only the vendor name for Paddle and MinerU failures
   recognized by Rust, the Python worker reports `ocr`) + `provider_code` in the failure → `?provider=…&code=…`, show the entry's `user_hint_zh`
   (example: GLM-OCR insufficient balance `provider_code=1113` → 「智谱账号余额或资源包不足，请充值后再试或换一个有余额的 API Key」 ("Zhipu account balance or resource pack insufficient; top up and retry, or use an API Key with balance")).
2. Translation stage: `provider` in the failure is `translation`, and most currently have no provider code and no HTTP status; when `upstream_host` has a value, find the vendor via `vendors[].hosts`.
3. No entry found: use `failure_codes[].recovery_hint` by `failure_code` (job failures already carry `recovery_hint`), or the broad category's `user_hint_zh`.
4. The data is static (embedded at compile time), so it can be fetched in full once on entering the page and cached, instead of requesting on every failure.

What the frontend has to do (when wiring it up, no hurry):
1. `npm --prefix frontend/packages/api run generate:client`: the contract gained an endpoint with `client_name`, so `src/generated/provider-error-codes.ts`
   must be regenerated (without it `generate:client:check` goes red; CI doesn't currently run this step).
2. On the failure card, add a line with the entry's `user_hint_zh` below the backend's `summary` / `recovery_hint`; where to put it and whether to show `meaning_zh` is up to the frontend.

Not yet done by the backend, for later (step 4, not done): add `upstream: {provider, http_status, code}` to job failures so the translation stage can also map precisely to an entry.
Currently translation-side errors only carry status-code text (「HTTP 401」), the vendor has to be inferred from the endpoint address, and the Python structured failures, Rust's `JobFailureInfo` (19 construction sites),
and both contracts `job-status.v1` / `job-reports.v1` would all have to change, which is no small amount; it will be done on a separate branch; until then the frontend makes do with step 2 above.

---

## Job failures carry the upstream error code `upstream`, `provider` of OCR failures names the provider (feat/failure-upstream)

2026-11-23, the user handed the error-code gaps to the backend: the frontend must be able to map failed jobs to entries in the error-code catalogue (`GET /api/v1/providers/error-codes`). Additive only, old fields as before.

New field `upstream` (contract definition `JobFailureUpstream`, one copy each in `job-status.v1`, `job-reports.v1`, `library-documents.v1`, same structure):

```json
"upstream": { "provider": "openai", "http_status": 429, "code": "insufficient_quota" }
```

- Appears in: `failure.upstream` of job details, `failure.upstream` of job lists / a book's job list (`JobFailureBriefView`),
  `upstream` of `GET /jobs/{job_id}/reports/failure` (`JobDiagnosticsView`), and `payload.upstream` of failure events.
- When present, all three keys are there, unknown ones are `null`; when neither HTTP status nor error code is known (timeout, can't connect, local exception, old jobs) **the key is absent entirely**.
- `provider` uses the vendor ids from the catalogue: translation `openai` / `anthropic` / `deepseek` / `zhipu` / `qwen` / `opencode`, unrecognized endpoint addresses are `custom`;
  OCR `paddle` / `mineru` / `glm_ocr`. `code` is the provider's own error code, as is, a string (`"1113"`, `"-60018"`, `"insufficient_quota"`).

How to look up catalogue entries: `upstream.provider` matches the vendor's `id` → first match `upstream.code` against `entries[].code` (then check `aliases`) → if no match, match
`upstream.http_status` against `entries[].http_status`. When `provider` is `custom` / `null`, or there is no `upstream`, show the generic hint by `failure_code` as before.
Three examples:

| Failure | `failure.provider` | `failure.upstream` |
|---|---|---|
| Translation 429 (OpenAI quota used up) | `translation` | `{"provider":"openai","http_status":429,"code":"insufficient_quota"}` |
| GLM-OCR insufficient balance | `glm_ocr` | `{"provider":"glm_ocr","http_status":429,"code":"1113"}` |
| Paddle daily quota used up (the Rust path) | `paddle` | `{"provider":"paddle","http_status":403,"code":"12001"}` |

Also: `failure.provider` of OCR failures used to be the generic `ocr` (reported by the Python OCR worker); now it is the provider id (`paddle` / `mineru` / `glm_ocr` / `local`),
so there is no need to read `request_payload.ocr.provider` any more. Places in `job-failure-model.ts` and `diagnostics.ts` that show `provider` as is will change from "ocr" to things like "glm_ocr";
whether to switch to Chinese names is up to the frontend.

What the frontend has to do:
1. The contract DTOs have been regenerated (`contracts/dist`); `JobFailureInfo` / `JobFailureBriefView` / `JobDiagnosticsView` gained an optional `upstream`;
   whoever uses the request functions generated in `frontend/packages/api` runs `generate:client` as usual to see whether anything changed.
2. Failure cards (`frontend/web/src/features/book-detail/domain/job-failure-model.ts`, `job-detail/domain/dialog/failure-recovery.ts`):
   when `upstream` is present, look up the catalogue by the rules above and show the entry's `user_hint_zh`; the place in `failure-recovery.ts` that takes `provider_code` from `ocr_provider_diagnostics.last_error`
   can switch to reading `failure.upstream.code` (the old way still works).

Details in the "Upstream information" section of [Failure structure](../../api/08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md). Translation failures via the Rust model executor used to have no `upstream`; this was added on 2026-11-23 (see the section further up).

---

---

## Progress reports "waiting" while the provider is rate limiting (feat/upstream-wait-events)

2026-11-23, user: when waiting because of rate limiting, carry it in the progress so the frontend shows 「服务商限流，等待中」 ("Provider rate limiting, waiting") instead of looking stuck. Additive only; old fields and old events unchanged.

What the backend provides:
- `stage_snapshot` of job details `GET /api/v1/jobs/{job_id}` and job lists (`include_live_stage`) gains an optional field `upstream_wait`:
  it appears while translation or OCR requests are backing off because of a provider 429 (rate limit) / 529 (overloaded) / 503 (temporarily unavailable), and once all waiting requests are done it is **absent** (not null).
  Shape `{provider, http_status, reason, code, retry_after_s, wait_source, attempt, max_attempts, started_at, until}`,
  `UpstreamWaitView` in contract `job-status.v1` (after regenerating `@retainpdf/contracts/job-status` there is an `UpstreamWaitView` type).
  `provider` is the provider id: `openai` / `anthropic` / `deepseek` / `zhipu` / `qwen` / `opencode` / `custom`, OCR `paddle` / `mineru` / `glm_ocr`.
- The event stream `GET /api/v1/jobs/{job_id}/progress/events` gains a pair of progress events: `payload.observation.upstream_wait_transition` is
  `started` (`payload.observation.upstream_wait` is the waiting information) and `ended` (`upstream_wait: null`). Progress numbers and `stage_detail` are the same as the previous event.
- Even if dozens of requests in the same stage are rate-limited at once there is only one pair of events; the field stays present throughout the wait.

What the frontend should do (recommended):
1. Progress cards, bookshelf cards: while `stage_snapshot.upstream_wait` is present, show 「服务商限流，等待中」 ("Provider rate limiting, waiting") next to the progress, optionally with the provider name and a countdown
   (e.g. 「DeepSeek 限流，约 30 秒后重试」 ("DeepSeek rate limiting, retrying in about 30 seconds"); the countdown reads `until`); when `until` has passed but the field is still there, just show 「等待中」 ("Waiting"); don't treat it as stuck or failed.
   `reason=overloaded` can say 「服务商繁忙」 ("Provider busy"), `unavailable` 「服务商暂不可用」 ("Provider temporarily unavailable"). When the field disappears, go back to normal.
2. Types: `npm --prefix contracts run generate` was already run on the backend branch (`contracts/dist` committed); the frontend just uses `JobStageSnapshotView.upstream_wait`,
   no need to piece together events itself.
3. No change needed: the progress bar and `stage_detail` stay as before.

Explained in [Querying job details](../../api/01-Jobs/02-Get%20Job%20Details.md#服务商限流等待stage_snapshotupstream_wait),
[Event overview](../../api/02-Progress%20Events/01-Event%20Overview.md#服务商限流等待事件2026-11-23).

## Asking the model once through the translation endpoint, images allowed (feat/model-image-input)

2026-11-22, the user wanted "后端增加一个 api，最好可以发图片" ("add an API in the backend, ideally one that can send images"). New endpoint `POST /api/v1/providers/translation/ask` (admin), in contract
`translation-providers.v1` (`askTranslationProviderModel`, `TranslationModelAskRequest`, `TranslationModelAskView`);
details in [Provider validation endpoints, section 9](../../api/08-Debugging%20and%20Diagnostics/05-Provider%20Validation.md). Additive only; other endpoints untouched.

What the frontend has to do:
1. `npm --prefix frontend/packages/api run generate:client`: the contract gained an endpoint, so `src/generated/translation-providers.ts` must be regenerated
   (without it `generate:client:check` goes red).
2. Whether to use it in the UI (e.g. "test image viewing" in settings, the debug panel) is up to the frontend; images in the request body are base64 (without the `data:` prefix), at most 4, 4 MB each.

## Fonts and Typst downloaded on demand (feat/runtime-assets)

2026-11-22, user decision: the installer no longer bundles Source Han Serif (about 33MB compressed) and Typst (about 16MB); they are downloaded in the background on first start, cached in the data directory,
and not re-downloaded on upgrade; when offline, typesetting uses the DroidSansFallback kept in the package for now. The backend half is done, **behaviour is unchanged until the switch is turned on** (while the package still bundles them,
the state is always `bundled` and nothing is downloaded).

What the backend provides:
- `GET /api/v1/runtime-assets`: `{downloads_enabled, assets: [{id: "fonts"|"typst", title, version, state, bytes_done, bytes_total, source, error}]}`,
  `state` = `bundled` / `ready` / `missing` / `downloading` / `failed`.
- `POST /api/v1/runtime-assets/download`: downloads missing and failed ones again in the background, returning the current state immediately.
- Neither is in a contract (called by hand like `/api/v1/fonts`).

What the frontend (step 3) has to do; **release only after the packages are published on npm**, otherwise users can't download them and only get the fallback font:
1. `frontend/desktop/src/main/backend-env.js`: add `RETAIN_PDF_RUNTIME_ASSETS: "download"`; set `RETAIN_PDF_FONT_PATH`,
   `RETAIN_PDF_TITLE_BOLD_FONT_PATH` only when that file exists in the package (if they point to a missing file, Python uses it anyway and then errors, it won't switch fonts on its own);
   stop hard-coding `RETAIN_PDF_TYPST_FONT_FAMILY` to `Source Han Serif SC`, just leave it unset (Python chooses based on whether Source Han Serif is present, otherwise uses `Droid Sans Fallback`);
   `TYPST_BIN` is still set only when the file exists (as it is now).
2. `frontend/desktop/src/main/plugins/backend.js` line 194: don't exit with an error when there is no typst in the package.
3. Packaging (`scripts/prepare-app.mjs`, the workflow steps that download Typst): stop copying `SourceHanSerifSC-*.otf` and `typst/`;
   `DroidSansFallbackFull.ttf` stays in `backend/fonts/`. `typst-packages` is still bundled (small).
4. Settings page: show each asset's state and progress (`bytes_done / bytes_total`), offer "Download again" (POST) on `failed`, and on `missing`/`failed` say
   「生成的 PDF 会暂时用后备字体」 ("Generated PDFs will use the fallback font for now").
5. Try once offline: fresh install without network, translate a book, the PDF still comes out (sans-serif style); after going online, re-render to switch to serif.

Why and how: [Fonts and Typst downloaded on demand](../../ops/planning/desktop-size/20261122-Download%20Fonts%20and%20Typst%20on%20Demand.md).

---

## Table translations visible on the reader page, the switch can go into the UI (feat/reader-table-translations)

2026-11-22. Table translation T4. When a job is created with `translation.tables` set to `translate`, for tables the table agent translated whole,
this block in `GET /api/v1/jobs/{job_id}/reader/regions` becomes:

| Field | Before (original only) | Now (whole table translated) |
|---|---|---|
| `status` | `source_only` | `translated` |
| `translated.text` | `null` | Whole-table translation HTML (`<table>…</table>`, row and column spans as in the original table) |
| `markdown` | Original table HTML | Whole-table translation HTML |
| `source.*`, `translated.bbox`, `region_type`, `sub_type` | Unchanged | Unchanged (position from the original) |

Tables where table translation is off, the whole table is kept in the original, or the structure was untrustworthy and not sent, stay `source_only`. No fields or contracts were added; these blocks just have translations now.

What the frontend has to do:

1. **Put the switch into the job-creation UI** (the earlier handoff's "don't add it yet" is void): `translation.tables`, `keep` (default) / `translate`,
   long present in the contracts (`create-job.v1`, `translateDocument` of `library-documents.v1`). Suggested text: 「翻译表格（试验）：正文翻完后逐张翻表格，
   只翻有文字层的表；阅读页能看到，译文 PDF 里表格还是原文」 ("Translate tables (experimental): after the body text is translated, tables are translated one by one, only tables with a text layer; visible on the reader page, but tables in the translated PDF stay in the original"). It costs some extra tokens (the 55 tables in the evaluation set took about 310,000 tokens; the usage page records them under "Table translation").
2. **Reader page**: `reader-blocks.ts` takes `translated.text` as the translation, and table block contents were HTML already, so the Markdown view, hover boxes, copy and
   MD bundle download are expected to get the translation without changes. Please confirm table-block translations render as HTML (not plain text showing `<td>`).
3. **Tables in the translated PDF are still the original** (putting them back into the PDF is T5). The translation side of the reader page's PDF view doesn't show table translations; that is expected.
4. **Table translations can't be "edited" yet**: single-block edits only change entries in the body translation manifest, and table translations aren't in the manifest (single-cell edits come later). Don't open "Edit" on table blocks for translations yet.

Why and how: [T4 reader page uses table translations](../../ops/planning/table-translation/20261122-T4-Use-Table-Translations-in-Reader.md).

---

## Downloaded translated PDF, side-by-side PDF and Word carry a watermark by default (feat/export-watermark)

2026-11-20, user decision: on by default, "logo + RetainPDF" in the bottom-right corner of each page. `/jobs/{id}/files/output/translated.pdf`, `side-by-side.pdf`,
`translated.docx` return the watermarked version by default; adding `?watermark=0` returns the original. Addresses and fields unchanged; download buttons get the watermark without changes.

Frontend has done (2026-11-20, `fix/reader-no-watermark`): the `resolveReaderTranslatedPdfUrl` exit uniformly goes through `withoutExportWatermark`, so translations shown when the reader page opens a book or compares versions carry `watermark=0`; the download menu uses `currentArtifactUrls` of the dialog runtime-port without it, so it is still watermarked. The book details page's download links don't add it either. The "Watermark on export" switch hasn't been built yet.

The original instructions: the translation the reader page displays also loads `translated.pdf`, so without changes a watermark would appear in the bottom-right of the reader page's translation.
- `frontend/packages/reader/src/shared/data/resource-resolver.ts`: append `watermark=0` to the translated PDF address (the `pdf` / `translated_pdf` / `result_pdf` that `manifestCandidates` gets,
  and the fallback `jobOutputFilePath(job_id, "translated.pdf")`) (use `&` if the address already has `?`);
- The reader page's "Download" menu (`shared/state/downloads/resolve.ts`, `web/src/features/reader/domain/dialog/runtime-port.ts`) uses the same address:
  add `watermark=0` for display, not for download (which should be watermarked).

Frontend optional: add a "Watermark on export" switch in settings; when off, download addresses carry `watermark=0` (`jobOutputFileUrl(...)` in `book-detail/domain/artifact-resources.ts`:
old `?download=1`, new `?download=1&watermark=0`; for the translated PDF item use the `pdfUrl` the backend gives and append to it).

How: [Export watermark](../../ops/planning/export-watermark/20261120-Export%20Watermarks.md).

## Per-job usage restored (feat/job-usage)

2026-11-20. `GET /api/v1/jobs/{job_id}/reports/usage` is back, additive only. Contract `token-usage.v1`: function name `getJobUsage`,
returns `UsageSummaryView`, the same shape as book usage (including `estimated_cost_usd`, `pricing`), and `scope` gained the value `"job"`.
`contracts/src` and `dist` were regenerated; the frontend runs `npm --prefix frontend/packages/api run generate:client` to generate the function.

Why: the 「1040.2 万 / 约 ¥15.58」 ("10.402 million / about ¥15.58") at the top of the progress page and the tokens on each node are the book total from `GET /documents/{id}/usage`;
this book had 10 jobs run over time, and this one actually used only about 760,000 tokens, about ¥1. What the frontend has to change:

- Tokens and cost at the top of the progress page (single job), and tokens on the translation and refine nodes, switch to `getJobUsage(job_id)`;
  split across nodes by `by_stage[].group` (`translation`, `preparation`, `refine`).
- The refine group (`group = "refine"`) is currently attached to the typesetting node; it should go on refine, and not be shown if there is no refine node.
- The book total (`getDocumentUsage`) can still go in the overview, labelled "whole-book total".

Frontend has caught up (`fix/job-usage`, 2026-11-20): `@retainpdf/api/usage` gained `fetchJobUsage`, `features/usage` gained `useJobUsage`;
`ProcessingTabWithUsage` now reads this job (placeholder ids starting with `doc:` are not read), and that page in the details area is renamed 「本次用量」 ("This run's usage");
`processing-hud-model` no longer attaches the refine group to the layout station (the pipeline has no refine station; it still counts in the total); the overview's "Cost" small print says 「全书累计 N 个任务，按标价估算」 ("Whole book, N jobs total, estimated at list prices").

---

## Fetching the model list goes into a contract (feat/provider-models-contract)

2026-11-19. `POST /api/v1/providers/translation/models` is registered in the new contract `contracts/translation-providers.v1.schema.json`
(`@retainpdf/contracts/translation-providers`), function name `listTranslationProviderModels`, fields as in the next section.
`contracts/src` and `dist` were regenerated; the frontend runs `npm --prefix frontend/packages/api run generate:client` to generate the function, and the hand-written one can be deleted.

---

## Fetching the model list from the translation endpoint (feat/provider-model-list)

2026-11-19. New endpoint, additive only. See section 8 of [Provider validation endpoints](../../api/08-Debugging%20and%20Diagnostics/05-Provider%20Validation.md).

- `POST /api/v1/providers/translation/models`, request `{base_url, api_key, api_protocol}` (inline Key, not stored after use).
- Returns `{ok, status, summary, source: "provider", base_url, fetched_at, provider_code, provider_message, chat_models, models}`;
  each item of `models` is `{id, display_name, owned_by, created, kind: "chat"|"other", price_provider, price_basis, price}`, sorted by id and de-duplicated.
- "Fetch from provider" in settings: by default list only `kind = "chat"`, "Show all" lists everything; `price` has the same shape as `/usage/prices`, so unit prices can be shown directly without another call.
- When `status = "unsupported"` say 「这个接口不支持列模型，请手动填」 ("This endpoint doesn't support listing models, please fill it in by hand"); `unauthorized` means the Key is wrong.

---

## Unit price lookup, cost estimates (feat/usage-estimate)

2026-11-19. New endpoints and new fields, additive only. See [Model usage](../../api/11-Usage/01-Model%20Usage.md#估价).

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/usage/prices` (`lookupModelPrices`) | Unit price of each candidate model in the dropdown (per million tokens, USD) |
| `GET /api/v1/documents/{id}/usage/estimate?base_url=&model=` (`estimateDocumentUsage`) | Roughly how much retranslating this book with this model would cost: `translation.low_cny`–`high_cny` |
| `GET /api/v1/usage/estimate?base_url=&model=&pages=` (`estimateLibraryUsage`) | For books not yet present, estimate by the library's per-page average |
| `pricing.usd_cny` in usage summaries, unit prices and estimates | 1 USD = 7.16 CNY (hard-coded); the frontend no longer needs its own 7.2 |

- Contract `token-usage.v1` gained three endpoints and types such as `PriceLookupView`, `UsageEstimateView`; `contracts/src` and `dist` were regenerated;
  the frontend's functions must be regenerated with `npm --prefix frontend/packages/api run generate:client`.
- Estimates are computed in the backend: caching, tiers, and DeepSeek peak/off-peak rules live in one place in the backend; the frontend only shows `low_cny`–`high_cny`.
  When `basis = "none"` (no usage to compare against) show no amount; `low_usd` being `null` means no price was found for the model.

---

## Second pass for humanities books split into two rounds (feat/agent-split-review)

2026-11-19. Endpoints, fields and events unchanged; no frontend change needed. The second pass on each page of humanities/social-science and popular books changes from "the editor does it all at once" to two rounds: first the proofreader checks meaning only, then the editor only improves the prose.
Editorial events are still a pair `review_started` / `review_done` (`tickets`, `applied`, `rejected` are summed over both rounds); in a block's edit history,
first-round notes start with 「审校（错译 / 漏译或添加 / 语气偏离 / 数字或术语）」 ("Proofreading (mistranslation / omission or addition / tone drift / numbers or terms)"), second-round ones with 「编辑（文笔）」 ("Editor (prose)").
The "editor model" (`reviewer_*`) is used for both rounds; with a flash model the first round makes some sentences stiffer, so if the UI recommends a claude-haiku-5-5-class model, it can say so in a hint.

---

## Editorial events: what the translation agent looked up (feat/agent-tools)

2026-11-19. Additive only: editorial events (`GET /jobs/:id/progress/editorial`) gain a kind `tool_call`, present only when the model called a read-only tool during the first translation:

- `page`, `role` (currently only `translator`);
- `tool`: `search_book` (search the original across the whole book) / `lookup_term` (look up the glossary);
- `query`: the search word, at most 80 characters;
- `found`: how many places / entries were found;
- `error`: only on errors, e.g. this page's call allowance is used up.

Several rounds of tool calls on the same page count within the same `translate_call`; no extra `translate_call` appears. The production flow hasn't enabled tools yet (being compared in agent_lab first),
so current jobs don't produce this event; unknown event types are skipped as before. Format in `docs/api/02-进度事件/03-编辑部事件.md`.

What the frontend can do (optional): have the editorial view recognize `tool_call` and show e.g. 「查全书：coroner（3 处）」 ("Searched book: coroner (3 places)"), 「查术语表：inquest（没有）」 ("Looked up glossary: inquest (none)").

---

## Translation versions: switching between several translations of one book (feat/translation-versions)

2026-11-18. Additive only: when an old frontend doesn't pass `version`, the reading entry behaves as before (user never chose a version = automatic, latest per page). Contract
`library-documents.v1` gains three endpoints and several types (`contracts/src` and `dist` regenerated):

- `GET /api/v1/documents/{id}/translation-versions[?include_hidden=true]` → `TranslationVersionsView`:
  `current_version_id` (null = automatic), `has_newer` (a version was chosen and newer ones exist: show "New version available"), `versions` (oldest to newest).
  Each version has `name` (for display), `label` (user-given), `origin`, `base_version_id`, `created_at`, `status`, `page_ranges`, `whole_book`,
  `engine`, `model`, `reviewer_model`, `edited_blocks` (how many blocks were edited by hand), `hidden`, `is_current`.
- `PUT /api/v1/documents/{id}/translation-version` `{ "version_id": "tv-…" | null }`: switch; null goes back to automatic; hidden versions give 409.
- `PATCH /api/v1/documents/{id}/translation-versions/{version_id}` `{ "label"?: string, "hidden"?: boolean }`: rename (empty string clears it), hide, restore.
- `GET /api/v1/documents/{id}/reading?version=<id|auto>`: the response gains `version_id` (null = automatic). Without `version` it reads the book's current version.

What the frontend has to do:

- Reader page `web/src/features/reader/domain/resolve-reading-target.ts`: `resolveReadingJobId` now calls `/reading`; when switching versions pass
  `version` (or first `PUT` the current version and then call `/reading` as before; either works, the latter remembers the user's choice).
- Add a version dropdown to book details / the reader page: list `versions` (`name` + `created_at`; `edited_blocks > 0` shows 「改过 N 处」 ("Edited in N places"), `status=running` shows translating),
  first item "Automatic (latest)" corresponding to `version_id: null`; with `has_newer` show "New version available". Rename and hide go in the dropdown's more menu.
- For versions produced by retranslating only a few pages ("Translate this book" in the library with page numbers), the other pages automatically use the source version when reading; the frontend doesn't need to stitch.
- Hand edits to translations still use `/jobs/{job_id}/translations/...` (edited within that version's job); the virtual job of merged reading is still read-only.

---

## Refined translation (agent) can have its own editor model (feat/agent-rewrite-pass)

2026-11-18. Endpoint fields unchanged. With `engine=agent`, the existing `reviewer_model`, `reviewer_base_url`, `reviewer_api_key` /
`reviewer_credential_ref`, `reviewer_api_protocol`, `reviewer_thinking` in job creation are now used: for humanities/social-science and popular books the "editor" rewrites each page block by block (also improving the prose),
STEM books still just get error-picking; when a reviewer model is filled in (with a different name from the translation model), editing / proofreading uses it, while read-through and first translation still use the translation model.

What the frontend can do (nothing goes wrong without it; the editor just uses the translation model):

- When "Refined translation" is chosen in the translation options, offer an optional "Editor model": provider and model name, submitted as `reviewer_*`. Tried combination: first translation qwen3.8-flash +
  editor claude-haiku-5-5, much more natural than all-qwen and cheaper than all-Haiku.
- "Editorial room" view: the editor's rewrite events are `review_started` / `review_done` just like proofreading (`applied` is how many blocks were changed); in a block's edit history notes start with
  「编辑（文笔）」 ("Editor (prose)") or 「编辑（意思）」 ("Editor (meaning)").

---

## The terms page can read the translation agent's terms (feat/agent-terms-dataset)

2026-11-18. Agent jobs (`engine=agent`) skip pre-translation preparation, have no `term-base.v1.json`, and `terms`, `term_conflicts` were always empty.
The data endpoint `GET /api/v1/jobs/{job_id}/data/{dataset}` gained two datasets (registry of contract `job-data.v1`, no new endpoint), reading the agent's
own glossary `translated/agent/run/glossary.json`:

- `agent_terms`: terms. Fields `id`, `source`, `target`, `category` (`term` term / `keep` keep original / `abbr` abbreviation / `name` personal and other proper names),
  `status` (`candidate` candidate / `approved` approved / `locked` given by the user), `scope`, `chapters`, `note`, `first_seen_page` (page label, string),
  `first_seen_quote`, `votes` (candidates: how many times each rendering was reported), `version`. `category`, `status`, `source`, `id` are filterable.
- `agent_term_tickets`: ambiguity tickets (the same word reported with a rendering different from the table, not unified automatically). Fields `term`, `source`, `current`, `proposed`,
  `page_label`, `quote`, `why`; the common fields `item_id`, `reader_item_id`, `page` are present (derived from the block id).

What the frontend has to do:

- `web/src/features/book-detail/ui/tabs/BookDetailTermsTab.tsx`: currently only `load(jobId, "terms", …)`, `load(jobId, "term_conflicts", …)`.
  When `terms` is unavailable (`available=false`) and `agent_terms` is available, read `agent_terms` instead (`limit: 1000`; there is no `frequency`, sort by `source`),
  and the conflicts column reads `agent_term_tickets`. Or read both and show them merged: a job only ever has one of the two.
- `web/src/features/book-detail/domain/terms-model.ts`: field mapping `treatment` → `category`, `review_status` → `status`; agent entries have no
  `kind`, `origin`, `level`, `annotate`, `frequency`, `conflict_candidates` (for candidates see `votes`).
- Old jobs and legacy jobs are unaffected; the `GET /data` catalogue gains two entries, `available=false` when no agent has run.

---

## The translation agent no longer only accepts the Anthropic protocol (feat/agent-openai-protocol)

2026-11-18. Creating a job with `translation.engine=agent` and `api_protocol=openai` / `openai_responses` no longer gives 400
(previously it returned `translation.engine=agent requires translation.api_protocol=anthropic`). Fields and values unchanged; the contract only changed the description of `engine`.

What the frontend has to do:

- `web/src/features/ingest/domain/workflow/payload.ts`: `agentEngineAvailable(apiProtocol)` used to say `return apiProtocol === "anthropic";`;
  change it to ignore the protocol (just `true`, or delete the function and have `translationEngineFields` only look at `engine === "agent"`); update the comment above it 「agent 只在 anthropic 协议下发（否则后端 400）」 ("agent is only sent with the anthropic protocol (otherwise the backend gives 400)") accordingly.
- `web/src/features/ingest/ui/components/TranslationOptionsPanel.tsx`: the `unavailable` text 「翻译 agent 只支持 Anthropic 格式的接口……」 ("The translation agent only supports Anthropic-format endpoints……") is no longer needed.
- An old frontend doesn't break without changes: it just can't select agent under the OpenAI protocol.

Why and how: [Agent on the OpenAI protocol](../../ops/planning/translation-agent/20261118-Connecting%20an%20Agent%20to%20the%20OpenAI%20Protocol.md).

---

## Job creation gains `translation.tables` (feat/table-agent)

2026-11-14. Table translation T3: `translation` in job creation gains `tables`, `keep` (default, behaviour unchanged) / `translate`; any other value gives 400.
The echoed `request.translation` in job details also gains `tables`. Contracts `create-job.v1`, `job-status.v1`, `library-documents.v1` (request body of `translateDocument`)
all gained this field, and `contracts/src` and `dist` were regenerated.

The frontend currently **doesn't need to do anything**: not submitting it means `keep`. The reader page and PDF don't use table translations yet (T4, T5), so don't put the switch in the UI yet. If you regenerate
`frontend/packages/api/src/generated/`, only this optional field appears.

---

## Three endpoints nobody called deleted (chore/api-delete-batch2)

2026-11-14. `GET /api/v1/jobs/{job_id}/reports/usage`, `GET /api/v1/jobs/{job_id}/reports/quality/items`,
`GET /api/v1/jobs/{job_id}/reader/regions/{item_id}` are deleted and now return 404. `getJobUsage` (`token-usage.v1`),
`listQualityItems` and the three `QualityItem*` types (`job-reports.v1`), and `getReaderRegion` (`reader-data.v1`) are deleted from the contracts accordingly. `UsageSummaryView.scope`
will no longer be `job`, but the value stays in the contract for now: `features/usage/domain/usage-view-model.ts` checks `scope === "job"`; once the frontend removes that check, tell the backend and it will be removed from the contract.

What the frontend has to do: regenerate `frontend/packages/api/src/generated/` (otherwise the generation consistency test is red); the hand-written `QualityItem`, `QualityItemsView`, `QualityItemKind` in `frontend/packages/api/src/quality.ts`
and the references to them in `web/src/platform/api/domains/quality.ts` and `mocks/quality.ts`
can be deleted. Why they could be deleted: [Second batch of endpoint deletions](../../ops/planning/api-reorg/20261114-second-batch-of-interface-removals.md).

---

## The OCR station follows the OCR child job's state (fix/ocr-stage-from-child)

2026-11-02. Fields unchanged, the meaning of the values is more accurate: when a job's OCR is run by a child job (`<job>-ocr`), `stages.ocr.state` follows the child job instead of being inferred from stage order.

| Situation | Before | Now |
|---|---|---|
| OCR and translation in parallel (GLM-OCR), translation has started, OCR still running | `completed` | `in_progress` |
| Translation failed, and the OCR child job also failed or was cancelled (e.g. stopped together on restart) | `completed` | `failed` |
| Translation failed, the OCR child job had already succeeded | `completed` | `completed` (unchanged) |

`translationOcrStatus` in the frontend's `features/library/domain/translation-ocr-reuse.ts` looks at `stages.ocr.state` first, so without changes it will no longer pick unfinished OCR
for reuse (previously it did, the backend returned `OCR_JOB_NOT_SUCCEEDED`, and the UI said 「现有 OCR 产物暂时无法复用」 ("The existing OCR artifacts can't be reused right now")). Worth a look is the "Progress" page: in parallel runs the OCR station used to
show the book's page count from `ocr_stream`; now `stages.ocr.state` itself is also `in_progress`, so check the two don't conflict in the display.

---

## The reader page's "AI" opens Studio's AI (feat/studio-bridge-ask-ai)

2026-11-02. Contract `contracts/studio-bridge.v1.schema.json`, additive only: Studio's capability `StudioFeature` gains `"ask-ai"`, and a new message `ask-ai`
(RetainPDF → Studio, only the three fields `protocol`, `v`, `type`, no other fields allowed). When embedded in Studio, only Studio's AI remains.

| Place | Now | Change to |
|---|---|---|
| The reader page's "AI" | Opens RetainPDF's own agent terminal | After the handshake, when `hello.features` has `ask-ai`: first send the current `reading` immediately (without debouncing), then send `ask-ai`, and don't open the own terminal; when Studio doesn't list `ask-ai`, as before |

---

## Telling Studio where the reader currently is (feat/studio-bridge-reading)

2026-11-02. Contract `contracts/studio-bridge.v1.schema.json`, additive only: new message `reading` (RetainPDF → Studio). Inside Studio only Studio's own AI is used;
it reads books through read-only endpoints (`/api/v1/documents`, `/search`, `/documents/:id/reading`, `/jobs/:id/reader/regions(/:item_id)`), and all it lacks is which book and which page the author is currently reading.

Message: `{protocol, v: 1, type: "reading", job_id, document_id, title, page_idx, page_count}`; all five fields must be written, `null` where absent:

- `job_id`: string (non-empty) or `null`; `document_id`, `title`: the same as in `quote` and `open-notes`;
- `page_idx`: integer from 0 (same as `navigate` and `page_idx` in the reader page address) or `null`; `page_count`: integer ≥1 or `null`;
- Leaving the reader page (back to home, details page): the same kind of message with all five fields `null`; no separate type.

| Place | Now | Change to |
|---|---|---|
| Receiving `hello`, replying `ready` | `features` has `theme`, `navigate`, `quote`, `notes` | Add `reading` once the next two rows are implemented (Studio doesn't need to register it in `hello.features`; send anyway) |
| Reader page (after handshake) | — | Send `reading` once on entering the reader page; after page turns, debounce and send again once it settles |
| Leaving the reader page | — | Send a `reading` with all five fields `null` |

---

## Calling up notes from the reader page (feat/studio-bridge-notes)

2026-11-01. Following on from the next section, contract `contracts/studio-bridge.v1.schema.json`, additive only. How it works:
[Calling up notes from the reader page](../../ops/planning/studio-workbench/20261101-Open-Notes-from-Reader.md).

| Place | Now | Change to |
|---|---|---|
| Receiving `hello` | Record origin, change colours, reply `ready` | Additionally record `hello.features` (optional; if absent assume only `quote`); add `notes` to the `features` of `ready` (once the next two rows are implemented) |
| Reader page toolbar (new "Notes" button) | — | Shown only after the handshake and if `hello.features` has `open-notes`; clicking it while notes are closed sends `open-notes` (`job_id`, `document_id`, `title`, same as in `quote`), while open sends `close-notes` |
| Receiving `notes` (new) | — | Show the "Notes" button pressed or not according to `open`; `title` can be used as a tooltip (「笔记：书名」 ("Notes: book title")) |

When Studio receives `open-notes` it opens this book's notes next to the reader page (on the right); the iframe gets narrower, and the reader page must reflow to the width.

---

## Talking to Studio (notes) when embedded in it (feat/studio-bridge-contract)

2026-11-01. A new contract; backend endpoints unchanged. Approach and division of work in [Connecting books and notes](../../ops/planning/studio-workbench/20261101-Connect-Books-and-Notes.md);
message format in `contracts/studio-bridge.v1.schema.json` (one definition per message kind; `description` says when it is sent and who recognizes it).

Studio's left column "Translate" puts the RetainPDF web pages in an iframe with `?embed=studio` in the address. What the frontend has to do:

| Place | Now | Change to |
|---|---|---|
| Address parameter `embed=studio` (`parseReaderParams`/`buildReaderParams` in `web/src/platform/navigation/pages.ts`, and the home and details page addresses) | No such parameter | Recognize it; when present, don't show the own top bar, branding, back-to-home and other things that duplicate Studio; carry it along when navigating between pages |
| Receiving messages (new) | — | Only listen to `message` when `embed=studio` and `window.parent !== window`; only accept those with `event.source === window.parent`, `event.origin` a local loopback address (`http://localhost`, `http://127.0.0.1`, `http://[::1]`, any port), and matching `protocol`/`v`; on `hello` record the origin, change colours by `theme`, reply `ready` (`features` lists what is implemented: `theme`, `navigate`, `quote`); on `theme` change colours (without changing the own stored settings); on `navigate` open `reader.html?job_id=&page_idx=&block_id=&embed=studio` |
| Reader page hover box (`packages/reader/src/pdf/ReaderTextHoverLayer.tsx`, the "Copy" group) | Id + copy | Only after the handshake (`hello` received), add "Clip to notes", which on click sends `quote`: `job_id`, `document_id`, `title`, `item_id` (four digits), `page_idx` (original page, from 0), `source_text`, `translated_text` (from `source.text`, `translated.text` of that item in `reader/regions`); targetOrigin is the origin recorded at the handshake, not `'*'` |

When not inside Studio (no `embed=studio` or no handshake) everything is as before, and the hover box shows no "Clip to notes".

---

## Fetching a single reader region (feat/reader-region-item)

2026-11-01. A new endpoint; old ones unchanged. Endpoint description in [Job endpoint categories · Reading](../../api/01-Jobs/04-Job%20Endpoint%20Categories.md#阅读).

| Place | What was added | Frontend use |
|---|---|---|
| `GET /api/v1/jobs/{job_id}/reader/regions/{item_id}` | New endpoint: one region, identical to the same item in `items[]` of `reader/regions` (`ReaderRegionItem`); `item_id` with three or four digits both accepted; no regions yet gives 404 `not_ready`, no such block a plain 404 | No change to the reader page. Use it when quoting a passage in notes, instead of fetching the whole book |

Contract: `contracts/reader-data.v1.schema.json` gains endpoint `getReaderRegion`. The frontend only has one thing to do: regenerate
`frontend/packages/api/src/generated` ("src/generated matches the contract endpoint table" in `api-client-codegen.test.mjs` is red until then),
and merge into `main` paired with the backend branch.

---

## Editorial events of the translation agent, translation coverage carries the engine (feat/agent-editorial-events)

2026-10-30. All new; old fields and addresses unchanged. Approach in [Editorial events endpoint](../../ops/planning/translation-agent/20261030-Editorial%20Event%20Interface.md),
endpoint description in [Editorial events](../../api/02-Progress%20Events/03-Editorial%20Events.md).

| Place | What was added | Frontend use |
|---|---|---|
| `jobs[]` of `GET /api/v1/documents/{document_id}/translation-coverage` (`CoverageJobView`) | `engine`: `"legacy"` / `"agent"` (old jobs and pure OCR jobs are `legacy`); `has_editorial_events`: there are editorial events to view | The translation station says 「翻译 agent · 模型名」 ("Translation agent · model name"); show the editorial room only when `has_editorial_events` is true |
| `GET /api/v1/jobs/{job_id}/progress/editorial?after=&limit=` | New endpoint: `{ events, next_after, has_more }`, events are editorial.v1 as is; legacy jobs give an empty list | While running, poll every few seconds with the previous `next_after`, and fetch again immediately when `has_more` is true; once translated, fetch everything from `after=0` for replay; if `next_after` is smaller than the `after` sent, refetch from 0 |

Contracts: `contracts/library-documents.v1.schema.json` (two new keys in `CoverageJobView`), `contracts/job-events.v2.schema.json`
(endpoint `listEditorialEvents`, types `EditorialEventsQuery`, `EditorialEventListView`, `EditorialEvent`).

Events match the format of the frontend parser `frontend/web/src/features/editorial-room/domain/events.ts`, with a few additions: `page` is the page number within this run (from 1),
and the read-through request has `page` 0; `run_started` gains `resumed` (number of pages already done when resuming), and a resume emits another `run_started`; the four keys of `page_done.statuses`
are always present.

---

## Old bookshelf addresses deleted: bookshelf list, bookshelf deletion, and GET of the collection workspace removed (refactor/drop-library-shelf-old-routes)

2026-10-22. Deleted after frontend branches `refactor/library-shelf-to-jobs`, `fix/collection-workspace-post` and others went into main (16d13071);
approach, what was kept, and usage data in [Deleting old bookshelf addresses](../../ops/planning/api-reorg/20261022-remove-old-bookshelf-URLs.md).

### What changed

| Address | Before | Now | Frontend uses instead |
|---|---|---|---|
| `GET /api/v1/library/books` (with or without `job_ids`) | Bookshelf list (frozen) | `404` | `GET /api/v1/jobs?job_ids=…&limit=…` (`limit` 1..=500, in batches) |
| `DELETE /api/v1/library/books/{job_id}` | Old address, OCR jobs 404 | `404`, can't delete jobs | `DELETE /api/v1/jobs/{job_id}` |
| `GET /api/v1/library/books/{job_id}` | Deleted 2026-10-19, `405` | `404` (no method left on this path) | `GET /api/v1/jobs/{job_id}` |
| `GET /api/v1/collections/{collection_id}/agent-workspace` | Old address, behaves like POST | `405` (the same path still has POST), doesn't materialize, doesn't touch the disk | `POST` on the same path |

Contract `contracts/library-books.v1.schema.json` (file name and `$id` unchanged) deleted `LibraryBookListView`, `LibraryBookListItemView`,
`LibraryBookDetailView`, `ListLibraryBooksQuery`, the `ArtifactDisplayItemView` used only by single-book details (the job-details type of the same name is in
the `job-status` contract, unaffected), and the three bookshelf endpoints. Kept: the job-list types `JobListView`, `JobListItemView`, `JobFailureBriefView`,
`JobProgressView`, `LibraryDeleteResultView` (used by `deleteJob` in `@retainpdf/api`), `LibraryDeleteQuery`,
`ListJobsQuery`. The generated types of `@retainpdf/contracts/library-books` lose these accordingly.

### What the frontend has to do

Nothing: before deleting, the backend checked that no code in `frontend/` (including the `dist` build artifacts), `backend/ai`, `backend/cli` or the desktop scripts calls these three addresses;
`frontend/packages/api/src/types.ts` only exports `LibraryDeleteResultView` from `library-books`; the
`JobListItemView`, `JobFailureBriefView`, `JobProgressView`, `JobStageSnapshotView` and the two enums read by the frontend contract tests are all still there.

Optional (only wording in comments, no effect at runtime): 「书架冻结 / no longer called」 ("bookshelf frozen / no longer called") in `frontend/packages/api/src/jobs.ts:127`, `frontend/web/scripts/frontend-homepage-smoke.py:24`,
`frontend/packages/api/README.md:13` can become 「已删」 ("deleted").

---


## 0000000000. Library tag remnants cleared, the two `/assets` endpoints deleted

Branch `chore/drop-tags-and-assets` (2026-10-19). Corresponds to library audit A2, B11, B12; decision and trade-offs in
[Deleting tag remnants and asset endpoints](../../ops/planning/api-reorg/20261019-remove-tag-remnants-and-asset-interface.md).

### What changed

1. `POST /api/v1/assets`, `GET /api/v1/assets/:asset_id` deleted (404). The frontend has no callers, no change needed.
2. The backend no longer mentions tags: the AI's `list_documents` tool drops the `tag` parameter and `tags` in results; the endpoint index's description of the book PATCH becomes 「书名、阅读状态」 ("title, reading status");
   `library-api.md` drops `tag=`, `tags[]`, `tags?`. **Endpoint behaviour unchanged**: `tag` on the book list and `tags` in PATCH are still silently ignored.

### What the frontend has to do

The frontend has already made the changes in `refactor/drop-document-tags` (that branch isn't merged yet); the mapping is recorded here:

| File | Old | New |
|---|---|---|
| `frontend/packages/api/src/documents.ts` | `DocumentListQuery.tag`, `params.set("tag", …)` when non-empty | Remove; `GET /documents` only sends `limit`, `offset`, `reading_status`, `collection_id`, `q` |
| `frontend/web/src/features/library/domain/documents/update-document.ts` | When `payload.tags !== undefined`, sends `tags` to PATCH and fills it back into the card | Remove; `PATCH /documents/:id` only sends `title`, `reading_status` |
| `frontend/web/src/features/library/ui/page/LibraryFilterMenu.tsx` | Filters by `item.tags` (always empty) | Remove the tag filter |

### Later

Once neither the frontend nor the AI sends them (after `refactor/drop-document-tags` is merged into main), the backend will add `deny_unknown_fields` to the book list's query parameters (`ListDocumentsQuery`) and
the PATCH request body (`PatchDocumentInput`): sending `tag`, `tags` or any other unknown field will then give 400. This step is not done this time.

---
## 000000000. Bookshelf frozen: deleting a single job uses `DELETE /jobs/{job_id}`, the bookshelf list calls `GET /jobs?job_ids=`

Branch `refactor/library-books-freeze` (2026-10-19). Corresponds to library endpoint audit A1; approach and trade-offs in
[Bookshelf freeze and the new job deletion address](../../ops/planning/api-reorg/20261019-freeze-bookshelf-and-new-task-deletion-URL.md), new endpoint in [Deleting jobs](../../api/01-Jobs/05-Delete%20a%20Job.md).

### What changed in the backend (additive only; the frontend works without changes for now)

1. New `DELETE /api/v1/jobs/{job_id}` (`?force=true` optional): deletes this job and its `{job_id}-ocr` child job, keeps the book.
   The response is the same as bookshelf deletion (`deleted`, `job_id`, `removed_paths`, `removed_child_jobs`), and the 409 / `job_has_dependents` / `force`
   rules are the same; the only differences: **OCR jobs can be deleted too** (bookshelf deletion blocked them with 404), and deleting the OCR child job `P-ocr` alone while the parent job `P` still exists gives
   409 + `job_has_dependents`.
2. `DELETE /api/v1/library/books/{job_id}` becomes an old address (marked in the endpoint index), behaviour unchanged. (Deleted 2026-10-22, see the section at the top.)
3. `GET /api/v1/library/books/{job_id}` deleted (never called by the frontend, AI or CLI). The same address still has DELETE, so GET returns 405.
4. `GET /api/v1/library/books` frozen: no more fields added; deleted once the frontend has done item 1 below. (Deleted 2026-10-22.)
5. The `LibraryBookDetailView` definition in contract `library-books.v1` stays for now (marked deprecated), because the frontend still references it (see item 4 below). (Deleted 2026-10-22.)

### What the frontend has to change

1. `fetchLibraryBookList` in `frontend/packages/api/src/library-books.ts` (callers: live state overlay on document cards
   `features/library/domain/documents/shape-documents-with-books.ts:60`, folders `features/collections/domain/controller.ts:67`):
   - Old: `GET library/books?limit=n&offset=0&job_ids=a,b`
   - New: `GET jobs?job_ids=a,b&limit=n&include_live_stage=true` (`limit` must be in 1..=500, out of range gives 400; request in batches when the list exceeds 500).
     Returns `JobListView`: `items[]` are job list items, the title is `display_name` (no `title`), stage and progress are in `items[].stage_snapshot`
     (`stage`, `stage_detail`, `progress`, which the existing `flattenStageSnapshot` can flatten; `stage_snapshot` of jobs in a final state is `null`),
     and `has_more` says whether there is another page. `/jobs` doesn't exclude OCR jobs, so the part in `shape-documents-with-books.ts:70-85` that "fills in misses one by one with
     `GET /jobs/:id`" will hardly be needed any more (it can stay as a fallback).
   - mock: `synthesizeMockBook` in `frontend/web/src/platform/mock/index.ts:90` must be changed to produce data in the shape of `/jobs?job_ids=`.
2. `deleteLibraryBook` in `frontend/packages/api/src/library-books.ts` (caller `features/library/domain/recent-jobs/actions.ts:75`,
   only used when a card has no `document_id`, see `documents/delete-actions.ts:76`):
   - Old: `DELETE library/books/{id}` (`?force=true`)
   - New: `DELETE jobs/{id}` (`?force=true`); response shape and error handling (`error.details.reason`) unchanged.
     `stripOcrSuffix` can stay: passing a `-ocr` child job id is meant to delete its parent job; to delete an OCR job alone, don't strip the suffix.
3. Recent-jobs pagination `features/library/domain/recent-jobs/loader.ts:85` (the `fetchLibraryBookList` option) →
   `recent-jobs/library-books-resource.ts:29` → `recent-jobs/pagination.ts:81`: without `fetchJobList` it falls back to calling the bookshelf list,
   which gives no `has_more`, so it can only guess from a "short page". Switch to using only `fetchJobList` (`GET /jobs`, whose response has `has_more`) and remove this fallback and the
   `fetchLibraryBookList` option (`app/home/composition/create-runtime-features.ts:196` already passes `fetchJobList` as well).
4. Contract types: delete the `LibraryBookDetailView` re-exported in `frontend/packages/api/src/types.ts:19`, and
   the test in `frontend/web/tests/contracts/library-books-contract.test.mjs:66` "LibraryBookDetailView fields exist in the contract".
   Once deleted, tell the backend, which will then delete this definition and the endpoint marked `removed` from `contracts/library-books.v1.schema.json`.
5. Once 1 and 3 above are done and `GET library/books` is no longer called, tell the backend, which will delete the bookshelf list and the old `DELETE library/books/{id}` address.

**Done**: the frontend finished 1–4 and they are in main (16d13071); on 2026-10-22 the backend deleted the bookshelf list, the old `DELETE library/books/{id}` address,
`LibraryBookDetailView` and that endpoint (`refactor/drop-library-shelf-old-routes`, see the section at the top).
## 00000000. The collection workspace switches to POST; a missing collection goes from 200 to 404, a malformed id gives 400

Branch `fix/collection-workspace-path` (2026-10-19). Corresponds to library endpoint audit A6; decision in
[Collection workspace id validation and POST](../../ops/planning/api-reorg/20261019-collection-workspace-ID-validation-and-POST.md).

### What changed

1. New address `POST /api/v1/collections/{collection_id}/agent-workspace` (no request body needed), returning the same manifest as the former GET
   `{ schema, collection_id, books[], skipped[] }`. `GET` on the same path still works with the same behaviour, marked as an old address, to be deleted once the frontend has switched.
   (**Done**: the frontend switched to POST; GET was deleted on 2026-10-22 and now gives `405`.)
2. Missing collection: previously `200` + empty manifest (while also creating an empty directory on disk), now `404 collection not found: …`.
3. An id not in the shape generated when creating collections (`col-` + 14 digits + `-` + 6 lowercase hex digits): `400 invalid collection_id: …`.
   The frontend only uses ids obtained from the `/collections` list, so this doesn't normally happen.
4. Books without a readable translation yet always go into `skipped[]` (`reason: "还没有可读的译文"` ("no readable translation yet")); previously it fell back to the book card's `active_job_id`, which could link to a job still running.
   When a folder has more than 200 books, the extras are also written into `skipped[]` (previously silently dropped).
5. After deleting a folder (`DELETE /collections/{id}`), the backend clears its workspace directory. Response unchanged.

### What the frontend has to do

- `ensureCollectionWorkspace` in `frontend/web/src/features/reader/domain/terminal-scope.ts:91`:
  old `` fetchJson(`/api/v1/collections/${encodeURIComponent(collectionId)}/agent-workspace`) `` (GET);
  new: the same path with `POST`. `fetchJson` currently only sends GET (defined in `frontend/web/src/features/reader/ui/terminal-chrome.tsx`,
  `fetch(new URL(path, baseUrl), { headers: { "X-API-Key": apiKey } })`; line 150 passes it to `ensureCollectionWorkspace`),
  so either add a method parameter to it, or pass a separate function that sends `method: "POST"`.
  The corresponding test `frontend/web/tests/reader/terminal-scope.test.mjs` changes accordingly. (**Done**, the frontend already sends POST.)
- 404 needs no special handling: `fetchJson` throws `HTTP 404` on non-OK, and `ensureCollectionWorkspace` already shows it as the failure reason and doesn't switch scope.
  For a Chinese message, 404 can say 「这个文件夹已经不存在了」 ("This folder no longer exists").
- The `reason` text in `skipped[]` changed (only for agents and humans to read; the frontend doesn't branch on it), no change needed.

---

## 0000000. Not produced yet: 404 with `error.details.reason = "not_ready"`; a missing job is a 404 without reason

Branch `fix/not-ready-404` (2026-10-19). Corresponds to audit C3, D2; the rule is in [Error conventions](../../api/00-Conventions/02-Authentication%20and%20Errors.md#还没产出404),
before and after for each endpoint in the [implementation record](../../ops/planning/api-reorg/20261019-return-404-when-not-yet-produced-implementation-notes.md).

### What changed

1. Raw files and reports (`/jobs/{id}/files/output|pages|internal/…`, `reader/markdown`, `reports/translation|translation-qa|layout-fit|refine`,
   `translations/{item}` and revision history / rewrite / retranslate): when the job exists but the thing hasn't been produced yet, `404` + `error.details.reason = "not_ready"`,
   with `message` unified to `<name> not ready` (e.g. `translated.pdf not ready`, no longer carrying the job id). These were 404 already; only the `reason` was added and the wording changed.
2. Job doesn't exist: still `404`, `error.details` is `{}`, `message` is `job not found: …`.
3. Only three places changed status code:
   - `files/output/all.zip` when the job didn't succeed: `409 job is not finished successfully` → `404` not_ready `all.zip not ready`;
   - `GET /jobs/{id}/translations` when there is no translation manifest yet: `404` → `200` empty list;
   - `reports/quality`, `reports/quality/items`, `data`, `data/{dataset}` when the job has no output directory yet (queued): `404 job has no output directory` → `200`
     (each section `null`, empty lists, `available: false`).
4. The addresses the reader hits (`/jobs/{id}`, `files`, `reader/regions`, `reader/metadata`, `reader/markdown`, `files/output/ocr.md`, `ocr/images/…`,
   `translated.pdf`, `/documents/{id}/files/source.pdf`, `/documents/{id}/reading`, `progress/layout`, `progress/pages/{page}`, `ai/board`)
   **all keep their status codes**; of these, `reader/markdown`, `ocr.md`, `ocr/images/…`, `translated.pdf` gained `reason: "not_ready"` when not produced.
   The live-translation `error.code`s (`LIVE_TRANSLATION_LAYOUT_NOT_READY` 409, `LIVE_TRANSLATION_PAGE_NOT_COMMITTED` 404) are untouched.

### What the frontend has to do

- `isStaleDocumentJobFailure` in `frontend/packages/reader/src/hooks/reader-session/session-load-plan.ts`:
  old `input.status === 404 && !input.jobId && …`, so a book still running that gets a 404 for its translated PDF is also treated as "job lost" and falls back to the original;
  new: add `&& input.reason !== "not_ready"`, and have the caller in `session-assets.ts` (around line 458) pass in `error.details.reason` from the error body
  (the thrown error must carry the `reason` from the response body). Not changing it is no worse than now: these addresses were 404 already.
- `frontend/packages/api/src/translation-debug.ts` (optional): `fetchTranslationDiagnostics` and `fetchTranslationItem` currently say for every 404
  「未找到…请确认已完成翻译」 ("Not found… please make sure translation has finished"); they could say 「还没生成」 ("Not generated yet") for `reason === "not_ready"` and 「任务不存在」 ("Job doesn't exist") when there is no `reason`.
  The `404 → empty list` branch of `fetchTranslationItems` will from now on only be reached when the job doesn't exist; correct without changes.
- `all.zip`: the frontend doesn't branch on 409, no change. Quality cards and data fetching on queued jobs go from errors to empty states, no change.
- To decide "not ready yet", only look at `error.details.reason`; don't match the English `message` (the wording has changed: `pdf not ready: <id>` → `translated.pdf not ready`,
  `markdown not found: <id>` → `markdown not ready`, `refine report not found: <id>` → `refine report not ready`……).

---

## 000000. Deletion has to consider other jobs: force-delete cancels first, referenced jobs can't be deleted directly, deleting a job clears the full-text index

Branch `fix/force-delete-stops-runner` (2026-10-19). Corresponds to state consistency audit 1-#5, 2-#1/#2/#4.

### What changed

1. `DELETE /library/books/{job_id}?force=true` and `DELETE /documents/{document_id}?force=true`: before deleting, queued / running jobs among them
   first go through the same path as `POST /jobs/{job_id}/actions/cancel` (register cancellation + terminate the worker process), and only then are rows and directories deleted. Previously a force delete neither cancelled nor killed processes,
   so the worker kept spending money on OCR / models, and the runner's next database write wrote the deleted job back (a ghost job without `document_id`).
   Now the runner's database writes (CAS) no longer INSERT when the row is missing, and when the runner sees the row is gone it terminates the worker and stops. Response shape unchanged.
2. **New 409 reason `job_has_dependents`**: when `DELETE /library/books/{job_id}` deletes a job and, outside the deletion scope (the job + its `-ocr` child job),
   other jobs still use its artifacts (`request_payload.source.artifact_job_id` points to it; typically the render job produced by "re-typeset with a different font",
   whose translation directory is the source job's `translated/`), it returns `409` + `error.details.reason = "job_has_dependents"`, with the dependants' ids listed in the message, and deletes nothing.
   Previously it deleted anyway, after which `/documents/{id}/reading` for the whole book returned 500 because the translation directory couldn't be found. `?force=true` still lets it through (the caller explicitly wants it deleted);
   for `DELETE /documents/{id}` deleting the whole book, the dependants are within the deletion scope anyway, unaffected. A job re-rendered in place references itself, which doesn't count as a dependency.
3. When a job is deleted, its rows in the full-text index (`blocks_fts`) are cleared at the same time, and the index is rebuilt from the book's remaining successful jobs; search no longer hits deleted jobs.

### What the frontend has to do

**No code changes** (the frontend doesn't pass `force`; deleting books goes through `DELETE /documents/{id}`, which can't hit `job_has_dependents`).
If the single-job deletion endpoint is used in future (now `DELETE /jobs/{job_id}`; the bookshelf's `DELETE /library/books/{job_id}` was deleted 2026-10-22): on `reason === "job_has_dependents"` show 「先删除依赖它的任务（message 里有编号）」 ("First delete the jobs that depend on it (ids in the message)"),
and don't add `force` automatically.

---

## 00000. Unknown fields in request bodies always give 400

Branch `fix/unknown-fields-400` (2026-10-19). For all request bodies read with `ApiJson` whose target type is `deny_unknown_fields` (invite codes, agent sessions,
translation revision PATCH, retry-stage, resolve-ocr-ambiguity……), unknown fields change from `422 UNPROCESSABLE_ENTITY` to `400 BAD_REQUEST`,
with a message like ``unknown field `x`, expected one of ... in the request body`` (field name only, no value). Wrong field types, missing fields and
unknown enum values are still `422`. Checked that nothing in the frontend branches on `422`; no change needed.

## 0000. Job actions refused: state not allowed is always 409, with `error.details.reason`

Branch `fix/actions-409-reasons` (2026-10-19). Corresponds to audit B1, B8. Rules in [Error conventions](../../api/00-Conventions/02-Authentication%20and%20Errors.md).

### What changed

1. **Status codes**: the current state of the job or artifact doesn't allow it = `409`; the request itself is malformed = `400`.
   Previously `retry-stage` (ocr / translation / render, including in-place re-render) and `resume`/`rerun` returned `400` for "job is running" and "artifact missing",
   and only refine and cancel returned `409`. Now all of them are `409`. Still `400`: unsupported `mode`, a `refine` object on a non-refine stage,
   `create_new_job=false` used for ocr / translation, `create_new_job=true` used for refine, invalid `overrides`, unknown fields in the request body.
2. **Stable reasons**: every job-action `409` carries `error.details.reason` (the rest of the envelope unchanged):

   | `reason` | When | Endpoints |
   |---|---|---|
   | `job_active` | The job is queued/running; cancel first | retry-stage (all stages), resume/rerun, resolve-ocr-ambiguity |
   | `job_not_active` | Cancelling a job that isn't running | cancel |
   | `artifacts_missing` | The artifacts or original source needed aren't there | retry-stage, resume/rerun |
   | `translations_not_owned` | The job being refined renders another job's translations | retry-stage refine |
   | `ambiguous_ocr_dispatch` | The OCR dispatch outcome is uncertain: use resolve-ocr-ambiguity (bind the receipt or accept the duplicate risk); don't steer towards retrying translation | retry-stage (ocr), resume/rerun |
   | `ambiguous_translation_request` | The translation request outcome is uncertain: after confirming the duplicate risk, retry-stage(translation) + accept_duplicate_risk | retry-stage (translation), resume/rerun |
   | `request_journal_corrupt` | The translation request journal is corrupt; confirming won't fix it | retry-stage translation, resume/rerun |
   | `model_executor_unsupported` | Bound to the Rust model executor; this old path doesn't support it | retry-stage, resume/rerun |
   | `stale_resolution` | The `resolution_revision` of the OCR ambiguity is outdated, or another request handled it | resolve-ocr-ambiguity |
   | `no_ocr_dispatch` | No OCR ambiguity to handle (neither failed nor cancelled, or no dispatch record) | resolve-ocr-ambiguity |
   | `ocr_dispatch_unsupported` | This provider/operation doesn't support binding a receipt | resolve-ocr-ambiguity |

   `reason` is additive only; treat unknown values as "state not allowed, see `message`".
3. **The same set of values in GET** (fields added only): each stage in `GET /jobs/:id/actions` gains `disabled_code` (`null` when `disabled_reason` is empty;
   when the translation stage's request outcome is uncertain, `can_retry` is still true and `disabled_code` is `ambiguous_translation_request`);
   `GET /jobs/:id/actions/resume` gains `reason_code` (`null` when resuming is possible).
4. **Unknown fields in the request bodies of `retry-stage` and `resolve-ocr-ambiguity` return `400`** (message like ``unknown field `createNewJob`, expected one of ...``).
   The `action.body` the backend itself gives in `GET actions` stays within the allowed fields (locked by a test). Allowed fields: `stage`, `mode`, `create_new_job`, `overrides`,
   `ambiguous_request_policy`, `refine`.
5. When the translation request journal is corrupt (`request_journal_corrupt`), `can_retry` of translation in `GET actions` is now `false` (it used to be `true`, and clicking always gave 409).

### What the frontend has to do

- `isAmbiguousTranslationRerunError` in `frontend/web/src/features/job-detail/domain/dialog/resume-actions.ts` and
  the place in `page/resume.ts` that calls it: currently it decides by regex-matching `409` and the English `translation request outcome is ambiguous`.
  Switch to reading the error body: `error.details.reason === "ambiguous_translation_request"` (the response body needs to be carried out of `ApiError`).
  OCR ambiguity is a different value `ambiguous_ocr_dispatch`, handled with resolve-ocr-ambiguity, not via translation's duplicate-risk confirmation. A corrupt journal is `request_journal_corrupt`; **don't** offer an "accept duplicate risk" entry for it any more.
  Both places work without changes: the message text hasn't changed and the old code still matches; after changing them they no longer depend on English wording.
- Anything that decides "job is running" should use `reason === "job_active"`, not `message`.
- OCR ambiguity is now also recognized on default book/translation jobs (previously the OCR dispatch record hung on the `<id>-ocr` child job and couldn't be found by job id):
  `ocr_ambiguity` of `GET /jobs/{id}/reports/failure` gives a value for such failed jobs, `retry-stage` (ocr) and `rerun` return
  `409 reason=ambiguous_ocr_dispatch`, and `resolve-ocr-ambiguity` is usable on them. Submission errors (timeouts, disconnects), cancellation mid-upload,
  and process restarts before the receipt is stored all make the dispatch record ambiguous. No frontend change; pages that already offer a handling entry based on `ocr_ambiguity` will show it on these jobs too.
- Don't slip fields `retry-stage` doesn't know (book metadata etc.) into request bodies of `retryJobStage` and the like, otherwise `400`. The backend has checked that what is currently sent is only
  `stage`, `mode`, `create_new_job`, `overrides`, `ambiguous_request_policy`, `refine`.
- Branches that relied on "running / artifact missing returns 400" should look at `409` instead.

---

## 000. The canonical name for resuming is `actions/resume`; the job view gains `actions.resume`

Branch `refactor/actions-resume-canonical` (2026-10-19). Additive only.

- `POST /api/v1/jobs/:job_id/actions/rerun` and `actions/resume` have always been the same handler; the former is now marked as an old address in the registry, behaviour unchanged, the old address still works.
- The job view's `actions` gains `resume`: `{enabled, method: "POST", path: ".../actions/resume", url}`, with `enabled` the same as `rerun`. `actions.rerun` stays for now with the same value.
- Contract: `JobActionsView` in `contracts/job-status.v1.schema.json` gains a required `resume`.
- What the frontend has to change: places that read `actions.rerun.url`, `actions.rerun.enabled`, or call `rerunJob` switch to `actions.resume`. Once the frontend no longer uses `rerun`, the backend deletes the old address and `actions.rerun`.

## 00. List items' `failure` is now in the contract: the job-failure-brief contract test can compare against the schema

Branch `feat/contract-job-failure-brief` (2026-10-18). JSON unchanged; the `failure` that always existed but was never described is just added to the contract.

- Definition: `contracts/library-books.v1.schema.json#/definitions/JobFailureBriefView`; `job-status.v1.schema.json` has a structurally identical copy (the two are kept identical by `contracts/tests/job-definitions-parity.test.mjs`). (On 2026-10-23 the `library-books` copy and this test were deleted; only `job-status.v1` counts.)
- `JobListItemView.failure` is an **optional** property (only failed jobs have it; for successful and in-progress ones the key is absent entirely, not null).
  `category`, `stage`, `retryable`, `summary` of `JobFailureBriefView` are required; `root_cause`, `suggestion`, `provider` are absent as keys when missing.
- The generated TS types are updated: both `@retainpdf/contracts/library-books` and `/job-status` export `JobFailureBriefView`, and `JobListItemView.failure?: JobFailureBriefView`. (Since 2026-10-23 only `/job-status` exports it.)
- What the frontend has to change: `frontend/web/tests/contracts/job-failure-brief-contract.test.mjs` currently reads `backend/packages/retainpdf-jobs/src/views/job_types.rs`
  to dig out the fields; switch it to compare against `properties` / `required` of the definition above, no longer reading Rust source (the frontend session changes this itself; the backend doesn't touch `frontend/`).
  The hand-written failure brief type in `frontend/packages/domain` can also be replaced with the generated `JobFailureBriefView`.
- On the backend side a test locks it: `failed_job_list_item_failure_matches_published_schema` in `backend/api/src/api_tests/job_view_contract.rs`
  fetches a failed job's list item through the real route, and the key set of `failure` must equal this definition.

## 0. Showing the three stages (OCR / translation / render): the data is sufficient, but read it from the right places

Backend commits: `364aaaf9` `b575906e` `c85ff4af` `fce89bcc`

### Only one place must change code

`JobStageTiming` gains two **required** fields; the generated DTO is in sync
(`@retainpdf/contracts` → `contracts/dist/job-status.d.ts`):

```ts
export interface JobStageTiming {
  stage: string; detail: string | null;
  enter_at: string; exit_at: string | null;
  duration_ms: number | null;
  terminal_status: JobStatusKind | null;
  progress_current: number | null;   // ← 新增，required
  progress_total: number | null;     // ← 新增，required
}
```

(The comments `// ← 新增，required` mean "← new, required".)

Places that only read and don't construct are unaffected. **Places that construct complete objects by hand** (most likely test fixtures and mock data)
will get missing-field errors from TypeScript; just fill in `null`.

Likewise `RuntimeInput` earlier gained `no_output_timeout_seconds` (also required; fill in `0`).

### What to read where

| What to show | Where to read it |
|---|---|
| Which stage it is in now, how far along | `stage_snapshot` (with `stage` + `substage`) + `stages.*.state` |
| Real-time push | `GET /api/v1/jobs/:id/live-events` (SSE long connection) |
| Fine-grained stage stream | `GET /api/v1/jobs/:id/events`, grouped by `display_stage`, filtered to `lane=main` |
| **Reviewing each stage's duration and progress after completion** | `runtime.stage_history` (the new `progress_current/total`) |

**Don't use `stages.*.progress` for the post-completion review**: it only reflects an instantaneous
snapshot of the currently active stage, and goes back to null as soon as the stage ends. This is intentional: `stages` answers "how is it now",
`stage_history` answers "how was it then"; two questions, two places.

The alternative (backfilling `stages.*.progress` in the final state) was rejected: a failed job would then show
"translation: 30/50", which looks as if it is still running while it actually died at 60%, and the frontend would have to read
`state` as well to tell whether the number is live or dead.

### What the events look like (the fields are designed for the three-stage display)

```jsonc
{ "display_stage": "ocr",              // 三段归属：ocr / translation / render
  "stage": "ocr_result_ready",         // 细阶段（全流程 15 个）
  "substage": "done",
  "lane": "main",                      // main / diagnostic / background
  "stage_detail": "Paddle 正在解析文件，第 4/4 页",   // 中文，可直接展示
  "provider": "paddle", "provider_stage": "done",
  "progress": { "unit": "step", "current": 4, "total": 4, "percent": 100.0 },
  "elapsed_ms": 0,
  "raw": { "source_kind": "ocr_child" } }              // 子任务事件已并入父流
```

In English: `display_stage` comment: "which of the three stages: ocr / translation / render"; `stage`: "fine-grained stage (15 in the whole flow)"; `lane`: "main / diagnostic / background"; `stage_detail` value 「Paddle 正在解析文件，第 4/4 页」 ("Paddle is parsing the file, page 4/4"), comment: "Chinese, can be displayed directly"; `raw`: "child job events are merged into the parent stream".

The fine-grained stages of each of the three:

| Stage | Fine-grained stages |
|---|---|
| OCR | `ocr_submitting` → `ocr_upload` → `ocr_processing` → `ocr_result_ready` → `normalizing` |
| Translation | `translating` → `translate` → `continuation_review` → `page_policies` → `garbled_repair` |
| Render | `rendering` → `render_prepare` → `render_preprocess` → `render` |

### No code change, but the behaviour is now right

- **`stage_history` order fixed**. It used to be
  `translating → finished → rendering → failed`: "finished" sat before "rendering",
  so a timeline couldn't be drawn in order. Now it is `translating → rendering → finished`.
  If you wrote workaround logic for this disorder, it can be deleted.
- **Progress text no longer contradicts itself**. Previously you could see 「进度 100% · 正在开始翻译」 ("Progress 100% · Starting translation")
  (the number came from the durable checkpoint, the text was the stage-entry message); now both come from the same source.
- **The render stage no longer carries translation's progress**. When archiving first went live, rendering and finished carried
  translation's `59/59` (that was the number of text blocks, not pages); fixed.

### One inconsistency that still exists

`stages.render.progress` often keeps a leftover `2/3` after the job ends, while ocr / translation
are null. That is an afterimage in `background_snapshots`, not real render progress. **Always draw the post-completion
review from `stage_history`**, and you won't run into it.

---

## 0.5 Reader view reads markdown in segments: use HTTP Range, no new endpoint

Backend commit: `perf(api): markdown 原文改走文件流，直接支持 Range` ("raw markdown now served as a file stream, supporting Range directly")

### Conclusion first

The two endpoints in your proposal, `/markdown/metadata` and `/markdown/chunks`, **are both not being built**;
use the existing `GET /api/v1/jobs/:job_id/markdown?raw=true` + standard HTTP `Range` instead.

The backend API already has 113 endpoints, and the markdown resource alone takes 3. Adding two custom endpoints to do something
HTTP already defines isn't worth it.

### Why the metadata endpoint isn't built

Every one of its fields is already in `artifacts.markdown` of the job detail:

| Proposed `MarkdownMetadataView` | Existing location |
|---|---|
| `ready` | `artifacts.markdown.ready` |
| `total_bytes` | `artifacts.markdown.size_bytes` |
| `raw_path` / `raw_url` | `artifacts.markdown.raw_path` / `raw_url` |
| `images_base_path` / `images_base_url` | Fields of the same name |
| `chunks_path` | No longer needed |

Moreover, the denominator in `Content-Range: bytes 0-262143/620000` is the total byte count, obtained with the first request,
so not even a preliminary query is needed.

### Why the chunks endpoint isn't built

`stream_file` has long implemented full Range support (parsing the header, `206`, `Content-Range`,
`Accept-Ranges`, seek + streaming read); only the markdown path wasn't wired to it: it used to `read_to_string` the whole document
into the heap and return it all. It is wired up now, which also fixes that whole-document read
(the largest `full.md` measured is 620 KB).

Your reason for rejecting Range was "cutting by bytes cuts into the middle of lines/multibyte characters, which makes stitching lines harder for the frontend".
The multibyte half doesn't hold in the browser: `TextDecoder(..., { stream: true })` is designed exactly for sequences spanning chunks,
a built-in capability. The line-boundary half does need doing in the frontend, but it is only a few lines.

### How the frontend uses it

```js
const res = await fetch(rawUrl, {
  headers: { ...apiHeaders, Range: `bytes=${offset}-${offset + WINDOW - 1}` },
});
// 206；Content-Range: bytes <start>-<end>/<total>
const total = Number(res.headers.get("Content-Range").split("/")[1]);
const etag = res.headers.get("ETag");
```

Two things you must do yourself:

1. **Character boundaries**: the whole read shares **one** `TextDecoder`, each time
   `decoder.decode(bytes, { stream: true })`. **Don't** decode each segment separately: that garbles
   multibyte characters spanning chunks.
2. **Line boundaries**: a segment may stop mid-line, splitting a code block / table row / formula. Keep the remainder after the last
   `\n` and prepend it to the next segment before handing it to rendering.

**Version detection**: compare the `ETag` (size + mtime) of each segment. The body is written by the pipeline in one go as a whole,
and currently no path rewrites it in place (non-render rerun/retry all create new jobs; an in-place render rerun
only touches the translated PDF in `rendered/`), so offsets are stable in practice; but that is a property of the current job lifecycle,
not a guarantee given by this endpoint. If the `ETag` changes midway, start again from 0; otherwise what you stitch together is a mix of two versions,
and silently so. You can also just use `If-Range`.

### A few reminders

- Images are still the original relative paths in the body (`images/...`); resolve them with `images_base_url`.
  **Reuse `resolveMarkdownAssetUrl` from `frontend/packages/domain/src/job/artifacts.ts`,
  don't rewrite it in the new data layer**: the `while (rel.startsWith("images/"))` on its line 281 strips a double prefix (`images_base_url` already
  ends with `/images/`, while the body says `images/x.png`); miss it and you get 404.
- Without `Range` the behaviour is unchanged: `200` + the whole document, old callers unaffected.
- `/markdown/document` stays. But once the reader moves away only the job-detail page uses it, and it is expensive in
  two places: it returns the whole body twice (original + version with image links rewritten), plus a `walkdir` over the whole images
  directory with a stat + mime_guess for each. **If job-detail can also switch to `?raw=true`, this
  endpoint can be deleted**, and markdown shrinks from 3 endpoints to 2. Whether to do it is your call; the backend side
  can cooperate any time.

---

## 1. Favourites blocking deletion → structured 409 + clear-favourites endpoint

> Reverted: the favourites feature was removed entirely in 2026-09; the backend has deleted `DELETE_BLOCKED_BY_FAVORITES` and the clear-favourites endpoints (`chore/drop-favorites-errors`),
> and the frontend code handling it, as well as the second confirmation "delete favourites too" in batch deletion, has also been deleted (`refactor/drop-favorites-leftovers`). Deletion now only returns 409 while there are still queued or running jobs, see
> "Deletion protection" in [Library data layer API](library-api.md). The original record is kept below.

Backend commit: `feat(library): 收藏挡住删除时返回结构化 409，并给出清空收藏的端点` ("return a structured 409 when favourites block deletion, and provide an endpoint to clear favourites")

### What changed

When deleting a document (`DELETE /api/v1/documents/:document_id`) or deleting a library book
(`DELETE /api/v1/library/books/:job_id`) is blocked by favourite anchors, the 409 response body changes from
"a Chinese message sentence" to a structured error with `error.code` and `error.details`.

At the same time two endpoints are added for clearing favourites in one go.

### What the frontend has to do

**Stop regex-extracting numbers from the message.** That sentence changes with copy edits and localization.

```jsonc
{
  "code": "DELETE_BLOCKED_BY_FAVORITES",
  "message": "document is referenced by 2 favorite(s); remove the favorites first",
  "error": {
    "code": "DELETE_BLOCKED_BY_FAVORITES",
    "http_status": 409,
    "details": {
      "scope": "document",              // 或 "job"
      "document_id": "6f1c…",           // scope=job 时是 job_id
      "favorite_count": 2,
      "clear_favorites_path": "/api/v1/documents/6f1c…/favorites"
    }
  }
}
```

(Comments: `// 或 "job"` = "or \"job\""; `// scope=job 时是 job_id` = "job_id when scope=job".)

Document level and run level **share the same error code**, because what the frontend has to do is identical; only the clearing target
differs, and that target is already given in `clear_favorites_path`. So only one branch is needed:

> Read `favorite_count` → ask the user 「该文档有 N 条收藏，是否一并删除？」 ("This document has N favourites; delete them as well?")
> → after confirmation `DELETE clear_favorites_path` → retry the original deletion

`DELETE clear_favorites_path` returns `{"data": {"deleted_count": N}}`.

A few edge cases:

- Idempotent: when the target exists but has no favourites it returns `deleted_count: 0`, not an error
- A missing target is **404**; don't confuse it with the previous item
- `force=true` **does not bypass** the favourites protection; it only bypasses "running jobs can't be deleted"
- Run-level clearing also clears the favourites of the `{job_id}-ocr` child job (because the deletion it unlocks
  also deletes the child job), so clearing once is enough and you won't get "retry gives 409 again"

See [Library data layer API](./library-api.md#两个必须处理的边界) for details.

---

## 2. New `no_output_timeout_seconds` (idle timeout)

Backend commit: the idle-timeout commit after `fix(jobs): 给 worker 输出收尾加上限…` ("cap the wind-down of worker output…")

### What changed

The `runtime` block of job submission gains a field:

```jsonc
"runtime": {
  "timeout_seconds": 1800,
  "no_output_timeout_seconds": 0    // 新增，0 = 关闭（默认）
}
```

(Comment: "new, 0 = off (default)".)

`timeout_seconds` is the limit for the whole run and must be set for the worst case: translating a big tome taking several hours
is normal, so the threshold has to be several hours. As a result, the case "stuck right after printing the first line" also isn't detected until
those hours have passed.

`no_output_timeout_seconds` independently watches "is it still moving": the timer restarts with every line of stdout received,
and it only triggers when the worker goes completely silent.

Both are judged `failed` / `process_timeout` (handled the same way), but `stage_detail` differs:

| Triggered by | `stage_detail` |
|---|---|
| `timeout_seconds` | `provider timeout` (in the normalizing stage `normalization timeout`) |
| `no_output_timeout_seconds` | `no output for {N}s` |

**This distinction is for users**: the former calls for adjusting the threshold or lowering concurrency, the latter for checking whether upstream stopped responding.
If the frontend has a display or text mapping for failure reasons, `no output for {N}s` needs its own wording.

Validation: negative numbers are rejected with 400 (`no_output_timeout_seconds must be zero (disabled) or
a positive integer`); `0` and positive numbers pass.

### What the frontend has to do

**Off by default, so nothing breaks without changes.** To let users set it, two field whitelists must change;
they are hand-written lists, not generated from the `@retainpdf/contracts` types:

- `legacyTopLevelFields` in `frontend/packages/api/src/jobs-submit.ts`
  (add `"no_output_timeout_seconds"` next to `"timeout_seconds"`)
- `frontend/web/src/platform/api/legacy/jobs-submit.ts`: the field
  array around line 33, and add a line of the same shape next to `appendFormField(form, "timeout_seconds", …)` around line 101

(The former multipart `/api/v1/translate/bundle` also accepted a flat field of the same name; that endpoint was deleted on 2026-10-19,
leaving only the JSON `runtime` block.)

The generated DTO type `RuntimeInput` of `@retainpdf/contracts` already carries this field
(`contracts/dist/job-status.d.ts`), and it is **required**: if anything constructs a complete
`RuntimeInput` object by hand, TypeScript will require it to be added; fill in `0`.

See the "Timeouts" section of [Creating jobs](../../api/01-Jobs/01-Create%20a%20Job.md)
for details.

---

## 3. Cancellation semantics: normalizing is no longer exempt

Backend commit: `fix(jobs): 取消一律终止进程，normalizing 不再豁免` ("cancellation always terminates the process, normalizing no longer exempt")

### What changed

Previously, cancelling an OCR job during the `normalizing` stage made the backend **skip killing the process** and let it finish.
The result was that the user clicked cancel, yet the job kept showing running until it ended naturally. Now cancellation always terminates the process.

### What the frontend has to do

**No code change**, but there is one timing issue to know about:

The OCR-specific cancel (`POST /api/v1/ocr/jobs/{job_id}/cancel`) only writes the final-state row itself while the job is still
`queued`. Past that point it kills the process, and the final state is written by the runner after it observes the process
exiting. So **polling right after cancelling may still read `running` once**.

If the current implementation is "cancel succeeded → immediately treat as cancelled → stop polling", the display will be inconsistent;
it should keep polling until the state really becomes `canceled`. This timing existed both before and after the change (before it was worse:
it might never change); it's just that the window is short now.

See [Resume, cancel and OCR ambiguity handling](../../api/06-Stage%20Operations/03-Resume,%20Cancel,%20and%20OCR%20Ambiguity.md) for details.

---

## After a restart, automatic translation resume checks the request journal first (fix/translation-resume-journal-gate)

Backend commit: `fix(runner): 重启后翻译自动续跑先看请求 journal，结果不明就落 failed` ("after restart, automatic translation resume checks the request journal first; if outcomes are unknown, mark failed")

### What changed

When the API / jobsd restarted, jobs running in the translation stage used to always resume automatically, and the resuming Python would resend requests that were in flight before the restart with unknown outcome (possibly billing twice), whereas manual retry requires user confirmation.
Now: when the request journal has requests that were "sent, with no final state" (or the journal can't be read), the job no longer resumes automatically but becomes `failed`, `failure_code = translation_request_ambiguous`,
`translation_request_recovery.requires_confirmation = true`. With a clean journal or no journal it still resumes automatically.

### What the frontend has to do

**No code change.** The failed job takes the existing ambiguity path: in `GET actions`, translation has `can_retry=true`, `disabled_code=ambiguous_translation_request`,
and `retry-stage` without `accept_duplicate_risk` returns 409 `ambiguous_translation_request`. The `failure_code` is a new value; the frontend handles it per "show `summary` for unknown values".

---

## Reconciliation after database restore, cap on automatic resumes (fix/recover-after-restore-and-crash-loop)

### What changed

1. **Database restore** (`POST /api/v1/backups/{id}/restore`): jobs that were queued / running at backup time used to come back as running forever after restore (nobody running them, spinning forever, rerun 409).
   Now on restore their old pids are cleared and they are reconciled immediately by the restart rules: those with a checkpoint go back to `queued` and resume automatically, those without become `failed` (`failure_code = worker_process_missing`).
   When jobs run in jobsd, jobsd's patrol takes over, within about 2.5 minutes. Endpoint requests and responses unchanged.
2. **Cap on automatic resumes**: when the same run is interrupted again after 3 consecutive automatic resumes with no new progress, the 4th resume doesn't happen and the job becomes `failed`,
   `failure_code = auto_resume_limit_exceeded` (`failure_category=internal`, `retryable=true`, `resume_from=null`),
   `summary` 「自动续跑次数超过上限，疑似导致运行时崩溃」 ("Automatic resumes exceeded the limit; suspected of crashing the runtime"), `recovery_hint` suggests checking the logs before retrying manually.

### What the frontend has to do

**No code change.** A full page refresh is needed after a restore anyway, and the job list then reads the reconciled states. `auto_resume_limit_exceeded` is a new `failure_code` value;
the existing failure dialog shows `summary` / `recovery_hint` (`failure-recovery.ts` prefers the backend's `recovery_hint`), and the retry button follows `retryable` and `GET actions`.

See [Failure structure](../../api/08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md), [Database backups](../../api/10-Backups/01-Database%20Backups.md).

---

## Book images follow the original, expired merged reading carries a reason (fix/library-media-freshness)

2026-10-19. Decision and trade-offs in [Library media freshness and merged reading](../../ops/planning/api-reorg/20261019-library-media-freshness-and-merged-reading.md).

### What changed

1. **Book covers, thumbnails, original pages** (`/documents/{id}/files/cover.jpg`, `thumbnail.jpg`, `pages/{page}.jpg`): after the original changes version (committed by Agent document operations)
   they are re-rendered from the new original (previously covers and thumbnails stayed the old images forever). Response headers are unified to `Cache-Control: private, max-age=0, must-revalidate`
   (previously covers and thumbnails `private, max-age=86400`, original pages `private, max-age=31536000, immutable`); `ETag` / `Last-Modified` as before, and 304 unchanged.
   Addresses unchanged.
2. **Virtual job ids of merged reading** (`merged-<book>-<fingerprint>` returned by `/documents/{id}/reading`): merged directories are now only cleaned up after **nobody has read them** for more than a day (previously by creation time,
   so ones being read were deleted too). After cleanup, read requests with the old id are still `404` with `message` still `job not found: merged-…`, plus
   `error.details.reason = "merged_reading_expired"`. Ordinary jobs that really don't exist are still 404 without reason.
3. **Translation coverage** (`/documents/{id}/translation-coverage`): page count now counts the original PDF, the same as the reading entry. Only old data (books with no recorded page count) changes:
   `page_count`, `segments` used to be 0 / empty, now the actual page count.

### What the frontend has to do

- Items 1 and 3: **no code change**.
- Item 2 is optional (without it, things are as now: a load failure is shown). The catch block of `load()` in `frontend/packages/reader/src/hooks/reader-session/session-assets.ts`
  (around line 455, around the `isStaleDocumentJobFailure` check): the old code only falls back to the original on 404 "on the book path without an explicit job", and an explicit `merged-…` goes straight to `failBoot`;
  the new code adds a branch: when `status === 404 && reason === "merged_reading_expired" && sessionJobId.startsWith("merged-")`, take the book id from the id
  (the 64 hex digits after `merged-`), call `fetchDocumentReading(apiPrefix, documentId)` (`frontend/packages/api/src/documents.ts:213`),
  and if a new `job_id` comes back reopen the reader with it (like `buildReaderPageUrl(jobId, anchor)` in `ReaderNavigation.tsx`); if not (`null`), fall back to reading the original by book.
  In `session-load-plan.ts` a pure function `isExpiredMergedReading({ status, reason, sessionJobId })` can be added alongside `isStaleDocumentJobFailure` to make testing easier.

## Library list pagination, unknown fields 400 (fix/library-paging-and-unknown-fields)

2026-10-22. Decision and caller check in [Library list pagination and unknown fields](../../ops/planning/api-reorg/20261022-library-list-pagination-and-unknown-fields.md).

### What changed

1. `GET /documents` gains `limit`, `offset`, `has_more` (also with `job_id`, where `has_more` is always false); `GET /search` and
   `GET /documents/{id}/metadata-suggestions` gain `limit`, `has_more`. Old fields unchanged.
2. `limit` out of range on these three lists now gives 400 (previously silently clamped): `/documents` 1..=500, `/search` and metadata suggestions 1..=100.
3. `/documents` sorting gains a secondary key `document_id DESC`, so books added within the same second no longer repeat or go missing across pages.
4. `has_more` of `GET /documents/{id}/jobs` is now decided by fetching one extra; `total` unchanged.
5. Unknown fields always give 400: query parameters of `GET /documents`, `/search`, the metadata suggestions list and a book's job list; request bodies of `PATCH /documents/{id}`,
   `POST /collections`, `PATCH /collections/{id}` (`parent_id` also 400), `POST /collections/{id}/documents`;
   query parameters of `DELETE /documents/{id}`. The query-string message is ``unknown field `x`, expected ... in the query string``.
   The bookshelf (`/library/books`) is frozen and not tightened (deleted entirely 2026-10-22).

### What the frontend has to do

Nothing: none of the parameters the frontend currently sends (main, `refactor/library-shelf-to-jobs`, `fix/collection-workspace-post` were all checked) will hit the new 400,
and the largest, `limit=500` (collection page), is exactly the cap. Optional:

| File | Now | Can become |
|---|---|---|
| `frontend/web/src/features/library/domain/documents/document-library-source.ts` | `hasMore = offset + documents.length < total` | Read `payload.has_more` (same result) |
| `frontend/web/src/features/library/domain/documents/job-actions.ts:81` | `fetchDocumentJobs(API_PREFIX, id)` fixed `limit=50, offset=0`; with more than 50 jobs only the first 50 are shown | Page by `has_more` |
| `frontend/packages/api/src/documents.ts` | `DocumentListView` already has `limit`, `offset` | Add `has_more: boolean`; `fetchDocumentMetadataSuggestions` only takes `suggestions`, no change needed |


## Library contract library-documents.v1 (contracts/library-documents-v1)

2026-10-22. Plan in [Library contract](../../ops/planning/api-reorg/20261022-library-contract.md).

### What changed

1. New contract [`contracts/library-documents.v1.schema.json`](../../../../../contracts/library-documents.v1.schema.json); the generated TS types are imported from
   `@retainpdf/contracts/library-documents`. It covers books (`DocumentRecord`, `DocumentListView`, `PatchDocumentInput`,
   `DeleteDocumentQuery`, `DocumentDeleteResultView`), the reading entry (`DocumentReadingView`), translation coverage (`TranslationCoverageView`,
   `CoverageSegment`, `CoverageJobView`), a book's file list (`DocumentFilesView`), metadata suggestions (`DocumentMetadataSuggestionView` etc.),
   full-text search (`SearchQuery`, `SearchResultView`, `BlockSearchHit`), and collections (`CollectionRecord`, `CollectionListView`,
   `CreateCollectionInput`, `PatchCollectionInput`, `AddCollectionDocumentsInput`, `CollectionDeleteResultView`,
   `CollectionDocumentRemoveResultView`). Endpoint behaviour didn't change at all; the current responses are just written down and pinned by Rust tests.
2. `library-books.v1` deleted the entry for the no-longer-existing `POST /library/books/batch-delete` and the two types `LibraryBatchDeleteInput`,
   `LibraryBatchDeleteResultView` (not referenced by the frontend; `git grep`ped main and two frontend branches). `LibraryBookDetailView` is still there, to be deleted once the frontend removes its references (deleted 2026-10-22, see the section at the top).

### What the frontend has to do

No code change. Hand-written types can gradually be replaced with the ones generated from the contract (`import type { … } from "@retainpdf/contracts/library-documents"`;
`frontend/packages/api` and `frontend/web` both already depend on `@retainpdf/contracts`):

| File | Currently hand-written | Replace with |
|---|---|---|
| `frontend/packages/api/src/documents.ts` | `DocumentRecord = Record<string, any> & {…}` | `DocumentRecord` |
| Same | `DocumentListView` (no `has_more`) | `DocumentListView` |
| Same | `DocumentMetadataEvidence`, `DocumentTitleCandidate`, `DocumentMetadataSuggestion` | `DocumentMetadataEvidenceView`, `DocumentTitleCandidateView`, `DocumentMetadataSuggestionView` |
| Same | `CreateDocumentMetadataSuggestionInput`, `ApplyDocumentMetadataSuggestionInput` | Same names |
| Same | `DocumentReadingView` | Same name |
| Same | `TranslationCoverageSegment`, `TranslationCoverageJob`, `TranslationCoverageView` | `CoverageSegment`, `CoverageJobView`, `TranslationCoverageView` (the backend has always given the five keys `note`, `kept_origin_blocks`, `kept_origin_blocks_supplied`, `failure_summary`, `error_head`, so the `?` can go) |
| `frontend/packages/api/src/collections.ts` | All six functions return `Promise<any>` | `CollectionListView`, `CollectionRecord` (create, update, add books), `CollectionDeleteResultView`, `CollectionDocumentRemoveResultView` |
| `frontend/packages/api/src/search.ts` | `searchLibrary` returns `Promise<any>` | `SearchResultView` |
| `frontend/web/src/features/collections/domain/controller.ts:17` | `CollectionRecord` (fields mostly optional) | `CollectionRecord` |
| `frontend/web/src/features/library/ui/island/index.ts:25` | `LibrarySearchHit` | Can be derived from `BlockSearchHit` |

Notes:

- When `DocumentRecord.active_version_id` is missing the key is absent entirely; it is optional in the type. `authors_json`, `year`, `doi`, `last_opened_at` have no function
  (always `"[]"`, `null`, `""`, `null`); don't display them.
- `PatchDocumentInput.reading_status` and `DocumentRecord.reading_status` are `"unread" | "reading" | "done"`, `title_source` is
  `"filename" | "pdf_metadata" | "ocr" | "user"` (the hand-written type has an extra `"ai"`, which nothing in the backend writes).
- Deleting a collection returns `{ deleted: true }`, removing a book from a collection returns `{ removed: true }`: two shapes of the same Rust type, split into two types in the contract.

---

## OCR provider options split into client and server: requests may not carry `ocr.options.command` (fix/ocr-server-owned-options)

2026-10-22, audit A2. Approach and the classification of each option in [OCR provider options split into client and server](../../ops/planning/api-reorg/20261022-separate-OCR-provider-options-for-client-and-server.md).

| Place | Before | Now | What the frontend has to do |
|---|---|---|---|
| `overrides.ocr.options` of `POST /api/v1/jobs`, `/documents/{id}/translate`, `/ocr`, `retry-stage` | `ocr.options.command` and `raw_provider` were laid over the server config as is, and the pipeline executed `command` | `400` `ocr.options.<key> is server-owned; …` | Nothing: the UI doesn't send `ocr.options` (`buildOcrPayload` only sends `provider`, `credential_ref`/token, `model_version`, `language`, `page_ranges`, and Paddle's `paddle_api_url`) |
| `options.<key>` of `GET /api/v1/providers/ocr` | No `client_settable`; `local.command` and `raw_provider` give the configured defaults | Each option gains `client_settable` (additive); `default` of the `false` ones is always `null` | Nothing (the frontend uses its own hard-coded `platform/config/providers.ts` and doesn't call this endpoint). To switch to it later, the contract is in `@retainpdf/contracts/ocr-providers`; don't make `client_settable: false` ones into input boxes |
| `--ocr-options` of `frontend/web/scripts/frontend-status-smoke.mjs` | Could pass `{"command": …}` to run local OCR | Carrying `command`/`raw_provider` gives 400 | When the smoke script runs local OCR, set `RETAIN_LOCAL_OCR_COMMAND` (or `ocr_providers.json`) in the backend instead, and put only client-settable things in `--ocr-options` (e.g. Paddle's `{"transport":"official_cli"}`). The help text `local requires a configured command` can become "the local command is configured in the backend" |

## Credentials not returned in plain text, rules for credential endpoints, the `/ready` envelope (fix/credentials-no-plaintext)

2026-10-22. Approach and trade-offs in [Credentials not returned in plain text, and internal endpoints](../../ops/planning/api-reorg/20261022-never-return-credentials-in-plaintext-and-internal-interfaces.md).
(Added at the end by convention, to avoid conflicts with branches being worked on at the same time.)

### What changed

| Endpoint | Before | Now |
|---|---|---|
| `GET /api/v1/credentials?include_values=true` | `200`, each entry carries the `secret` in plain text | `400` (``unknown field `include_values` … in the query string``); without parameters still `200`, and no endpoint has a `secret` field any more |
| `GET /api/v1/credentials` with other query parameters | Ignored | `400` |
| `PUT /api/v1/credentials/{credential_ref}` with a different `kind` | Changes the kind | `400`, credential unchanged; with the same `kind` (case and whitespace don't count) as usual |
| The three credential `409`s | `error.details` is `{}` | Gains a `reason`: `credential_in_use`, `credential_revision_conflict`, `credential_vault_revision_conflict`; top-level `code` and `error.code` unchanged |
| `GET /ready` not ready (`503`) | Envelope `code: 0`, `message: "ok"` | `code: 50300`, `message: "not ready"`, plus `error` (`SERVICE_UNAVAILABLE`); `data` unchanged |
| `GET /health` can't read job counts | `queue_depth`, `running_jobs` are `0` | `null` (numbers as usual when normal) |
| `POST /api/v1/internal/model/jobs/{job_id}/capability` | Issued the model executor's capability token | Deleted (`404`); the frontend never called it |

### What the frontend has to do

Functionally nothing: `git grep`ped, no frontend caller sends `include_values` (`createCredentialVault` isn't referenced,
`browser.ts` has not fetched plain text from the server since 2026-09-16), the `kind` sent by `PUT` is the same as before, and `/ready` is only checked by status code. Dead code that can be removed along the way:

| File | Now | Change to |
|---|---|---|
| `frontend/packages/api/src/credentials.ts:16` | `secret?: string` in `CredentialMetadata` | Delete (the backend won't give it any more) |
| `frontend/packages/api/src/credentials.ts:81-82` | `listCredentials(apiPrefix, { includeValues = false } = {})`, appending `?include_values=true` when `includeValues` is true | `listCredentials(apiPrefix)`, no parameter appended (appending it gives 400) |
| `frontend/packages/api/dist/credentials.{js,d.ts}` | Build artifacts of the above | Rebuild |
| `frontend/web/tests/credentials/mineru.test.mjs:171`, `frontend/web/tests/home/credentials-dialog-component.test.mjs:315` | Comments mention `?include_values=true` | Can become "the backend has deleted this parameter" |

Two more points left for the frontend to decide:

- The settings page says "Keys are only stored in this browser", but Keys inlined when submitting a job are imported into the credential store by the backend and stay on the server as long as the job exists (when they are cleared: see
  [Credentials](../../api/14-Credentials/01-Credentials.md#建任务时内联的密钥)).
  Whether to add "Clear keys saved on the server" to the settings page (list with `GET /credentials`, delete with `DELETE /credentials/{credential_ref}`) is up to the frontend.
- Credential `409`s can now branch on `error.details.reason`; the code at `credentials.ts:75` that reads the top-level `code` still works.

## Single-machine mode tightens CORS, terminal handshake checks Origin, Host checked when listening on loopback (fix/single-mode-origin-checks)

2026-10-22. Audit section 3 item 6, the user decided to "tighten". Rules in [API main entry 1.1](../api/index.md#11-单机模式的来源和主机),
plan in [Single-machine origin and host validation](../../ops/planning/api-reorg/20261022-single-machine-origin-and-host-validation.md).

### What changed

| Place | Before | Now |
|---|---|---|
| Single-machine CORS | `CorsLayer::permissive()`: every origin gets `Access-Control-Allow-Origin: *` | Only returned to loopback pages (`localhost`, `127.0.0.0/8`, `[::1]`, any port), pages on the same host as the API differing only in port, and origins listed in `RUST_API_ALLOWED_ORIGINS`; what is returned is the origin itself (not `*`), with `Vary: origin`. Other origins get no CORS headers, but the request is processed as usual (no 403). `null` and `file://` are not allowed |
| Preflight | Everything allowed | Methods and request headers echoed from the preflight (`X-API-Key`, `Content-Type`, `Range` all pass) |
| Response headers readable cross-origin | All (`*`) | Unchanged, still all (`Content-Disposition`, `Content-Range`, `ETag`, `Accept-Ranges`, `Content-Length`……); no `Allow-Credentials` returned, the single-machine frontend never sends credentials anyway |
| Assistant terminal `ws(s)://…/api/v1/ai/terminal` | Only checks the key | If the handshake carries an `Origin` not in the list above, HTTP `403` (`error.code = "FORBIDDEN"`); without `Origin` (command line) only the key is checked as before |
| AI service `/v1/fx/terminal` (41100) | Only checks the key | Any `Origin` is refused (browsers never connect to it directly; the frontend goes through the one above) |
| `Host` | Not checked | When the backend listens on a loopback address (dev stack with the default key, desktop app), a `Host` that isn't `localhost`, an IP literal or a host name in `RUST_API_ALLOWED_HOSTS` gives `403 request host is not allowed` (including `/health`). When listening on a non-loopback address (Docker, dev stack with a changed key), it is only checked when the list is configured |

### Callers checked (no change needed)

- Dev stack: page `http://127.0.0.1:40001` / `http://localhost:40001` → API `:41000`, loopback origins; when accessed via LAN / public IP or domain on two ports,
  the page and API are on the same host differing only in port, both allowed. `serve_same_origin.py` forwards same-origin; the backend receives `Host: 127.0.0.1:41000`, and the page's `Origin`
  is forwarded as is. If it isn't in the list, CORS headers are simply not returned; to the browser it is same-origin, so unaffected. It doesn't forward WebSocket; the terminal still connects directly to `apiBase`.
- Desktop shell gateway: page `http://127.0.0.1:<gateway port>`; when forwarding `/api/*` it removes `Host`, which Node fills in as `127.0.0.1:<backend port>`; the terminal WebSocket
  connects directly to `apiBase` (`http://127.0.0.1:<backend port>`) with `Origin` `http://127.0.0.1:<gateway port>`, loopback, allowed. Readiness probes and reuse probes all hit
  `http://127.0.0.1:<port>/health`.
- Docker: the web container's NGINX proxies same-origin, forwarding `Host $http_host` as is; the backend listens on `0.0.0.0` and doesn't check `Host`; container health checks hit
  `http://127.0.0.1:41000/ready`, `http://127.0.0.1/health`.
- The AI service, `retainpdf-agent`, the CLI's default `apiBase`, and probes in `dev.sh` / `dev_stack.py` all use `127.0.0.1`; IP literals are allowed.

### Desktop shell falling back to `file://`: the frontend has done it in fix/desktop-gateway-origin

When the gateway can't start, the desktop shell falls back to `file://` pages. Measured (Electron 44.4.3): then `fetch` sends no `Origin` and no preflight, so it goes through "no `Origin`, only the key is checked",
unaffected; but the terminal WebSocket handshake carries `Origin: file://`, which the backend doesn't allow (neither `file://` nor `null` is allowed: a local HTML file opened by double-clicking in a browser also has this origin).
The frontend has fixed it in `fix/desktop-gateway-origin`: when gateway ports are exhausted it falls back to port 0; when falling back to `file://` it uses `session.webRequest.onBeforeSendHeaders`
to change the `Origin` of requests to the local `apiBase` to `http://127.0.0.1`.

### Other

- The comment on line 89 of `frontend/packages/api/src/internal/runtime.ts` says "the backend is currently `CorsLayer::permissive()`", which is no longer true; the frontend can fix it along the way,
  without affecting behaviour.

## Provider key validation: timeouts, redirects, unknown fields, local models testable in single-machine mode (fix/provider-probes)

2026-10-22. Plan in [Provider probes and usage](../../ops/planning/api-reorg/20261022-provider-probing-and-usage.md), endpoint description in
[Provider validation endpoints](../../api/08-Debugging%20and%20Diagnostics/05-Provider%20Validation.md).

### What changed

| Endpoint | Before | Now |
|---|---|---|
| `POST /providers/mineru/validate-token` | Invalid, expired token and timeouts all reported `provider_error` 「没能完成 MinerU 校验，请稍后重试」 ("Couldn't complete MinerU validation, please try again later") | Distinguished: `unauthorized`, `expired`, `network_error`; a provider 3xx gives `redirected` |
| `POST /providers/{mineru,paddle}/validate-token` | 120-second timeout (Paddle also retried 3 times); the frontend gave up after 30 seconds first | The four endpoints share 20 seconds (`RUST_API_PROVIDER_PROBE_TIMEOUT_SECS`), no retries |
| The four validation endpoints | Followed redirects (the Key would be carried to the redirect target) | Don't follow; `status: "redirected"`, `ok: false` |
| The four validation endpoints | Unknown fields in the request body ignored | 400, `message` names the field |
| The four validation endpoints (single-machine) | 400 when `base_url` is `127.0.0.1`, `localhost` or an intranet address | Checked normally (link-local `169.254.x` still 400); multi-user unchanged |
| The four validation endpoints | `provider_message` not truncated | At most 500 characters, ending with `…` when longer |
| `GET /usage` and the other two usage endpoints | One row with a weird timestamp in the ledger could make the endpoint 500 | That row is still counted in the totals, just not in `by_month` |

### What the frontend has to do

No code change; fields and addresses unchanged; checked that all fields the frontend sends are accepted (`mineru_token`; `paddle_token`, `base_url`; `api_key`, `base_url`, `model`,
`api_protocol`; balance `api_key`, `base_url`).

- `status` has a new value `redirected`; the UI just shows `summary`;
- The comment at `frontend/packages/api/src/providers.ts:4-6` can be updated along the way: the backend's timeout variable is now called `RUST_API_PROVIDER_PROBE_TIMEOUT_SECS`
  (shared by the four endpoints, default 20 seconds; the old name `RUST_API_DEEPSEEK_PROBE_TIMEOUT_SECS` is still accepted);
- Once there is a contract (`provider-probe.v1`), replace the four functions' `Promise<any>` with contract types; no contract was added this time.

## Backup restore and sync detached from the request, 409 with reason, `last_restore` (fix/backup-sync-detached)

2026-10-22. Plan in [Backup restore and sync detached from the request](../../ops/planning/api-reorg/20261022-backup-restore-and-sync-outside-the-request.md).

### What changed

1. `GET /api/v1/backups` (and `status` in the restore and delete responses) gains `last_restore`: the result of the most recent restore (success or failure), `null` if there was never a restore
   or after a service restart. Fields: `backup_id`, `ok`, `safety_backup` (may be `null`), `reason`, `error`, `started_at`, `finished_at`.
   When the restore request is cut off midway (the settings page was closed) the restore still completes, and after refreshing this tells you the result.
2. The restore `409` carries `error.details.reason`: `restore_blocked` (jobs running), `backup_damaged`, `backup_newer`.
   **Damaged backups and backups from a newer version change from `400` to `409`.** The `409` when `POST /sync/run` doesn't run carries `sync_disabled` / `sync_not_configured`,
   and the latter's `message` becomes 「同步已开启，但还没有填写同步位置」 ("Sync is on, but no sync location has been filled in yet").
3. Unknown fields in the request bodies of `PUT /api/v1/sync` and `POST /api/v1/sync/test` give `400` (previously silently ignored); when `PUT /sync` validation fails nothing is changed.
4. `POST /sync/test` reaches a verdict faster: 10 seconds per request, no retries, 60 seconds overall; the timeout `error` is 「测试连接超时：60 秒内没有结果」 ("Connection test timed out: no result within 60 seconds").
5. After the request for an immediate backup is cut off, `running` goes back to `false` (previously it stayed stuck at `true` and the "Back up now" button was disabled).

### What the frontend has to do

No code change. Checked:

- `readEnvelope` in `frontend/packages/api/src/backups.ts:38-50` and `sync.ts:76-88` only reads `message`, not the status code; after 400 becomes 409 the hint text is unchanged
  (「这份备份已损坏，不能恢复：…」 ("This backup is damaged and can't be restored: …"), 「这份备份来自更新版本的程序…」 ("This backup comes from a newer version of the program…")). `frontend/web/tests/backup/backup-panel.test.mjs:62` already mocks it as 409.
- The `PUT /sync` sent by `SyncSettingsPanel.tsx` (`save({ folder, transport })`, `save({ device_name })`, `save({ enabled })`, `davPayload()`)
  and `POST /sync/test` (`davPayload()`) only carry known fields; the CLI `backend/cli/src/cmd/sync.rs` also only sends known fields.

Optional:

| File | Now | Can become |
|---|---|---|
| `BackupStatus` in `frontend/packages/api/src/backups.ts` | No `last_restore` | Add `last_restore: { backup_id: string; ok: boolean; safety_backup: string \| null; reason: string \| null; error: string \| null; started_at: string; finished_at: string } \| null` |
| `frontend/web/src/features/backup/ui/BackupPanel.tsx` | When the restore request fails (network cut) it only shows the error | After refreshing the status look at `last_restore`: if `ok`, say it was restored and give `safety_backup`; on failure show `error` |

## Glossaries: reruns use the current table, PUT keeps fields not given, import deleted (fix/glossaries-rerun-and-put)

2026-10-22. Plan in [Glossary reruns and full replacement](../../ops/planning/api-reorg/20261022-rerun-glossary-and-replace-entire-file.md), endpoint in
[Glossaries](../../api/04-Translation/03-Glossaries.md).

### What changed (works as before without frontend changes)

1. When a rerun or stage retry produces a new job, the glossary is re-resolved from the **current** table, plus the entries inlined at the time; if the table the source job used has been deleted, `409`,
   `error.details.reason = "glossary_missing"` (previously `404`); if disabled, `409 glossary_disabled`.
2. `description`, `source_lang`, `target_lang`, `enabled` not present in a `PUT /glossaries/:id` request keep their original values (previously they were cleared and
   `enabled` reset to `true`). `name` and `entries` are still required, `422` if missing. Optional `expected_updated_at`: if the table was changed elsewhere, `409 glossary_changed`.
   `PUT` on a deleted table is `404`; it won't be recreated.
3. When creating a job, `translation.glossary_id` pointing to a missing or disabled table gives `400` (previously missing gave `404`, disabled was used anyway). The frontend dropdown already filters out deleted tables;
   disabled tables are still listed in the dropdown and choosing one gives 400, so item 2 below must change.
4. The de-duplication key becomes (source term, context); source terms with `case_insensitive` are compared in lower case, the rest case-sensitively: same words with different contexts and exact terms differing in case,
   which used to be swallowed, are kept from now on. The `parse-csv` response gains `duplicate_count`.
5. CSV: errors carry the row number (`row 3: …`); tab-separated text (copied from Excel) can be parsed directly; exports carry a BOM and `Content-Disposition`,
   and cells starting with `= + - @` get a `'` prepended (removed when pasted back into the parse box).
6. Unknown `level`/`match_mode` in JSON entries and regexes that don't compile give `400`; `context` at most 500 characters. The frontend only sends valid values, unaffected.
7. Unknown query parameters on `GET /glossaries` give `400`, and an empty `?q=` no longer returns an empty list. The frontend sends no parameters, unaffected.
8. Deleted `POST /api/v1/glossaries/import` (unused by the frontend, `git grep`ped).

### What the frontend has to do

| File | Now | Change to |
|---|---|---|
| `frontend/web/src/features/glossaries/domain/glossaries-store.ts:44-50` | `GlossaryEntryRow` has no `context` | Add `context: string` |
| Same `:135-143` (`normalizeEntryForRow`) | Drops `context` when reading details | `context: entry.context \|\| ""` |
| Same `:171` (`readEditorPayload`) | `context: ""` hard-coded | `context: \`${row.context \|\| ""}\`.trim()` (the editor can hide this column for now, but must pass it back unchanged, otherwise one save clears `context`) |
| `frontend/web/src/features/ingest/domain/workflow/glossary-options.ts:47` | `fetchGlossaries(apiPrefix)` lists all | The dropdown lists only enabled ones: `GET /glossaries?enabled=true` (add an optional query parameter to `fetchGlossaries` in `frontend/packages/api/src/glossaries.ts:6`) |
| `frontend/web/src/features/glossaries/ui/GlossaryImportPanel.tsx:21` | Placeholder `原词,译文,类型,匹配模式,备注` ("source term,translation,type,match mode,note") (without a header row the backend reads `原词,译文,备注` ("source term,translation,note"), so column 3 is taken as the note) | Change to `原词,译文,备注` ("source term,translation,note"), or hint 「第一行写表头：原词,译文,类型,匹配模式,备注」 ("Put the header in the first row: source term,translation,type,match mode,note") |
| `frontend/web/src/features/glossaries/domain/controller.ts:192` (optional) | `PUT` without a version | Send the `updated_at` from details as `expected_updated_at`; on `409` with `reason === "glossary_changed"` say 「术语表已被别处修改，请刷新后再改」 ("The glossary was changed elsewhere; refresh before editing") |
| Hints for failed reruns and retries (optional) | Only show `message` | When `reason === "glossary_missing"` say 「术语表已删除，请改选后重新翻译」 ("The glossary has been deleted; choose another and translate again") |
| `parse-csv` preview (optional) | — | When `duplicate_count > 0` say 「有 N 行重复，已按最后一行」 ("N duplicate rows; the last one was used") |

## Contract endpoints gain `client_name`, `transport`: phase 0 can start (contracts/client-names-phase0)

2026-10-22. The plan is the frontend's [Generating frontend request functions from contracts](../../ops/planning/api-client-codegen/20261022-Generate%20Frontend%20Request%20Functions%20from%20Contracts.md);
what the backend did and how the consistency check compares is in [Contract endpoints gain function names and transport](../../ops/planning/api-reorg/20261022-add-function-name-and-transport-method-to-contract-endpoints.md);
field descriptions are under "Endpoint table" in [`contracts/README.md`](../../../contracts/README.md).

### What changed (endpoint behaviour unchanged)

1. All 17 endpoints of `contracts/library-documents.v1.schema.json` now have `client_name` (following the list the frontend gave; methods and addresses checked one by one) and
   `transport: "json"`.
2. In `agent-calculation.v1`, the computed-artifact download's `response_body: "binary"` becomes `transport: "binary"` (`git grep`ped; nobody in the frontend reads
   `response_body`). `GET /jobs/:job_id/progress/stream` in `reader-data.v1` is marked `transport: "sse"`. The other endpoints have no `transport`,
   which counts as `json`, and no `client_name` yet.
3. `npm --prefix contracts run lint:schemas` now checks the endpoint tables: keys are whitelisted, `transport` can only be `json`/`sse`/`binary`/`websocket`/`raw_json`,
   `client_name` is lowerCamelCase and **unique across all contracts**.
4. rust_api test `route_manifest::contract_endpoints_are_registered`: every method plus address in the contract endpoint tables must be in the endpoint registry (excluding
   jobs-control; `runtime-config` compares `proxy_path`; `{x}`/`:x` normalized; `?` query strings removed). All addresses in the contracts are now live.
5. The TS types generated by `@retainpdf/contracts` are unchanged (the generator only reads the definitions `input`/`query`/`output` point to).

### The frontend can start phase 0

| What to do | Where |
|---|---|
| Write the generator: read `endpoints` of `contracts/library-documents.v1.schema.json`, and generate functions for those with `client_name` and `transport` `json` (or not written) | `frontend/packages/api/scripts/` → `frontend/packages/api/src/generated/` |
| Hand-write `request()` (build the address, `X-API-Key`, unwrap the envelope, `attachErrorDetails`) | `frontend/packages/api/src/` |
| Replace `documents.ts`, `collections.ts`, `search.ts` with the generated functions; those with Chinese error messages or fallbacks stay as thin wrappers | `frontend/packages/api/src/` |

Notes:

- Generated function names follow the contract. To rename, or to name endpoints of other contracts, tell the backend to change the contract (lint blocks duplicates).
- The query-parameter and request-body definitions are all `additionalProperties: false`; the backend returns 400 for unknown fields.
- For endpoints to be added to contracts in phase 1, give the backend a list (section 5 of the plan).

## Phase 1a: existing endpoints get `client_name` (contracts/client-names-phase1a)

2026-10-22. Decision and list in [Contract phase 1a adds function names](../../ops/planning/api-reorg/20261022-add-function-names-to-contract-phase-1a.md). Endpoint behaviour and generated TS types unchanged.

1. All 16 in the frontend's 1a list get `client_name` per the list, with `transport: "json"`: `listJobs`, `getJob` (job-status), `createJob` (create-job),
   `deleteJob` (library-books), `listJobDatasets`, `getJobDataset` (job-data), `listJobEvents` (job-events.v2), `listJobFiles`,
   `getLiveLayout`, `getLivePage`, `getReaderMarkdown`, `getReaderMetadata`, `getReaderRegions` (reader-data), `getUsageSummary`,
   `getDocumentUsage`, `getJobUsage` (token-usage).
2. The `GET /api/v1/jobs` entry in `library-books.v1` stays and gets no name (if it were deleted, `JobListView` and `ListJobsQuery` would no longer be exported from
   `@retainpdf/contracts/library-books`). The generator takes endpoints by `client_name`, so it won't generate twice.
3. `progress/pages/:page` starts from 0, consistent with the returned `page_idx`.
4. The `query` of `getJobDataset` used to be a descriptive text, which made the generator error; now it is `JobDatasetQuery` (`@retainpdf/contracts/job-data`):
   `fields`, `group_by`, `sort`, `offset`, `limit` named, the remaining keys are equality filters (index signature `string | number | boolean | undefined`),
   so `{ group_by: "reader_item_id", limit: 1000 }` can be passed directly.

| What to do | Where |
|---|---|
| Replace the hand-written job, reader and usage requests with the generated functions | The jobs-, reader- and usage-related files in `frontend/packages/api/src/` |
| (Optional) Import `JobListView`, `ListJobsQuery` from `@retainpdf/contracts/job-status` instead; afterwards the backend can delete the duplicate `GET /jobs` entry in `library-books.v1` | Places under `frontend/` that import `@retainpdf/contracts/library-books` |

## Phase 1b: job actions and reports (contracts/phase1b-job-actions-reports)

2026-10-22. Decision in [Contract phase 1b: job actions and reports](../../ops/planning/api-reorg/20261022-contract-phase-1b-task-actions-and-reports.md). Endpoint behaviour unchanged; only contracts were added.
The translation items and a book's translate / OCR / job list from the same phase are on another branch.

1. Two new contracts, imported from new subpaths:

   | Import | Endpoints (`client_name`) | Main types |
   |---|---|---|
   | `@retainpdf/contracts/job-actions` | `listJobActions` (`GET actions`), `cancelJob` (`POST actions/cancel`), `resolveOcrAmbiguity`, `getResumePlan` (`GET actions/resume`), `resumeJob` (`POST actions/resume`), `retryJobStage` | `StageActionsView`, `StageRetryActionView`, `LastRefineView`, `JobResumePlanView`, `JobSubmissionView`, `RetryStageRequest`, `RetryStageSubmissionView`, `ResumeJobInput`, `OcrAmbiguityResolutionRequest`, `OcrAmbiguityResolutionView`, `ActionBlockReason` |
   | `@retainpdf/contracts/job-reports` | `getFailureReport` (`GET reports/failure`), `getQualityReport` (`GET reports/quality`), `listQualityItems` (`GET reports/quality/items`), `getTranslationReport` (`GET reports/translation`) | `JobDiagnosticsView`, `OcrAmbiguityView`, `QualitySummaryView`, `QualityItemsQuery`, `QualityItemsView`, `QualityItem`, `TranslationDiagnosticsView` |

   The raw schemas are `@retainpdf/contracts/job-actions.v1.schema.json`, `job-reports.v1.schema.json`.

2. Error codes (full text in each endpoint's `note`):
   - Refused actions are always 409, with `error.details.reason` a value of `ActionBlockReason`; branch on it, don't parse text:
     cancel `job_not_active`; resume `job_active`, `artifacts_missing`, `model_executor_unsupported`, `ambiguous_ocr_dispatch`,
     `request_journal_corrupt`, `ambiguous_translation_request`, `stale_resolution`; retry additionally `translations_not_owned`;
     OCR ambiguity handling `job_active`, `no_ocr_dispatch`, `stale_resolution`, `ocr_dispatch_unsupported`.
   - Malformed requests 400 (unknown fields, a wrong combination of stage / `create_new_job` / `refine` for `retry-stage`, wrong `kind` or `limit` for `quality/items`).
   - `reports/translation` report not generated yet: 404, `error.details.reason=not_ready`. The other report endpoints still return 200 when a report is missing, with that section null / an empty list.
   - In multi-user mode, when resume, retry or OCR ambiguity handling creates a new job without enough page quota: 402, `error.code=PAGE_QUOTA_EXCEEDED`.

3. What doesn't match the hand-written types and needs attention when switching to the generated ones (`frontend/packages/api/src/`):

   | File | Currently hand-written | In the contract |
   |---|---|---|
   | `jobs-actions.ts` | `reason`, `disabled_reason`, `will_reuse`, `will_rerun`, `danger` of `JobStageRetryActionView` optional, fields in `action` optional | All required; `action` is `null` when retry isn't possible; extra `disabled_code` (`ActionBlockReason \| null`); `action.body` is `RetryStageRequest` |
   | `jobs-actions.ts` | `mode`, `escalated_count`, `escalated` of `LastRefineView` optional | All required (empty string / 0 / empty array when old reports don't have them) |
   | `jobs-actions.ts` | `JobDiagnosticsView` only declares `failure_code`, `ocr_ambiguity`, the rest `[key: string]: unknown` | All fields; `render_diagnostics`, `translation_request_recovery` are absent as keys when missing |
   | `jobs-actions.ts` | `fetchResumePlan`, `resumeJob`, `cancelJob`, `retryJobStage` return `any` | `JobResumePlanView`, `JobSubmissionView`, `JobSubmissionView`, `RetryStageSubmissionView` |
   | `jobs-actions.ts` | The body of `resumeJob` is `Record<string, unknown>` | `ResumeJobInput`: only the four key fields of `overrides.translation`; anything else 400 |
   | `quality.ts` | `QualitySummaryView.layout.min_scale`, `min_final_font_size` are `number`; `refine.qa_before`, `qa_after` not nullable | `number \| null`; `QaSnapshot \| null` |
   | `quality.ts` | `QualityItem.page` is `number`, `translation_item_id`, `reason` optional | `page` is `number \| null`; `translation_item_id`, `reason` required; per-kind ones like `scale` may be `null`; extra `attempts` |
   | `quality.ts` | `QualityItemsView` has no `has_more` | Has `has_more` |
   | `translation-debug.ts` | `fetchTranslationDiagnostics` returns `any` | `TranslationDiagnosticsView` (`summary` is the pipeline's diagnostics file, `{[k]: JsonValue}`, not expanded in the contract) |

4. The parameters callers currently send are all in the contracts: `cancelJob` sends `{}` (the backend doesn't read the body); `resumeJob` sends `{}` by default; `retryJobStage` only sends
   `stage`, `mode`, `create_new_job`, `overrides`, `ambiguous_request_policy`, `refine`; `resolveOcrAmbiguity` sends
   `resolution`, `resolution_revision` and the receipt fields; `fetchQualityItems` sends `kind`, `offset`, `limit`, optional `page`, `severity`.

## Phase 1b: translation items and a book's jobs into contracts (contracts/phase1b-translations-documents)

2026-10-22. Decision in [Contract phase 1b: translation items and a book's jobs](../../ops/planning/api-reorg/20261022-contract-phase-1b-translation-entries-and-book-tasks.md). Endpoint behaviour unchanged; only contracts and types were added.

| Function name | Method, address | Types imported from | Returns | Request |
|---|---|---|---|---|
| `listTranslationItems` | `GET /api/v1/jobs/:job_id/translations` | `@retainpdf/contracts/translation-revisions` | `TranslationDebugListView` | Query `ListTranslationItemsQuery` |
| `getTranslationItem` | `GET /api/v1/jobs/:job_id/translations/:item_id` | Same | `TranslationDebugItemView` | — |
| `replayTranslationItem` | `POST /api/v1/jobs/:job_id/translations/:item_id/replay` | Same | `TranslationReplayView` | No request body |
| `listDocumentJobs` | `GET /api/v1/documents/:document_id/jobs` | `@retainpdf/contracts/library-documents` | `DocumentJobListView` | Query `ListDocumentJobsQuery` (only accepts `limit`, `offset`) |
| `translateDocument` | `POST /api/v1/documents/:document_id/translate` | Same | `JobSubmissionView` | `CreateJobInput` |
| `ocrDocument` | `POST /api/v1/documents/:document_id/ocr` | Same | `JobSubmissionView` | `CreateJobInput` |

Points to note:

1. **402 page quota** (multi-user mode only): `{"code": "PAGE_QUOTA_EXCEEDED", "message": "页数额度不够：…", "error": {"code": "PAGE_QUOTA_EXCEEDED", "http_status": 402, "details": {"required_pages": 3, "balance": 2}}}` (`message` means "Not enough page quota: …").
   The top-level `code` is a string, not a number; recognize it by `error.code` (which is how the current `pageQuotaErrorFromPayload` does it); the type of `details` is
   `PageQuotaExceededErrorDetails`. No job is left behind when refused.
2. Errors when translation reuses OCR (404 `OCR_JOB_NOT_FOUND`; 409 `OCR_JOB_NOT_SUCCEEDED`, `OCR_ARTIFACT_NOT_REUSABLE`, `OCR_ARTIFACT_MISSING`,
   `OCR_PAGE_COVERAGE_MISMATCH`) also have a top-level string `code`, with sibling `reason` and `can_fallback_to_ocr`, which are also in `error.details` (`documentRequestError` already reads both places).
3. `CreateJobInput` is the same as the one in `@retainpdf/contracts/create-job` (copied verbatim, locked by a test); the two types are interchangeable.
4. `JobSubmissionView` has no `document_id` (the fallback `result.document_id || documentId` in `use-book-detail-*.ts` must stay);
   `sibling_job_ids` only appears when translation is split into several jobs. A book's job list entries are `JobListItemView` (same shape as `GET /jobs`), **without** `ocr_reused`,
   so the optional field `DocumentJobSummary.ocr_reused` can never be read in the list; only the submission result has it.
5. The translation item list is a 200 empty list while the job hasn't produced a translation manifest yet; 404 only means the job doesn't exist (the fallback in `fetchTranslationItems` treating 404 as an empty list can go;
   whether to remove it is up to the frontend). A 404 for a single item or replay carrying `error.details.reason = "not_ready"` means the manifest isn't out yet. `item` and `payload` are the raw entry and
   development script output, typed as open objects. Replay runs the model once synchronously, up to 300 seconds; on failure (script error, timeout) 500; when the model call itself fails it is still 200,
   with the reason in `payload.replay_error`. Replaying on the virtual job of merged reading (`merged-…`) gives 409 `TRANSLATION_REVISION_CONFLICT`, `reason: read_only_job`.
6. Regenerate once the generator is merged: `src/generated/` gains `translation-revisions.ts` (3 functions), and `library-documents.ts` gains 3 functions.

| What to do | Where |
|---|---|
| Switch to the generated functions; Chinese error messages and the 404 fallback stay as thin wrappers | `frontend/packages/api/src/translation-debug.ts`, `documents.ts` (`fetchDocumentJobs`, `translateDocument`, `ocrDocument`) |
| Replace the hand-written `DocumentJobSubmissionView`, `DocumentJobsView`, `DocumentJobSummary` with contract types | `frontend/packages/api/src/documents.ts` |

## Job list contract gains `include_live_stage` (contracts/list-jobs-include-live-stage)

2026-10-23. Decision in [Job list contract gains include_live_stage](../../ops/planning/api-reorg/20261023-add-include_live_stage-to-task-list-contract.md). Endpoint behaviour unchanged.

- `ListJobsQuery` in `job-status.v1` and `library-books.v1` gains `include_live_stage?: boolean`: `false` only reads the job summaries in the database without importing event history;
  omitted or `true` gives the full live stage.
- What the frontend has to do: regenerate `frontend/packages/api/src/generated`; the loosely typed variables used in recent jobs and the job center to get around excess property checks when calling `listJobs` can go,
  and `{ ..., include_live_stage: false }` can be passed directly.

## Removing the job list registered twice in `library-books.v1` (contracts/library-books-drop-duplicate-list-jobs)

2026-10-23. Decision in [Removing the duplicate job list from library-books](../../ops/planning/api-reorg/20261023-remove-duplicate-task-list-from-library-books.md). Endpoint behaviour unchanged.

- `library-books.v1` only has `DELETE /api/v1/jobs/:job_id` (`deleteJob`) left. `@retainpdf/contracts/library-books` only exports `LibraryDeleteQuery`,
  `LibraryDeleteResultView`; `JobListView`, `JobListItemView`, `JobFailureBriefView`, `JobProgressView`, `ListJobsQuery` etc. come from
  `@retainpdf/contracts/job-status`. `src/generated` doesn't need regenerating (that entry never had a `client_name`).
- What the frontend has to do: two tests still read the job list definitions from `contracts/library-books.v1.schema.json`; switch them to `contracts/job-status.v1.schema.json`:
  - `CONTRACT_PATH` in `frontend/web/tests/contracts/library-books-contract.test.mjs` (reads `JobProgressView`, `JobStatusKind`, `WorkflowKind`,
    `JobListItemView`, `JobStageSnapshotView`);
  - `SCHEMA` in `frontend/web/tests/contracts/job-failure-brief-contract.test.mjs` (reads `JobFailureBriefView`).
- Once changed, tell the backend, which will then delete these 14 job list definitions from `library-books.v1`.
- After the frontend's `test/contracts-read-job-status-schema` (8fa12fba) was done, the same branch deleted these 14 definitions: `definitions` of `library-books.v1.schema.json`
  only has `LibraryDeleteQuery` and `LibraryDeleteResultView` left, `contracts/tests/job-definitions-parity.test.mjs` was deleted,
  and the `package-boundary` assertion no longer copies them back. The generated TS didn't change; nothing for the frontend to do.

## Refusing new uploads and jobs when the disk is nearly full (fix/disk-space-guard)

2026-10-24. Decision in [Minimum free disk space](../../ops/planning/backend-review/20261024-Minimum%20Free%20Disk%20Space.md). Additive only.

- When free space on the disk holding the data directory is below the minimum (`RUST_API_MIN_FREE_DISK_MB`, default 1024 MiB), `POST /uploads`, all job-creation entry points
  (`POST /jobs`, a book's translate and OCR, retry, resume) and in-place reruns return `503`, `error.details.reason = "insufficient_storage"`,
  with an English `message` "not enough free disk space to …: N MiB left …, need at least M MiB". Nothing is written when refused.
- The `data` of `GET /health` gains `disk`: `{ free_bytes: number | null, min_free_bytes: number, low: boolean }`.
  `/ready` doesn't become 503 because of the disk.
- What the frontend can do (optional): on `reason === "insufficient_storage"` say 「磁盘空间不够，删掉一些任务再试」 ("Not enough disk space; delete some jobs and try again"), don't parse `message`;
  if needed, show a warning on the settings page or home page based on `disk.low` from `/health`. Currently such 503s go through the generic error display.

## Queued jobs start in order, 429 when the queue is full (fix/job-queue-fifo)

2026-10-24. Decision in [Queue first-come-first-served and queue limit](../../ops/planning/backend-review/20261024-FIFO%20Queueing%20and%20Queue%20Limits.md). Additive only.

- Queued jobs now start in the order they were submitted (previously, when a slot freed up, whichever polled first ran). Endpoints unchanged.
- When there are already `RUST_API_MAX_QUEUED_JOBS` (default 1000) queued (not yet started) jobs, all job-creation entry points (`POST /jobs`, a book's translate and OCR,
  retry, resume) and in-place reruns return `429`, `error.code = "TOO_MANY_REQUESTS"`, `error.details.reason = "queue_full"`,
  with an English `message` "N jobs are already waiting to run (limit M); try again after some of them start". Nothing is written when refused.
- What the frontend can do (optional): on `reason === "queue_full"` say 「排队的任务太多了，等前面的开跑再交」 ("Too many queued jobs; wait for earlier ones to start before submitting"), don't parse `message`;
  during batch submission it can stop the rest when this happens. Currently such 429s go through the generic error display. Normal use (dozens or hundreds of books) won't hit it.

## Uploads and job creation during a backup restore return 409 `restore_in_progress` (fix/restore-in-progress-gate)

2026-10-28. Decision in [No job creation or uploads while restoring a backup](../../ops/planning/backend-review/20261028-Block%20Task%20Creation%20and%20Uploads%20During%20Backup%20Restoration.md). Additive only.

- During the few seconds of restoring a database backup, `POST /uploads`, all job-creation entry points (`POST /jobs`, a book's translate and OCR, retry, resume) and in-place reruns return `409`,
  `error.code = "CONFLICT"`, `error.details.reason = "restore_in_progress"`, with an English `message`
  "a database backup is being restored; try again in a moment". Nothing is written when refused.
- What the frontend can do (optional): on `reason === "restore_in_progress"` say 「正在恢复备份，稍等再试」 ("Restoring a backup; try again shortly"), don't parse `message`; batch uploads hitting it can
  wait until `running` of `GET /backups` goes back to `false` and then continue. Currently such 409s go through the generic error display. Restoring already requires no queued or running jobs, so normal use rarely hits it.

## Glossary contract glossaries.v1 (contracts/glossaries-v1)

2026-10-29. Settings batch 2, group 1 (in the order the frontend set). Decision in [Settings batch 2: glossary contract](../../ops/planning/api-client-codegen/20261029-Settings%20Phase%202%20Batch%201%20-%20Glossary%20Contract.md). Endpoint behaviour unchanged; only a contract was added.

- New contract `contracts/glossaries.v1.schema.json`, npm subpath `@retainpdf/contracts/glossaries`. All 7 endpoints have `client_name`:
  `listGlossaries` (`GET /glossaries`, query `ListGlossariesQuery`), `createGlossary`, `getGlossary`, `updateGlossary`, `deleteGlossary`
  (all return `GlossaryDetailView`), `exportGlossaryCsv` (`transport: binary`, the CSV file directly), `parseGlossaryCsv` (returns `GlossaryCsvParseView`).
- Same 7 addresses and methods as hand-written in `frontend/packages/api/src/glossaries.ts`; the hand-written ones all return `any`, and after switching to the generated ones they are typed. The names aren't all the same:
  hand-written `fetchGlossaries`, `fetchGlossary` are called `listGlossaries`, `getGlossary` in the contract; the other 5 have the same names. `deleteGlossary` returns the deleted table
  (`GlossaryDetailView`), and the `parseGlossaryCsv` response has `duplicate_count` (rows dropped by de-duplication).
- What the frontend can do: regenerate `src/generated` and replace the 7 hand-written requests in `glossaries.ts` (folding in the few places in `glossaries-store.ts` that build addresses).

## Full-text search hits gain the whole-book page number document_page

2026-11-03. Found while checking a Studio session: for books translated in segments, `page_idx` in hits of `GET /api/v1/search` is the local page number of the job that built the index,
while the merged job from `GET /documents/{id}/reading` numbers pages across the whole book, so "found on page N → read page N by book" lands on a different page.

- New field `document_page` (from 1, the page number in the whole book; `null` when the job record can't be read); old fields unchanged. `BlockSearchHit` in contract `library-documents.v1`
  gains this key (required, may be `null`), and the generated DTO is updated.
- What the frontend can do (optional): when jumping from search results to the job read by book, use `document_page - 1`; when opening the hit's `job_id` job directly, use `page_idx` as before.

## Studio jumps by book: navigate in studio-bridge.v1 gains document_id

2026-11-03. Plan in [Jumping by book](../../ops/planning/studio-workbench/20261103-Navigate-by-Book.md). Contract additive only.

- `NavigateMessage` gains an optional `document_id`; `Feature` gains `navigate-document`. `job_id` is still required (used when lookup by book fails).
- What the frontend has to do (reader page, `frontend/web/src/platform/studio-bridge/`):
  1. Add `navigate-document` to the features of `ready` (add it only after doing the next item; only when Studio sees it will it send `document_id`).
  2. On a navigate with `document_id`: call `GET /api/v1/documents/:document_id/reading`, and if a `job_id` comes back, open it;
     if `job_id` is `null` or the request fails, open the `job_id` in the message as before. `page_idx` and `block_id` are used as before: jobs opened by book are all paged across the whole book,
     no conversion needed.
- Without `navigate-document` nothing changes: Studio keeps sending only `job_id`.

## RetainPDF's own AI removed (2026-11-03)

2026-11-03. Decision in [RetainPDF doesn't need its own AI](../../ops/planning/frontend-migration/20261103-RetainPDF%20Shouldn't%20Have%20Its%20Own%20AI.md): the product keeps only
Studio's (`frontend/studio`) own AI, and the backend has deleted RetainPDF's own AI service and all its endpoints. The web side stopped calling these endpoints on 2026-11-03.
This time endpoints are deleted, not additive-only; all addresses listed below are now `404`.

- **Deleted endpoints**:
  - `/api/v1/ai/*`: `POST /ai/ask`, `GET|PUT /ai/runtime-config`, `/ai/conversations…` (list, create, read, update, delete, `fork`,
    `messages`, `operations`, `calculations`), `/ai/operations/:operation_id…` (read, `run`, `retry`, `cancel`, `commit`,
    `candidate.pdf`), `/ai/calculations/:calculation_id…` (read, `artifacts/:artifact_id`), the assistant terminal WebSocket `GET /ai/terminal`;
  - `/api/v1/internal/agent/*` (capability tokens, document operations, calculations, runtime sessions);
  - The board `GET /api/v1/jobs/:job_id/ai/board`, `GET /api/v1/jobs/:job_id/ai/board/:name` (job endpoints go from 9 categories to 8; no more `ai`);
  - The collection's Agent workspace `POST /api/v1/collections/:id/agent-workspace` (deleting a collection still clears `<data_root>/collections/<id>/`);
  - A book's Agent versions `GET /api/v1/documents/:id/agent-versions`.
- **Deleted contracts** (both copies in `contracts/` and `backend/contracts/`, with the `@retainpdf/contracts` subpaths removed too): `ai-ask.v1`,
  `ai-conversations.v1`, `agent-calculation.v1`, `public-document-operation.v1`, `runtime-config.v1`.
  Comments in `frontend/web/tests/contracts/library-books-contract.test.mjs` and `job-status-contract.test.mjs` still mention `ai-ask`, `ai-conversations`, but only in comments.
- **Old health-check fields kept**: the `ai_service` key of `GET /health` is still there with the fixed value `"disabled"`; `components.ai_service` of `GET /ready` is
  fixed at `{ "required": false, "status": "not_required" }`, and `reasons` will no longer contain `ai_service_not_healthy`. The frontend reading these two keys needs no change.
- **Not deleted**: the large models used for translation, credentials, the model executor (`/api/v1/internal/model/jobs/...`), the translation agent, the `retainpdf-agent` executable,
  `retainpdf-pipeline diagnose-failure`; the database tables for conversations, document operations and calculation records also stay (no endpoints read or write them any more). Deleting credentials no longer checks
  references in `secrets/ai-runtime.json`.
- **The desktop shell has to follow** (belongs to the frontend session; the backend didn't touch `frontend/`):
  1. `frontend/desktop/src/main/plugins/backend.js`: remove `startRetainpdfAiService` and the two places that call it (when reusing an external backend, when `RUST_API_AI_SUPERVISE`
     is not `1`), `AI_SERVICE_PORT = 41100`, `aiServicePort` / `aiServiceRoot`, and the shutdown ordering that stops the AI first; replace
     「Rust API 与 AI 服务正在启动」 ("Rust API and AI service are starting") in the startup progress. rust_api no longer recognizes `RUST_API_AI_SUPERVISE` and won't start the AI service.
  2. `frontend/desktop/src/main/backend-env.js`: remove `RUST_API_AI_*` (`RUST_API_AI_SERVICE_BASE`, `RUST_API_AI_HOST`, `RUST_API_AI_PORT`,
     `RUST_API_AI_SUPERVISE`) and `RETAIN_AI_*` (`RETAIN_AI_HOST`, `RETAIN_AI_PORT`, `RETAIN_AI_API_KEYS`, `RETAIN_AI_RUST_API_KEY`,
     `RETAIN_AI_RUST_API_BASE`, `RETAIN_AI_DATA_ROOT`, `RETAIN_AI_FX_AGENT_CLI_COMMAND`, and those written from the `assistant` section of settings:
     `RETAIN_AI_LLM_MODEL`, `RETAIN_AI_LLM_BASE_URL`, `RETAIN_AI_LLM_API_KEY`, `RETAIN_AI_MAX_TOOL_ROUNDS`); update `backend-env.test.mjs` accordingly.
     The backend no longer reads these variables; leaving them doesn't error, they are just unused.
  3. `frontend/desktop/scripts/prepare-app.mjs`: delete the part that copies `backend/ai` to `app/backend/ai_service` (`servicesAiRoot`,
     `aiServiceSrc`/`aiServiceDst`, the `retainpdf_ai/__main__.py` check). Now that `backend/ai` is gone, this part errors right away with
     `missing ai_service at …`, and desktop packaging fails.
  4. `frontend/desktop/scripts/report-package-size.mjs`: remove the `app/backend/ai_service` item.
  5. `frontend/desktop/requirements-ai-service.txt`: `.github/scripts/sync_backend_python_requirements.py` no longer generates it, and CI's desktop packaging
     (`build-desktop-packages.yml`) no longer `pip install -r`s it; the file can be deleted.

## Command-line retainpdf-agent removed (2026-11-03)

User decision: `retainpdf-agent` (the command line used by the agent in RetainPDF's own AI terminal to call local endpoints) is deleted too. The Agent capability token
authentication it relied on was already gone with the AI removal, and translation, the translation agent, the pipeline and Studio don't use it. The previous section lists it under "Not deleted"; this section takes precedence.

- The backend deleted `backend/api/src/bin/retainpdf-agent.rs`; the Docker image no longer includes it; CI's macOS desktop package check no longer requires `bin/retainpdf-agent`.
- What the frontend has to do (desktop shell): `resolveAgentBinary` and the bin-copying part in `frontend/desktop/scripts/prepare-app.mjs`, the manifest field
  `agentBinaryBundled`; remove it from `requiredBackendBinaries` in `scripts/run-local.mjs`; and the places in `src/main/backend-env.js` that mention it.
  `cargo build --workspace --bins` no longer produces it, and packaging errors when it can't be found, so this must be merged together with this branch.

## OCR provider capabilities and limits read from the endpoint (2026-11-12, plugin P1b)

Each provider in `GET /api/v1/providers/ocr` gains 4 fields (contract `ocr-providers.v1`, additive only), with data from the backend's provider list
`backend/config/ocr_providers.json`:

| New field | Corresponds to what the frontend hand-copied in `frontend/web/src/platform/config/providers.ts` |
|---|---|
| `limits.max_pages` (0 = unlimited, environment variable overrides already applied) | `maxPages` |
| `limits.max_file_bytes` (0 = unlimited) | `maxBytes` |
| `docs_url` | `docsUrl` |
| `streams_pages`: `always` / `never` / `chunked_upload` | (not in the frontend; use it to show "OCR and translation in parallel") |
| `shares_translation_key_host`: for GLM-OCR it is `open.bigmodel.cn` | (the frontend's logic for carrying the translation key itself in OCR-only jobs can refer to it) |

What the frontend has to do (scheduled by the frontend session): switch `maxPages`, `maxBytes`, `docsUrl` in `providers.ts` to read this endpoint, and delete the hand-copied values.
PaddleOCR returns `max_file_bytes = 104857600` (100MB) and `limits.chunked_upload_exempt = true`: whole-book translation jobs (translation right after OCR)
upload in chunks and ignore the file size (the backend stopped blocking this on 2026-11-12; previously creating a job over 100MB was refused); pure OCR jobs, a self-hosted service address filled in,
and `transport=official_cli` submit the whole file and still have the 100MB limit. The frontend's `maxBytes: 0` is right for whole-book translation; pure OCR jobs must be blocked at 100MB.

## Tail end of the endpoint rules: all 409s carry a reason, `GET /jobs` tightened, translation edits no longer return 422 (2026-11-25, fix/api-rule-tail)

See [Finishing the tail end of the rules](../../ops/planning/api-reorg/20261125-Finish%20Up%20the%20Remaining%20Rules.md). All changes are additive or no longer affect the frontend; **the frontend works as usual without changes**.

1. Editing a single translation `PATCH /jobs/{job_id}/translations/{item_id}` when the new translation fails the check: `422` → `400`, `error.code` still
   `TRANSLATION_REVISION_REJECTED`, `details` unchanged. `reviseTranslationItem` in `frontend/packages/api/src/translation-debug.ts`
   produces hints by `details.reason`, no change needed; if anywhere else (tests, comments) says 422, change it to 400 along the way.
2. Unknown parameters in the `GET /jobs` query string give `400` (previously ignored). All parameters sent by `listJobs` in `frontend/packages/api/src/jobs.ts` are known,
   and so are `limit`, `offset` of the desktop shell's `backend-http.js`; new parameters must be added to the backend first. `ListJobsQuery` of contract `job-status.v1` gained
   `additionalProperties: false`; the generated type only gains a piece of description.
3. New 409 `reason`s (previously `details` was `{}`): `legacy_job_unsupported` (jobs made by very early versions whose artifacts can't be read), `event_source_not_file`
   (fallback), `job_exists` (the id specified when creating a job already exists; the frontend doesn't specify ids, so it can't hit this), `tag_name_taken` (renaming a tag collides, carries `existing_tag_id`;
   the frontend hasn't wired up the tag endpoints yet). Optional: give `legacy_job_unsupported` a human sentence, e.g. 「这是很早的版本做的任务，读不了，请重新上传翻译」 ("This job was made by a very early version and can't be read; please upload and translate again").

The frontend has caught up (`feat/idempotent-submit`, 2026-11-25):
- Item 1: the mocked error in `frontend/web/tests/book-detail/edit-translation.test.mjs` changed to `status: 400`; the frontend has no code branching on 422.
- Item 3: `request()` in `@retainpdf/api`, on `legacy_job_unsupported`, replaces whatever text the caller gave with
  「这是很早的版本做的任务，读不了它的文件，请重新上传翻译。」 ("This job was made by a very early version and its files can't be read; please upload and translate again.") and attaches the `reason` (`explainLegacyJob` in `http.ts`); all generated request functions go through it.
  Artifacts downloaded directly by address (`<a href>`) don't go through it.

## The old resume name `actions/rerun` deleted (2026-11-25, chore/drop-rerun-alias)

`POST /jobs/{job_id}/actions/rerun` is deleted (404). The frontend has long only called `actions/resume` (`resumeJob`), unaffected; the submission endpoints accepting `Idempotency-Key`
are now 6 (minus rerun). The job view's `actions.rerun` field is still there, with exactly the same value as `actions.resume` (the address is also `actions/resume`).

What the frontend has to do (no hurry): remove the fallback `actions.rerun?.enabled ?? artifactActions.rerun?.enabled` in `frontend/packages/domain/src/job/actions.ts`
and only read `resume`; after removing it tell the backend, which will then delete the `actions.rerun` field. See [Deleting the old resume name rerun](../../ops/planning/api-reorg/20261125-remove-old-resume-name-rerun.md).

The frontend has caught up (`chore/drop-rerun-fallback`, 2026-11-25): `resolveJobActions` only looks at `actions.resume` (and `artifacts.actions.resume`)
and no longer reads `actions.rerun`; demo-mode job data also switched to `actions.resume`. The backend can delete the `actions.rerun` field now.

## Third batch of endpoint deletions (2026-11-25, chore/api-delete-batch3)

Deleted `POST /fonts/upload`, `GET /jobs/{job_id}/data` (dataset catalogue, `listJobDatasets`), `GET /jobs/{job_id}/reports/translation-qa`,
`reports/layout-fit`, `reports/refine`; the frontend called none of them. See [Third batch of endpoint deletions](../../ops/planning/api-reorg/20261125-Third%20Batch%20of%20API%20Removals.md).

What the frontend has to do:
1. Regenerate the request functions: `listJobDatasets` in `frontend/packages/api/src/generated/job-data.ts` disappears (`getJobDataset` stays); without regenerating,
   the check "src/generated matches the contract endpoint table" is red. Contract `job-data.v1` deleted `JobDataCatalogView`, `JobDataDatasetInfo`, `JobDataFieldInfo`.
2. Optional: `/api/v1/fonts/upload` in the blocklist of `frontend/desktop/src/main/lan-share.js` and its test can be deleted (blocking a non-existent address is harmless).

The frontend has caught up (`chore/api-client-regen-batch3`, 2026-11-25): both done. `generate:client` regenerated `job-data.ts`; the hand-written
`frontend/packages/api/src/job-data.ts`, `web/src/platform/api/domains/job-data.ts`, `mocks/job-data.ts` dropped the export of and references to `JobDataCatalogView`;
the `lan-share.js` blocklist and `lan-share.test.mjs` dropped `/api/v1/fonts/upload`.

## Translation edits can carry the old translation that was read (2026-11-25, feat/revision-expected-text)

The request body of `PATCH /jobs/{job_id}/translations/{item_id}` gains an optional `expected_translated_text`; a mismatch gives 409 `text_mismatch` (carrying
`current_translated_text`). This is for agents; the frontend edit box doesn't need to send it, **no frontend change needed**. To make `REVISION_REASON_MESSAGES` complete, you can add
`text_mismatch: "这段译文刚被别处改过，重新打开再改。"` ("This translation was just changed elsewhere; reopen it and edit again."). Contract `translation-revisions.v1` has been regenerated.

## Stopping workers on exit, draining in-flight requests (2026-11-26, fix/shutdown-inflight)

Backend state management step 0, Z1. When the packaged desktop app exits, jobsd now stops the workers it started (previously workers became orphans and kept spending money); after translation receives SIGTERM it
waits up to 2 seconds for in-flight requests to come back, writes their final state, then exits; requests that never even established a connection are recorded as `failed_not_sent`, not counted as unknown outcomes. The effect is that after exiting and reopening, or after losing the network,
fewer jobs end up as `translation_request_ambiguous` needing user confirmation. **No frontend change needed**: no new fields or states (the "awaiting confirmation" state is step 1's business),
the desktop shell's 10-second exit limit for the backend is unchanged (`frontend/desktop/src/main/graceful-stop.js`), and the backend finishes in about 7 seconds.

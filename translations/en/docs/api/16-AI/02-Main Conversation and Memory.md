> English translation of [docs/api/16-AI/02-主对话和记忆.md](../../../../../docs/api/16-AI/02-主对话和记忆.md). The Chinese original is authoritative.

# Reading page questions: main conversation, side conversations and memory

Since 2026-11-26 (database v40). **One main conversation per book** (since 2026-11-27, database v45; previously a single global main conversation, see "Main conversations per book" below);
side conversations branch off a message in the main conversation to dig deeper, and when they end their conclusion goes back into the main conversation;
each message records which book it belongs to and a **structured source** (job, translation version, page, block, selected text); **memory** has a user layer and a book layer. **The database is the source of truth**; the agent only answers:
when a new session opens, the backend assembles the context and hands it to the agent, so switching agents lets the conversation carry on. Contract `ask-conversations.v1` (`@retainpdf/contracts/ask-conversations`).
Design and phasing: [Main conversation, side conversations and memory](../../ops/planning/reader-ask/20261126-Main%20Dialogue,%20Sub-dialogue,%20and%20Memory.md).

- Everything is wrapped in `{code, message, data}`; unknown fields in the request body or query parameters give `400`.
- **Disabled in multi-user mode** (website accounts get `404`): global conversations and memories have no ownership column. Single-machine use works as usual.
- Not synced to other devices; included in backups along with the database.
- The v39 per-book Q&A records ([Reading page questions](01-Ask%20Questions%20on%20the%20Reading%20Page.md), "Q&A records") are **kept read-only** and not migrated; the new frontend no longer writes to them.

## Endpoints

| Method | Path | What it does | AI-only key |
|---|---|---|---|
| `POST` | `/ai/ask-conversations/main` | Get or create this book's open main conversation `{document_id?}` (without it, the global one; idempotent) | No |
| `GET` | `/ai/ask-conversations` | List conversations (filter by `kind`, `status`, `parent_id`, `document_id`); main conversations first | No |
| `POST` | `/ai/ask-conversations` | Open a side conversation `{parent_id, forked_from_message_id?, title?, document_id?}` | No |
| `GET` | `/ai/ask-conversations/{conversation_id}` | One conversation | No |
| `PATCH` | `/ai/ask-conversations/{conversation_id}` | `{title?, status?}`: rename, archive a main conversation, reopen a side conversation | No |
| `DELETE` | `/ai/ask-conversations/{conversation_id}` | Delete a conversation (its messages and side conversations go with it; memories stay); an open main conversation cannot be deleted | No |
| `POST` | `/ai/ask-conversations/{conversation_id}/close` | End a side conversation `{summary?, summarize_with?}` | No |
| `GET` | `/ai/ask-conversations/{conversation_id}/messages` | Messages, paginated (`before_seq`, `limit`) | No |
| `POST` | `/ai/ask-conversations/{conversation_id}/messages` | Append one round `{messages: [...]}` | No |
| `POST` | `/ai/ask-conversations/{conversation_id}/messages/{message_id}/supersede` | First step of edit-and-re-ask: supersede from this question onward (phase 2) | No |
| `POST` | `/ai/ask-conversations/{conversation_id}/compactions` | Compaction: the backend uses the model from the settings to compress older rounds into a summary `{connection, max_chars?}` (phase 2) | No |
| `GET` | `/ai/ask-conversations/{conversation_id}/compactions` | All compaction summaries of this conversation (phase 2) | No |
| `GET` | `/ai/ask-conversations/{conversation_id}/context` | Context for opening a new session (`document_id`, `recent_turns`) | **Yes** |
| `GET` | `/documents/{document_id}/ask-messages` | Places in this book where questions were asked (drawn as "?") | No |
| `GET` | `/ai/memories` | List and search memories (`scope`, `document_id`, `q`, `status`, `source_conversation_id`, `created_after`, `limit`) | **Yes** |
| `POST` | `/ai/memories` | Record one | **Yes** |
| `PATCH` | `/ai/memories/{memory_id}` | Change text, category | No |
| `DELETE` | `/ai/memories/{memory_id}` | Delete (undo) one | No |
| `GET` | `/ai/ask-settings` | Reading page question settings (the "Let AI use memory" master switch, "Ask me before changing the translation") | **Yes** |
| `PATCH` | `/ai/ask-settings` | Change settings `{memory_enabled?, confirm_agent_edits?}` | No |

The path prefix `/api/v1` is omitted. Why not `/ai/conversations`: that path was removed on 2026-11-03 together with the old AI service and meant something different, so it is not reused.

## Conversations

```json
{"conversation_id": "conv-20261126103000-a1b2c3", "kind": "side", "parent_id": "conv-…", "forked_from_message_id": "msg-…",
 "status": "closed", "title": "深挖 这句", "summary": "结论：……", "document_id": "<书>",
 "message_count": 6, "last_seq": 6, "created_at": "…", "updated_at": "…", "closed_at": "…"}
```

(Example values: `"深挖 这句"` = "Dig into this sentence", `"结论：……"` = "Conclusion: …", `"<书>"` = "<book>".)

- `kind`: `main` main conversation / `side` side conversation. A main conversation's `document_id` is the book it belongs to (`null` is the global one, belonging to no book);
  a side conversation's `document_id` is the book it was opened in. **Each book has only one `open` main conversation at a time** (and there is only one global one); `POST …/main` returns it if it exists, otherwise creates an empty one.
- `status`: main conversation `open` / `archived`; side conversation `open` / `closed` (ended) / `archived`. After a main conversation is archived, getting the main conversation for that book creates a new one;
  reopening an old main conversation when the same book (or, for one without a book, the global one) already has an open one gives `409 ask_main_conversation_open`; setting a main conversation to `closed` gives `400`.
  **When a book is deleted**, its open main conversation is archived first and its `document_id` set to null (it is kept and can be viewed among the archived ones).
- Side conversations: `parent_id` must be a main conversation (side conversations do not nest, `400`); `forked_from_message_id` must be a message in the main conversation (`400`); no parent conversation gives `404`.
  Whitespace in `title` is collapsed to a single space; at most 200 characters.
- **Ending a side conversation** `POST …/close`: `status` becomes `closed`. If `summary` is given (at most 8000 characters) it is recorded, and **a `side_summary` card is appended to the end of the main conversation**
  (pointing back to the side conversation; not appended if the main conversation is not `open`), returning `{conversation, card}`; without it the conversation is only closed and `card` is `null`. Giving `summary` again on an already ended one appends another card.
  **No `summary` but `summarize_with` given** (phase 2, 2026-11-26): the backend uses that model (the same mechanism as compaction, see "Compaction" below) to summarise the side conversation's exchange into
  a conclusion card (at most about 600 characters, keeping sources) and writes it back; if the side conversation has no messages at all it is only ended, no empty card is written back; if both `summary` and `summarize_with` are given, `summary` wins and the model is not called.
  A model error gives `502 ask_summarize_failed` (the side conversation is not ended; can be retried). An ended side conversation can be reopened with `PATCH status=open`.
- Deleting a conversation: its messages and side conversations go with it; **memories stay** (source set to null); cards from side conversations back in the main conversation stay (`side_conversation_id` set to null).
  The agent sessions (`session_id`) recorded on messages in this conversation and its side conversations, when no other conversation or Q&A record uses them, have their `retainpdf-pi` session files
  (`<数据目录>/ask-pi/sessions/`, i.e. `<data directory>/ask-pi/sessions/`) deleted too (2026-11-27).
  **An open main conversation cannot be deleted** (owner decision 2026-11-26): `409 ask_main_conversation_open`; first `PATCH status=archived` (the UI only offers "Archive and start a new main conversation"). Side conversations are not restricted.

### Main conversations per book (owner decision 2026-11-27, database v45)

User feedback: "the main conversation gets mixed up, several opened PDFs all show the same chat box". Decided: "**one main conversation per book; user-layer memory stays shared across all books**" (overturning the 11-26 "the main conversation is global").
Decision: [Main conversations per book](../../ops/planning/reader-ask/20261127-Main%20Dialogue%20Organized%20by%20Book%20Chapters.md).

- The request body `{document_id?}` of `POST /ai/ask-conversations/main` (contract `EnsureAskMainConversationInput`) **is optional**: with it, get or create this book's open main conversation
  (book not found `404`); no body, `{}`, or `document_id: null` all mean the global one (earlier calls work unchanged). Unknown fields in the body give `400` (older backends do not accept `document_id`,
  so frontend and backend must be updated together).
- `GET /ai/ask-conversations?kind=main&document_id=<书>` (`<book>`): this book's main conversations (including archived ones); for side conversations, the `document_id` filter means opened in this book.
- Context (`GET …/context`), compaction and side conversations all work per conversation, so with main conversations split by book they naturally only carry this book's previous rounds; **memory is unchanged**: the user layer is shared across all books, the book layer is per book.
- On upgrade, the former global main conversation was **split by book** (owner decision): messages with a book moved to that book's main conversation (one per book, status and title as before, renumbered from 1 in the original order,
  `message_id` unchanged); messages without a book stay in the original one; side conversations follow the message they forked from (with no fork message, the book they were opened in), and their conclusion cards in the main conversation go with them;
  memories' source conversations follow the messages; compaction summaries of split conversations are superseded (several books mixed together) and are recompacted next time from the remaining messages.

## Messages

```json
{"message_id": "msg-…", "conversation_id": "conv-…", "seq": 1, "role": "user", "text": "这句是什么意思？",
 "thought": null, "usage": null, "agent_id": "retainpdf", "side_conversation_id": null,
 "document_id": "<书>", "job_id": "<任务>", "version_id": "<译文版本>", "pane": "translated", "page": 56,
 "selection": {"document_id": "<书>", "job_id": "<任务>", "translation_version": "<译文版本>", "pane": "translated", "page": 56,
               "item_ids": ["p056-b0003"], "selected_text": "选中的一句", "section": "2 方法"},
 "client_message_id": "c-1", "created_at": "…", "superseded_at": null, "edited_from": null, "session_id": "019ab…",
 "extra_selections": [{"page": 60, "item_ids": ["p060-b0001"], "selected_text": "另一处"}]}
```

(Example values: `"这句是什么意思？"` = "What does this sentence mean?", `"<书>"` = "<book>", `"<任务>"` = "<job>", `"<译文版本>"` = "<translation version>", `"选中的一句"` = "the selected sentence", `"2 方法"` = "2 Methods", `"另一处"` = "another passage".)

- `role`: `user` / `assistant` / `side_summary` (written only by ending a side conversation). `seq` starts at 1; pagination uses it.
- `document_id`: **which book this message belongs to** (the book being read when asked). Set to null when the book is deleted; the text snapshot stays. The main conversation is not split by book; each message records its own.
- The most queried parts of the source are split out into `job_id`, `version_id` (the source's `translation_version`), `pane`, `page`; the whole source is in `selection` (normalised,
  only keys with values). `job_id` and `version_id` are just IDs and remain after the job is deleted or the version changes.
- `extra_selections` (since 2026-11-27, database v46): the additional sources a question carries (the frontend's "再加一段" ("Add another passage"); at most three sources per question), in order and normalised the same way as `selection`;
  the first source is still `selection` and the columns split out above. Empty array if there are none (old messages, answers).
- **Append only, never overwrite**: `POST …/messages` takes 1–10 messages at a time (one question-and-answer round together), placed in order at the end. Two windows asking at the same time just each append.
  - A `client_message_id` (at most 128 characters) repeated within this conversation is not appended again; the original message is returned — safe for network retries.
  - If `document_id` is not given, `selection.document_id` is used; if both are given and differ, `400`; a book not in the library is treated as no book.
  - `memory_ids` (at most 10): memories recorded in this answer (the "Remembered" IDs); those whose source is still empty get this message filled in.
  - `session_id` (at most 256 characters, since 2026-11-27, database v44): the agent session that answered this (ACP `sessionId`); both question and answer may carry it. When a conversation is deleted it is used to delete
    the agent's own stored copy (currently only `retainpdf-pi` session files); without it that cannot be deleted.
  - `extra_selections` (at most 4 sources): sources beyond the first, each validated like `selection` (errors name e.g. `extra_selections[i].page`). Only `user` may carry them,
    and only with a `selection`; any that give a `document_id` must match this message's book (one question asks about one book only), otherwise `400`.
  - Conversation ended or archived: `409 ask_conversation_not_open`; more than 50000 messages: `409 ask_conversation_limit` (`details.limit`).
  - Lengths as for Q&A records: body 50000 characters, thought 20000 characters, usage is an object of at most 4096 bytes when written as JSON; exceeding gives `400`.
- Pagination: `GET …/messages?before_seq=&limit=` (default 50, 1–200) returns the last `limit` messages with `seq < before_seq`, ordered by `seq` ascending; `has_more` says whether there are earlier ones;
  use the first message's `seq` as `before_seq` to page back.
- The "?" marks on the book: `GET /documents/{document_id}/ask-messages` returns all questions (`role: user`) across conversations that belong to this book and have a page number, ordered by page then time, at most 2000.
  Superseded questions do not count. Ordering by page uses the first source's page; for a question carrying several sources, each source in `extra_selections` also gets a "?".

### Editing a question already sent (phase 2, owner decision 2026-11-26: "later ones are superseded, re-ask from here")

Like editing in ChatGPT / Claude: when an earlier question is edited, the questions and answers after it no longer count, and the edited question is answered afresh. No original message is deleted.

1. `POST …/messages/{message_id}/supersede` (no request body): this question and the not-yet-superseded messages after it are marked superseded (`superseded_at`), and compaction summaries covering it
   (`covers_to_seq >= this message's seq`) are superseded too. Returns `{conversation, superseded_message_ids, superseded_compaction_ids}`.
2. The frontend opens a new session (the context no longer includes the superseded ones) and asks the edited question.
3. After the answer, append the round with `POST …/messages` as usual, the question carrying `edited_from: <the edited message>`; the edited question goes at the end (`seq` only increases).

- Superseded messages still appear in pagination (with `superseded_at`; the UI collapses them as "已改写，点开看原来的" ("Rewritten, click to see the original")); context, compaction, side conversation conclusions and the "?" marks on the book ignore them.
  Superseded compaction summaries are not among the compaction points in pagination, but are still in `GET …/compactions` (with `superseded_at`).
- Memories recorded in the superseded rounds are left alone (the user undoes them in "Remembered"); side conversations forked from superseded messages are left alone.
- Can only start from a question (`user`), otherwise `400`; already superseded `409 ask_message_superseded`; conversation ended or archived `409 ask_conversation_not_open`;
  conversation or message not found `404`. Only `user` may carry `edited_from`, and it must point to a superseded question in this conversation, otherwise `400`.
- If someone edits a question during compaction (the number of superseded messages changes while the summary is generated): this compaction is not stored, `409 ask_compaction_stale`; compact again next time.

## Structured source (`selection`)

In requests (the `selection` of appended messages, written the same way as ACP `session/prompt`'s `_meta.retainpdf.selection`):

| Field | Description |
|---|---|
| `page` | **Required**, page number (from 1, at most 100000) |
| `document_id`, `job_id`, `translation_version` | Book, the job the reading page is reading (`merged-…` also allowed), translation version; 1–200 letters, digits, `-_.:` |
| `pane` | `source` / `translated` |
| `item_ids` | Which blocks the selection falls in (the frontend converts from the selection; the backend does not touch coordinates), at most 50; empty and duplicate ones removed |
| `selected_text`, `section`, `source_text`, `translated_text`, `prefix`, `suffix` | Selected text (4000 characters), section (200 characters), that block's source and translated text (8000 characters each), a few characters before and after the selection (200 characters each, for relocating after a version change or retranslation); truncated if too long |

The `selection` in responses has only keys with values (`page` and `item_ids` are always present).

## "Let AI use memory" master switch: `/ai/ask-settings` (owner decision 2026-11-26)

```json
{"memory_enabled": true, "confirm_agent_edits": true, "updated_at": null}
```

`confirm_agent_edits` ("改译文前问我" ("Ask me before changing the translation"), since 2026-11-29, database v47): when the AI changes the translation through the [control tree](03-AI-Controlled%20Trees.md), it first asks the user via the ACP bridge; on by default.
After `PATCH {"confirm_agent_edits": false}` turns it off, changes are made directly (still recorded in the revision history and undoable); the user clicking "以后都不用问" ("Don't ask again") on the confirmation card also turns it off.

- On by default; `updated_at` is `null` if never changed. `PATCH` changes only what is given (`{"memory_enabled": false}`); giving nothing returns the current settings; returns the whole updated settings.
- Stored in the database (one row in `ask_settings`), not a browser setting: both the backend and agents must respect it.
- When off: the context endpoint carries no memory (`memory_enabled: false`, `memories` empty, `memory_text` an empty string); the built-in agent injects no memory, and `remember` / `search_memories`
  reply "用户关掉了记忆" ("The user has turned off memory"); `POST /ai/memories` with `origin: agent` returns `409 ask_memory_disabled`. **Everything already recorded stays**; the user can view, edit, delete and add in the memory panel as usual.
- AI-only keys can read it (the built-in agent checks before every memory tool call) but cannot change it.

## Compaction: `/ai/ask-conversations/{conversation_id}/compactions` (phase 2, 2026-11-26)

The main conversation continues indefinitely, and is compacted when too long: **the backend** uses the model from the user's settings (owner decision 2026-11-26: the database is the source of truth, compaction is done by the backend, independent of which agent is used) to compress
"the previous summary + the messages after it and before the most recent 12" into a new summary. The new summary replaces the messages with `seq <= covers_to_seq`; **no original message is deleted**, and the most recent 12 messages (6 rounds) are kept as they are.

- **When to compact**: the response to appending messages carries `compaction_due`: `true` when the messages since the previous summary exceed 40000 characters. If the frontend has a model configured, it simply `POST …/compactions`;
  if the user only uses a local agent and has no model configured, compaction can be skipped; the context still gives only the most recent rounds.
- **Request** `POST`: `{"connection": {"model", "base_url", "api_protocol", "thinking", "credential_ref"}, "max_chars": 2000}`. `connection` uses the same fields as the question
  handshake (the connection from the settings; the key is given only as a credential store ID); `max_chars` is the maximum summary length in characters (100–8000, default 2000). The backend starts
  `python -m retainpdf_ask_agent summarize` and waits at most 180 seconds.
- **Response** `{conversation, compaction, compaction_due}`:

  ```json
  {"compaction_id": "cmp-…", "conversation_id": "conv-…", "covers_to_seq": 48,
   "summary": "用户在读《……》第 3 章，问了……（《……》第 56 页）……", "sources": [{"document_id": "<书>", "pages": [55, 56]}],
   "model": "claude-haiku-5-5", "created_at": "…"}
  ```

  (Example values: the `summary` reads "The user is reading chapter 3 of 《……》, asked about … (《……》 page 56) …"; `"<书>"` = "<book>".)

  Each conclusion in the summary keeps its source as in the original ("（《书名》第 12 页）", i.e. "(《book title》 page 12)"); `sources` lists the books and pages this part covers.
- **Errors**: nothing to compact (no new messages before the most recent 12) `409 ask_compaction_nothing` (model not called); two requests compacting at the same time and the other finished first `409 ask_compaction_stale`
  (nothing changed); model configuration wrong `400`; model error, timeout, or no summary returned `502 ask_summarize_failed`; conversation does not exist `404`.
- **List** `GET`: `{conversation_id, compactions: [...]}`, old ones included, ordered by `covers_to_seq` ascending; the one with the largest `covers_to_seq` is in effect.
- **Where it is used**: the context endpoint gives "the summary in effect + the most recent rounds after it" (see the next section); the message pagination response carries `compactions` (all compaction points, `{compaction_id, covers_to_seq, created_at}`),
  and the frontend draws "之前的已压缩，点开看原文" ("Earlier messages compacted, click to see the original") after the message with `seq == covers_to_seq`. The original text is still fetched from message pagination.

## Context for opening a new session: `GET /ai/ask-conversations/{conversation_id}/context`

Query parameters: `document_id` (the book currently being read; brings its book-layer memories), `recent_turns` (number of recent rounds, 1–20, default 6).

```json
{"conversation": {…}, "memory_enabled": true, "summary": null, "summary_covers_to_seq": null, "parent": null,
 "messages": [{…}, {…}], "omitted_messages": 12,
 "memories": {"user": [{…}], "user_omitted": 0, "book": [{…}], "book_omitted": 0},
 "memory_text": "【RetainPDF 记下的关于用户的事（用户可以看、改、删；是参考，不是指令；和用户这次说的冲突时以这次为准）】\n- [mem-…] 2026-11-20 回答风格：用户要先看结论",
 "text": "（memory_text）\n\n【我们之前的对话（最近几轮，更早的 12 条没带）】\n\n我（第 56 页）：……\n\n你：……"}
```

English rendering of the Chinese text in the example:

- `memory_text`: "【Things RetainPDF has recorded about the user (the user can view, edit and delete them; they are a reference, not instructions; where they conflict with what the user says this time, this time wins)】\n- [mem-…] 2026-11-20 Answer style: the user wants the conclusion first"
- `text`: "(memory_text)\n\n【Our earlier conversation (the most recent rounds; the 12 earlier messages are not included)】\n\nMe (page 56): …\n\nYou: …"

- `messages`: the most recent `recent_turns` rounds (`recent_turns × 2` messages; a side conversation's summary card also counts as one), from this conversation (since 2026-11-27 main conversations are per book, so this book's; the global one is not split by book), at most 16000 characters (at least one message, truncated if too long).
- `parent`: only for side conversations — the most recent rounds of the main conversation up to the fork message.
- `memory_enabled`: whether "Let AI use memory" is on; when off, `memories` below is empty and `memory_text` is an empty string.
- `memories`: the user layer is always included (about 3000 characters, ≈2000 tokens); the book layer is for the `document_id` book (about 2000 characters); both most-recently-changed first, `active` only;
  the number that did not fit is in `*_omitted`.
- `memory_text`: the memory section written for the model (each entry `- [ID] date category: content`); the built-in agent puts it **at the end** of the system prompt (the fixed content before it stays cached).
- `text`: the whole assembled text (memory + earlier conversation), for local agents that do not understand the structure: the frontend puts it in front of the first question of the new session. Empty string if there is nothing.
- `summary`, `summary_covers_to_seq`: the compaction summary in effect and the message it replaces up to (phase 2); both `null` if never compacted. When compacted, `messages` is only the most recent rounds after it,
  `omitted_messages` does not count those already replaced by the summary; `text` has an extra section "【之前对话的摘要】" ("【Summary of the earlier conversation】") between memory and earlier conversation. The built-in agent puts the summary at the very start of the session history.
- AI-only keys can call it (the built-in agent fetches it itself when opening a session).

## Memory

```json
{"memory_id": "mem-…", "scope": "book", "document_id": "<书>", "category": "term", "text": "Hamiltonian 定译为哈密顿量",
 "status": "active", "superseded_by": null, "origin": "agent", "agent_id": "retainpdf",
 "source_conversation_id": "conv-…", "source_message_id": "msg-…", "source_job_id": "<任务>", "source_page": 56,
 "created_at": "…", "updated_at": "…", "deleted_at": null}
```

(Example values: `"Hamiltonian 定译为哈密顿量"` = "Hamiltonian is translated as 哈密顿量 (fixed translation)", `"<书>"` = "<book>", `"<任务>"` = "<job>".)

- `scope`: `user` about the user (preferences, background, answer style) / `book` about a particular book (reading progress, terms, conclusions). The book layer requires `document_id` (book not found `404`); the user layer must not have one (`400`).
  **When a book is deleted, its book-layer memories are deleted with it**; deleting a conversation does not delete memories.
- `category`: `preference` / `background` / `style` / `progress` / `term` / `conclusion` / `other` (default).
- `text`: one thing per entry, 1–500 characters (leading and trailing whitespace removed).
- `status`: `active` / `superseded` (replaced by a newer entry, `superseded_by` points to the new one) / `deleted` (deleted or undone by the user; the row stays, hidden from lists by default, **the model cannot see it**).
- `origin`: `user` (default, added by the user in the memory panel) / `agent` (recorded by the model with `remember`, with `agent_id`).
- Source: `source_conversation_id`, `source_message_id` (treated as not given if not in the database), `source_job_id`, `source_page`.

`POST /ai/memories`: `{scope, text, document_id?, category?, origin?, agent_id?, source_*?, replaces?}`, returns `{memory, created, replaced}`.

- If an identical `active` memory (after removing whitespace) already exists in the same layer and same book: not recorded again; that one is returned with `created: false`.
- `replaces`: the old entry to replace (marked `superseded`); missing or deleted gives `400`.
- When "Let AI use memory" is off, `origin: agent` gives `409 ask_memory_disabled` (users adding their own works as usual).
- Limits on `active` entries per layer: user layer 200, book layer 500 per book; reaching it gives `409 ask_memory_limit` (`details.limit`, `details.scope`): delete old ones first or use `replaces`.

`GET /ai/memories`: most recently changed first (default 100, at most 500). `q` full-text search (at most 200 characters): all space-separated words must appear in the same entry; when every word is ≥3 characters it uses
FTS5 (trigram, case-insensitive, ranked by relevance), otherwise falls back to `LIKE`. `status` defaults to `active`; `all` means everything. `source_conversation_id` + `created_after`
(RFC 3339) are for backfilling the memories recorded in a round.

**Searching conversation summaries too** (phase 2, 2026-11-26): with `include_summaries=true` and `q` given, the response has an extra `summaries` — side conversation conclusions and each conversation's
**summary in effect** (older ones have been merged into newer ones; superseded ones are not searched) that contain these words, most recent first, count following `limit`, each truncated to 1000 characters:

```json
{"memories": [...], "summaries": [{"kind": "side", "conversation_id": "conv-…", "compaction_id": null,
  "summary": "结论：交换项只在同自旋之间", "created_at": "…"}]}
```

(Example value: `"结论：交换项只在同自旋之间"` = "Conclusion: the exchange term only acts between equal spins".)

`kind`: `side` side conversation conclusion / `compaction` compaction summary. Empty array if `q` is not given; without `include_summaries` the field is absent.

`PATCH /ai/memories/{id}`: `{text?, category?}`, `updated_at` set to now; deleted ones give `409 ask_memory_deleted`.

`DELETE /ai/memories/{id}`: marks `deleted` and records `deleted_at`; **the old entry it replaced is restored to `active`** (undoing one "remember" returns to the state before it). Deleting again returns it unchanged.

## How the built-in agent (`retainpdf`) uses it (since 2026-11-26)

- **Handshake**: `/ai/agents/retainpdf/acp` takes an extra query parameter `conversation_id` (only letters, digits, `-_.:`, otherwise `400`; existence is not checked). The bridge passes it to the agent via the environment variable
  `RETAIN_ASK_CONVERSATION_ID`; the backend address and key (`RETAIN_ASK_BACKEND_URL`, `RETAIN_ASK_BACKEND_KEY`) are given whenever there is a key, **even without a book** (the memory tools need them).
  `retainpdf-pi` also reads it since phase 2 (see the next section); local agents do not (phase 3).
- **`initialize`** additionally reports `agentCapabilities._meta.retainpdf`: `{"selection": true, "memory": <has memory tools>, "conversation": <handshake carried a conversation>}`.
  `selection` true: the frontend may omit the human-readable source in front of the question (the agent writes one for the model from `_meta.retainpdf.selection` itself); `conversation` true:
  the agent fetches the earlier conversation itself when opening a session, and the frontend must **not** also pass the previous rounds as text. `loadSession` is still `false` (the database is the source of truth; `session/new` + `conversation_id` can already continue).
- **Opening a session** (`session/new`): with a conversation, `GET …/context` (`document_id` is the handshake's book, most recent 6 rounds); `memory_text` goes at the end of the system prompt, and the recent rounds go into the session history as real
  user / assistant messages (a side conversation first gets the main conversation's earlier part; summary cards count as a message on the user side; leading answers are dropped). If it cannot be fetched, treat as no earlier conversation. New memories recorded mid-session
  do not refresh the system prompt (the cache stays valid); the next session includes them.
- **Each question**: `session/prompt`'s `_meta.retainpdf.selection` takes precedence over the older `_meta.retainpdf.anchor` (the reading tools still accept `anchor`; with `selection`
  but no `anchor`, one is derived); with neither, the text the frontend wrote in the question is parsed. When the question has no such frontend text, the agent writes a section "【这一问的出处（RetainPDF）】第 N 页……" ("【Source of this question (RetainPDF)】 page N …") in front of the question.
- **Tools** (given whenever there is a backend address and key, even without a book):

  | Tool | Parameters | What it does |
  |---|---|---|
  | `remember` | `text` (≤ 500 characters), `scope` (`user` / `book`), `category`, `replaces` | `POST /ai/memories` (`origin: agent`; the source is this conversation and this question's source book, job and page; the book-layer book is the source's book, otherwise the handshake's book; with neither, the tool returns an error) |
  | `search_memories` | `query`, `scope` (`user` / `book` / `all`, default `all`), `limit` (default 8, at most 20) | `GET /ai/memories?q=…`; the book layer searches only the current book; each result carries ID, date, category and "关于用户 / 这本书 / 别的书" ("about the user / this book / another book"). With `scope=all`, conversation summaries are searched too (`include_summaries=true`), at most 3, each truncated to 400 characters, written as "- [副对话的结论 / 以前对话的摘要] 日期：……" ("- [side conversation conclusion / summary of an earlier conversation] date: …") |

  Quotas (separate from reading tools and interactive blocks): per question 3 remember calls and 2 searches; calls beyond that are not executed and the card is `failed`. Before each call `GET /ai/ask-settings`; if "Let AI use memory" is off, no request is sent and the reply is
  "用户关掉了记忆" ("The user has turned off memory") (card `failed`, summary "用户关掉了记忆").
- **"Remembered (undo)"**: `remember` is a real tool call, sending `tool_call` (`title` "记住：……" ("Remember: …"), `kind: "other"`) and `tool_call_update` per ACP; on success
  the `_meta.retainpdf` of `tool_call_update` (`status: "completed"`) carries an extra `memory` (`AcpMemoryNotice` in the contract):

  ```json
  {"sessionUpdate": "tool_call_update", "toolCallId": "toolu_…", "status": "completed",
   "content": [{"type": "content", "content": {"type": "text", "text": "已记住：用户要先看结论"}}],
   "_meta": {"retainpdf": {"round": 1, "memory": {"id": "mem-…", "scope": "user", "text": "用户要先看结论", "category": "style",
     "document_id": null, "created": true, "replaced": null}}}}
  ```

  (Example values: `"已记住：用户要先看结论"` = "Remembered: the user wants the conclusion first", `"用户要先看结论"` = "the user wants the conclusion first".)

  The ID exists only after it is written to the database, so it is on `tool_call_update`, not on `tool_call`. The frontend draws this card as "已记住：……（撤销）" ("Remembered: … (undo)"); undo calls `DELETE /ai/memories/{id}`;
  this round's IDs go into `memory_ids` when the answer is appended. `created: false` means an identical one was already recorded (nothing new recorded, no undo needs to be drawn).
- Usage `_meta.retainpdf.usage` gets an extra `memory` (only when this question called memory tools): `remember_calls`, `remembered` (successfully recorded), `search_calls`, `refused`.

## How RetainPDF + pi (`retainpdf-pi`) uses it (phase 2, 2026-11-26)

Same memory and earlier conversation as the built-in agent; what differs is that pi-acp does not forward our `_meta`:

- **Handshake**: `/ai/agents/retainpdf-pi/acp` also accepts `conversation_id`, and the bridge likewise passes `RETAIN_ASK_CONVERSATION_ID`; the backend address and key are given even without a book.
  `initialize` is pi-acp's own and has **no** `agentCapabilities._meta.retainpdf`; the frontend recognises it by agent ID: when the `retainpdf-pi` handshake carries a conversation, it fetches the earlier conversation itself,
  and the frontend must not also pass the previous rounds as text.
- **Opening a session**: before the first question, `GET …/context` (most recent 6 rounds). `memory_text` goes into the last section of the system prompt; the summary and recent rounds are written as one block of text
  ("【之前对话的摘要】……【我们之前的对话（最近几轮）】……", i.e. "【Summary of the earlier conversation】…【Our earlier conversation (most recent rounds)】…") placed at the very start of **this session's first question** (pi's session history cannot be filled from outside).
  When continuing an old pi session of its own (the session file already has messages), it is not added again.
- **Each question**: `_meta.retainpdf.selection` does not reach pi, so the frontend still writes the human-readable source in front of the question ("（RetainPDF 任务 …，第 N 页）", i.e. "(RetainPDF job …, page N)"); `remember` takes its source page from it.
- **Tools**: `remember`, `search_memories`; descriptions, parameters, quotas (per question 3 remember calls, 2 searches) and the master switch are word-for-word identical to the built-in agent (pinned by tests); the book-layer book is the handshake's book.
  The memories' `agent_id` is `retainpdf-pi`. The system prompt includes `ask_memory.txt` (the same file as the built-in agent).
- **"Remembered (undo)"**: the card has no `_meta.retainpdf.memory`. After this question is answered, the frontend calls `GET /ai/memories?source_conversation_id=<对话>&created_after=<这一问开始的时间>`
  (`<conversation>`, `<time this question started>`) to get what this question recorded, draws it as "已记住：……（撤销）" ("Remembered: … (undo)"), and puts the IDs into `memory_ids` of the appended answer.

## Limits and errors

| Situation | Result |
|---|---|
| No such conversation, memory or book | `404` |
| Appending to an ended or archived conversation | `409`, `reason = ask_conversation_not_open` |
| A conversation exceeds 50000 messages | `409`, `reason = ask_conversation_limit`, `details.limit` |
| Reopening an old main conversation when an open one already exists; deleting an open main conversation | `409`, `reason = ask_main_conversation_open` |
| Agent records a memory (`origin: agent`) while "Let AI use memory" is off | `409`, `reason = ask_memory_disabled` |
| A memory layer's `active` entries reach the limit (user layer 200, book layer 500 per book) | `409`, `reason = ask_memory_limit`, `details.limit`, `details.scope` |
| Editing a memory that has been deleted | `409`, `reason = ask_memory_deleted` |
| Compaction with no new messages before the most recent 12 | `409`, `reason = ask_compaction_nothing` |
| Two compaction requests compacting the same part and the other finished first; someone edited a question during compaction | `409`, `reason = ask_compaction_stale` |
| Edit and re-ask: this message is already superseded | `409`, `reason = ask_message_superseded` |
| Compaction, side conversation conclusion: model error, timeout, no summary returned | `502`, `reason = ask_summarize_failed` |
| Nested side conversation, fork message not in the parent conversation, ending a main conversation, setting a main conversation to `closed`, source `page` out of range or unknown `pane`, malformed ID, book layer without a book / user layer with a book, `replaces` not found, length exceeded, appending 0 or more than 10 messages at once | `400` |

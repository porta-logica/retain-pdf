> English translation of [docs/api/00-接口目录/25-AI-对话和记忆.md](../../../../../docs/api/00-接口目录/25-AI-对话和记忆.md). The Chinese original is authoritative.

# AI: Main Conversation, Side Conversations and Memory for Reading Page Questions

<!-- Generated from the endpoint registry (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs. Do not edit by hand:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

19 endpoints. Belongs to the [endpoint index](../00-API%20Index.md); see there for the values of "Who can use", "Owner" and "Who is using". The `/api/v1` prefix is omitted from the addresses.

| Method | Address | Who can use | Owner | Who is using | Description | Old address | Handler |
|---|---|---|---|---|---|---|---|
| GET | `/ai/ask-settings` | closed | library | agent | Settings for reading page questions (the master switch "让 AI 使用记忆" ("Let AI use memory")); the built-in agent checks it before each call to a memory tool |  | `ask_conversations::get_settings_route` |
| PATCH | `/ai/ask-settings` | closed | library | none | Change the settings for reading page questions |  | `ask_conversations::patch_settings_route` |
| POST | `/ai/ask-conversations/main` | closed | library | none | Get or create the current global main conversation (only one is open at a time) |  | `ask_conversations::ensure_main_conversation_route` |
| GET | `/ai/ask-conversations` | closed | library | none | List conversations (main and side conversations; filterable by kind, status and main conversation) |  | `ask_conversations::list_conversations_route` |
| POST | `/ai/ask-conversations` | closed | library | none | Open a side conversation from a message in the main conversation |  | `ask_conversations::create_side_conversation_route` |
| GET | `/ai/ask-conversations/:conversation_id` | closed | library | none | One conversation |  | `ask_conversations::get_conversation_route` |
| PATCH | `/ai/ask-conversations/:conversation_id` | closed | library | none | Change a conversation: title, archive a main conversation, reopen a side conversation |  | `ask_conversations::patch_conversation_route` |
| DELETE | `/ai/ask-conversations/:conversation_id` | closed | library | none | Delete a conversation (together with its messages and its side conversations; memories are kept); the open main conversation cannot be deleted, archive it first |  | `ask_conversations::delete_conversation_route` |
| POST | `/ai/ask-conversations/:conversation_id/close` | closed | library | none | End a side conversation: if a conclusion is given (or a model is given so the backend summarizes), it is written back to the main conversation (as a summary card) |  | `ask_conversations::close_conversation_route` |
| GET | `/ai/ask-conversations/:conversation_id/messages` | closed | library | none | A conversation's messages (paged backwards by seq) |  | `ask_conversations::list_messages_route` |
| POST | `/ai/ask-conversations/:conversation_id/messages` | closed | library | none | Append a round (question and answer together, each with structured sources; append-only, never overwrite) |  | `ask_conversations::append_messages_route` |
| POST | `/ai/ask-conversations/:conversation_id/messages/:message_id/supersede` | closed | library | none | First step of edit-and-re-ask: invalidate from this question on (it and later messages, plus compaction summaries covering it; the originals are kept), then append the edited question as usual, with edited_from |  | `ask_conversations::supersede_messages_route` |
| POST | `/ai/ask-conversations/:conversation_id/compactions` | closed | library | none | Compaction: the backend uses the model from the settings to compress the messages after the previous summary and before the last few rounds into a new summary (original messages are not deleted) |  | `ask_conversations::create_compaction_route` |
| GET | `/ai/ask-conversations/:conversation_id/compactions` | closed | library | none | All compaction summaries of a conversation (old ones included) |  | `ask_conversations::list_compactions_route` |
| GET | `/ai/ask-conversations/:conversation_id/context` | closed | library | agent | Context for starting a new session: memories at the user level and for the current book, the last few rounds, and the assembled text |  | `ask_conversations::context_route` |
| GET | `/ai/memories` | closed | library | agent | Memories: list and full-text search (filter by level, book, status) |  | `ask_conversations::list_memories_route` |
| POST | `/ai/memories` | closed | library | agent | Record a memory (added by the user, or the agent's remember; can replace an older one) |  | `ask_conversations::create_memory_route` |
| PATCH | `/ai/memories/:memory_id` | closed | library | none | Change a memory |  | `ask_conversations::patch_memory_route` |
| DELETE | `/ai/memories/:memory_id` | closed | library | none | Delete (revoke) a memory: marked deleted, and the older entry it replaced is restored |  | `ask_conversations::delete_memory_route` |

> English translation of [docs/ops/planning/reader-ask/20261125-第3步：问答记录.md](../../../../../../docs/ops/planning/reader-ask/20261125-第3步：问答记录.md). The Chinese original is authoritative.

# Reading Page Questioning: Step 3 - Question/Answer Records

2026-11-25, branch `feat/ask-records`. This follows "Step 3" of "[Backend ACP Bridge and Built-in Agent](20261125-backend-acp-bridge-and-built-in-agent.md)" in the "step-by-step" section.
On the frontend, a "?" is drawn next to the question mark on the left side of the book page. Clicking on the question mark re-opens the question/answer session (from the "Questioning on the Reading Page" page [20261125-reading-page-questioning.md]), and the record is only stored for that specific session.
This step requires the backend to store the question/answer data associated with the book. This ensures that the record persists even if the user closes and reopens the book. See the "Question/Answer Records" section of the [docs/api/16-AI/01-reading-page-questioning.md](../../../api/16-AI/01-reading-page-questioning.md) documentation for API usage.

## Data Storage: Database, Two New Tables (v39)

This is most similar to **user data associated with a book**: tags (v37 `item_tags`), translation versions (v30 `translation_versions`), and book title suggestions.  These are all stored in the database and are associated with the book's file (`item_files.file_id` = `document_id` in the API). Deleting a book will cascade and delete related files. Annotations and notes will also be stored in the database (see the "Book Item Model" section [database-redesign/20261121-book-item-model.md] 5c, 5d).
Currently, the data directory only stores product files (task directory, uploads, book folder exports).  There is no precedent for storing user-generated content. Therefore, the following data will be stored:

- `ask_threads`: One row per question.  This uses a foreign key relationship to `item_files(file_id)` with `ON DELETE CASCADE` (like translation versions). The anchor point is broken down into columns ( `pane` has a `CHECK` constraint, `page >= 1`, `item_id`, `selection`, `source_text`, `translated_text`, `section`, `point_x` / `point_y`).  It's not stored as a single JSON block because the list needs to be retrieved by book and page, and it makes searching for questions easier. It also includes `agent_id`, `session_id`, `title`, and timestamps.
- `ask_messages`: One row per question or answer (`thread_id`, `position` has a `CHECK` constraint, `text`, `thought`, `usage_json`). The `usage_json` contains information provided by the agent (e.g., `_meta.retainpdf.usage` for built-in agents) and is stored as a JSON block. All other fields are stored as columns. The number of items in the list is calculated using `COUNT(*)`.

The following will *not* be implemented:

- **Not included in the main item table** (`library_items` new type). Question/answer sessions are not something users typically organize, tag, or put in folders. Adding them to the main table would require modifying the `item_type`'s `CHECK` constraint (SQLite only allows table reconstruction, which is problematic due to existing foreign key relationships), and the benefits would not outweigh the risks.  If we need to "convert questions/answers into notes" in the future, we can use the existing `item_relations` ( `derived_from`) to link the note item to the book.
- **Not synchronized** (no `sync_dirty` trigger): Initially, this will only be used locally.  If synchronization is required, a new synchronization type can be added without modifying the table structure.
- **No ownership column**: In a multi-user environment, the `document_id` in the path is validated for ownership by the middleware.  The `thread_id` is associated with `Nested` (the processing function searches for the book; if it's not found in the current book, it returns a 404).

## Domain: Book Library

The records are associated with the book and are deleted when the book is deleted. They are in the same category as tags and translation versions and are placed in the book library package (`retainpdf-library`'s `ask_threads.rs`).
The database layer is located in `database/retainpdf-db/src/db/ask_threads.rs`, and the processing function is in `backend/api/src/routes/ask_threads.rs` (which imports `ROUTE_SERVICE_IMPORT_ALLOWLIST` and only uses `crate::services::library`). The API is registered in `app/router/documents.rs` ( `owner: library`).
The ACP bridge (providers domain) only forwards requests and does not interact with the records. There is no mutual dependency between the two.

## API

All endpoints are under the book's path (`/api/v1/documents/:document_id/ask-threads`), require authentication (`by(web)`), and support the following operations: list (without the question/answer text), create, read, update, and delete.
To update a question/answer, use `PATCH` to replace the entire session. The frontend currently holds the entire conversation (as exported by assistant-ui). Each completed round of conversation is written once. Re-sending the same data will not create a new record, and network retries and editing do not require additional handling. A separate "append" endpoint is not necessary.

The contract is `ask-threads.v1` (two files + generated TypeScript).  The client name is not included in the endpoint definition yet. The frontend generation client (`frontend/packages/api`) has drift checking, so the generation code will be added along with the frontend implementation.

## Limits

| Item | Limit | Exceeded |
|---|---|---|
| Questions per book | 500 | 409 `ask_thread_limit` (`details.limit`) |
| Number of questions/answers per question | 200 (two entries per question/answer) | 400 |
| Text/summary per entry | 50000 / 20000 characters | 400 |
| Total text and summary per question | 1000000 bytes | 400 (request body default limit is 2MB, leaving some headroom) |
| Usage | Object, 4096 bytes as JSON | 400 |
| Selected text/original text/translation/section in the anchor | 4000 / 8000 each / 200 characters | Truncated (only the source is included; the reader will truncate the selected text to 4000 characters anyway) |
| `agent_id` / `session_id` / `item_id` | 64 (alphanumeric, `-_.`) / 256 / 200 characters | 400 |

## Testing

The database layer has 3 unit tests, the library package has 4 unit tests, and `api_tests::ask_threads` has 5 tests (which execute the actual API and verify the contract, key sets, request types, and contract fields; also verifies 404 if the book doesn't exist, deletion cascades, and limit checks). The `schema.sql` file will be regenerated. A copy of the real database will be used for `db-snapshot dump|diff`: after the migration, each book will have a single new field: `ask_threads: []`.  See the development log for specific numbers.

## Future Considerations

- For built-in agents, implement `session/load` ( `loadSession = true` to replay the session history).  The built-in agent's `session/load` functionality can directly use the recorded `session_id`.
- Frontend integration: List the "?" marks when the book is opened.  Use `GET` to re-open the question/answer session. Use `PATCH` to update the answer. Use `DELETE` to remove the "?". The integration details are documented in [backend changes handoff](../../../core/frontend/backend-changes-handoff.md).
- Whether to synchronize and whether to "convert question/answers into notes" will be determined based on user feedback.
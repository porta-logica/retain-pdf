> English translation of [docs/ops/planning/reader-ask/20261127-主对话按书分.md](../../../../../../docs/ops/planning/reader-ask/20261127-主对话按书分.md). The Chinese original is authoritative.

# reader: Main dialogue organized by book

2026-11-27, branch `feat/ask-main-per-book`. This modifies the third item that the user has specified in the [main dialogue, sub-dialogue, and memory](../../../../../../docs/ops/planning/reader-ask/20261126-主对话副对话和记忆.md): "The main dialogue is global." The rest remains the same. See the [docs/api/16-AI/02-主对话和记忆.md](../../../api/16-AI/02-Main%20Conversation%20and%20Memory.md) for the usage of the endpoint. "The main dialogue is organized by book."

## Why the change

On 11-26, a global main dialogue was implemented (the user initially stated that having a main dialogue for each book "didn't feel good"). After one day of use, the user provided feedback that "the main dialogue is confusing; having multiple PDF files open all leads to the same chat window." The frontend team asked the user for their preference, and the user chose: "**One main dialogue per book, with user-level memory still shared across all books.**"

## User-specified requirements (2026-11-27)

1. One main dialogue per book; books without a designated main dialogue will use the global one.
2. User-level memory remains shared across all books; book-level memory is specific to each book.
3. The previous global main dialogue is **split up by book** (this was a question asked to the user, who chose "split by book"; the other options were to leave it as is or archive the old one).

## How to implement

- Database v45 (`v45_ask_main_per_book.sql`):
- The `ask_conversations.document_id` field is used to indicate which book a main dialogue belongs to (this field was previously only used for sub-dialogues, indicating which book it was associated with).
- The unique index for "only one active main dialogue at a time" is changed from `(kind)` to `(COALESCE(document_id, ''))`: one for each book and one for the global dialogue.
- When a book is deleted, this field is set to NULL (foreign key `ON DELETE SET NULL`). If an active main dialogue is associated with a book, it will conflict with the unique index for the global dialogue, preventing the book from being deleted. A trigger is added to the `item_files` table to archive the active main dialogue for that book before deletion. The archived dialogues are kept and can be viewed.
- Migrating old data: Messages associated with a book are moved to the corresponding book's main dialogue (one per book, with an ID consisting of the old ID plus the first 12 digits of the book number, the status and title remain the same, renumbered sequentially starting from 1, the `message_id` remains unchanged, so `edited_from`, the branching point of sub-dialogues, and the origin message of memories do not need to be modified); messages not associated with a book remain in the original global dialogue (the numbering remains unchanged, leaving gaps); sub-dialogues follow the message they branch from; if there is no branching message, the sub-dialogue is associated with the book it is open in; the conclusion card (`side_summary`, which does not contain book information) for the sub-dialogue follows it; the origin message for memories follows the origin message; the compressed summaries for migrated dialogues are invalidated (because messages from multiple books are mixed together), and will be recompressed based on the remaining messages in the future.
- Endpoint: The `POST /ai/ask-conversations/main` endpoint accepts a request body that can optionally include `{document_id?}`. If `document_id` is provided, it either retrieves or creates the book; if it is not provided, it defaults to the global dialogue (this change only affects the backend and does not change the frontend). The old backend request body uses `deny_unknown_fields`, so providing `document_id` will result in a `400` error. Therefore, the frontend and backend need to be updated together. The `GET /ai/ask-conversations` endpoint now includes a `document_id` parameter for filtering.
- Context, compression, sub-dialogues, and edits are calculated per dialogue and do not need to be changed. After the main dialogue is organized by book, the most recent rounds of context will naturally only include messages from that book.

## Verification

- New tests: Each book has one active main conversation, and a global conversation that is independent and can be archived and reopened on a per-book basis. Deleting a book first archives it. Migration splits the old global main conversation into individual conversations for each book.
(Two books + messages without a book association + sub-conversations and conclusion cards + memories + compressed summaries). The endpoint supports both versions with and without a `document_id`. Books that don't exist return a 404 error, unknown fields return a 400 error, and filtering is done on a per-book basis.
- `retainpdf db-snapshot dump|diff` on a real library replica (dumped once for the main branch and once for each branch): Only the conversations have changed – the original global main conversation, which contained 18 messages, has been split into the main conversations of two books (16 messages and 2 messages respectively). The original conversation now has 0 messages and remains open. The other 872 conversations remain unchanged.

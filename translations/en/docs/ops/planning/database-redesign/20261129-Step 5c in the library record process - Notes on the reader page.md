> English translation of [docs/ops/planning/database-redesign/20261129-书库条目第5c步：阅读页笔记.md](../../../../../../docs/ops/planning/database-redesign/20261129-书库条目第5c步：阅读页笔记.md). The Chinese original is authoritative.

# Library Item, Step 5c: Reading Page Notes (2026-11-29)

## Background

The frontend session request (user on 2026-11-29, determined in the frontend session, see `docs/ops/planning/reader-ask/20261129-用户定：笔记存库.md`):
- "Save as note" under AI responses: either save the selected segment or the entire entry.
- Right-click "Add Note Here".
- The note is pinned to the corresponding page in the library, and can be listed in the lower-left corner.

This needs to be stored in the backend. The user, in the backend session, decided to **implement this according to the library item specification**: notes are step 5c of the [library item model](20261121-Library%20Entry%20Model.md).

## How to Store

- **Main Table:** Each note is a row in the `library_items` table, with `item_type = 'note'`, and `parent_item_id` linked to the book's document item (and linked to the same book as the PDF file item). The `owner_user_id` is linked to the book. This allows for direct use of tags, collections, recycle bin, and item associations.
- **Sub-table** `item_notes` (database v48): one row per note:

| Column | Description |
|---|---|
| `item_id` | Primary key, foreign key to `library_items` (deletion of the item also deletes this) |
| `file_id` | The book (the `document_id` in the API), foreign key to `item_files`; deletion of the book also deletes this (a trigger also deletes the corresponding row in the main table, preventing orphaned entries) |
| `pane` | `source` / `translated` |
| `page` | Page number, starting from 1 |
| `translation_version_id` | The version of the translation to which the note is pinned (nullable; becomes null if the version is deleted) |
| `block_id` | Block ID of that section (nullable) |
| `point_x`, `point_y` | Position within the page, as a percentage of the total page area (0-1, nullable; either both are present or neither is) |
| `quote_exact` | The selected text (nullable string) |
| `body` | Plain text in Markdown format |
| `source_conversation_id`, `source_message_id` | From which conversation and message was this note saved (nullable; becomes null if the conversation is deleted) |

- Location follows the unified anchor point in the [state description](../state-management/20261126-State-Review-Library-and-User-Data.md), section 8.1, item 3: document page number + quote is the primary identifier; block ID and translation version are secondary information.
- For this implementation, only `quote_exact` is stored. Context before and after the quote (`prefix` / `suffix`) will be added as columns later when needed.
- **Deletion to Recycle Bin:** The API deletion sets the `deleted_at` field for the row in the main table, and the item no longer appears in the list; the recycle bin is cleared afterwards. Deleting a book also deletes the entire book, including its notes.
- **Synchronization:** Notes are not synchronized across multiple devices in this version. The synchronization trigger for the main table previously treated each row as a book (type `document`), but this has been changed to skip `item_type = 'note'`.

## API (Contract `reader-notes.v1`)

| Method | Address | Description |
|---|---|---|
| `GET` | `/api/v1/documents/{document_id}/notes` | Notes for this book, sorted by page, vertical coordinate within the page, and creation time. |
| `POST` | `/api/v1/documents/{document_id}/notes` | Creates a new note. |
| `PATCH` | `/api/v1/documents/{document_id}/notes/{note_id}` | Modifies the content and position (only modifies values that are provided). |
| `DELETE` | `/api/v1/documents/{document_id}/notes/{note_id}` | Deletes (moves to recycle bin). |

`signed`, `by(web)`: In a multi-user environment, searches based on the book's ownership (same as question records). If the `note_id` does not belong to this book, it returns 404.

A note (returned):

```json
{
"note_id": "note-20261129-…",
"document_id": "…",
"pane": "translated",
"page": 12,
"translation_version_id": "tv-…",
"item_id": "p012-b0003",
"point": {"x": 0.42, "y": 0.31},
"selected_text": "……",
"body": "Markdown content",
"conversation_id": "conv-…",
"message_id": "msg-…",
"created_at": "…",
"updated_at": "…"
}
```

Request body for creation: `pane`, `page`, and `body` are required. `translation_version_id`, `item_id`, `point`, `selected_text`, `conversation_id`, and `message_id` are optional.
Request body for modification: Only modify `body`, `pane`, `page`, `translation_version_id`, `item_id`, `point`, and `selected_text` if they are provided. Setting `translation_version_id`, `item_id`, or `point` to `null` will clear those values.

Validation:
- `pane` must be one of two values. `page` starts from 1. The x and y values in `point` must be between 0 and 1.
- The content cannot be empty, and the maximum length is 20,000 characters. The maximum length of the selected text is 4,000 characters.
- The translation version must belong to this book. If the conversation or message is not in the database, it is treated as not provided.
- A book can have a maximum of 2000 notes.

## Not implemented yet

Learning cards, favorites (to be determined by the user later); full-text search of notes, export, tags, and synchronization (to be implemented later in 5c). {document_id} {document_id} {document_id} {note_id} {document_id} {note_id}

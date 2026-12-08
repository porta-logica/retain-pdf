> English translation of [docs/api/13-书库/06-阅读页笔记.md](../../../../../docs/api/13-书库/06-阅读页笔记.md). The Chinese original is authoritative.

# Reader Notes

Since 2026-11-29 (database v48, library entry model step 5c). A note on the reader page is pinned to one spot on a book page: "存成笔记" (Save as note) under an AI answer (if a passage is selected, that passage is saved, otherwise the whole answer),
or "在这里记一笔" (Make a note here) in the right-click menu. Contract `reader-notes.v1` (`@retainpdf/contracts/reader-notes`). For the design see
[Library entries step 5c: reader notes](../../ops/planning/database-redesign/20261129-Step%205c%20in%20the%20library%20record%20process%20-%20Notes%20on%20the%20reader%20page.md).

| Method | Path | Description |
|---|---|---|
| `GET` | `/documents/{document_id}/notes` | This book's notes, ordered by page, vertical position within the page (notes without a position go last on their page), and creation time; notes in the recycle bin are not listed |
| `POST` | `/documents/{document_id}/notes` | Add a note |
| `PATCH` | `/documents/{document_id}/notes/{note_id}` | Change the body or the position |
| `DELETE` | `/documents/{document_id}/notes/{note_id}` | Delete (moves to the recycle bin) |

The path prefix `/api/v1` is omitted. All are `signed` (in multi-user mode, checked against the book's owner, the same as Q&A history); successful responses are wrapped in `{code, message, data}`.

## A note

```json
{
  "note_id": "note-20261129-…",
  "document_id": "…",
  "pane": "translated",
  "page": 12,
  "translation_version_id": "tv-…",
  "item_id": "p012-b0003",
  "point": {"x": 0.42, "y": 0.31},
  "selected_text": "选着的那段",
  "body": "Markdown 正文",
  "conversation_id": "conv-…",
  "message_id": "msg-…",
  "created_at": "2026-11-29T…",
  "updated_at": "2026-11-29T…"
}
```

(Example values: `"选着的那段"` = "the selected passage"; `"Markdown 正文"` = "Markdown body".)

| Field | Description |
|---|---|
| `note_id` | Note ID, which is also its entry ID in the library's main table |
| `pane` | `source` original / `translated` translation |
| `page` | Page number, starting at 1 (page numbering of the original PDF) |
| `translation_version_id` | When pinned to the translation, which translation version; `null` if none or if the version was deleted |
| `item_id` | Block ID of that block; `null` if none |
| `point` | Position within the page, as a fraction of the whole page (0–1); `null` if none |
| `selected_text` | The selected text; empty string if nothing was selected |
| `body` | Body, in Markdown |
| `conversation_id`, `message_id` | Which conversation and which message it was saved from; `null` if written by the user directly or if the conversation was deleted |

## Create, update, delete

- **Create** (`POST`): `pane`, `page`, `body` are required; `translation_version_id`, `item_id`, `point`, `selected_text`, `conversation_id`, `message_id` are optional.
- **Update** (`PATCH`): only the given fields among `body`, `pane`, `page`, `translation_version_id`, `item_id`, `point`, `selected_text` are changed;
  passing `null` for `translation_version_id`, `item_id`, `point` clears them. `updated_at` is set to now.
- **Delete** (`DELETE`): moves the note to the recycle bin (writes `deleted_at` in the library's main table); it no longer shows up in the list and can no longer be updated or deleted; returns `{"note_id": "…", "deleted": true}`. Emptying the recycle bin comes later.
- Deleting a book deletes its notes too. Notes are not part of multi-device sync in this version.

## Validation and errors

| Case | Response |
|---|---|
| `pane` is not one of the two values, `page` is less than 1, `point` is outside 0–1, the body is empty or longer than 20,000 characters, the selected text is longer than 4,000 characters, an ID contains characters other than `-_.:`, the request has unknown fields | `400` |
| `translation_version_id` does not belong to this book | `400`, `error.details.reason = translation_version_not_in_document` |
| `conversation_id`, `message_id` not in the database | Treated as not given (stored as `null`) |
| No such book; the note is not on this book, or is in the recycle bin | `404` |
| The book already has 2000 notes (not counting the recycle bin) | `409`, `error.details.reason = note_limit`, `details.limit = 2000` |

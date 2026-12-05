> English translation of [docs/api/13-书库/02-合集标签与检索.md](../../../../../docs/api/13-书库/02-合集标签与检索.md). The Chinese original is authoritative.

# Collections, Tags, and Search

See the following API documentation for collections: [Collection API](../00-API%20Index/15-Collections.md), tags: [Tag API](../00-API%20Index/16-Tags.md), and books: [Book API](../00-API%20Index/14-Books.md).  The `/search` endpoint is also relevant.
Field names and data structures adhere to the contract defined in [`library-documents.v1.schema.json`](../../../../../contracts/library-documents.v1.schema.json).
For requests with unrecognized fields in the request body, a `400` error will be returned.  Search and relationship endpoints only return persistent IDs and safe projections.  Clients should not treat local file paths as resource identifiers.

## Collections

Collections are folders used to group books. In version 1, collections are structured in a flat hierarchy.

```http
POST   /api/v1/collections                       {"name": "…", "parent_id": null}
GET    /api/v1/collections
PATCH  /api/v1/collections/{collection_id}       {"name": "…", "sort_order": 3}
DELETE /api/v1/collections/{collection_id}
POST   /api/v1/collections/{collection_id}/documents               {"document_ids": ["…"]}
DELETE /api/v1/collections/{collection_id}/documents/{document_id}
```

- The `GET` endpoint returns a list of collections `{collections: [...]}` without pagination, sorted by `sort_order` and then by creation time. Each collection includes the following fields: `collection_id`, `name`, `parent_id`, `sort_order`, `created_at`, and `document_count`.
- The `name` field is required (`400` if empty). When creating a collection, you can optionally specify a `parent_id` (this is not supported on the client side).  The `PATCH` endpoint only accepts `name` and `sort_order`.  Specifying a `parent_id` in a `PATCH` request will result in a `400` error (this behavior was implemented on 2026-10-22; previously, it would pass but have no effect).
- Deleting a collection only removes the collection itself; the books within the collection are not affected.  The corresponding directory `<data_directory>/collections/<id>/` is also deleted. If deleting the directory fails, an error is logged, but the deletion operation still succeeds.
- To add a book to a collection: if the book does not exist, a `404` error is returned. If you try to add the same book multiple times, the operation is idempotent (no error is returned, and the document count is not incremented). If the collection does not exist, a `404` error is returned.
- To get a list of books in a collection, use the following endpoint: `GET /documents?collection_id=…` (see [Books and Documents](01-Books%20and%20Documents.md#书列表)).
- The Agent workspace for collections (`POST /collections/{collection_id}/agent-workspace`) was deprecated and removed on 2026-11-03, along with RetainPDF's AI features.

## Tags

Starting on 2026-11-21 (only adding functionality), a tag can be applied to multiple books, and a book can have multiple tags.  Tags with the same name (case-insensitive, ignoring leading/trailing whitespace) are considered duplicates and only one will exist. The tag ID is derived from the name, and tags created on different devices with the same name will be synchronized to become the same tag.

```http
GET    /api/v1/tags                                → {tags: [{tag_id, name, color, document_count, created_at, updated_at}]}, sorted by name
POST   /api/v1/tags                {"name": "…", "color": "#RRGGBB"}   Returns the existing tag if a tag with the same name already exists
PATCH  /api/v1/tags/{tag_id}       {"name": "…", "color": "…"}
DELETE /api/v1/tags/{tag_id}                       → {tag_id, deleted: true}, removes the tag from all books it is applied to (the books themselves are not affected)
PUT    /api/v1/documents/{document_id}/tags        {"tag_ids": ["…"]}   Sets the tags for a document to the specified IDs. An empty array removes all tags; returns the updated document.
GET    /api/v1/documents?tag_id=…                  Returns a list of documents with the specified tag
```

- The `name` field must be between 1 and 64 characters long after removing leading and trailing whitespace (`400` if empty or too long). The `color` field must be in the format `#RRGGBB`. An empty string or missing value indicates that no color should be set. Other formats will result in a `400` error.
- A `409` error is returned if the `PATCH` request attempts to rename a tag to a name that is already in use. A `404` error is returned if the tag or any of the documents being modified do not exist.

## Full-Text Search

```http
GET /api/v1/search?q=光学光谱&limit=20[&document_id=…]
```

This endpoint searches the **full text** (original and translated text) and is used for full-text search in readers. To search only by book title or filename, use `GET /documents?q=`.

The response includes the following: `{query, hits, limit, has_more}`. Each hit includes:

| Field          | Description                                                                                                                                 |
|----------------|---------------------------------------------------------------------------------------------------------------------------------------------|
| `document_id`, `job_id`, `page_idx`, `block_id` | Anchor points: `job_id + page_idx + block_id` represents the document's location in the reader.                                                        |
| `source_snippet`, `translated_snippet`    | Snippets of the matching text, with the matching words enclosed in `[...]`. The client can use this to highlight the matching text.                                 |
| `document_page` | The page number of the snippet within the entire book (starting from 1; added on 2026-11-03). If the task record is not available, this value is `null`. |

- `page_idx` (starting from 0) is the local page number used by the indexing task. For books with segmented translations, the page numbers may differ. To get the correct page number for reading, use the reading task endpoint: `/documents/{id}/reading` (merged tasks use the page numbers of the entire book, so subtract 1: `document_page - 1`).  If you are directly accessing the task using the `job_id`, use the `page_idx`.
- The `q` parameter can be of any length (queries with 3 or more characters use the full-text index; shorter queries use fuzzy matching).
- Only the `q` and `limit` parameters are accepted. Other parameters will result in a `400` error. The default value for `limit` is 20, and the allowed range is 1 to 100. Values outside this range will result in a `400` error (before 2026-10-22, this was silently ignored).  There is no `offset` parameter. The `has_more` flag indicates whether there are more results available; to retrieve more results, increase the `limit` value.
- When a task is deleted, its corresponding entry in the full-text index is also removed, and the index is rebuilt based on the remaining successful tasks for that book.
- **Which translation is used in the index?** (starting on 2026-11-24): The translation used in the index follows the same rules as the reading endpoint `GET /documents/{id}/reading`—if a book has a selected translation, that translation is used (including the corresponding source translation, with the source version displayed underneath). If no translation is selected, the system automatically selects the latest translated version for each page (hidden versions are not included in the automatic selection). If a translation is selected but no translation task is available for a particular page, the original text is returned. Previously, the system always used the latest translation for each page, regardless of the selected version.
- **When is the index updated?** The index is rebuilt immediately when a task is completed or deleted. When a translation is modified (`PATCH /jobs/{id}/translations/{item_id}`), a translation version is switched or hidden, or changes are synchronized from another device, the background process rebuilds the index (changes to translations and version switches trigger an immediate rebuild, typically within a few seconds; synchronized changes are processed periodically, with a default interval of 60 seconds, see [Book Folders · Auto Refresh](05-Book%20Folders.md#自动刷新)). Previously, these three situations did not trigger an index update, so the index might contain outdated translations.

## Deprecated Features

- Collections: The `/api/v1/favorites…` endpoint for managing favorites was completely removed on 2026-09 (returning a `404` error).
- Assets: The `POST /api/v1/assets` and `GET /api/v1/assets/{asset_id}` endpoints for managing assets (previously used for saving screenshots) were removed on 2026-10-19.
- Collection Agent Workspace: See the description above.
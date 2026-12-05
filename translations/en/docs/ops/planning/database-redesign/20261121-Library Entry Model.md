> English translation of [docs/ops/planning/database-redesign/20261121-书库条目模型.md](../../../../../../docs/ops/planning/database-redesign/20261121-书库条目模型.md). The Chinese original is authoritative.

# Library Item Model

2026-11-21. Following up on [Overall Design of the Database System](20261120-Overall%20Database%20Redesign%20Plan.md). Users have requested the addition of **notes, bibliography management (like Zotero), and highlighting**. They also want the ability to install **plugin features** (see [Installable Plugin Architecture](../plugin-architecture/20261121-Installable-Feature-Plugins.md) for details) and are asking if the database should be structured as "a main table + multiple tables".

## User Requirements

*   The library should be redesigned using a "**main item table + detailed sub-tables for each type**," following the Zotero approach.
*   **Maintain the MIT license:** Zotero uses AGPL-3.0, but we only need to borrow its data model, field definitions, and import/export formats. **Do not copy any code**.
*   Implement steps 1-4 of the overall design (on the task side) as planned. Change **step 5 (the library)** to follow the structure defined in this document instead of simply "adding book titles to a table." This avoids needing to redesign the system again when adding notes.
*   Plugins should be able to install and uninstall features, and the library needs to provide a space for plugins to store data.

## A Clear Distinction: User-Created vs. Program-Generated

| | User-Created (Library) | Program-Generated (Tasks) |
|---|---|---|
| **What it is** | Bibliographic information, notes, highlights, tags, folders, plugin data | Tasks, artifacts, progress events, checkpoint resume records |
| **Size** | Small | Large (currently, 512MB of the database is mostly this) |
| **If lost** | **Irrecoverable** | Can be recreated |
| **Synchronization** | Must be synchronized across devices, merging fields | Currently synchronized, but can be optimized to only synchronize results in the future |
| **Cleanup** | Only deleted by the user, moved to the recycle bin | Automatically cleaned up based on retention policies |

Consider the table structures, synchronization, and backup strategies separately. In the future, the library could be split into a separate database file (small, fast backup, and allows rebuilding the task database if it's corrupted). **This document will not include this split for now**, but ensure that the library tables do not depend on the task tables. The decision to split or not will be made after step 5 is completed. The library should only be associated with the original file's content fingerprint (see below).

## What We're Borrowing from Zotero

Zotero's database structure: Books, notes, attachments, and annotations are all represented as a single row in the `items` table, with a type and parent item. Bibliographic fields, authors, note content, attachments, and annotations each have their own sub-tables. Tags, folders, links, the recycle bin, and synchronization versions are the same for all types. Key aspects to borrow include:

1.  **Bibliographic information and PDF files are separate entries:** A single citation can exist without a PDF (imported from Zotero/BibTeX), a PDF can be attached to a citation, or it can exist independently. **Annotations are attached to the PDF attachment, not the citation itself.** Our current `documents` structure combines these two, using the PDF's SHA256 hash as the `document_id`. We must separate these when adding bibliography management functionality.
2.  **Authors are in a separate table** (surname, given name, role, order), not a JSON blob. This is necessary for author-based searches and generating citation formats.
3.  **Tags and folders are applicable to all types.** The recycle bin is a "deleted_at" column, and items are only truly deleted when the recycle bin is emptied.
4.  **Annotations are stored as a whole block** (page number + bounding box coordinates), along with the cited text. A sorting key is used for listing.

**What we are NOT borrowing:** The "attribute-value" three-table structure for bibliographic fields (`itemData`/`fields`/`itemDataValues`) in Zotero. This structure is flexible but difficult to query and modify, which is what we are trying to improve. Instead, we will use **common fields as columns + store the remaining fields as a single JSON blob (CSL-JSON)**. This allows us to read the entire JSON blob when exporting citations, adhering to the principle of "use JSON for storing large blocks of data." Note content in Zotero is stored as HTML, while we will store it as **Markdown**.

## Target Structure

```text
library_items              Main table: one row per item
├─ item_references         Bibliographic information (common fields as columns) + CSL-JSON for remaining fields
│  └─ item_creators        Authors, editors, etc. (order, role, surname, given name)
├─ item_files              File attachments: PDFs, etc. (content fingerprint, filename, size, page count, storage path)
│  └─ (Tasks, translation versions, full-text index linked by content fingerprint)
├─ item_notes              Note content (Markdown)
├─ item_annotations        Highlights / annotations (attached to file attachments)
├─ tags / item_tags        Tags
├─ collections / collection_items   Folders (can contain any item)
├─ item_relations          Relationships between items
└─ plugin_data             Plugin-specific data (can be attached to items)
```

### `library_items` (Main Table)

| Column | Description |
|---|---|
| `item_id` | Randomly generated ID (not using content SHA256 as the ID; content fingerprint is a column in file attachments) |
| `item_type` | `reference` / `file` / `note` / `annotation`. For plugins, use `plugin:<plugin_id>/<type>`. `CHECK` constraint ensures only built-in types and plugin prefixes are allowed. |
| `parent_item_id` | Parent item: PDFs are attached to citations, notes are attached to citations or PDFs, annotations are attached to PDFs; null for top-level items. Foreign key; cascade deletion on parent item. |
| `created_at`, `updated_at` |  |
| `deleted_at` | Timestamp when the item is moved to the recycle bin; null if the item is active. |
| `owner_user_id` | Preserved for multi-user compatibility. |

Synchronization is done on a per-item basis: A single item (main table row + its sub-tables) is a synchronization entity, using the current field-by-field merging synchronization mechanism.

### Detailed Sub-Tables

*   **`item_references`**: `item_id`, citation type (CSL's `article-journal`, `book`, `thesis`, etc.), title, short title, original date and year (for searching), journal/book title (container title), volume, issue, page numbers, publisher, DOI, ISBN, URL, language, abstract, `extra_csl_json` (remaining CSL fields as a single JSON blob), source of title, and whether the title is locked (current `document_title_state`).
*   **`item_creators`**: `item_id`, order, role (author, editor, translator), surname, given name, or full name (for organization authors).
*   **`item_files`**: `item_id`, `content_sha256` (**same as the current `document_id`**), original filename, size, page count, storage path (relative path in the data directory), reading status, last opened timestamp, chosen translation version (`chosen_version_id`, null if automatically selected, replaces `translation_version_choices` and `documents.active_*`). Only one file entry can have a specific content fingerprint (unique index).
*   **`item_notes`**: `item_id`, Markdown content, title (calculated from the first line of the content for use in lists).
*   **`item_annotations`**: `item_id` (parent item must be a file attachment), type (highlight, underline, comment, selection box), color, comment (Markdown), **location** (single JSON block: page number + bounding box coordinates), **citation** (selected original text + a few characters before and after), **original text block ID** (just a hint, will change after re-identifying the layout), sorting key (page number + vertical coordinate for listing), and which side it's on (`source` original text / `translation` translated text + translation version; default is original text, see "Requirements").
*   **`tags` / `item_tags`**: Tag name, color; a many-to-many relationship between items and tags.
*   **`collections` / `collection_items`**: Folders can be nested; members can be any type of item.
*   **`item_relations`**: Subject item, relationship type, object item (`related`, `cites`, `derived_from` - e.g., a note derived from a highlight).
*   **`plugin_data`**: `plugin_id`, `item_id` (nullable: for plugin-specific global data), key, value (single JSON blob), update timestamp. Plugins can only read and write data associated with their own plugin. When a plugin is uninstalled, its data is by default preserved; users can choose to delete the data along with the plugin. Synchronization: The plugin manifest declares whether the data needs to be synchronized.

### How it Connects to the Task Side

*   Tasks, translation versions, and full-text indexes (`blocks_fts`) are linked to the `item_files` table using the **original file content fingerprint** (`content_sha256`, the current `document_id`). They do not directly point to citation items. This ensures that changes to citation information or attaching a PDF to a different citation do not affect translations.
*   The existing API uses `document_id` to query for citations: `document_id` continues to be the PDF's content fingerprint. The database layer constructs a `DocumentRecord` from `item_files` + parent citation (`item_references`), **without changing the API**.
*   Upload records (`uploads`) record "what file was uploaded," and are either added to `item_files`' source information or stored in a separate `document_uploads` table (step 5a will determine).

### Mapping Existing Tables

| Existing | Migration To |
|---|---|
| `documents` row | One `reference` item (title, author, year, DOI) + one `file` item attached to it (filename, size, page count, reading status) |
| `documents.authors_json` | One row in `item_creators` per author |
| `document_title_state` | `item_references`'s source of title and whether it's locked |
| `document_metadata_suggestions` | Rename to `item_title_suggestions`, pointing to the citation item |
| `translation_version_choices`, `documents.active_job_id`, `active_version_id` | `item_files.chosen_version_id` |
| `collection_documents` | `collection_items` (members are citation items) |
| `uploads` | Will be determined in step 5a (see above) |
| `glossaries` | Remains unchanged (glossaries are not library items) |

## Breaking Down Step 5 into Sub-Steps

Steps 5a and 5b will involve refactoring the existing code (without changing the API), while steps 5c and later will be **new features** (with new APIs and frontends). Each step will be in its own branch and merged separately.

| Step | Description | API |
|---|---|---|
| 5a | Main table + citation + author + file attachment; existing book data will be migrated to "citation + PDF" entries; task and translation versions will be linked to content fingerprints; synchronization types will be changed to item-based | No changes (comparison with existing `document`, `upload`, and `list` endpoints) |
| 5b | Tags and folders will be applicable to any item, recycle bin, and item relationships | No changes + new API for tags |
| 5c | Notes: create, modify, delete, attach to citation or PDF, full-text search | New API |
| 5d | Highlights and annotations: display page markers on the original text, lists, jump to annotations, export as notes | New API (requires frontend coordination for the reading page) |
| 5e | Bibliography management: import/export BibTeX/RIS/CSL-JSON, import user's `zotero.sqlite` database, generate citations (using Rust's `hayagriva` + CSL style sheets, verify licenses before integration) | New API |
| 5f | Plugin data table + plugin registration table (along with step Q on the plugin side) | New API |

## Requirements

1.  **Where should annotations be placed: on the original text or the translated text?** The preference is to place annotations **only on the original text** (for stability and to avoid losing them during re-translations). When displaying the translation in the reading view, the annotations should be mapped to the corresponding position. We need to decide if users should be allowed to directly annotate the translated text, in coordination with the frontend team.
2.  **Should the library be split into a separate database file?** The preference is to postpone this decision until after steps 5a and 5b are completed, and the size of the library is measured.
3.  **How should upload records be handled?** Either add them to the file attachment information or store them in a separate `document_uploads` table (since a single file can be uploaded multiple times for different books). Determine which approach is used in the existing code and which is more suitable.
4.  **Should translation versions be synchronized?** Currently, `translation_versions` are not part of the synchronization types (they are on the task side). Verify whether this is intentional or an oversight.
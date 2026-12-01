> English translation of [docs/api/13-书库/05-书文件夹.md](../../../../../docs/api/13-书库/05-书文件夹.md). The Chinese original is authoritative.

# Book Folder

Export the book collection to Markdown format and place it in the `<data directory>/books/` directory. This allows AI (Claude Code, Codex, Gemini CLI, etc.) to directly open, read, and grep the files.
See the interface list at [Interface Directory · Book](../00-interface-directory/14-book.md). See the planning directory `docs/ops/planning/ai-data-access/` ("How AI can access book data") for the overall plan and subsequent steps.

This folder is **derived**: You can delete and re-export it at any time. It is not synchronized or backed up; each device generates its own copy. The files within this folder are read-only; any changes will be overwritten during the next export.

## Export

```http
POST /api/v1/book-folder/export
{"document_ids": ["…"]}
```

- `document_ids`: If not provided or empty, export the entire book collection and remove the folders of any books that are no longer in the collection. If provided, only export the specified books.
- Returns `400` for unrecognized fields in the request body.
- Not available in the multi-user version (`404`).
- Command line: `retainpdf books export [--document <book_id>]...` (the backend must be running).
- Response:

```json
{
  "root": "/…/data/books",
  "documents": 12,
  "exported": 3,
  "unchanged": 8,
  "empty": 1,
  "removed": 0,
  "failed": [{ "document_id": "…", "message": "…" }]
}
```

| Field     | Meaning                                                              |
|-----------|----------------------------------------------------------------------|
| `exported` | Books that have been rewritten.                                    |
| `unchanged`| Books that are the same as the last export (determined by source fingerprint, without reading the content). |
| `empty`     | Books with no exportable content (not yet recognized); listed only in `library.md`. |
| `removed`   | Removed folders: old folders left behind when a book is deleted or the book title is changed, folders with no content. |
| `failed`    | Books that failed to export and the reason for the failure; other books are exported normally. |

Generating a merged reading directory (same pipeline as the reading entry point) may take some time, especially for large collections.

### Automatic Refresh

**After the initial export** (when the `<data directory>/books/` directory exists), the backend automatically keeps it up-to-date. The backend periodically checks (default: 60 seconds) the book collection's database against the database timestamp of each book.
Books that have changed will be re-exported (only the `meta.json` timestamp is updated if the source fingerprint has not changed). Folders are deleted if books are removed, and `library.md` is rewritten if the book metadata changes.

- The timestamp check only queries the database, not the files: It checks for successful tasks (ID, completion time), registered translation revisions, translation versions (source version, hidden, included tasks), and the current version of the book selected. Book titles, authors, page numbers, tags, and collections are also included. Tasks that are running or have failed are not considered.
- Changes to translations, switching or hiding translation versions immediately trigger a check (after a short delay of 2 seconds to merge consecutive changes). Changes to book titles, tags, and collections, as well as the completion of recognition and translation tasks, will be synchronized with other devices periodically.
- If a book has not been exported, no action is taken (the user's `books/` directory is not created, and this overhead is avoided). To remove this directory, simply delete the entire `books/` directory.
- The period is set by the environment variable `RUST_API_LIBRARY_REFRESH_SECS` (default: `60`). Setting it to `0` disables the automatic refresh of the book folder and only updates the full-text index when tasks are completed or deleted.
- Only the API process writes to the `books/` directory (tasks are also finalized in the `jobs` process). The check compares the database, regardless. The export interface and the check do not write at the same time.
- The same check is also responsible for the full-text index: If the main text portion of the timestamp changes, the index for that book is rebuilt using the selected translation version for all users, regardless of whether they have a `books/` directory (see [Full-Text Search](02-collections-tags-and-search.md#full-text-search)).

You can still manually trigger the export interface to force a refresh or to create the `books/` directory for the first time.

## Directory Structure

```text
books/
  README.md                  Instructions for AI
  library.md                 Book catalog: book title, author, tags, collections, content (original text + translation / original text only / none), folder
  <book_title>-<first_8_characters_of_book_id>/
    meta.json
    toc.md                   Table of contents: heading → page number → text/file: line number
    text/NN-<chapter_name>.md    Main text
    source.pdf               Link to the original PDF
```

- Folder name: Only letters and numbers (including Chinese characters) are allowed in the book title. All other characters are replaced with hyphens. The folder name must be no more than 48 characters long, followed by the first 8 characters of the book ID. If the book title changes, the folder name is also updated. Old folders are removed during the next export.
- If a link cannot be created for `source.pdf` (e.g., due to Windows permissions), do not include it. In the `meta.json` file, set `source_pdf` to the path of the original PDF and `source_pdf_linked: false`.
- Images are not copied. The address of Markdown images is written as a relative path to the `text/` directory (pointing to the OCR images in the data directory). Absolute paths are used for images that are not in the data directory.

### Which Version to Read

The same rules apply as for the reading entry point [`GET /documents/{id}/reading`](01-book-and-document.md): The current translation version of the book is displayed. If no version has been selected, the latest version is automatically displayed (page by page). For multiple-range translations, the merged result is displayed. For pages that have not been translated and for books with no available translation, the original text is displayed from the most recent successful OCR task.

### Main Text

The main text is divided into files based on top-level headings (the highest-level heading that appears at least twice). Each file should not exceed 200KB. If a file exceeds this limit, a new file is created starting from the next section. Books without headings are divided by size, and the filename uses the starting page number (e.g., `01-p1.md`). The first line of each file is `# Book Title · Page x–y`.

Each section:

```markdown
<!-- p012-b0034 job=20261101093000-ab12cd page=12 -->
The entropy of an isolated system never decreases.

> 孤立系统的熵永不减少。
```

- The original text is followed by the translated text, which is presented as a block quote (`>`). If a block is not translated, only the original text is displayed. Headings are written as `## Original Title | Translated Title`.
- Headers, footers, and page numbers (`sub_type` is `page_number`, `header`, `footer`, `page_header`, `page_footer`, etc.) are not exported.

### Anchors

`<!-- <item_id> job=<task> page=<page_number> -->`:

- `job` is the **actual task** that created this section. `item_id` is the ID of this section within that task. The prefix page number is the task's local page number—consistent with the full-text search (`/search`) `job_id` and `block_id`. For merged reading, the virtual task (`merged-…`) changes the page number to the book's overall page number, and it is read-only. During export, it reverts to the source task according to the merge plan.
- `page` is the page number of the entire book and is displayed to the user.
- The block number will change after re-recognition. When referencing a block, in addition to the "book ID + task + block ID", a small snippet of the original text is stored. If there is a mismatch, the original text is used to find the correct block.
- To jump to the reading page: `reader.html?job_id=<reading_task>&page_idx=<page - 1>&block_id=…`. The reading task is obtained from `GET /documents/{id}/reading`.

### meta.json

```json
{
  "format_version": 1,
  "document_id": "…",
  "title": "…",
  "authors": ["…"],
  "page_count": 320,
  "reading": { "job_id": "merged-…", "merged": true, "contributing_job_ids": ["…"], "version_id": null },
  "source_only_job_id": "…",
  "sources": [{ "job_id": "…", "regions_fingerprint": "…", "role": "reading" }],
  "fingerprint": "…",
  "change_stamp": "…",
  "generated_at": "…",
  "source_pdf": "/…/uploads/…/book.pdf",
  "source_pdf_linked": true,
  "files": [{ "path": "text/01-Introduction.md", "first_page": 1, "last_page": 18 }]
}
```

- `reading`: The ID of the task being used for reading (same as the reading entry point). If no translation is available, it is set to `null`.
- `source_only_job_id`: The ID of the task that added the original text. This is only present if the original text has been added.
- `fingerprint`: The source fingerprint (format version, book title, author, page count, translation version, original text path, participating tasks, and their block fingerprints). This is not rewritten if it is the same as the previous version.
- `change_stamp`: The database timestamp for this book at the time of export (see "Automatic Refresh" above). The backend uses this to check for changes.
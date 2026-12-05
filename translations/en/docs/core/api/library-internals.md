> English translation of [docs/core/api/library-internals.md](../../../../../docs/core/api/library-internals.md). The Chinese original is authoritative.

# Library, Credentials, Glossary: Internal Design

For external API usage, see `docs/api/`: [Books and Documents](../../api/13-Library/01-Books%20and%20Documents.md), [Collections, Tags, and Search](../../api/13-Library/02-Collections,%20Tags,%20and%20Search.md),
[Metadata Suggestions](../../api/13-Library/03-Metadata%20Suggestions.md), [Fonts and Runtime Resources](../../api/13-Library/04-Fonts%20and%20Runtime%20Resources.md),
[Credentials](../../api/14-Credentials/01-Credentials.md), [Glossary](../../api/04-Translation/03-Glossaries.md). This document outlines the implementation details and the reasoning behind the design choices.
The original content was located in `backend/api/docs/api-spec/credentials.md`, `document-metadata.md`, `jobs-document-history.md`, and `glossaries.md`.
(2026-11-24: Moved usage instructions to `docs/api/`. Implementation details remain here).

## Credential Vault

The code for reading and writing credentials is located in the `backend/packages/retainpdf-providers/src/credentials/` package. The file format includes version information, limits, paths, naming conventions, and security checks performed before reading.
This information is defined only once in `backend/packages/retainpdf-data/src/credentials.rs`. The key used by the task runtime is shared to avoid inconsistencies in reading and writing formats between different components.

- Location: `<data_directory>/secrets/credentials.json`, format: `retainpdf_credential_vault_v1`.  The file contains a `revision` field at the library level and a `credentials` table. Each credential entry includes:
  `kind`, `provider`, `label`, `secret`, `revision`, and `managed_by` (only inline keys imported during job import are marked as `legacy_job_import`). A timestamp is also included.
- Maximum file size: 256 KiB. Maximum secret size: 8192 bytes. Before reading, checks are performed to ensure that the file is not a symbolic link, a regular file, or too large. On POSIX systems, the file must have permissions `0600` (readable only by the owner). The directory must have permissions `0700`, and the file must have permissions `0600`.
- Writing: Atomic replacement. On POSIX systems, a private file lock (`.credentials.lock` using `flock`) is acquired to ensure serial access from different backend processes. Before a successful write, the replacement file and its parent directory are flushed to disk using `fsync`. On other platforms, only process-level locks and atomic replacement are used.
- File I/O, process-level and cross-process locks, `fsync`, and SQLite reference counting during deletion for the five interfaces are performed in a blocking thread (`spawn_blocking`) to avoid blocking the asynchronous worker threads.
- New credential ID: `cred_<16-digit hexadecimal random number>`.
- Revision number: Each credential entry has its own `revision` number, and the library also has a library-level revision number. Updating a credential only increments the revision number of that specific entry, preventing conflicts with other credentials (e.g., another OCR credential). The library-level revision number is reserved for old clients and for creating or deleting credentials.

### Lock between creating tasks and deleting credentials

When creating a task, the shared usage lock (`CredentialUsageLock`: process-level read lock + POSIX shared file lock) is held from the validation stage to the task persistence stage. An exclusive lock is used for deleting credentials.
Therefore, concurrent deletion cannot occur between these two steps. Either the task must be persisted before deletion (deletion will return `CREDENTIAL_IN_USE`), or the deletion must complete before task creation (task creation will return `CREDENTIAL_REF_NOT_FOUND`).
This locking mechanism is implemented at the process level on all platforms and is only available cross-process on POSIX systems.

When deleting a credential, all references in persisted tasks (including completed tasks: retries and resubmissions) are checked. Previously, references in the AI runtime configuration file (`secrets/ai-runtime.json`) and AI environment variables were also checked, but these were removed along with the AI service on 2026-11-03. Responses to conflicts do not include the task ID, count, runtime fields, or secrets.

### Importing and Recycling Inline Keys

- Inline keys such as `ocr.mineru_token`, `ocr.paddle_token`, `ocr.options.credential|token|api_key` for command-line service providers, and `translation.api_key` are imported as managed credentials (`get_or_create_managed_credential`) before the task is persisted. Only references to these managed credentials are stored in the task.
- Only the selected OCR key is imported when OCR processing is actually required. All other inline OCR fields are cleared. Inline OCR keys are discarded when reusing existing OCR outputs.
- When recycling resources (`retainpdf-jobs/lifecycle/managed_credential_gc`), managed credentials that are no longer referenced by any task (including deleted tasks, books, and obsolete `-ocr` sub-tasks) are deleted. The credential that is used for retries is not included in this recycling process. Explicit `PUT` requests to managed credentials remove the `managed_by` field, making them user-managed.

### How Secrets Are Retrieved at Runtime

When creating a task, references are validated, and only opaque references are stored in the library. The actual secret is resolved only at the moment before starting a worker. The secret is then passed to the worker using the existing environment variables of each service provider (e.g., `RETAIN_TRANSLATION_API_KEY`, `RETAIN_REVIEW_API_KEY`, `RETAIN_OCR_CREDENTIAL` for command-line OCR, along with provider-specific variables).
The OCR stage specification only includes references in the form of `env:...`, which do not include credential vault references or secrets. The resolved secret is used to redact the stdout/stderr of the worker, as well as the task status that is persisted.

## How Books (Documents) Are Stored

- Books are now stored as record models: `library_items` (record), `item_files` (a file, `file_id` is the `document_id`, including `active_job_id`, `chosen_version_id`, `reading_status`), `item_references` (title, title source, lock status, year, DOI), `item_creators`, `item_tags`.
- The `DocumentRecord` is read from the `library_documents` view (located in `database/retainpdf-db/schema.sql`).
- Related tables for tasks: `uploads` (original filename, size, number of pages), `jobs` (status, stage, progress, timestamp, request and runtime status), `artifacts.artifacts_json` (path to each task's output, including cached book display information such as `cover_image_path` and `thumbnail_image_path`; scanning Markdown image directories is a fallback), `job_artifact_entries` (normalized list of artifacts), and `events` (complete history).
- `has_translation` is calculated using SQL at read time (a single lookup for each row using an index) and only queries the task table, without opening the PDF.
- The page number for the book list and the `total` count are read from the same SQLite snapshot, preventing row skipping, so `has_more` can be calculated directly using `offset + count < total`.
- `q` uses `LIKE` instead of a full-text index because it only searches the title and filename columns, which is sufficient for personal document libraries.
- Deleting a book: First, all rows in the library are deleted in a single transaction, and then the disk file is deleted. Deleting the file cannot be included in the transaction, so you must choose between "leaving orphaned files" and "losing index entries." Choosing to leave files occupies recoverable space, deletion is idempotent, while losing index entries is unrecoverable.

### Merging Translations

Multiple range translations are merged into a virtual task named `merged-<document_id>-<fingerprint>`, stored in `<data_directory>/documents/<document_id>/merged/<fingerprint>/` (in `retainpdf-library/merge/`).

- Each read of the virtual ID refreshes the `.last-used` timestamp in the directory. Old merged directories are only cleaned up if they have not been accessed for more than 24 hours and the same book has a new merged version. The reading entry currently points to the version that is always preserved.
- Only one instance of the same fingerprint is created at a time; subsequent requests are queued until the first one completes. A maximum of two instances can run concurrently across the entire process.
- The number of pages for a book is taken from the actual page count of the original PDF (cached using file timestamps). If the page count cannot be read, the value from `documents.page_count` is used. `/translation-coverage` uses the same value. Opening the details page will not trigger a merge.

### Translation Versions

Database version 30 (2026-11-18): `translation_versions`, `translation_version_jobs` (tasks included in each version). The chosen version for a book is stored in `item_files.chosen_version_id`.
The documentation specifies which types of tasks create new versions and which are merged into the base version (see [Books and Documents · Translation Versions](../../api/13-Library/01-Books%20and%20Documents.md#译文版本) and [Translation Versions Phase 1](../../ops/planning/translation-versions/20261118-Translation%20Versions%20-%20Phase%201.md)). When reading a specific version, its own tasks are placed on top of the base version chain (its own pages are always prioritized).

## Implementation of Metadata Suggestions

The code is located in `backend/packages/retainpdf-library/src/metadata_suggestions.rs` and the corresponding directory.

- Only the Info dictionary in the PDF is parsed to read the `Title` (the entire PDF is only parsed if the Info dictionary is in a compressed object stream). Info dictionary titles are not provided for encrypted PDFs.
- The document is normalized and hashed simultaneously (the evidence hash remains unchanged), and only the first 8 pages are used. Files larger than 256 MB are rejected. Both processes are performed in a blocking thread and do not block the asynchronous runtime.
- The normalized document uses the version registered during task creation (`artifacts.normalized_document_json`, read using the `stored_path` from the task package) and does not attempt to guess the normalized document for tasks that have not been registered (e.g., `<task_directory>/ocr/normalized/document.v1.json`). This is consistent with reusing OCR outputs and retrying stages.
- Suggestions and the evidence hash are first persisted to the database (`item_title_suggestions`) before being returned. The application is completed in an immediate SQLite transaction, updating both the suggestion and the book simultaneously.
- The title source (introduced in database version 12) has been changed for previously renamed books. In version 28, these books were marked as `user` and locked.
- In the future, a model-based fallback will be added. Only bounded candidate evidence can be read, and a new suggestion with `source=ai` will be added. This suggestion will still go through the same guarded "application" process, and direct modification of the book's rows will not be allowed.

## Task List for Documents

For `/documents/{id}/jobs`, the `total` count uses `COUNT(*)`. The list will skip over any rows that cannot be read, so `has_more` is changed to use a multiple-read check instead of calculating the total (the last page previously incorrectly reported that there were more pages). `attempt`, `retry_count`, and `last_retry_at` are read from the task's `runtime_json`.

## Glossary

- De-duplication and the "inline coverage table" use the same key (the original word, context): The original word is compared in lowercase using `case_insensitive`, `exact`, and `regex` are case-sensitive, and the context is case-insensitive. JSON interfaces are strict (a `400` error is returned for unrecognized `level` and `match_mode`, and for regular expressions that cannot be compiled). CSV is more lenient (defaults are used for unrecognized values).
- CSV delimiter recognition: Scores are assigned based on the CSV quoting rules. Recognition of the header row is prioritized, followed by the ability to split into multiple columns. If the first row can be split into multiple columns using a tab character, the tab character is prioritized (Excel-copied cells do not have quotes, and commas in notes will not be treated as delimiters (2026-11-09)). Then, the consistency of the number of rows and columns is checked.
- During export, cells starting with `=`, `+`, `-`, `@`, tabs, or line breaks are prefixed with `'` to prevent formula injection. The `parse-csv` tool removes this prefix, and it can be restored by importing the CSV file.
- The task stores a snapshot (the merged `glossary_entries`) and user-defined entries (`glossary_inline_entries`). Re-parsed entries are used for re-running tasks, and existing entries are re-rendered without re-parsing.

## Other

- The font list requires spawning a `fc-list` subprocess (approximately 70 milliseconds), and the front-end frequently requests this list, so it is cached with a 10-minute expiry based on the modification time of the font directory. The font cache is cleared when a font is uploaded. `fc-cache -f` is also executed in a blocking thread.
- Full-text search uses the trigram tokenizer of FTS5. Queries with fewer than 3 characters return the results of a `LIKE` scan (`database/retainpdf-db/src/db/documents/search.rs`).
- When deleting a collection, the corresponding directory `<data_directory>/collections/<id>/` is also cleared (the Agent workspace for collections was previously located there). If the directory cannot be cleared, a log message is written.
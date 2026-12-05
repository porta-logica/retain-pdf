> English translation of [docs/core/contributing/database.md](../../../../../docs/core/contributing/database.md). The Chinese original is authoritative.

# Database and Persistence Contribution Guide

## Runtime Location

The current Rust API uses SQLite, with the default location being `DATA_ROOT/db/jobs.db`. Common paths for local development are:

- `data/db/jobs.db`: The SQLite database, not committed by default.
- `data/jobs/**`: Task execution directories and intermediate files, not committed by default.
- `data/uploads/**`: Uploaded files, not committed by default.
- `data/downloads/**`: Downloaded files, not committed by default.

See [Runtime Storage Structure](../api/storage.md) for the storage structure.

## Code Boundaries

Database access is centralized in `database/retainpdf-db/src/db.rs` and its submodules (`retainpdf-data` re-exports to `retainpdf_data::db`):

- `db.rs`: The `Db` facade, providing persistence capabilities for jobs, artifacts, events, documents, collections, glossaries, translation versions, and synchronization.
- `database/retainpdf-db/schema.sql`: **The complete definition of each table** (columns, types, defaults, primary keys, foreign keys, indexes, triggers). This provides a snapshot of all tables and migrations when a new, empty database is created.
  If you modify the schema (including migrations), you need to regenerate it: `UPDATE_SCHEMA=1 cargo test -p retainpdf-db schema_snapshot`. Check the diff to ensure only the intended changes are present.
  An existing database can be upgraded to match a new one, or you can compare it directly:
  `an_old_database_upgraded_matches_a_fresh_one`. To compare against a real database, use:
  `RETAINPDF_COMPARE_DB=<database file> cargo test -p retainpdf-db compare_a_real_database -- --ignored --nocapture`.
- `db/snapshot_diff.rs`: **A tool for comparing database states before and after schema changes**. This tool is used whenever the database is rebuilt and compares the data from before and after the changes.  It only calls the public read interfaces of `Db` and exports the data as a line-delimited JSON file (sorted by category and ID, with credentials replaced by fingerprints). You compare the files from before and after the changes to ensure that only the expected changes occurred. The read interfaces must remain unchanged. To list the keys used for reading (for uploads, progress streams, and continuations), use `enumerate_keys`. **Modify this when renaming or splitting tables.**
  Example usage:

  ```bash
  sqlite3 data/db/jobs.db ".backup /tmp/x/before.db" && cp /tmp/x/before.db /tmp/x/after.db
  <main build of retainpdf> db-snapshot dump --db /tmp/x/before.db --out /tmp/x/before.jsonl
  <branch build of retainpdf> db-snapshot dump --db /tmp/x/after.db --out /tmp/x/after.jsonl   # Runs new migrations on creation
  retainpdf db-snapshot diff /tmp/x/before.jsonl /tmp/x/after.jsonl [--ignore category[:field path prefix]]...
  ```

  The exit code will be 0 for no differences, 1 for differences, and will list the lines, fields, and values that differ. Use `--ignore` only for **intentional** changes. Document any ignored changes and the reason for ignoring them in the merge description.
- `db/schema/base.sql`: The initial schema for the first few tables (uploads, jobs, artifacts, events, glossary). This is the starting point for a new database; do not add new tables or columns here.
- `db/schema/mod.rs`: The executor for ID migrations, as well as the idempotent addition of legacy columns (`LEGACY_COLUMNS`, currently only `jobs.document_id`).
- `db/schema/migrations/`: ID migrations. Each migration is a `vNN_<domain>.sql` file, with a description at the beginning. The list of migrations is in `migrations/mod.rs`. The version number corresponds to the position in the list. Only additions are allowed after the migrations have been deployed; changes, deletions, and reordering are not allowed.
  For migrations that cannot be re-run (v32 and later), such as those that change column values, delete columns, or add columns with foreign keys, register a query in `schema/mod.rs` in the `APPLIED_CHECKS` section that represents the state after the migration:
  `"already migrated"`. This is used for testing purposes to roll back the `user_version` and re-run migrations.
  To test the upgrade from an older database, first create a new database at version N using `schema::create_at_version(conn, N)`, then populate it with data written according to the schema at that version, and finally run `Db::init`. This avoids manually reverting the changes made by subsequent migrations (an example is in `documents/tests.rs` in the `a_v35_book_reads_the_same_after_the_library_items_migration` test).
- Values for states and processes are stored as **plain text** and validated using `CHECK` constraints (v32 and later for `jobs.status` and `jobs.workflow`).
  In the code, use `JobStatusKind::as_str()` / `WorkflowKind::as_str()` instead of `serde_json::to_string()` to avoid adding quotes.
  The parent job ID for OCR subtasks is stored in `jobs.parent_job_id` (the database layer automatically fills this with the ID `{parent_job}-ocr` when a task is created; leave it blank if the parent job is not in the database).
- Runtime information for tasks (available in the API as `runtime`, starting from v33) **must only include values that can be calculated**: the history of stages is stored in `job_stage_history` (one line per entry, only appended; only the changed lines are modified when writing). The current stage, last error, retry times, and the final failure category and summary are columns in the `jobs` table. The `JobRecord::fill_derived_runtime` function calculates these values when reading, and the `sync_runtime_info` function (the last step before writing) calculates the same values. This ensures that the values read back are exactly what was computed before writing (`runtime_reads_back_exactly_what_was_computed_before_writing` ensures this). The `LEGACY_COLUMNS` will no longer be added from v33 (otherwise, the deleted `runtime_json` column would be added back).
- `job_usage_cache` / `job_usage_rollups` (v34): These tables summarize the model usage for each task and are **cached**. The actual data is in the task directory in manifest files and reports. The `source_key` records the size, modification time, and price table fingerprint of these files. If there is a mismatch, the usage is recalculated (manifest files in `reports/usage/cache.rs`). There is no foreign key to `jobs` (tasks can be deleted from the database while the directory and the usage data still exist).
- Progress stream `event_feed_items` (v35 and later): Entries from `events` only store the `source_event_uid` (the ID of the original event). The content is calculated on the fly by the task package `progress/event_feed/sync.rs`'s `project_event` function when read. Entries from JSONL files in the task directory are stored as `payload_json`.
  When original events are deleted due to retention policies, the revision of the source changes, and the progress stream is rebuilt. If a change is detected while reading, an error is reported as "the event stream has changed", and the frontend must re-read from the beginning.
- Duplicate submission prevention (v38, see [Duplicate Submission Prevention](../../ops/planning/api-reorg/20261124-防重复提交.md]): `job_derivations` records the source task from which new tasks derived (new tasks are deleted along with the source), and `Db::save_derived_job_as_new_run` checks for existing derived tasks in the source task's queue/running state within the same `BEGIN IMMEDIATE` transaction. `idempotency_keys` are short-lived records (24 hours) for `Idempotency-Key` request headers (used by the rust_api's `app/idempotency.rs` and periodically cleaned up). Neither table is synchronized or backfilled.
- Artifact paths are stored as relative paths from the data directory (`normalize_job_artifacts_for_storage`). Event logs (`events_jsonl`) and the previous version of the PDF (`previous_output_pdf`) were added on 2026-11-21. They are handled leniently: paths outside the data directory (e.g., those synced from other devices) are stored as-is without errors. If a path was previously stored as an absolute path on the local machine, it is relativized once when running `Db::init`.
- Incremental vacuum: `PRAGMA incremental_vacuum` returns one row per page, so you need to use `maintenance::incremental_vacuum` to complete the operation ( `execute_batch` only executes one step and returns one page).
- `db/rows.rs`: Shared database row decoding; domain-specific decoding is kept in the corresponding submodules.
- The library (v36 and later) is a "main table of entries + detail tables for each type": The main table `library_items` (currently only references, but will eventually include notes, annotations, and plugins), the bibliography `item_references` (frequent CSL fields are columns, the rest are stored in `extra_csl_json`), authors `item_creators` (one row per author), files attached to entries `item_files` (`file_id` = SHA256 of the PDF content = `document_id` in the API; reading status, the current task, and the chosen version are also stored), suggestions for titles `item_title_suggestions`, relationships between entries `item_relations`, and members of collections `collection_items` (members are entries).  When a PDF is uploaded, a new entry is automatically created with the file content's fingerprint as the ID (`item_id = file_id`).
  **The `LibraryDocument` record is read from the `library_documents` view**.  Searching and filtering by book are implemented in this view. When writing, the entry, bibliography, author, files, and title suggestions are written separately. Deleting a book deletes the entry (`DELETE FROM library_items`), and the bibliography, author, files, title suggestions, and associated translation versions and collection members are deleted via cascading foreign key constraints. Tasks, translation versions, and full-text indexes are associated with the file content fingerprint, not directly with the entry. The design is described in [Library Entry Model](../../ops/planning/database-redesign/20261121-Library%20Entry%20Model.md) and [Adjustments in Step 5a](../../ops/planning/database-redesign/20261121-Library%20Entries%20Step%205a.md).
- Question-and-answer records for reading pages (v39, see [Step 3: Questions and Answers](../../ops/planning/reader-ask/20261125-第3步：问答记录.md]): `ask_threads` stores one question per row (anchors are split into columns: column, page, block, selected text, original text and translation for that block, chapter, and page position), and `ask_messages` stores one question-and-answer pair per row (the entire exchange is stored in JSON). They are associated with `item_files(file_id)`, and deleting a book will cascade the deletion. They are not synchronized and do not have a belonging column.  The comparison tool exports `ask_threads` from the `document` entry for each book.
- `db/documents/*`: Documents, search, backfilling, and reading document rows. (AI conversations, AI calculations, AI rewrites, and the collections table were removed in v31).
- `db/pipeline/*`: Pipeline attempts, dispatches, stages, units, events, and transactional writes. Reading and writing should not be combined into a single file.

General rules:

- When working with the database, prioritize using the `Db` facade and existing domain modules. Avoid writing SQL directly in route, HTTP service, or presentation layers.
- Queries, transactional writes, row decoding, and compatibility migrations should be kept separate. Cross-table atomic operations should be centralized in the domain `tx` module.
- When adding new persistence fields, first determine whether they belong to a database record, a file manifest, or a runtime temporary state. Avoid storing temporary states directly in the database.
- The database should primarily store relative paths, artifact keys, job IDs, and stable metadata. The actual file paths are resolved at runtime using the storage path resolver.
- API fields should be output from view/projection layers, not directly from database columns or internal fields of `JobSnapshot`.
- Stable tables/views should be designed for data that can be consumed by the frontend for the long term, such as glossaries, libraries, artifact manifests, and reader metadata.

## Compatibility Requirements

When modifying the schema, you must consider:

- Whether the old `jobs.db` can start.
- Whether old jobs can be listed, viewed, and deleted.
- Whether old artifacts can be downloaded.
- Whether the old glossary can still be read or migrated.
- Whether old documents/conversations/operations/versions can still be restored and the active version remains consistent.
- Whether running pipeline attempts, dispatches, and committed units can still be recognized after a process restart.
- Whether it will affect re-rendering, breakpoint recovery, or failure diagnosis.

Do not commit the local `data/db/jobs.db`. If you encounter a database problem, provide the minimum SQL, a sanitized fixture, the job ID, the schema version, and the steps to reproduce the problem.

## Common Checks

```bash
BACKEND_ROOT="$(python3 .github/scripts/resolve_backend_source.py --print-path)"
cargo test --locked --workspace --manifest-path "$BACKEND_ROOT/api/Cargo.toml"
python3 "$BACKEND_ROOT/api/scripts/check_architecture.py"
```

When adding new database behavior, add the minimum unit tests to the corresponding `retainpdf-data/src/db/**` domain submodules. Only extend `db.rs` for functionality that truly belongs to the public facade.

## PR Description

PRs that involve the database must include the following information:

- Which tables, columns, indexes, or JSON fields have been added or modified.
- Whether it is compatible with old jobs, artifacts, glossaries, documents, conversations, and operations.
- Whether a migration, backfill, cleanup, or one-time fix script is required.
- Which database tests have been covered and whether the changes have been verified with old data samples.
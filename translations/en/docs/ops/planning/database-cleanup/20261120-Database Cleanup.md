> English translation of [docs/ops/planning/database-cleanup/20261120-数据库整理.md](../../../../../../docs/ops/planning/database-cleanup/20261120-数据库整理.md). The Chinese original is authoritative.

# Database Cleanup

2026-11-20. User: "Let's take a look at our current database; I feel like it's quite messy." Agreed to start from step 1, and agreed to only read the real database (only check the number of rows and size, not the content).

## Inventory

The table structure is based on the code (`database/retainpdf-db`: initial table creation in `db.rs`, adding columns in `ensure_legacy_columns`, migration of v01-v30 numbering).
We read-only checked the number of rows and the space occupied by each table in the real database (`data/db/jobs.db`, user_version 30).

| Group | Table | Real Database |
|---|---|---|
| Jobs | `jobs`, `artifacts` (old, a large JSON blob), `job_artifact_entries`, `events`, `pipeline_attempts`/`dispatches`/`stages`/`units`, `model_sessions`/`model_operations` | 148 jobs |
| Progress Events | `event_feeds`, `event_feed_items`, `event_source_versions`, `event_feed_retention` | 400,000 entries |
| Books | `uploads`, `documents`, `document_title_state`, `document_metadata_suggestions`, `collections`, `collection_documents`, `blocks_fts`, `translation_versions`/`_jobs`/`_choices`, `glossaries` | 43 books |
| Sync | `sync_*` (11 tables) | In use (`/api/v1/sync`) |
| Accounts (multi-user, 10-16 were offline) | `users`, `sessions`, `invite_codes`, `page_ledger`, `job_page_charges`, `platform_settings` | 0 rows in each |
| Dead Tables | `ai_conversations`, `ai_messages`, `assets`, `agent_calculation_runs`, `agent_calculation_artifacts`, `document_operations`, `document_operation_attempts`, `document_operation_events`, `document_versions`, `favorites` | 0 rows in each |

**The database is 1.4GB** (148 jobs, 43 books). The space is mainly used in three places:

- Progress events are stored twice: `event_feed_items` (536MB, about 97MB with index), `events` (201MB, about 60MB with index), totaling about 900MB;
- `jobs` (195MB), almost entirely in `result_json`: the complete stdout of the worker is stored. One task from 2026-11-03 has 177MB (171MB of stdout).
  Tasks after 2026-11-03 are within 0.2MB, truncated, and the old data is still present;
- Full-text search `blocks_fts` (about 216MB, 147,000 blocks, which is normal). Free pages are about 28MB.

## What's the problem?

1. 10 dead tables: Conversations, messages, screenshots, AI calculations, AI document rewrites, and favorites (the interfaces and frontend are already gone) from RetainPDF's own AI (removed in 2026-11-03), but the code for reading and writing, backups, and synchronization still exist.
2. The old `artifacts` table (see "Step 2 will not be done" below): `artifacts` (inside `JobSnapshot.artifacts`) is the original, while `job_artifact_entries` is a derived table, one row per file.
3. Half of the `jobs` table is JSON: `status_json`, `command_json`, `request_json`, `log_tail_json`, `result_json`, `runtime_json`, `failure_json`. In addition, there are `stage` and `progress_*` fields copied from JSON.
4. Three ways to define tables: initial table creation in `db.rs`, adding columns at startup, and migrating numbering. You have to piece together the definition of one table from three places.
5. Progress events are stored twice (`events` is the original, `event_feed_items` is the organized version for the interface), and the timing for keeping each is not unified.
6. The multi-user ownership column (v22 `owner_user_id`) is still present even in single-user mode. `documents.active_version_id` is a column left over from AI document rewrites, which is always empty but still part of the book's interface contract (optional field).

## Steps

| Step | Action | Status |
|---|---|---|
| 1 | Drop 10 dead tables and corresponding code (migrate to v31) | Completed, see below |
| 2 | Remove the old `artifacts` table | Not done (reasoning below) |
| 3 | Slim down: Only keep the tail of program output, incremental shrinking, one-time cleanup with `retainpdf compact` | Completed, see below |
| 4 | Take a schema snapshot (`schema.sql`), upgrade an old database to match a new one, move the embedded table definition to `base.sql` | Completed, see below |
| 5 | Clarify which columns are authoritative for the JSON columns and redundant columns in `jobs` | Solution only |
| - | Do not touch the account group (multi-user frozen); remove `active_version_id` from the contract when appropriate | - |

## Step 1 (branch `refactor/db-drop-dead-tables`)

- Migrate to v31 `drop_dead_tables`: Drop tables that are referenced first, then drop the tables that reference them. Indexes, sync triggers (v17, v19), and tables are dropped together.
  In the accounting for synchronization, clear all pending, known, undetermined, and own records for these categories (`favorite`, `asset`, `conversation`, `calculation`, `operation`).
  `documents.active_version_id` has no foreign key and is not affected.
- Code removed: Remove `conversations.rs`, `agent_calculations.rs`, `document_operations/` from the `db` package; remove `models/document_operation.rs` from the `core` package.
  Remove record types and list limits for conversations and messages; stop checking "AI is rewriting the document" or "AI calculation is not complete" during backup and recovery; stop looking at favorites when filling in orphaned data for books;
  remove the types, tables, and file path columns for synchronization; remove these categories from "do not send if not finished"; remove `conversation_id` and `calculation_id` from account parameters.
- Synchronization compatibility: Old devices will still send these categories, so add `RETIRED_SYNC_KINDS`. Ignore outdated changes and treat received outdated categories as "only available in new versions" and leave them pending for upgrade.
  These categories will never be upgraded and will remain in the pending list.
- Testing: Remove the specific tests for these categories from the synchronization tests; change the "favorites" in the convergence test to "glossary"; add a test for the third phase to register and test the glossary; add a new test to ignore outdated categories sent by old devices.
  Add a check in the database to verify that "after the migration, these 10 tables and their indexes and triggers are no longer present" and that "books can still be written".
  Run the event stream back to v13 and re-run the migration test; supplement these tables during the rollback.
- Real database replica: Run v31 on a real database replica: 58 tables → 48 tables. Passed foreign key and integrity checks. Took about 10 seconds.

## Step 2: Not done (2026-11-20)

After investigating, it was found that the `artifacts` table is not obsolete. When reading a job, `rows.rs` `LEFT JOIN artifacts` retrieves `JobSnapshot.artifacts`, which contains about 32 fields, half of which are file paths and the other half are OCR sub-task numbers and statuses, tracking numbers, `ocr_page_numbers`, the number of translation entries, the duration of each segment, OCR diagnostics, and the completion time of the previous PDF.
`job_artifact_entries` is a derived table that registers files on a per-file basis (used for downloads and listings). Only the file path part is duplicated.
It used to be inside `jobs.artifacts_json`, and was deliberately moved to a separate table. To remove the duplication, the file path would have to be read only from the registration table, and `JobSnapshot.artifacts` would have to be used everywhere, which would be a large change with little benefit. Therefore, do not do this. The user will first do the slimming down.

## Step 3: Slimming down (branch `refactor/db-slim`)

It was found that both progress event streams are in use (`events` for breakpoints, real-time translations, and re-translations; `event_feed_items` for the frontend progress page). There are 30 days of cleanup to delete both (the oldest events are from 10-30 days ago), but **deleting rows in SQLite does not reduce the file size**. Even after cleanup, the size does not decrease. The entire stdout is stored in `result_json` (originally in the `logs/` directory).
One task from 2026-11-03 has 280,000 "submitted a translation unit" events (about 330MB in total for both streams) plus 171MB of stdout.

- **Only keep the tail of program output:** Only keep the tail of the stdout and stderr stored in the database (limit of 64KB); if it exceeds the limit, write a note indicating how much was omitted (in `retainpdf_core`'s `stored_output_tail`). The tail is sufficient for failure diagnostics.
- **Incremental shrinking:** Set `auto_vacuum = INCREMENTAL` when creating the new database. After 30 days of cleanup, delete the events and run `PRAGMA incremental_vacuum` to return free pages to the disk (in `Db::release_free_pages`; does nothing if not in this mode). The old database needs to be fully vacuumed before switching to incremental shrinking.
- **`retainpdf compact [--drop-events task]... [--yes]`**: The backend rejects this command. First, create a backup; expire events for the specified completed tasks (in `Db::expire_job_events`, the same accounting as the 30-day cleanup: mark the event source as the end point, change the epoch for the event stream, but do not rebuild from the log; do not change the global end point; do not delete tasks that are not finished); truncate the program output of old tasks; run `VACUUM` and switch to incremental shrinking.
- **Wait for the development stack:** Change `DEV_STACK_READINESS_TIMEOUT` (default 600 seconds) and pass it to `dev_stack.py --readiness-timeout`. Before upgrading to v31, it took 2 minutes and 20 seconds to compress and back up the 1.4GB database, and it was stopped after 60 seconds because it didn't start.

Demonstration on a real database replica (`--drop-events 20261103044311-4bdc13`): 1.4GB → 537MB, `auto_vacuum` = 2, passed integrity and foreign key checks, 149 jobs and 43 books are present; truncated the program output of 19 jobs, `jobs.result_json` 190MB → 3.2MB; the backup took about 2 minutes and 20 seconds. The remaining large part: the event stream is about 170MB, and the full-text search is about 210MB.

## Step 4: Consolidate table structures (branch `refactor/db-schema-snapshot`)

Because the migration cannot be changed or merged (the databases on local machines and desktops are at different versions), we did not create a baseline migration. Instead, we did the following:

- **Take a schema snapshot (`database/retainpdf-db/schema.sql`):** After creating a new database and running `base.sql`, `LEGACY_COLUMNS`, and all migrations, create a snapshot of each table's columns, types, nullability, defaults, primary keys, foreign keys, indexes, and triggers (in `db/schema/describe.rs`). There are 41 tables and 553 rows. The test `the_schema_snapshot_is_up_to_date` ensures that this is up-to-date.
  If the structure is changed, regenerate it with `UPDATE_SCHEMA=1`. In the future, to see "what each table looks like now", only look at this one file.
- **Upgrade an old database to match a new one:** Compare an old database (from the pre-library state) upgraded to the latest version with a newly created database, sorting the columns by name.
  Only compare the real database once (using `compare_a_real_database_with_a_fresh_one`, which is disabled by default): **they are completely identical**. Compare with a backup before upgrading to v30 to find 52 places where v31 dropped the 10 tables and their indexes and triggers, which confirms that the comparison is accurate.
- **Move embedded SQL to a file:** Move the table definitions of the earliest few tables from `db.rs` to `db/schema/base.sql`; move the `idx_uploads_content_hash` that was added during the migration to the table creation process after the migration (this is an old column). The behavior remains the same.

Only step 5 (clarify which columns are authoritative for the JSON columns and redundant columns in `jobs`) remains, and a solution will be provided.
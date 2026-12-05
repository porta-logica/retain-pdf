> English translation of [docs/ops/planning/database-redesign/20261120-数据库重做总体设计.md](../../../../../../docs/ops/planning/database-redesign/20261120-数据库重做总体设计.md). The Chinese original is authoritative.

# Database Redesign: Overall Plan

2026-11-20. User: "I feel like the database needs a major overhaul because it's too messy and disorganized right now." The previous cleanup efforts ([Database Cleanup](../database-cleanup/20261120-Database%20Cleanup.md): deleting obsolete tables, slimming down the database, taking snapshots of table structures) were just for cleaning up. This is a complete redesign.

## User Requirements

*   **Incremental Migration by Domain:** Instead of replacing the entire database at once, we'll migrate one domain at a time. This involves designing new tables, writing migration scripts to move data, and modifying the database layer. **The public API and frontend code should remain unchanged.** Each domain will be merged and validated separately, allowing us to revert to a clean state at any point.
*   **Address Four Key Pain Points:** The redesign must address the following issues: difficulty understanding the database, inability to make changes easily, unreliable data, and slow performance.
*   **Preserve Existing User Data:** The existing tables for user management (`users`, `sessions`, `invite_codes`, `page_ledger`, `job_page_charges`, `platform_settings`) and the `owner_user_id` column in various tables should be preserved and remain unchanged.
*   **Versioning of Synchronization Format:** The synchronization format can be updated to newer versions, but devices using older versions must be upgraded along with the database.

## Principles

1.  **Single Source of Truth:** Each piece of information should be stored in only one place. If data needs to be accessed from elsewhere, it should be retrieved at that point, rather than duplicated. Any cached data should be clearly labeled as such, along with the responsible party for its maintenance.
2.  **Columns for Queried and Updated Fields:** Fields that are frequently queried or modified should be stored in separate columns. Large, unstructured data should be stored using JSON. For values like status or category, use plain text columns (no more JSON strings like `"succeeded"`), and include `CHECK` constraints to define valid value ranges.
3.  **Table Names Prefixed by Domain:** Table names should start with a prefix indicating the domain they belong to (e.g., `job_*` for task-related tables, `document_*` for document-related tables). This makes it easier to understand the purpose of each table.
4.  **Complete Foreign Keys:** All foreign keys should be explicitly defined. When deleting records, specify whether cascading deletes are allowed or if the deletion should be prevented. Currently, the `events`, `event_source_versions` tables do not have foreign keys pointing to `jobs`, so deleting a task requires manual intervention in the code.
5.  **Separate Current State and History:** Current data should be stored in a single row, which can be easily modified. Historical data should be appended only, with a retention period, and automatically archived.
6.  **Database Layer as the Sole Entry Point:** All SQL queries should be executed within the `retainpdf-db` package. Changes to tables should not affect this package, and the return types of APIs should remain unchanged.
7.  **Snapshots for Each Domain:** A snapshot of the schema (`schema.sql`) should be maintained for each domain. Testing should include verifying that "upgrading from the old database to the new one results in the same schema." Snapshots of the API (routes, file responses, submissions) should also be taken to prevent unexpected changes.

## Current Issues (by Domain)

### Tasks (15 tables, most issues)

| Issue                                                                                                   | Location                                                                                    |
| :------------------------------------------------------------------------------------------------------ | :------------------------------------------------------------------------------------------ |
| "The product of a task" is a JSON blob with 32 fields.                                                  | `artifacts.artifacts_json` (used in 300+ places in the code as `JobArtifacts`): half are file paths (duplicate with `job_artifact_entries`), the other half are OCR subtask IDs and statuses, tracking numbers, pages processed, translation entries, segment durations, OCR diagnostics. |
| The same information is stored in multiple places.                                                      | Stage: `jobs.stage` and `runtime_json.current_stage`; Failure: `error`, `failure_json`, `runtime_json.final_failure_*`; Progress: `progress_*` columns (only 11 out of 153 tasks have these filled), and events; Stage duration: `runtime_json.stage_history` and `pipeline_stages` timestamps (need to verify if they represent the same thing). |
| Status is stored as a JSON string.                                                                   | `jobs.status_json`, `workflow` stores values like `"succeeded"`, `"book"`; queries require `status_json IN ('"queued"', …)` |
| Run-time information is scattered across the `jobs` table.                                                | `pid`, `worker_identity`, `result_json` (program results), `run_generation` are in `jobs` (only the last run is recorded); each run is logged in `pipeline_attempts`. |
| Progress events are stored in two places.                                                              | `events` (raw) and `event_feed_items` (for the frontend progress stream, each item is roughly 4x larger than the raw event), plus three ledger tables: `event_feeds`, `event_source_versions`, `event_feed_retention`. |
| Parent-child task relationships are determined by concatenating IDs.                                       | OCR subtask IDs are created by adding `-ocr` to the parent task ID (`ocr_child_job_id`); no relationship column exists. |

### Documents (10 tables)

| Issue                                                                         | Location                                                                        |
| :---------------------------------------------------------------------------- | :------------------------------------------------------------------------------ |
| "Which translation is currently being viewed" has three different answers. | `documents.active_job_id`, `translation_version_choices`, `documents.active_version_id` (leftover from AI rewriting, always empty). |
| Books and uploads have separate ID schemes.                                  | Book `document_id` is the SHA256 of the original, upload `upload_id` is different; both are recorded in `jobs` (`jobs.upload_id`, `jobs.document_id`). |
| Book title status is in a separate table.                                    | `document_title_state` (source, locked status, suggested title) - one row per book, one-to-one with `documents`. |

### Glossary (1 table)

Entries are stored as a large JSON blob in `glossaries.entries_json`, requiring a read and write of the entire table to modify a single entry. This table is currently empty and will be addressed later.

### Synchronization (11 tables), User Accounts (6 tables)

The structure of the synchronization tables is clear. However, they rely on table and column names, so changes to other tables will require corresponding changes to these tables (`entity_spec`, triggers). Each change to a domain requires an update to the synchronization format. The user accounts group will remain unchanged as per the user's requirement.

## Target Structure

### Tasks

| New Table          | From                         | Stores                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| :----------------- | :--------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `jobs`             | `jobs` (removing duplicates) | **Current state and identity**: `job_id`, `workflow`, `status` (plain text), `parent_job_id` (for OCR subtasks), `document_id`, `upload_id`, `stage`, `stage_detail`, timestamps, `run_generation`, `request_json` (entire request that created the job), `failure_json` (**the canonical representation of a failure**).                                                                                                                                          |
| `job_attempts`    | `pipeline_attempts` + `jobs` data | **Each run**: run number, generation, process, command, program result (only the tail), start/end time, auto-rerun count.                                                                                                                                                                                                                                                                                                                             |
| `job_stages`, `job_units`, `job_dispatches` | `pipeline_stages`, `pipeline_units`, `pipeline_dispatches` (renamed) | Breakpoint resumption stages, units, external service call records (already well-structured, just renaming, adding foreign keys).                                                                                                                                                                                                                                                                   |
| `job_files`        | `job_artifact_entries` + `artifacts_json` file paths | **Canonical representation of artifact files**: one file per row (category, relative path, size, checksum, stage of creation).                                                                                                                                                                                                                                                                                                            |
| `job_stats`        | Non-file data from `artifacts_json` | Pages processed, translation entries, segment durations, OCR tracking numbers, and diagnostics (one row per task, columns as needed).                                                                                                                                                                                                                                                                                                                    |
| `job_events`       | `events`                       | **Canonical representation of progress events**, append-only, 30-day rolling retention.                                                                                                                                                                                                                                                                                                                                                                   |
| Progress Stream  | `event_feeds`, `event_feed_items`, etc. | **To be decided** (see "To Do" below): Either store only "which raw event corresponds to which progress stream item" without duplicating the large content, or calculate the content on the fly during reads.  Preference for option A: Keep the frontend's pagination and semantic consistency.                                                                                                                                                                 |
| `model_sessions`, `model_operations` | As is                         | Model request logging (already well-structured, just add foreign keys).                                                                                                                                                                                                                                                                                                                                                                          |

Remove: `artifacts` table (move data to `job_files`, `job_stats`), `error` in `jobs` (calculate from `failure_json`), `progress_*` (calculate progress from events), `runtime_json` (read `stage` for current stage, `failure_json` for failure, duration from `job_stages`/events – **verify first**), `log_tail_json` (calculate from events). The `JobSnapshot` and `JobArtifacts` structures remain unchanged; the database layer will reconstruct them from the new tables. This avoids changes to the public API and frontend code, keeping the changes contained within the database package.

### Documents

| New Table          | From                 | Change                                                                                                                                                                                           |
| :----------------- | :------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `documents`        | `documents` + `document_title_state` columns | Book title source, locked status, and suggested titles are direct columns in the `documents` table. Remove `active_job_id` and `active_version_id`.                                                                                                                                                                   |
| `document_uploads` | `uploads` (renamed) | Each upload is a row, pointing to the book (`document_id`), with the original file path and upload time.                                                                                                                                                                                                                         |
| `document_title_suggestions` | `document_metadata_suggestions` (renamed) | Book title suggestions.                                                                                                                                                                                                                                                                                            |
| `translation_versions`, `translation_version_jobs` | As is                   | **"Which translation is currently being viewed" is determined only here**: `translation_version_choices` is merged into a single column `documents.chosen_version_id` (empty = automatically select the latest).                                                                                                                                                                           |
| `collections`, `collection_documents`, `blocks_fts` | As is                   | Unchanged.                                                                                                                                                                                                                                                                                                           |

### Glossary

Postpone this for later. When editing entries, split `glossary_entries`.

## Migration Steps

1.  **One Table at a Time:** For each table to be migrated: Create the new table → `INSERT … SELECT` to move data (extract fields from JSON using `json_extract`) → verify row count → delete the old table in a single transaction (rollback if any error occurs). Take a full backup of the database before upgrading.
2.  **Database Layer Change:** Modify the database layer to read and write to the new tables. Keep the `JobSnapshot` structures and API return types unchanged. The API will not be affected.
3.  **Synchronization:** Update the synchronization format to reflect the new table structure. Devices using older versions should be prompted to upgrade.
4.  **Verification:**
    *   Regenerate `schema.sql` and check for differences only in the modified domain.
    *   Run the "upgrade from old to new database" test and verify that it passes.
    *   Perform a full test on a replica of the database, comparing the `JobSnapshot` and book information before and after the migration. Use a comparison tool to ensure complete consistency.
    *   Run a full translation task, open a reading page, and download a file.
5.  **Merge and Deploy:** After merging, stop the development stack, upgrade the local database, and restart the server.

## Migration Order

| Step | Branch                     | Action                                                                                                                                | Size | Risk |
| :--- | :------------------------- | :------------------------------------------------------------------------------------------------------------------------------------ | :--- | :--- |
| 0    | `feat/db-snapshot-diff`   | Create a comparison tool to compare `JobSnapshot` and book information between the old and new databases. This is essential for verification. | Small | Low  |
| 1    | `refactor/db-job-core`      | Change the `jobs` table: Convert the status to plain text, add `parent_job_id`; move runtime information to `job_attempts`; remove duplicate columns like `error` and `progress_*`. | Medium | Medium |
| 2    | `refactor/db-job-files`     | Split the `artifacts` table: move files to `job_files`, move the rest to `job_stats`.                                                                  | Large | Medium-High (requires changes to `JobArtifacts`) |
| 3    | `refactor/db-job-events`    | Process progress events: rename `events`, add foreign keys; change the progress stream according to "To Do" item 1.                                 | Medium | Medium (affects the frontend's progress page, API must remain unchanged) |
| 4    | `refactor/db-job-pipeline` | Rename `pipeline_*` to `job_*` and add foreign keys.                                                                                   | Small | Low  |
| 5    | `refactor/db-documents`    | Redesign the document table: merge book title status into `documents`, remove `active_job_id` and `active_version_id`; rename `uploads`.                                             | Medium | Medium |
| 6    | -                          | Finalize: organize synchronization formats, regenerate `schema.sql`, and update documentation.                                                         | Small | Low  |

Each step can be stopped and resumed. Before merging, run a full suite of tests. After merging, upgrade the local database.

## To Do

1.  **How to Combine the Progress Stream (before step 3):**
    *   A. The progress stream stores only "which raw event corresponds to which progress stream item" and minimal metadata. The content is fetched from the raw event during reads. This saves a significant amount of space, but adds an extra query during reads.
    *   B. Do not store the progress stream at all, and calculate it from the raw event during reads. This is the simplest approach, but requires redesigning the pagination and cursor mechanism for the frontend progress page.
    *   Preference for A: Maintain the frontend's pagination and semantic consistency.
2.  **Should Table Names Be Prefixed by Domain?** Using domain-prefixed table names (e.g., `job_*`, `document_*`) improves readability, but requires changes to all SQL queries and synchronization code for each change.
    *   Preference: Implement this, combining it with the structural adjustments in each step.
3.  **Can `runtime_json` Be Eliminated Completely?** Verify that the stage duration information (`stage_history`) in `job_stages` and events is consistent with the summarized information. If not, keep a consolidated view.
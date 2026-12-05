> English translation of [docs/ops/planning/database-redesign/20261121-实施进度与调整.md](../../../../../../docs/ops/planning/database-redesign/20261121-实施进度与调整.md). The Chinese original is authoritative.

# Implementation Progress and Adjustments

2026-11-21. The results of steps 0-3 of the overall design (see [Overall Design](20261120-Overall%20Database%20Redesign%20Plan.md)), along with a few planned changes based on real data.

## Completed Tasks

| Step | Branch | Description | Verification on a replica of the real database |
|---|---|---|---|
| 0 | `feat/db-snapshot-diff` | Used the `retainpdf db-snapshot dump|diff` tool to compare snapshots. | Two dumps are identical (714 entries). A manual change to a field is detectable. |
| 1a | `refactor/db-job-status` | v32: Status and process information stored as plain text + CHECK; added `parent_job_id`; synchronized format 4. | 714 entries are the same before and after the upgrade; 49 OCR subtasks linked to a parent task. |
| 1b | `refactor/db-job-stage-history` | v33: `runtime_json` was separated, stage history moved to `job_stage_history`, calculated values are read during retrieval; synchronized format 5. | 714 entries are the same; 617 stage history entries. |
| 2a | `refactor/db-job-usage` | v34: Usage for each job is summarized and stored in the database (cached, invalidates based on file status and price table fingerprint). | "Total usage" takes 25-31 seconds initially, then 58 milliseconds; only one entry has a difference of 1 in the 6th decimal place. |
| 3 | `refactor/db-job-events` | v35: The progress stream only stores the original event ID; content is calculated during retrieval. | The progress stream for 153 jobs was read page by page (12.6 million entries), identical to the previous version; database size reduced from 550MB to 393MB. |
| 2b | `fix/db-relative-event-paths` | Fixed the issue where event log paths were stored as absolute paths instead of relative paths to the data directory. | Absolute paths for 146 jobs were changed to relative paths. |
| 5a | `refactor/db-library-items` | v36: The library was changed to a main table for items + tables for metadata, authors, and file details; the interface now reads from views; synchronized format 6.  See [Library Items Step 5a](20261121-Library%20Entries%20Step%205a.md) for details on the changes and differences from the original design. | 742 entries (46 books) are the same before and after migration; see the merge commit for details. |
| 5b | `refactor/db-library-tags` | v37: Collection members were changed to any item; tags are associated with items; the tag interface only allows adding tags; synchronized format 7. See [Library Items Step 5b](20261121-Library%20Entries%20Step%205b.md) for details. | 742 entries, with each book now having a `tags: []` array. |

## Planned Changes Based on Real Data

- **Step 1c will not be implemented** (defined by user 11-21): The original plan was to move `pid`, process identity, commands, program results, and original error messages to a table called "每次运行". After review:
  - These columns only store the most recent run (previous runs do not exist).
  - The record of running a pipeline from a breakpoint ( `pipeline_attempts`) only exists after the worker starts, not during queuing.
  - There is no place to store commands.
  - Modifying this would affect the core table for breakpoint continuation.
  - The benefits are small, and the risks are high. The progress column and the tail of the log are the current state and cannot be recalculated after the event expires, so they will be kept.
- **Move usage speed improvement to step 2** (user defined): This will be implemented as described in 2a.
- **Move step 3 before step 2b, and reduce step 2b to a minor fix** (user defined): The product information `artifacts_json` is only 0.3MB in the entire database. 13 out of 14 file paths are identical to `job_artifact_entries`. A complete separation would not save much space and would introduce significant risk. The real issue is that 142 jobs stored event logs as absolute paths on the local machine (which would be synchronized to other devices). 2b only fixes this. A complete separation will be implemented in step 5 as part of the library item model. The 550MB database size is mainly due to the progress stream (approximately 194MB, step 3), full-text indexing for searching within books (approximately 212MB, not originally planned, to be investigated separately), and raw events (approximately 75MB).

## Accidental Discoveries and Fixes

- **Incremental vacuum only returned one page at a time:** `PRAGMA incremental_vacuum` returned one row per page, and `execute_batch` only processed one step. Since the database slimming process started on 11-20, the incremental vacuum has only returned one page in the last 30 days. Step 3 has been modified to process all pages (`maintenance::incremental_vacuum`), and an incremental vacuum is also run after the migration.
- **A column was accidentally omitted when moving the original event in the progress stream:** This was a mistake made during development, detected by comparing with real data (the retry count was read as the progress). It has been fixed, and a column-by-column comparison test has been added.

## Remaining Tasks

- 4 (skipped, user defined, directly proceed to step 5): Rename breakpoint continuation tables and add foreign keys.
- 5c–5f: Remaining steps of the library item model; recycle bin interface (5b only implemented the table) (see [Library Item Model](20261121-Library%20Entry%20Model.md).
- 6: Finalization.
- Investigate whether the 212MB full-text index can be reduced.
- The upload file path should follow the `--db` format (relative/absolute) consistently. In the future, the output should be relative to the data directory.
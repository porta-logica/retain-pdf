> English translation of [docs/ops/planning/api-reorg/20261019-正确性与状态一致性审计.md](../../../../../../docs/ops/planning/api-reorg/20261019-正确性与状态一致性审计.md). The Chinese original is authoritative.

# Correctness and State Consistency Audit

> Date: 2026-10-19
> Branch: `docs/state-consistency-audit` (documentation only, no code changes)
> Audit Scope: Local `main` branch plus the first batch of 9 fixes (integrated from the `integrate/jobs-audit-batch1` branch)
> Detailed Breakdown: Each entry includes the specific steps and code locations where errors occur:
> - [1 Task State Machine](20261019-correctness-and-state-consistency-audit-details/1-task-state-machine.md)
> - [2 Library and Ownership](20261019-correctness-and-state-consistency-audit-details/2-library-and-ownership.md)
> - [3 Disk Artifacts and Cache](20261019-correctness-and-state-consistency-audit-details/3-disk-artifacts-and-cache.md)
> - [4 Events and Progress](20261019-correctness-and-state-consistency-audit-details/4-events-and-progress.md)
> - [5 Upstream Calls, Credentials, and Quotas](20261019-correctness-and-state-consistency-audit-details/5-upstream-call-credentials-and-quotas.md)
> - [6 Rust and Python Pipeline Conventions](20261019-correctness-and-state-consistency-audit-details/6-pipeline-conventions.md)

## How the Audit Was Conducted

- The user requested that Sonnet review the system. The audit is divided into 6 sections, with each section having a dedicated Sonnet agent to review it. The review is read-only, and tests are not executed.
- The goal is to identify instances where "the state is incorrect or inconsistent," not to assess code style. This includes:
  - The same task existing in multiple places with inconsistent data.
  - Multi-step updates failing midway or crashing.
  - Concurrent operations conflicting with each other.
  - State machines skipping steps or having their final states overwritten.
  - Redundant upstream calls.
  - Using expired caches.
  - Errors being suppressed, leaving the system in an incomplete state.
- Each entry describes the specific steps that lead to the error and indicates whether it has been "confirmed" (the code path has been traced from beginning to end) or "suspected" (a specific step hasn't been confirmed).
- A few entries have been marked as "verified" by me, after I reviewed the code myself.

A total of 60 issues were identified, categorized as follows:

| Section                   | Count | High | Medium | Low |
|---------------------------|-------|------|--------|-----|
| Task State Machine        | 10    | 1    | 5      | 4   |
| Library and Ownership      | 14    | 0    | 5      | 9   |
| Disk Artifacts and Cache  | 11    | 0    | 6      | 5   |
| Events and Progress       | 6     | 0    | 1      | 5   |
| Upstream Calls, Credentials, Quotas | 9     | 1    | 4      | 4   |
| Pipeline Conventions       | 10    | 0    | 3      | 7   |

The two "high" severity issues are actually the same problem, identified in different sections. After removing the duplicates, approximately 25 issues need to be addressed.

## Overall Assessment

**The fundamental principles are well-implemented:**
- Temporary files are always written before renaming. Python uses `fsync` before renaming breakpoint files, translation pages, revision logs, and request logs.
- The final state of a task is achieved using Compare-And-Swap (CAS), preventing late writes from overwriting the established final state.
- Event streams are reliable and non-redundant, and the cursor is always accurate.
- Success is determined not only by the exit code but also by the completeness of the artifacts and a page-by-page hash verification.
- Breakpoint fingerprints cover the configuration, including the model, page range, and glossary, preventing incorrect continuation after a configuration change.
- Credentials are written atomically, and inline keys are not stored in the database.

**The issues are concentrated in the "edges"**, meaning the records are written correctly, but the process that reads the records and makes decisions based on them is flawed:
1. Records for preventing duplicate upstream calls are assigned to the wrong task, or they are never marked as "the result is unreliable," making the protection ineffective. This can lead to repeated billing.
2. Several external actions do not notify the runner:
   - Forced deletion;
   - Local re-run;
   - API preemptive finalization;
   - Second API instance;
   - Database recovery.
   As a result, tasks get stuck, are resurrected as "ghost" entries, or the execution log remains at "running."
3. Two sets of rules contradict each other: one set is used for runtime library management, while another is used at startup to recalculate all library entries.
4. Deletion only targets the deleted object: it does not check if other tasks depend on its artifacts, clear the full-text index, or update the document catalog.

## I. Priority: Issues that cause financial loss, task failures, and lack self-recovery

| # | Issue                                                                                                                              | Location      | Verification |
|---|------------------------------------------------------------------------------------------------------------------------------------|---------------|--------------|
| 1 | **OCR duplicate submission fails in the default process.**  The entire translation task puts the OCR process in a child task `<id>-ocr>`, and the record of "submitted to upstream" is stored under the child task name. Checks before retries, failure diagnostics, and "bind to existing receipt" recovery all examine the parent task.  Result:  After a crash or output error, OCR is submitted again, and the bound receipt can never be read. Existing tests put the record directly under the task name, not covering the parent-child structure. | 1#1, 5#1      | Verified: Record uses child task ID, query uses parent task ID |
| 2 | **OCR submission fails during the request (timeout, disconnection), and the record is not marked as "result unreliable,"** remaining at "sent." Retries only recognize the "unreliable" state, so it's re-sent.  `mark_pipeline_dispatch_ambiguous` is not called anywhere in the production code. | 5#2, 1#1      |              |
| 3 | **Translations and proofreads automatically resume after a restart, without checking the request logs.** This resends requests that were already sent. Manual retries require user confirmation, and OCR also prevents this.  This inconsistency exists in three places. | 5#3, 6#6      |              |
| 4 | **Forced deletion of running tasks or libraries does not notify the runner.** The runner continues to run and consume resources.  The next CAS write attempts to insert the task, resurrecting it as a "running" entry without a library. | 1#5, 2#1, 3#5 |              |
| 5 | **There's no self-healing mechanism for "queued/running but no runner is running."**  This only occurs at startup. Tasks can be lost in several places: <br> • Rejected for claiming are silently dropped; <br> • Remote submission failures only log an error; <br> • `let _ = persist_failed_job` in the error branch. <br> Also, CAS only checks the state, not which run it was. After cancellation, it immediately restarts locally, which overwrites the queuing state of the old runner. The cancellation flag also remains in memory, so the next local restart starts with a cancellation. | 1#2, 1#3, 1#7 |              |
| 6 | **All library entries are recalculated as "most recent successful task" at each startup.**  If no successful task exists, the entries are cleared.  The runtime rule preserves failed entries and displays tasks that are running, which is the opposite of the startup rule.  After a restart, failed and progress entries disappear.  When a task is changed to the final state during startup recovery, the library and full-text index are not updated. | 2#3, 2#8      | Verified: `backfill_active_jobs` |
| 7 | **If a抢 preempts the runner and finalizes the state, the record for that run will remain at "running" forever.** Subsequent translation attempts will remain at "waiting," and the record cannot be fixed when read. | 4#1, 1#8      |              |
| 8 | **When translating, if the Python subprocess is forcibly terminated (client disconnect, API shutdown), the page files will be ahead of the breakpoint record.**  The rollback is in the error handling, so it won't be executed during a forced termination.  Each subsequent translation attempt returns a 409 `publication_inconsistent` error, rendering fails because the hash doesn't match, and only re-running the translation stage can fix it. | 3#1            |              |

## II. Secondary: Issues that are difficult to trigger or have a small impact

- **Re-rendering old PDFs locally** (1#4, 3#2, 6#8):
  - `rerun.rs` deletes the old rendered result and OCR child task before verification. If the request fails, the old PDF is lost.
  - If a local re-render fails, the task loses the original PDF, and `previous_output_pdf` is no longer used.
  - Files are deleted before being written to the database, without concurrency protection.
  This also corrects audit item B14: "Old PDF is treated as a new result," which is not actually possible. The real problem is that `rerun.rs` prematurely cleans up.
- **Incomplete deletion** (2#2, 2#4, 2#5, 3#10):
  - Deleting a task does not check if other tasks depend on its translation catalog. Tasks that point to the deleted task will cause a 500 error when reading.
  - Deleting a task does not clear the full-text index, causing search to return the deleted task.
  - Deleting a library does not clear the `data/documents/<id>/` directory.
  - For libraries that are收藏ed in old databases, deletion returns a 500 error, which is not the 409 error documented.
- **Inconsistencies between translated text and artifacts when translation is changed but not re-rendered** (3#3, 3#4): No "PDF expired" mark. Word caches only compare the modification time of the PDF. QA and diagnosis reports are not updated. The fingerprint for merged reading only calculates the manifest, not the page files.
- **Database recovery** (3#6): "Queued/running" tasks are restored as-is from the backup. They only reconcile with the system at the next startup, which means they continue to loop until then.
- **Killing processes without identity verification** (1#6, 1#9, 6#3):
  - When a second API instance starts in the same data directory, it checks for conflicts and kills the worker of the first instance.
  - The startup reconciliation kills the entire process group based on the old PID stored in the database, without verifying if it's actually our worker.
  - `tereminate` in jobsd kills its own process group when it receives `pid=0`.
- **Errors reading stdout** (6#1): The worker exits if there's an error reading the stdout, and no one monitors it. Even if the exit code is 0 and the artifacts are complete, the task is still marked as failed. I suspect that the "watchdog for timeout if no output is written" is still running after the writer exits, so writing to the closed pipe will cause an error, which means the likelihood of a "worker running a complete translation and being paid for it" is lower than the report suggests.
- **Missing "../" protection when unpacking MinerU's returned package** (6#10): This comes from an external service, so it's a security boundary and should be fixed along with section 1.
- The remaining entries are listed in the detailed breakdowns for each section and are not elaborated here. These include:
  - Download uses a production artifact child process without a timeout, which can fill the limited capacity (3#8).
  - The submission interface lacks idempotency keys (5#4).
  - The Python model client leaks concurrent slots when encountering unexpected responses like `choices: []` (5#5).
  - The agent workspace uses the task from the library entry, which links to a running, unfinished task (2#7).
  - After a local re-run, the snapshot of the stage selects from the entire task history, potentially displaying the `finished` state from the previous run (4#2).
  - Tasks that can be resumed have no limit on the number of attempts, leading to a crash loop (1#10).
  - After importing breakpoints from a failed task for resuming, the real-time translation cannot see the inherited page (6#2, suspected).

## III. Low Priority

The remaining approximately 30 entries are of low priority and are detailed in the breakdowns for each section. These include:
- Inconsistent timestamp precision (4#4).
- SSE does not end with the task (4#5, also mentioned in task interface audit B10).
- Preheating lacks a "completed" marker (4#3).
- The cover write is not atomic (3#7).
- The empty result of domain recognition timeout is permanently cached (6#7).
- Potential issues with multi-user quotas (5#9, multi-user is already frozen).

## Recommended Fixes and Order

1. **OCR Duplicate Submission** (Section 1, items 1, 2, and 3): Create a branch for this.
   - Standardize record assignment to the parent task, or query both the main task and the `<id>-ocr` task.
   - Mark submission errors as "result unreliable."
   - Before resuming translations, check the request logs. If there's an "unreliable" state, pause and wait for user confirmation.
   - Create an end-to-end test to reproduce the issue: a complete task, a crash, and a retry should be blocked by a 409 error. Bind the receipt correctly.
2. **Runner Awareness of External Actions** (Section 1, items 4, 5, and 7):
   - Add an "attempt" counter to CAS. Discard writes from the old runner.
   - Do not insert tasks if the task entry does not exist.
   - Cancel the runner before forcing deletion.
   - When an API preemptively finalizes a state, include the entire run in the cancellation.
   - Add a periodic check to handle "queued/running but no runner is running" tasks.

   These are core changes to the runner and require extensive testing.
3. **Library Rule Unification** (Section 1, item 6): Use the same runtime rules for startup backfilling. Only fix library entries that are clearly incorrect, such as those pointing to deleted tasks or libraries from other books.
4. **Forcibly Terminated Translation Process** (Section 1, item 8): Instead of using `kill_on_drop` to kill the writing process, send a SIGTERM first and wait for it to roll back. Alternatively, in the next PATCH, check for "page file ahead of breakpoint" and automatically roll back.
5. Fix the items in section 2 in batches, broken down by section. Fix the "../" protection in unpacking with item 1.
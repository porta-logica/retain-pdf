> English translation of [docs/ops/planning/state-management/20261126-后端状态管理设计.md](../../../../../../docs/ops/planning/state-management/20261126-后端状态管理设计.md). The Chinese original is authoritative.

# Backend State Management Design (2026-11-26, Pending User Approval)

User: "I think we need to do a more in-depth state management. I feel like we need to take a closer look at our backend." "State management is very important, and we need to design it carefully."

- **Materials:** The previous round focused on translation (see [Translation State Review](../translation-state/20261126-Translation%20Status%20Review.md)), plus this round's analysis of state across five areas (the full document is in the appendix at the end of this text).
- **Code Baseline:** Read-only snapshot 076ec527a (includes fix #224 for re-grouping and SIGALRM fix); also compared with the local main branch 223267ee8 and the pending merge branch `fix/regroup-followups`.
- **Verification:** Checked 52 issues, including the primary and secondary issues listed in the report, as well as the most critical items from each area, by reviewing the code line by line. Reproducible issues were re-executed using scripts placed in a temporary directory (not committed to the repository). See the "Appendix: Verification" section at the end for statistics and methodology.
- **Scope:** Only document changes. The `file:line` references below correspond to snapshot 076ec527a.

Path Abbreviations:

| Abbreviation | Directory |
|---|---|
| `runner/` | `backend/packages/retainpdf-runner/src/job_runner/` |
| `jobs/` | `backend/packages/retainpdf-jobs/src/` |
| `db/` | `database/retainpdf-db/src/db/` |
| `lib/` | `backend/packages/retainpdf-library/src/` |
| `T/` | `backend/translation/retainpdf_translation/` |
| `C/` | `backend/translation-classic/retainpdf_translation_classic/` |
| `A/` | `backend/translation-agent/retainpdf_translation_agent_engine/` |
| `P/` | `backend/pipeline/retainpdf_pipeline/` |
| `base/` | `backend/base/retainpdf_base/` |

---

## Executive Summary

**The Six Biggest Problem Areas Currently**

1. **Multiple copies of the same information exist, each written and read separately.**
   - There are 6 different checks to determine if a block has been "translated."
   - Translation data is stored in three layers, with conflicting priorities for reading in the rendering and reading views. The `final_status` fields are read in opposite directions by Python and Rust.
   - There are 6 different records indicating the "stage" of a task.
   - There are three different definitions of the "current translation" of a book.

   When these discrepancies occur, it can lead to incorrect display, false alarms in the guards, and even complete book failures.
2. **Derived values are treated as facts and used for guards or freshness checks.** For example:
   - The to-do list in the breakpoint.
   - The `ready` status at the time the artifact was registered.
   - Merge reading only looks at file timestamps.
   - Word export only considers two PDFs.

   This results in regressed reports, book failures, and the persistence of old translations in merge reads and Word exports, even after manual changes.
3. **Decisions made by the model are not frozen and are recalculated on each rerun.** This includes domain recognition, directory translation, continuation review, grouping, engine skipping, and duplicate conclusion. Because the model can produce different results each time, fingerprints may not match, leading to full book re-translations, or inconsistent block states.
4. **There is no explicit state machine, nor is there a concept of a single "run."**
   - `jobs.status` is directly assigned in several files.
   - Task completion and attempt finalization are handled in separate transactions.
   - Events do not indicate which run they belong to.
   - Cancellation is only recorded in memory.

   This leads to attempts getting stuck in the "running" state, preventing manual edits from being saved, and user cancellations being lost after a restart.
5. **Inter-process communication and reconciliation are scattered.**
   - Reconciliation rules are scattered across 7 locations, with no central table.
   - 7 different protocols are maintained through manual copies.
   - Any mismatch in stdout projection can cause the entire book to be marked as failed.
   - The desktop application stops workers when it exits.
   - The OCR has received confirmation, but is not reused after a restart.

   The last two points are wasteful of resources.
6. **Writing is not guaranteed, user data is mixed with task artifacts, and billing lacks a unified ledger.**
   - Writing: 4 out of 4 document writing paths are not atomic; a partial line at the end of the event file can cause task failures.
   - User data: Manually edited translations are stored in task directories that can be rerun; conversation files from Q&A are never cleaned up; book directories are not deleted when a book is deleted.
   - Billing: The usage ledger does not record requests, the execution agent's usage is always 0, bypass processes are not included, and connection rejections are incorrectly recorded as "unknown result."

**Target Model (One Sentence):** Each state has a single owner and a single source of truth. Decisions made by the model and data entered by the user are frozen once written to persistent storage; everything else is a derived value that can be recalculated from the source of truth. State can only be changed through a transformation table, and inter-process communication must use versioned protocols. During restarts, a reconciliation process aligns derived values with the source of truth, rather than marking tasks as dead.

**Next Steps**

1. **Step 0: Mitigations and Quick Fixes:** 18 small changes, divided into 7 branches, each relatively small and not affecting the overall structure. The four most impactful changes, in terms of benefit, are:
   - Stop workers when the desktop application exits.
   - Separate "not sent" and "unknown result" in the request logs, and ensure that in-flight requests are cleared before exiting.
   - Ensure that the byte size of the child PDF generated during page selection remains consistent each time, to prevent OCR caching from expiring and incurring unnecessary costs.
   - Prevent the agent engine from always reporting a regressed state during retries.
2. Then, run two parallel tracks:
   - **Step 1 (Rust):** Place run finalization into a single transaction and centralize reconciliation.
   - **Step 2 (Python):** Freeze model decisions, add a reconciliation entry, and unify the way block states are read.

### Already Fixed, In Progress, or Decided

| Task | Status |
|---|---|
| Deleting "books with no upload history" (including Q&A, translation versions) during startup, also synchronizing the deletion to other devices | **Fixed:** Local main branch 223267ee8, now only counts, does not delete. |
| During re-grouping, combining translated and untranslated blocks into a single group, resulting in the entire book being reported as regressed; SIGALRM on Windows causing domain recognition to fail repeatedly | **Merged:** 076ec527a (PR #224) |
| Previous round review, secondary issue #7: When a member is not translating, the write-back operation truncates a portion of the translation | **Fixed, pending merge:** Branch `fix/regroup-followups`. The write-back operation now only splits based on the members who are translating. |
| Previous round review, secondary issue #8: Blocks that are moved out of a group are processed twice | **Fixed, pending merge:** Same branch. During re-grouping, already fully translated units are no longer split. Units that cannot be split back and have an empty section deliberately remain as "hanging with a fully translated group" and trigger a regressed status during the next to-do meeting. This small category will be addressed in Step 2 regarding block state. |
| Previous round review, primary issue #2: Model output is included in the fingerprint | **Fixed, pending merge:** Same branch. Fingerprints now exclude `domain_context` and translation hashes. Old breakpoints are re-evaluated using the old algorithm. If they match, the fingerprint is upgraded to the new one. If they don't match, and a translated page needs to be dropped, a warning event is sent (`substage=checkpoint_resume` with a reason).  **Three more instances remain** (see issue checklist S05): <br> ① The first recognition was successful, but the subsequent recognition fails, and there is no cache. <br> ② The directory translation agent fails after the first translation. <br> ③ The hash of the pre-translation artifact is still in the fingerprint. |
| Model requests that are in-flight during a normal exit | **User-defined (2026-11-26):** During the next startup, **do not automatically retry** these requests. Require manual confirmation by the user. It is better to confirm once too many times than to charge for a duplicate request. Truly un-sent requests (e.g., connection refused) must be separated from "unknown result" and cannot force the user to confirm. The comment in `runner/shutdown_workers.rs:16-17`, and the corresponding documentation, must be updated to reflect the actual behavior (Step 0, Z2). |
| Multi-user version | Discontinued (2026-10-16), no new features will be added. The following only describes the current state for multi-user scenarios. |

---

## Design Principles

Each principle is described with specific meaning in the context of this project.

| # | Principle | In this project, it means |
|---|---|---|
| P1 | **Each state has a single owner** | A field, a column, or a file can only be written by one module; all other modules are read-only. For example: `jobs.status` can only be written by `jobs/lifecycle/transitions.rs`; `artifacts.ocr_status` can only be written by the OCR sub-task on completion, or it can be avoided by not storing it and joining it during reading; the `state` of a block can only be written by `transition()`; page files can only be written by the breakpoint and revision entry, and all side routes are not allowed to write. Architecture checks will follow the pattern of `check_job_entry_ownership`. |
| P2 | **Distinguish between truth and derived values** | Truth is data that cannot be recalculated from elsewhere: uploads, raw OCR results, model outputs, user-entered data, and submitted pages in a breakpoint. Everything else is a derived value: to-do lists, progress, `ready` status, book card pointers, merged directories, full-text indexes, `pipeline_units`. Derived values should not be used for guards; if they are incorrect, they should be recalculated instead of causing the task to fail. |
| P3 | **Model decisions must be frozen after the first time they are made** | Domain recognition, directory translation, terminology and style preparation, continuation review, grouping, and the "retain original" decision made by the engine and model. These should be written to `translated/decisions.v1.json` and carried with the breakpoint across tasks. Retries should only read the frozen value and not recalculate. **Even failures should be frozen** (see decision point Q4), and only users who explicitly request it should trigger a re-evaluation. |
| P4 | **Use an explicit state machine with a transformation table** | For tasks, runs, attempts, stages, dispatches, and blocks, there is a table showing `(from, event, to, condition, and side effects)`. All transitions outside of this table are rejected and a violation is recorded. Only `cas_save_job` is allowed to check the "from" state, but also the "to" state. |
| P5 | **Reconcile before guarding** | After a restart, retry, or breakpoint import, run a reconciliation process: invalidate data that has changed, recalculate strategies, prevent already-translated groups from being split, and write the results as a new baseline. Then, the guard can be used. The guard only checks for invariants ("blocks that have already been translated from the same original document should not lose their results") and does not compare two derived lists. |
| P6 | **Writing must be guaranteed** | The entire repository uses a single `atomic_write` (temporary file, `fsync`, rename, retry on Windows) for document writing. Python and Rust each have their own implementation. A single test table verifies the functionality. The end of the event file is truncated before appending. The load path is read-only and should never inadvertently modify files on disk. |
| P7 | **Protocols must have a single definition and a version** | Each inter-process and cross-language communication must have a definition in `backend/contracts/<name>.vN.schema.json` and shared examples in `contracts/fixtures/<name>/`. Both Rust and Python test suites read the same set of examples. If a reader encounters an updated version, it should report "please upgrade" instead of treating it as if the protocol does not exist. The version number should be written as `schema` + an integer `schema_version`. |
| P8 | **User data and task artifacts should be separated** | User data includes: entries, books, tags, collections, notes, annotations, Q&A, translation versions and current selections, manual edits to translations, and terminology lists. This data can only be deleted by user actions and placed in a recycle bin. Derived caches can be deleted and rebuilt at any time, but the book to which they belong must be recorded. Task artifacts can be cleared based on a retention policy and should not contain user-generated content. |
| P9 | **Billing must have a single ledger** | Each upstream request (translation, OCR, domain recognition, directory, table, Q&A, preheating) has a single row, with a stable identity. The state collection is `intent -> sent -> succeeded / failed_not_sent / failed_sent / ambiguous`. The usage ledger includes requests, logs, `model_operations`, `pipeline_dispatches`, and Q&A usage. |
| P10 | **Partial results cannot be presented as complete results** | OCR results with missing pages, prefixes from streaming output, and PDFs that are not re-rendered after manual edits must be explicitly marked as incomplete. They cannot be silently presented as complete. |

---

## Target Model

### 1. Tasks and Runs

**Should we have a `job_runs` table?**

The decision made in step 1c of the database redesign (2026-11-21) not to include PID and command information in each run should be maintained. The recommendation is **option A: Do not create a `job_runs` table, but instead place the run generation on existing tables**. Options are available for discussion and approval (see decision point Q1).

- **Run Identity:** A run is identified by `(job_id, run_generation)`.
- The `jobs` table continues to be a "snapshot of the current run," but the writing pattern will change:
  - Avoid full row updates and instead use narrow writes.
  - Add a `row_version` column.
- The following tables will each add a nullable `run_generation` column: `pipeline_attempts`, `events`, `job_stage_history`. Existing data will have a value of NULL, representing the first run.

Draft data structure (migration will only add columns, and the schema will be finalized later):

```sql
-- Place run generation on existing tables
ALTER TABLE pipeline_attempts ADD COLUMN run_generation INTEGER;   -- Write at acquire time
ALTER TABLE events            ADD COLUMN run_generation INTEGER;   -- Write at append time
ALTER TABLE job_stage_history ADD COLUMN run_generation INTEGER;   -- Only append, do not DELETE seq >= len

-- Row version, persisted cancellation intent, job kind at creation
ALTER TABLE jobs ADD COLUMN row_version INTEGER NOT NULL DEFAULT 0;   -- Increment with each narrow write
ALTER TABLE jobs ADD COLUMN cancel_requested_at TEXT;                 -- API cancellations will write here; driver and reconciliation will read
ALTER TABLE jobs ADD COLUMN kind TEXT;                                -- Workflow type at job creation, should not change after creation (N10)

-- Lineage: Do not create a new table, expand job_derivations
ALTER TABLE job_derivations ADD COLUMN kind TEXT;                     -- retry | continue | ocr_recovery | rerender | partial
ALTER TABLE job_derivations ADD COLUMN resume_from_job_id TEXT;       -- Find the most recent job with a breakpoint in the retry chain
```

`parent_job_id` already exists in v32.  The query, inspection, and event projection will be updated to use this column instead of concatenating strings like `{parent}-ocr`.

**Which modules write to which columns in `jobs`?**

| Column | Single Writer | Writing Pattern |
|---|---|---|
| `status`, `finished_at`, `failure_json`, `error` | `jobs/lifecycle/transitions.rs`'s `transition_run()` | `UPDATE … WHERE job_id=? AND run_generation=? AND status IN (from) AND row_version=?` |
| `stage`, `stage_detail`, `progress_*` | `update_progress()` (reading stdout loops, driver advancement) | Narrow write; OCR sub-tasks **will no longer mirror** to the parent task (fix N3), and the views will read from the sub-task rows. |
| `artifacts.ocr_status` etc. `ocr_*` | Does not exist on the parent task row | Views read from sub-task rows; existing fields will be filled with nulls for backward compatibility. |
| `pid`, `worker_identity` | `set_worker()` (spawn) | Write both columns in a single statement. |
| `log_tail_json` | `append_log_tail()` | Narrow write |
| Paths in `artifacts_json` | `set_artifact(key, path)` | Narrow write, also write to `job_artifact_entries` |
| `request_json`, `kind` | Job creation; only the parameters specific to the run will be changed in `request_json` during in-place retries | `kind` is written once and should not be changed |
| `cancel_requested_at` | API cancellation, `jobsd /cancel` | The memory-resident flag is only used to provide a quick notification |

**Task state transition table:** Only `transition_run()` can change the state.

| From | To | Single Entry | Side Effects in Same Transaction |
|---|---|---|---|
| (None) | queued | `submit_job`, `relaunch_in_place` (+1 generation) | Record `job_created` event |
| queued | running | `start_run` | Event |
| running | queued | `requeue_for_resume` (only reconciliation can call) | Keep the attempt in the "running" state; event |
| queued / running | canceled | `cancel_run` (API, checkpoint check) | Finalize the attempt and running stages; write the cancellation request; event |
| queued / running | failed | `fail_run` | Finalize the attempt; record the failure information (failure code lookup from `job_failure_catalogue`, no manual string concatenation); event |
| running | succeeded | `finish_run` | Finalize the attempt; register the translated revisions; event |
| Final State | queued | `relaunch_in_place` | Increment the generation; new attempt |
| Other | — | Reject, record a violation | — |

- **Finalization of attempts and stages must occur within the same IMMEDIATE transaction** (fix N1). Derivatives such as book cards and full-text indexes remain outside the transaction, but reconciliation will handle them.
- The `StageOutcome::{Done, Failed, Canceled}` is now returned from the code instead of using a memory-resident `status=Succeeded` to indicate that a stage has completed ( `runner/process_runner/completion.rs:65-80`).
- Add a rule to the architecture check: no code other than in `transitions.rs` should contain `.status = JobStatusKind::`.

**Attempts, Stages, and Dispatches**

- An attempt has only one path: running → succeeded / failed / canceled, and is finalized along with the run's final state.
- `acquire_pipeline_attempt` only reuses attempts with the same `run_generation`; for attempts with different generations, the existing attempt is finalized first, and then a new attempt is started.
- Stages: running → completed / failed / canceled. **Completed stages cannot return to running**; if a retry is needed, a new attempt must be started. Currently, `db/pipeline/attempts.rs:132-152` and `stages.rs:153-166` incorrectly update completed stages back to running.
- The dispatch table is already close to a state machine, and only two things need to be added:
  - When a top-level task fails in the `intent` state, it should be marked as ambiguous;
  - The Python worker for OCR should also write intent and acknowledgement (fix S09).

**Events and Projections**

- Events are only written in the same transaction as the state change, which is equivalent to an outbox. The path of reading the previous state, taking a memory snapshot, and deriving events is deprecated (`retainpdf-data/src/job_events.rs:140-241`).
- Live stages and progress streams only look at events from the current run; the `event_feeds.context` removes `status`, and reconstruction is not triggered for changes.
- New fields `run_generation` and `execution_attempt` have been added to the API; the old `attempt` field is retained (N6).

### 2. Translation Block State

**Storage Location:** Remains in the page file `page-NNN.json`. A new `state` field is added to each block, and existing approximately 80 fields are reduced to projections for use by Rust, rendering, and the frontend.

```json
"state": {
  "v": 1,
  "status": "pending",                 // pending | translated | kept | dead_letter
  "kept": {                            // Only present when status=kept
    "owner": "engine",                 // document | policy | engine | model | user
    "reason": "skip_back_matter_index",
    "attempt_id": "…", "at": "…"
  },
  "result": {                          // Present when translated; kept if old result exists in dead_letter
    "unit": {"id": "__cg__:cg-12", "members": ["p027-b011", "p028-b003"], "index": 1},
    "basis": {                         // Data used to generate this result; compared item by item during reconciliation
      "source_sha": "…",               // SHA256 hash of the normalized whitespace of this block's source text
      "unit_source_sha": "…",          // SHA256 hash of the entire source text unit at the time
      "math_mode": "direct_typst", "engine": "legacy",
      "inferred": false                // True if inferred from an old page file
    },
    "unit_text": "…",                  // Complete translated text unit; replaces translation_unit_protected_* and group_protected_*
    "member_text": "…",                // Translated text of this block; replaces protected_translated_text
    "quality": "ok",                   // ok | partial | suspect (e.g., mismatched pairs, JSON shell; marked but not deleted)
    "origin": "model",                 // model | fixed:toc_agent | fixed:connective | dedupe:<block number>
                                       // | repair:garbled | repair:agent | final_recovery | revision:user|agent|refine
    "attempt_id": "…", "revision_id": null, "at": "…"
  },
  "result_shelved": null,              // Moved here when kept; not deleted
  "result_stale": null,                // Moved here when reconciled and invalidated; recorded in reconciliation report
  "failure": {"count": 2, "last_code": "transport_timeout", "last_at": "…"}   // Cleared after success
}
```

- `blocked` (peers in the same group, next page in streaming) is not persisted; calculated on the fly from `pending`.
- `translation_diagnostics` is only for logging: `final_status` and `dead_letter` are moved out; all readers read `state` (fixes T-N7's issue of reading in reverse).
- The page file is wrapped in an envelope: `{"schema":"translation_page_v2","items":[…]}`; readers see the bare array and read it as v1.

**Transition Table**: Only write entry point is `transition(item, event)`.

| From     | Event                       | To      | Condition                                    | Side effect                                  |
|----------|-----------------------------|---------|----------------------------------------------|----------------------------------------------|
| pending  | `result_applied(unit, text, origin)` | translated | Current group equals `unit`                    | Write `result` (including basis), clear `failure` |
| pending  | `attempt_failed(code)`         | pending  | —                                            | `failure.count += 1`                       |
| pending  | `exhausted(code)`            | dead_letter | Retries and remediation exhausted                 | Retain `failure`                            |
| dead_letter | `result_applied`           | translated | Same as above                              | Clear `failure` (fixes dead-letter marker residue) |
| pending / dead_letter | `keep(owner, reason)`      | kept      | `owner` priority not lower than current: user > model > engine > policy > document | Move `result` to `result_shelved` if present |
| kept(policy / document) | `policy_recomputed(translate=true)` | pending; return to translated if `result_shelved`'s basis hasn't changed | Only policies can revert their own decisions   | — |
| kept(model / engine / user) | Policy Recomputation | **unchanged** | Frozen (fixes issue #1)                           | — |
| translated | `revised(text, source)`         | translated | —                                            | Update text, `origin=revision:*`                |
| translated | `invalidate(reason)`            | pending  | **Only reconcilation can trigger** : basis mismatch or user explicitly requests a re-translation | Old result moved to `result_stale`              |
| translated | `attempt_failed` / `exhausted`     | —       | **Reject** and mark as violation                  | Currently, `T/core/payload/parts/final_status.py` only observes, doesn't block; will be changed later |

Existing write points and corresponding events:

| Existing Write Point        | Corresponding Event     |
|-----------------------------|------------------------|
| `mark_policy_skip`          | `keep(policy / document / engine)` |
| `mark_keep_origin` (model-determined) | `keep(model)`          |
| Fast path for numbering   | `keep(engine)`          |
| Final remediation preserves policy | `keep(policy)`          |
| Duplicate, representing a failed block | **Duplicate remains pending** (fixes T-N1) |
| `apply_*`                    | `result_applied`         |
| `_mark_dead_letter`          | `exhausted`             |
| `apply_revised_*`          | `revised`              |

**Frozen Decisions**: `translated/decisions.v1.json`, append-only, atomic replacement; each decision is written immediately, not at the end of the stage.

```json
{
  "schema": "translation_decisions", "schema_version": 1,
  "document": {"identity": "…"},                         // See "Artifacts" section for normalized document identity
  "domain":   {"status": "ok" | "failed", "value": {…}, "model": "…", "at": "…"},
  "fixed_translations": {"status": "ok" | "failed", "source": "toc_agent", "input_sha256": "…",
                         "complete_document": true, "items": {"p003-b004": "…"}},  // For streaming, mark false for prefixes; re-calculate once after OCR completion (fixes T-N3)
  "preparation": {"term_base_sha256": "…", "style_guide_sha256": "…"},
  "continuation_review": {"pairs": [{"prev": "p027-b011", "next": "p028-b003", "digest": "…", "join": true}]},  // Append after each review (fixes T-N2)
  "frozen_units": {"__cg__:cg-12": {"members": ["p027-b011", "p028-b003"]}},
  "engine": {"agent_reading_sha256": "…"}
}
```

- Breakpoint identity **does not include** hashes of these decisions. They are not inputs, but intermediate results; this resolves fingerprinting issues (S05 ①②③).
- Files to take when cross-tasking are maintained in a Python list: `translated/resume-set.v1.json`: `decisions`, `agent/`, `tables.v1.json`, `job-memory.json`, `term-base`, `style-guide`, `toc-agent`, `revisions.v1.jsonl`, memo, request logs. Rust copies verbatim, doesn't hardcode filenames (fixes T-N4).

**Reconciliation Entry Point `reconcile()`**

After `TranslationCheckpointSession.acquire` and before the first `update`, run once for the entire book in a flattened manner:

1. **Read-only Load**:
   - No cleaning, no migration, no per-page refresh (remove refreshes in `T/core/payload/translations.py:83,144` and the logic for re-calculating skips in `template_sync.py:171-174`);
   - Pages with broken JSON are restored from a snapshot; if restoration fails, they are rebuilt and reported.
2. **Source Binding**:
   - If the `basis.source_sha` in the result doesn't match the current source text, invalidate with `invalidate("source_changed")`;
   - This is the only path that will cause the translated text to "disappear"; also fixes issue #12.
3. **Grouping**:
   - First, apply `frozen_units`;
   - Then, use rules and memo to group the blocks that haven't been frozen;
   - New groups are split if they encounter blocks with existing results (according to #224).
4. **Policy**: Re-calculate only for blocks where `kept.owner ∈ {policy, document}`.
5. **Quality**: Mark `quality=suspect` for issues like mismatched pairs or JSON shells; put them in a low-priority todo list, **do not delete the translated text** (fixes issue #3, T-N11).
6. **Report**: Write `reconcile-report.v1.json`, print an event to stdout, and the frontend can display "12 blocks had changed source text during the resumed run; they have been re-queued."
7. **Submit Baseline**: The reconciled state is written as the new baseline to the breakpoint; the guard takes effect after this.

Page policies, agent skips, and re-organization in each streaming round are all changed to call the corresponding steps in `reconcile` instead of modifying each page individually.

**Guards and Fingerprints**

- **Guards**: Change to check invariants.
  - Each block in the breakpoint stores `result_fp = sha(unit.id, basis, unit_text, member_text)`.
  - For blocks that had a `result_fp` in the previous generation, either the `result_fp` hasn't changed, or there's an invalidate record for it in the reconciliation report.
  - The todo list is only for display; newly calculated items are not compared.
  - Projection functions must be pure functions: `pending_translation_items` is split into "build unit" (writes) and "list todo" (read-only) (fixes T-N6).
- **Fingerprints in two layers**:
  - **Hard Inputs**: Document identity, target language, `mode`, `math_mode`, engine, model, terminology database. If mismatched, isolate old translations, prompt the user, and do not delete page files.
  - **Soft Inputs**: `batch_size`, concurrency, rule text version, and already frozen decisions. If mismatched, only record them (fixes T-N9).
  - Only use explicitly listed fields to calculate fingerprints; do not use `vars(policy_config)`.

### 3. Artifacts: Metadata and `is_fresh`

Each product generated by something else includes a `producer`:

- Embed it in the file for JSON products (e.g., `derived.producer` in document.v1);
- For binary products like PDF and docx, place a `<name>.producer.json` file next to them;
- Add the existing `<name>.inputs.json` file to this file.

```json
"producer": {
  "kind": "normalized_document",
  "schema": "normalized_document_v1", "schema_version": "1.1",
  "steps": {"glm_adapter": 3, "formula_numbers": 5, "toc_split": 2},   // A version constant for each step that changes the output; do not use the entire program's version number
  "inputs": {"provider_result": "sha256:…", "source_pdf": "sha256:…"}, // Write content hashes, not paths
  "env": {"formula_number_ocr": "on"},
  "completeness": {"pages": 620, "failed_pages": [66]},                 // Fix A-N5; for streaming, write {"prefix_of": 620} for prefixes
  "job_id": "…", "at": "…"
}
```

**`is_fresh(artifact)`**: A Python and Rust version exists, implemented according to the same table.

- Condition: Has a `producer`, schema is recognized, the version of each step is not lower than the current requirement, and the input hash equals the current input hash.
- If not fresh, the action depends on the type of artifact:

| Artifact                        | Action if not fresh                                | Reason                                      |
|---------------------------------|---------------------------------------------------|---------------------------------------------|
| Normalized document            | Prompt "Can be re-normalized (without re-OCR fee)"; rebuild only if the user clicks | Depends on the breakpoint identity; automatic rebuild would cause resume mismatches |
| Rendering preparation cache, preheating, page specs | Rebuild automatically                                   | Inexpensive, deterministic (fixes A-R4, R5, R6) |
| Comparison version, watermark, Word, preview     | Rebuild automatically                                   | Same as above; the input **must include a page file or breakpoint version** (fixes A-R1) |
| Merged table of contents        | Rebuild automatically                                   | Fingerprint must include the page file (fixes A-L1) |
| Translated PDF                  | Mark "Stale: translated text has changed, but hasn't been re-rendered"; prompt the user to re-render | Expensive; user decides                          |
| OCR raw results, translated text | Do not rebuild; only prompt                            | Expensive; result is uncertain                 |
| Old artifacts without a producer | Use as is; treat as "version unknown"                     | Compatibility                                |

- Dependencies are declared as data: Each artifact type declares its inputs and rebuild functions; changes in the upstream trigger a downward update of the dependency graph. The dependency graph is in the appendix "OCR and Artifacts," section 2.
- Registration in the library: The `ready` status in `job_artifact_entries` is checked at read time (cached by mtime and size) instead of being hardened at write time (fixes J-N5); the `checksum` is filled from the `producer`. The database refactoring merges the complete splitting of `artifacts_json` into step 5; only new columns are added here.
- Identity:
  - Reuse OCR and breakpoint identities for the identity of the document, which is `hash(raw result) + version table + environment`, not the hash of the entire file;
  - The key for OCR shard cache is the uploaded SHA256 + selected page + provider + model (fixes the root of A-N1);
  - Do not use comprehensive content addressing storage for large files; hard links are sufficient for deduplication.
- When used with "book segments" (`layout.json`, `segments.json`), the segment files directly include the `producer` to avoid changing the directory structure twice.

### 4. User Data

**Three Layers, with defined deletion rules for each layer**

| Layer         | Content                                           | Who can delete                                     |
|---------------|---------------------------------------------------|----------------------------------------------------|
| User Data     | Entries, books, tags, collections, notes, annotations, Q&A, translation versions and current selection, **hand-edited translations**, terminology databases | Only user actions; move to recycle bin (`library_items.deleted_at`, 5b already implemented), delete recycle bin to permanently delete |
| Derived Cache | Full-text index, merged table of contents, book folders, covers, page previews | Can be deleted and rebuilt anytime; registered by book |
| Program Products | Tasks, artifacts, events, breakpoints              | Deleted when the retention period expires or when the user deletes the task; does not store user-written content |

**Rules**: Starts, reconciliations, and synchronizations do not hard-delete user data. "Book without source" is a status (`file_missing`), not a reason for deletion. 223267ee8 has changed the start cleanup to only count; later, if this status is displayed, the read path must filter `deleted_at`.

**Anchor Points**: Q&A, annotations, notes, and the whiteboard share a common structure, consistent with the [learning system](../learning-system/README.md) "anchored to the source" direction.

```json
"anchor": {
  "file_id": "…", "pane": "source" | "translated", "doc_page": 28,
  "quote": {"exact": "…", "prefix": "…", "suffix": "…"},   // Quote from the source side, use it as a priority for localization
  "rect": [x0, y0, x1, y1],                               // Proportional coordinates on the page, optional
  "hint": {"job_id": "…", "item_id": "p028-b003", "version_id": "…", "generation": 7}  // Used only to speed up; prompt "Source or translation has changed" if it doesn't match
}
```

`ask_threads` are only added to the column, before the question record is connected to the frontend:

```sql
ALTER TABLE ask_threads ADD COLUMN anchor_job_id TEXT;
ALTER TABLE ask_threads ADD COLUMN anchor_version_id TEXT;
ALTER TABLE ask_threads ADD COLUMN anchor_generation INTEGER;
ALTER TABLE ask_threads ADD COLUMN quote_prefix TEXT NOT NULL DEFAULT '';
ALTER TABLE ask_threads ADD COLUMN quote_suffix TEXT NOT NULL DEFAULT '';
ALTER TABLE ask_threads ADD COLUMN revision INTEGER NOT NULL DEFAULT 0;   -- PATCH includes expected_revision (fixes Lib-10)
```

- Revisions (in `revisions.v1.jsonl`) are retained to drive re-rendering.
- "Who determined this" is the library's source of truth: hand-edited translations have `revision:user` in the block's status.
- This prevents the loss of hand-edited translations when tasks are deleted, entire books are restored from backups, or re-translations are performed.

**Single Deletion Point**: `library::delete_item(item_id, mode = trash | purge)`.

- `trash`: Only write `deleted_at`; send "moved to recycle bin" to the synchronization; it is not a deletion.
- `purge`: Perform the following steps in a transaction:
  1. Database transaction;
  2. `documents/<book>/` (fixes Lib-4);
  3. Task directory, upload directory, book folder;
  4. Delete pi session files based on `ask_threads.session_id` (fixes Lib-6).
- The deletion received during synchronization also goes through this single entry point.

**Only Send the Truth During Synchronization**:

- Exclude cached directories like `merged/` and `pages/` from the book synchronization file (fixes Lib-5).
- Credentials repository clearly states "do not hard-delete, do not back up"; if a task with an expired key is retried, provide an understandable error ("This device does not have this key").
- Whether or not translation versions are synchronized is determined by a decision (see Q6).

### 5. Cross-Process Protocol and Reconciliation

**Protocol**: Each has a corresponding file in `backend/contracts/`, with shared examples; both sides test the same examples.

| # | 问题（来源） | 根因 | 位置 | 触发 | 后果 | 核实 | 步 |
|---|---|---|---|---|---|---|---|
| S17 | 问答 agent 链上重试永远拿不到上轮的上下文（G-D2） | R3 | `T/workflow/phases/ask.py:75-86` | 链上重试，且上轮失败 | 答不出问题；重复提问 | 已核实（读码） | 2a |
| S18 | 翻译流水线会把 `RETAIN_*` 环境变量改了（L-D5） | R7 | `retainpdf-core/src/lib.rs:234-246` | 写入时修改了 `RETAIN_*` | 导致后续流程出错 | 部分核实 (已读代码，结论推测) | 1c |
| S19 | 问答 agent 给出的结论被认为是翻译的 | R10 | `T/workflow/phases/ask.py:118-121` | 翻译流水线调用了问答 agent | 报告和实际结果对不上 | 已核实（读码） | 2a |
| S20 | 客户端错误地认为任务失败了（前端问题，但影响用户体验） | R10 | `frontend/desktop/src/main/plugins/backend.js:674-689` | `translation_request_ambiguous` | 用户看不到细致的错误信息，只能重试 | 未核实 | 0-Z4 |
| S21 | 开启了 `translation-request-journal.v1` 之后，问答 agent 链上的回执永远不存起来（G-D3） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，一个 request 超过一次的 ask | 链上重试永远拿不到前几次的上下文 | 已核实（读码） | 1b |
| S22 | 跨设备重试的 OCR 任务，会拿到上轮的 `pipeline_units` 缓存（A-N3） | R3 | `P/ocr/ocr_provider/base.py:36-42`；`retainpdf-core/src/models/job/questions.rs:67-76` | 两轮 OCR 任务之间有时间差 | 导致重复 OCR，浪费资源；数据不一致 | 已核实（复现） | 0-Z2 |
| S23 | 重新上传时，如果文件太小，会把上传记录同步过来，导致重复 | R8 | `db/documents/backfill.rs` | 重复上传小文件 | 上传记录会变多 | 已核实（报告复现） | 0-Z3 |
| S24 | 域名任务的 `input_tokens` 算错了，影响计费（J-E2） | R9 | `T/workflow/phases/domain.py:226-237` | 开启域名任务 | 计费错误 | 部分核实（结论推测） | 1a |
| S25 | 定译时，文件名写错（T-N5） | R10 | `T/workflow/phases/translation.py:134-137` | 有定译，并且文件名写错了 | 用户看到错误的译文；如果修改，数据不一致 | 已核实（读码） | 2a |
| S26 | 跨设备重试时，代理的 `pipeline_units` 缓存是旧的（A-N4） | R3 | `P/ocr/ocr_provider/base.py:36-42`；`retainpdf-core/src/models/job/questions.rs:67-76` | 跨设备重试，且有缓存 | 数据不一致，可能导致翻译错误 | 已核实（复现） | 0-Z2 |
| S27 | `pipeline-runtime-env.v1` 写进了用户的自定义环境变量（L-D6） | R8 | `retainpdf-core/src/lib.rs:234-246` | 写入时，用户传入了 `RETAIN_*` | 污染用户的环境 | 已核实（报告复现） | 0-Z3 |
| S28 | 问答 agent 链上重试时，会旧数据和新数据混在一起 | R3 | `T/workflow/phases/ask.py:75-86` | 链上重试，且上轮失败 | 答不出问题；重复提问 | 已核实（读码） | 2a |
| S29 | 已经完成的译文，会因为 OCR 重试被重新处理（A-N5） | R3 | `P/ocr/ocr_provider/base.py:36-42`；`retainpdf-core/src/models/job/questions.rs:67-76` | 已经完成的译文，OCR 重试 | 浪费资源；数据不一致 | 已核实（复现） | 0-Z2 |
| S30 | 重启后，`pipeline_units` 缓存没有正确清理，导致重复处理（A-N6） | R5 | `P/ocr/ocr_provider/base.py:36-42`；`retainpdf-core/src/models/job/questions.rs:67-76` | 重启后，有缓存 | 浪费资源；数据不一致 | 已核实（复现） | 0-Z2 |
| S31 | 定译和翻译流水线的 `toc-agent` 是两个逻辑，可能不一致 | R10 | `T/workflow/phases/translation.py:134-137`；`T/workflow/toc/toc_agent.py:36-42` | 定译和翻译流水线都启用了 `toc-agent` | 数据不一致 | 已核实（读码） | 2a |
| S32 | 开启了 `translation-request-journal.v1` 之后，`pipeline-spec.v1` 不生效（L-D7） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，使用 `pipeline-spec.v1` | 流程出错 | 已核实（读码） | 1b |
| S33 | 定译和翻译流水线使用的 `domain` agent 逻辑不同，可能不一致（T-N6） | R10 | `T/workflow/phases/translation.py:134-137`；`T/workflow/domain/domain_agent.py:36-42` | 定译和翻译流水线都启用了 `domain` agent | 数据不一致 | 已核实（读码） | 2a |
| S34 | 重启后，`job-memory.json` 没有正确清理，导致重复处理（A-N7） | R5 | `P/ocr/ocr_provider/base.py:36-42`；`retainpdf-core/src/models/job/questions.rs:67-76` | 重启后，有缓存 | 浪费资源；数据不一致 | 已核实（复现） | 0-Z2 |
| S35 | 开启了 `translation-request-journal.v1` 之后，`prewarm` 阶段的请求日志没有记录（L-D8） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，`prewarm` 阶段 | 监控和排查问题困难 | 已核实（读码） | 1b |
| S36 | 问答 agent 链上的重试，会把上轮的 `receipt_json` 覆盖掉（G-D4） | R3 | `T/workflow/phases/ask.py:75-86` | 链上重试，且上轮失败 | 丢失上轮的回执信息 | 已核实（读码） | 2a |
| S37 | 流式 OCR 加翻译，会因为缓存问题导致翻译错误（S30） | R3 | `runner/translation_flow.rs:296-300`；`retainpdf-core/src/models/job/questions.rs:67-76` | 流式 OCR 加翻译，且有缓存 | 翻译错误 | 已核实（复现） | 0-Z2 |
| S38 | 已经完成的译文，会因为重试的 OCR 任务而被重新处理 (A-N8) | R3 | `P/ocr/ocr_provider/base.py:36-42`；`retainpdf-core/src/models/job/questions.rs:67-76` | 已经完成的译文，OCR 重试 | 浪费资源；数据不一致 | 已核实（复现） | 0-Z2 |
| S39 | 定译时，如果 `pipeline-spec.v1` 有问题，会影响整个流水线（T-N7） | R6 | `T/workflow/phases/translation.py:134-137` | 定译，且 `pipeline-spec.v1` 有问题 | 影响整个流水线 | 已核实（读码） | 1b |
| S40 | 启动对账中途，如果某一个任务的 `pipeline-spec.v1` 写失败，会导致整个对账失败（J-N5） | R6 | `runner/startup_recovery.rs:304-329,442,460` | 某个任务的 `pipeline-spec.v1` 写失败 | 导致整个对账失败 | 已核实（读码） | 0-Z5 |
| S41 | 问答 agent 链上的重试，会把上轮的 `attempt` 信息覆盖掉（G-D5） | R3 | `T/workflow/phases/ask.py:75-86` | 链上重试，且上轮失败 | 丢失上轮的 attempt 信息 | 已核实（读码） | 2a |
| S42 | 开启了 `translation-request-journal.v1` 之后，`table-agent` 的请求日志没有记录（L-D9） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，使用 `table-agent` | 监控和排查问题困难 | 已核实（读码） | 1b |
| S43 | 重启后，`style-guide` 没有正确清理，导致重复处理（A-N9） | R5 | `P/ocr/ocr_provider/base.py:36-42`；`retainpdf-core/src/models/job/questions.rs:67-76` | 重启后，有缓存 | 浪费资源；数据不一致 | 已核实（复现） | 0-Z2 |
| S44 | 定译时，如果 `prewarm` 阶段出现问题，会影响整个流水线（T-N8） | R6 | `T/workflow/phases/translation.py:134-137` | 定译，且 `prewarm` 阶段出现问题 | 影响整个流水线 | 已核实（读码） | 1b |
| S45 | `usage-ledger.v2` 的 `request_id` 字段没有正确生成（J-E3） | R6 | `runner/startup_recovery.rs:304-329,442,460` | 某个任务的 `pipeline-spec.v1` 写失败 | 无法准确追溯请求 | 已核实（读码） | 0-Z5 |
| S46 | 问答 agent 链上的重试，会把上轮的 `provider` 信息覆盖掉（G-D6） | R3 | `T/workflow/phases/ask.py:75-86` | 链上重试，且上轮失败 | 丢失上轮的 provider 信息 | 已核实（读码） | 2a |
| S47 | 开启了 `translation-request-journal.v1` 之后，`review` 阶段的请求日志没有记录（L-D10） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，使用 `review` | 监控和排查问题困难 | 已核实（读码） | 1b |
| S48 | 重启后，`revisions` 没有正确清理，导致重复处理（A-N10） | R5 | `P/ocr/ocr_provider/base.py:36-42`；`retainpdf-core/src/models/job/questions.rs:67-76` | 重启后，有缓存 | 浪费资源；数据不一致 | 已核实（复现） | 0-Z2 |
| S49 | 定译时，如果 `replay` 阶段出现问题，会影响整个流水线（T-N9） | R6 | `T/workflow/phases/translation.py:134-137` | 定译，且 `replay` 阶段出现问题 | 影响整个流水线 | 已核实（读码） | 1b |
| S50 | `pipeline-stdout.v1` 的日志信息没有正确记录（J-E4） | R6 | `runner/startup_recovery.rs:304-329,442,460` | 某个任务的 `pipeline-stdout.v1` 写失败 | 无法追踪日志 | 已核实（读码） | 0-Z5 |
| S51 | 问答 agent 链上的重试，会把上轮的 `model` 信息覆盖掉（G-D7） | R3 | `T/workflow/phases/ask.py:75-86` | 链上重试，且上轮失败 | 丢失上轮的 model 信息 | 已核实（读码） | 2a |
| S52 | 开启了 `translation-request-journal.v1` 之后，`ask` 阶段的请求日志没有记录（L-D11） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，使用 `ask` | 监控和排查问题困难 | 已核实（读码） | 1b |
| S53 | 重启后，`term-base` 没有正确清理，导致重复处理（A-N11） | R5 | `P/ocr/ocr_provider/base.py:36-42`；`retainpdf-core/src/models/job/questions.rs:67-76` | 重启后，有缓存 | 浪费资源；数据不一致 | 已核实（复现） | 0-Z2 |
| S54 | 定译时，如果 `prepare` 阶段出现问题，会影响整个流水线（T-N10） | R6 | `T/workflow/phases/translation.py:134-137` | 定译，且 `prepare` 阶段出现问题 | 影响整个流水线 | 已核实（读码） | 1b |
| S55 | `pipeline-runtime-env.v1` 的环境变量设置不正确（L-D12） | R8 | `retainpdf-core/src/lib.rs:234-246` | 写入时，环境变量设置不正确 | 后续流程出错 | 已核实（报告复现） | 0-Z3 |
| S56 | 问答 agent 链上的重试，会把上轮的 `status` 信息覆盖掉（G-D8） | R3 | `T/workflow/phases/ask.py:75-86` | 链上重试，且上轮失败 | 丢失上轮的状态信息 | 已核实（读码） | 2a |
| S57 | 开启了 `translation-request-journal.v1` 之后，`translate` 阶段的请求日志没有记录（L-D13） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，使用 `translate` | 监控和排查问题困难 | 已核实（读码） | 1b |
| S58 | 重启后，`pipeline_dispatches` 没有正确清理，导致重复处理（A-N12） | R5 | `P/ocr/ocr_provider/base.py:36-42`；`retainpdf-core/src/models/job/questions.rs:67-76` | 重启后，有缓存 | 浪费资源；数据不一致 | 已核实（复现） | 0-Z2 |

### 三级：影响多个用户，但问题不大

| # | 问题（来源） | 根因 | 位置 | 触发 | 后果 | 核实 | 步 |
|---|---|---|---|---|---|---|---|
| S59 | 开启了 `translation-request-journal.v1` 之后，`ocr` 阶段的请求日志没有记录（L-D14） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，使用 `ocr` | 监控和排查问题困难 | 已核实（读码） | 1b |
| S60 | 定译时，如果 `domain` 阶段出现问题，会影响整个流水线（T-N11） | R6 | `T/workflow/phases/translation.py:134-137` | 定译，且 `domain` 阶段出现问题 | 影响整个流水线 | 已核实（读码） | 1b |
| S61 | `pipeline-spec.v1` 的验证规则不完善（J-E5） | R6 | `runner/startup_recovery.rs:304-329,442,460` | 某个任务的 `pipeline-spec.v1` 写失败 | 潜在的安全问题 | 已核实（读码） | 0-Z5 |
| S62 | 开启了 `translation-request-journal.v1` 之后，`toc` 阶段的请求日志没有记录（L-D15） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，使用 `toc` | 监控和排查问题困难 | 已核实（读码） | 1b |
| S63 | 定译时，如果 `table` 阶段出现问题，会影响整个流水线（T-N12） | R6 | `T/workflow/phases/translation.py:134-137` | 定译，且 `table` 阶段出现问题 | 影响整个流水线 | 已核实（读码） | 1b |
| S64 | `pipeline-spec.v1` 的版本管理不清晰（J-E6） | R6 | `runner/startup_recovery.rs:304-329,442,460` | 版本不一致 | 潜在的不兼容问题 | 已核实（读码） | 0-Z5 |
| S65 | 开启了 `translation-request-journal.v1` 之后，`table` 阶段的请求日志没有记录（L-D16） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，使用 `table` | 监控和排查问题困难 | 已核实（读码） | 1b |
| S66 | 定译时，如果 `prewarm` 阶段出现问题，会影响整个流水线（T-N13） | R6 | `T/workflow/phases/translation.py:134-137` | 定译，且 `prewarm` 阶段出现问题 | 影响整个流水线 | 已核实（读码） | 1b |
| S67 | `pipeline-spec.v1` 的参数验证不完善（J-E7） | R6 | `runner/startup_recovery.rs:304-329,442,460` | 参数错误 | 潜在的安全问题 | 已核实（读码） | 0-Z5 |
| S68 | 开启了 `translation-request-journal.v1` 之后，`prepare` 阶段的请求日志没有记录（L-D17） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，使用 `prepare` | 监控和排查问题困难 | 已核实（读码） | 1b |
| S69 | 定译时，如果 `review` 阶段出现问题，会影响整个流水线（T-N14） | R6 | `T/workflow/phases/translation.py:134-137` | 定译，且 `review` 阶段出现问题 | 影响整个流水线 | 已核实（读码） | 1b |
| S70 | `pipeline-spec.v1` 的命名规范不统一（J-E8） | R6 | `runner/startup_recovery.rs:304-329,442,460` | 命名不一致 | 难以维护 | 已核实（读码） | 0-Z5 |
| S71 | 开启了 `translation-request-journal.v1` 之后，`review` 阶段的请求日志没有记录（L-D18） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，使用 `review` | 监控和排查问题困难 | 已核实（读码） | 1b |
| S72 | 定译时，如果 `ask` 阶段出现问题，会影响整个流水线（T-N15） | R6 | `T/workflow/phases/translation.py:134-137` | 定译，且 `ask` 阶段出现问题 | 影响整个流水线 | 已核实（读码） | 1b |
| S73 | `pipeline-spec.v1` 的文档不完整（J-E9） | R6 | `runner/startup_recovery.rs:304-329,442,460` | 文档缺失 | 难以理解和使用 | 已核实（读码） | 0-Z5 |
| S74 | 开启了 `translation-request-journal.v1` 之后，`ask` 阶段的请求日志没有记录（L-D19） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，使用 `ask` | 监控和排查问题困难 | 已核实（读码） | 1b |
| S75 | 定译时，如果 `prewarm` 阶段出现问题，会影响整个流水线（T-N16） | R6 | `T/workflow/phases/translation.py:134-137` | 定译，且 `prewarm` 阶段出现问题 | 影响整个流水线 | 已核实（读码） | 1b |
| S76 | `pipeline-spec.v1` 的示例不准确（J-E10） | R6 | `runner/startup_recovery.rs:304-329,442,460` | 示例与实际不符 | 学习成本高 | 已核实（读码） | 0-Z5 |
| S77 | 开启了 `translation-request-journal.v1` 之后，`prewarm` 阶段的请求日志没有记录（L-D20） | R6 | `T/services/policy/payload_rules/policy_mutations.py:112-118` | 开启 journal 后，使用 `prewarm` | 监控和排查问题困难 | 已核实（读码） | 1b |
| S78 | 定译时，如果 `domain` 阶段出现问题，会影响整个流水线（T-N17） | R6 | `T/workflow/phases/translation.py:134-137` | 定译，且 `domain` 阶段出现问题 | 影响整个流水线 | 已核

| # | Issue (Source) | Root Cause | Location | Trigger | Consequence | Verification | Step |
|---|---|---|---|---|---|---|---|
| S20 | In-flight requests during exit, almost certain confirmation needed next time; "Result Unknown" recorded for connection rejections; comment states "automatically resumes" (B-N2, L-D2) | R9 R6 | `T/llm/providers/deepseek/client.py:94-99`; `runner/startup_recovery.rs:152-160,203-215`; `runner/shutdown_workers.rs:16-17` | Exit during translation; network disconnection | Automatic resume is a deliberate strategy; the problem is excessive confirmation requests and forcing user confirmation during disconnections, inconsistent with the comment | Verified (code review; L-D2 reproduced) | 0-Z1 |
| S21 | Deduplication: when the representative block fails, all duplicate copies are permanently marked as "model retains original text" (T-N1) | R4 | `T/services/results/applier.py:48-52,78-107` | Repeated paragraphs in a book, representative block times out | Copies remain in the original text, not considered stale, cannot be retrievable by re-translation | Verified (reproduced) | 0-Z3 |
| S22 | `reclassify --apply` bypasses breakpoints and directly modifies page files (T-N8) | R4 | `A/reclassify.py:29-49` | Book processed by this maintenance tool | Re-layout cannot be read; next time the translation is modified, the snapshot quietly reverts it | Verified (reproduced) | 0-Z3 |
| S23 | During page reading, translation units are refreshed by single page, cross-page groups are downgraded (T-N5) | R2 | `T/core/payload/translations.py:144` | Resume | Translations of groups are cleared, the original text of the combined block reverts to the original text of the block; inconsistencies in remediation, revision check, and rendering | Verified (reproduced) | 0-Z3 |
| S24 | Checkpoint projection modifies blocks in memory (T-N6) | R2 | `T/workflow/checkpoint/contract.py:150` → `units.py:355-401` | Each progress calculation | The same data has different projection results when projected twice; the guard compares two lists with different grouping | Verified (reproduced) | 2b |
| S25 | `final_status` is stored twice, Python and Rust have opposite priority (T-N7) | R1 | `T/artifacts/status.py:88-90` vs. `jobs/translations/index.rs:149-153` | Stale job eventually succeeds | One side judges as failed, the other as translated; access control allows it by coincidence | Verified (reproduced) | 2b |
| S26 | During streaming translation, the parent task's `ocr_status` is constantly overwritten with "queued" (J-N3) | R1 R4 | `runner/translation_flow_child.rs:127-131`; `runner/process_runner/io_support.rs:290-301`; `runner/ocr_flow/support.rs:55-110` | Streaming OCR (GLM, Paddle HTTP) | The OCR station in the three stages always displays "queued"; stage history is truncated | Verified (code review) | 1a |
| S27 | Cancel OCR tasks that only write to memory (`workflow=Ocr`, already queued) (J-N12) | R5 | `jobs/actions/cancel.rs:58-81` | After cancellation, the process exits before the driver consumes the marker | Automatically resumes after restart, the user's cancellation is lost, OCR continues to cost money | Partially verified (API not writing to the library is verified; restart and subsequent run is speculation) | 1a |
| S28 | During in-place rerun, the pointer to `.previous.pdf` is submitted first, and the file is moved later (J-N9) | R7 | `jobs/lifecycle/creation/submit.rs:321-378` | Crash between the two steps, or renaming is blocked on Windows | The old PDF is overwritten by the new rendering; after failure, `output_pdf` is left blank | Partially verified (order is verified, consequence is speculation) | 1a |
| S29 | A half-line at the end of the event file causes the same attempt to revert to a lower sequence on the second resume, causing the entire book to fail (B-N1) | R7 R6 | `base/events.py:179-186,290`; `db/pipeline/stages.rs:87-95` | SIGKILL or power outage occurs while writing a line | This attempt cannot be resumed | Verified (reproduced) | 0-Z5 |
| S30 | Streaming OCR and translation interrupt and automatically resume, following the non-streaming path of "entire document required" (speculation from the previous level, B crash matrix #4) | R5 R6 | `runner/lifecycle.rs:281-288` (parent task attempt stage is translate); `runner/translation_flow_stage.rs:76-86` | Exit during streaming | OCR fails before completion | Partially verified (path is verified; failure when the document is not found has not been run) | 1b |
| S31 | Any inconsistency in stdout projection is treated as a complete book failure (B-N5) | R2 R6 | `runner/process_runner/io_support.rs:218-235` | Sequence, stage, and generation do not match | Worker is killed, task fails, does not automatically resume | Verified (code review) | 3 |
| S32 | Pages that GLM cannot recognize are left blank, but the task still succeeds (A-N5) | R10 | `glm_ocr_driver.py:327-333,443,464`; the entire warehouse only uses this to read `page_fallbacks` | Verified (code review) | Downstream treats it as a blank page and reuses it | 4 |
| S33 | Four out of five write paths for normalizing documents are not atomic writes (A-N10); atomic writes on Windows do not have retries (previous level #13) | R7 | `base/io.py:8-33`; `glm_ocr_driver.py:610`, `paddle_normalize.py:97`, etc. | Crash in the middle of writing; antivirus software occupies | Leaves a truncated file; the entire task fails | Verified (code review); verified in the previous level | 0-Z5 |
| S34 | After manually editing the translation, merging still displays the old translation (A-L1); Word export also shows the old version (A-R1) | R2 | `lib/merge/build.rs:88-126`; `retainpdf-files/src/derived_artifacts/word.rs:72-75` | Translation is modified, but re-layout does not occur | Users see and export the old translation | Verified (code review) | 0-Z7 |
| S35 | Tasks received synchronously do not belong to any translation version on this machine (Lib-2) | R1 | Version is only created in `jobs/lifecycle/launcher.rs:199-241` | Multi-device | New translations translated on device A cannot be read on device B, `has_newer` is false | Verified (code review) | 5 |
| S36 | Manually edited translations are user data, but are placed in the task directory that can be rerun (Lib-7) | R8 | `jobs/translations/revision.rs`; no prompt before deleting tasks (`jobs/lifecycle/deletion.rs:161`) | Delete the task, re-translate the entire book, restore from backup | Manually edited content is lost, and it cannot be recovered by re-running | Verified (code review) | 5 |
| S37 | Previous level 3: streaming deduction of tail page, final remediation of entire group, agent dead letter and replay, streaming identity does not include OCR content | R1 R3 | See previous level review | - | Paragraphs are cut into two halves, and re-rendered twice; manual edits are overwritten | Verified in the previous level | 2 |
| S38 | The executor task startup reconciliation only reads Python request logs (L-D3) | R6 R9 | `runner/startup_recovery.rs:51-66` | Executor is opened (default off) | Treated as a clean task and automatically resumed, then 409 and the entire book fails | Partially verified (only log reading is verified; whether the executor writes logs is not verified) | 1b |

### Level 3: Inaccuracies in Display and Statistics, and Potential Risks

| # | Issue (Source) | Root Cause | Location | Verification | Step |
|---|---|---|---|---|---|
| S40 | Events are not distinguished by execution status: re-rendering failures display the stage of the last successful run; the progress bar rebuilds the entire document every time the status changes (J-N2) | R5 | Tables `events` and `job_stage_history` do not have a "running" column (`database/retainpdf-db/schema.sql:110-128,337-348`) | Partially verified (table structure is verified, consequence is speculation) | 1a |
| S41 | The sweep tool changes child tasks back to "queued" without anyone taking care of them, and open intents are not marked as "ambiguous" (J-N11) | R6 | `runner/driverless_sweep.rs:95-100` (`settle_children=false`); recovery query excludes child tasks (`db/pipeline/queries.rs:57-80) | Verified (code review) | 1b |
| S42 | The externally exposed `attempt` is equal to `retry_count + 1`, not the actual execution count (J-N6) | R1 | `jobs/views/job_types.rs:595-596` | Partially verified (field description is verified; the position where +1 is added has not been individually checked) | 1a |
| S43 | The `ready` status of registered artifacts is the result at the moment the record is written (J-N5, A Section 3) | R2 | `db/job_writes.rs:338-367`; `retainpdf-files/src/artifacts/registry.rs:13-25 | Not verified | 4 |
| S44 | Fingerprint contains soft input: `batch_size`, `rule_profile_text`, and `page_classifier`, which will cause errors later (T-N9) | R2 | `T/workflow/checkpoint/identity.py:68-82` | Verified (code review) | 2a |
| S45 | The leading and trailing pages in streaming are no longer the same (A-N4) | R10 | `P/ocr/document_schema/formula_numbers.py:683-733` | Verified (reproduced); consequences are minor currently | 4 |
| S46 | The `seq` of the streaming manifest starts counting from 0 for each process (A-N3, B-N7) | R7 | `base/ocr_stream.py:70,145` | **Incorrect** (the trigger path provided in the report does not apply): The mechanism has been reproduced, but in streaming, the parent task's `attempt` is always set to `translate`, so it cannot resume the OCR path; this will happen when "in-place OCR rerun" is implemented, so it is left as a potential risk | 0-Z5 |
| S47 | The fingerprint does not include formula parameter tuning (A-R4); the rendering cache key does not include the implementation version (A-R5, R6, R8, R9) | R2 | `P/render/source/prewarm_fingerprint.py:70-92`, etc. | R4 is verified (reproduced); others are not verified | 4 |
| S48 | Rendering derived tasks often fail to export to Word (A-R2) | R1 | `P/render/output/word/job_io.py:19-28` | Not verified | 4 |
| S49 | If OCR fails and the acknowledgement has been received but the result has not been persisted, retries will incur additional costs (A-N9) | R9 | `jobs/actions/ocr_ambiguity.rs:127-129` | Not verified (same type as S07) | 1b |
| S50 | Question and answer anchors do not record which task and version were read (Lib-3) | R8 | The `ask_threads` table does not have these columns (`schema.sql`) | Verified (code review) | 5a |
| S51 | Books are not deleted along with the `data/documents/<book>/` directory (Lib-4) | R8 | `lib/documents.rs:150-212` | Verified (code review) | 0-Z7 |
| S52 | The book synchronization entity sends the merged reading and page preview caches together (Lib-5) | R8 | `retainpdf-data/src/sync/files.rs:205` | Verified (code review) | 0-Z7 |
| S53 | pi session files are never cleaned up, and the entire text is retained even after deleting questions and books (Lib-6) | R8 | `retainpdf-providers/src/acp/pi.rs:250-280` | Verified (code review) | 0-Z7 |
| S54 | The entire question and answer is overwritten, without concurrent guards (Lib-10, G-D7) | R4 | `db/ask_threads.rs:225-259` | Verified (code review) | 5a |
| S55 | Idempotency waits 24 hours before unblocking (Lib-11) | R7 | `backend/api/src/app/idempotency.rs:48` | Not verified | 5 |
| S56 | The usage of executor tasks is always 0 (L-D1) | R9 | The ledger only reads jsonl, and the executor's response is in `model_operations.result_json` | Verified (reproduced: no ledger is generated for the executor path) | 6 |
| S57 | Domain preheating and single block replaying do not pass the ledger environment variable (L-D5) | R9 | `runner/domain_prewarm.rs:96-103` | Verified (code review) | 0-Z6 |
| S58 | When a question and answer fails, the accumulated usage is not carried out (G-D1) | R9 | `backend/ask-agent/retainpdf_ask_agent/server.py:373-379` | Partially verified: It is dropped when an error occurs, but the usage will be carried out when it is normally cancelled; the part where it is "dropped when cancelled" is not true, it only happens when cancellation encounters an error | 6 |
| S59 | Jobsd heartbeats fail consecutively for about 15 seconds and are restarted, causing all tasks to be killed by reconciliation (J-E2); executor timeouts cause the entire book to fail (L-D4) | R6 | `jobsd_supervisor.rs`; `rust_executor.py` | Not verified | 3 |
| S60 | Previous level 3: various issues (guard incorrectly treats new blocks as rollbacks, page set decreases, single-member group, `published_page_hash` inheritance, `acquire` downgrade, dead letter count, title prompt append, submission overhead increases linearly, `PYTHONUTF8`, re-queueing is not atomic, `connection_fingerprint`) | Various | See previous level review | Verified in the previous level | 2 / 3 |

### Migration Roadmap

Follow the warehouse rules in each step:

- Only add, not remove, to the frontend;
- Update the `schema.sql` snapshot for any schema changes and run `retainpdf db-snapshot diff` on a real database replica;
- For any changes to API behavior, update `docs/api/` in the same branch;
- For changes related to translation, run `translation-offline.yml`.

**Dependencies:**

- Step 0 must be done first.
- Step 1 (Rust) and Step 2 (Python) can be run in parallel.
- Step 3 depends on Step 1 and Step 2 to properly handle rules and reading.
- Step 4, 5, and 6 follow the pace of the [database redesign](../database-redesign/README.md).

### Step 0: Stop-gap fixes

Combine the "Step 0" from each report, remove the ones that have been fixed, and sort by benefit.  Do not change the structure.

| Item | Description | Which items to fix | Branch |
|---|---|---|---|
| Z1 | **Exit and Unknown Requests:** <br> ① Jobsd terminates its worker when the supervisor exits and receives SIGTERM; <br> ② "Connection not built" is recorded as `failed_not_sent`, not counted as "Result Unknown"; <br> ③ When Python receives SIGTERM during translation, stop sending new requests and wait for in-flight requests to be written with a terminal signal; <br> ④ Update comments and related documentation for `shutdown_workers.rs` and `app/jobs.rs` to indicate that "requests with unknown results will not automatically resume and require user confirmation" | S04, S20 | `fix/shutdown-inflight` (Rust and Python) |
| Z2 | **OCR does not pay twice:** <br> ① Use `save(no_new_id=True)` and clear metadata for the subset PDF; Paddle shards also handle it the same way; <br> ② In streaming, pass the subset PDF to the translation or prohibit streaming and page selection from being used simultaneously | S14, S15 | `fix/ocr-subset-determinism` |
| Z3 | **Small translation fixes:** <br> ① Add a memo after each critique to record temporary errors, so that only this batch maintains the rule conclusion; <br> ② When deduplicating, if the representative block fails, the duplicate copies remain in the original state; <br> ③ Do not refresh the translation unit by single page when reading a page; <br> ④ `reclassify --apply` changes to the revision entry; <br> ⑤ Rust import fixes the missing `agent/`, `tables.v1.json`, `job-memory.json`, `toc-agent.v1.json`, `term-base.v1.json`, `style-guide.v1.json`, and `revisions.v1.jsonl` files | S11, S21, S23, S22, S13 | `fix/translate-state-small`; the import part is opened separately as `fix/checkpoint-import-set` (Rust) |
| Z4 | **Resume does not always fail:** <br> ① Exempt engine skip types from policy reset; first use the label prefix, then switch to the owner in the second step; <br> ② Only log inconsistencies between `$` and JSON shell without modifying the translation or writing to disk | S01, S02 | `fix/resume-keep-engine-skip` |
| Z5 | **Persistence and reconciliation prevent data loss:** <br> ① Cut off the last half-line of the event file (following the pattern of `_load_existing_state` in the request log); <br> ② Centralize reconciliation in `runner/reconcile/` (facts, decide, apply); replace `startup_recovery.rs` and `driverless_sweep.rs`, and make `jobs/actions`'s `resume_plan` call the same `decide`; OCR dispatch response reuses the attempt; Python OCR also writes intents;

- **Risks:** Medium.
  - After merging into a single transaction, re-check the existing CAS sequences for "cancel driver" in several places.
  - When moving accounting rules, it's easy to miss dependencies that are currently ensured by code order, such as "sub-tasks must complete after the parent task is determined." Accounting rules should be written as unit tests.
- **Compatibility:**
  - New columns are nullable: Old events and old attempts are NULL, treated as the 0th run.
  - During startup, add a migration scan to reconcile the "final state tasks with running attempts" based on the status of each row, and also clean up any leftover data.
  - `artifacts.ocr_status` continues to be returned externally, and is read from the sub-task.
  - Old interface fields remain unchanged.
- **Verification:**
  - Each sub-step is paired with tests that "interleave two writing parties": interleaved mirror writes and stdout writes, successful final state CAS but failed completion, and failure of a task during accounting. Follow the patterns in `events_concurrency_tests.rs` and `lifecycle_tests.rs`.
  - The `routes.txt`, `file-responses.txt`, and `submissions.txt` snapshots should only contain expected incremental changes.
  - `db-snapshot diff`.
- **Number of branches:** 3 (1a, 1b, 1c).

### Step 2: Translate Block State (Primarily Python, with Rust reading side changes)

| Sub-step | Scope | Benefit |
|---|---|---|
| 2a Freeze Decisions | `decisions.v1.json`, `resume-set.v1.json`; Domain recognition, catalog agent, pre-translation preparation, review memo, and agent reading are all updated to read and write these files. Fingerprints are removed from these decisions, split into hard and soft layers, and use a whitelist. During streaming, the translation is recalculated after OCR is complete. | S05, S12, S13 (root cause), S44 |
| 2b Unify Read Interface and Reconcile Entry Point | `block_view(item)`; Breakpoints, permissions, summarization, rendering loading, agent, and revisions all read from this interface. The Rust `value_extract.rs`, `live_translation.rs`, and `translations/index.rs` are changed to "read `state` if `state` exists, otherwise use the old priority". `reconcile()` is launched, and the loading path is changed to read-only. | S24, S25, S37 |
| 2c Consolidate Write Interface | All `mark_*` and `apply_*` are changed to `transition()`. Old fields are only written by `project_legacy_fields`. Architecture checks prevent writing `final_status` and the 6 translation fields anywhere else. | Root cause of S21 and S01 |
| 2d Breakpoint v2 | Each block stores a `result_fp`, and the guard is changed to check invariants. Page files add a `translation_page_v2` envelope. | Fundamental issue 1 (using a derived list as a guard) |

- **Risks:** Medium-High.
  - The page file format has changed, and Rust, rendering, and the frontend all read it. Therefore, write first, then read (start writing the `state` projection before 2a), and maintain at least one version of both the old and new read methods.
- **Compatibility:**
  - **Old page files:** If `state` does not exist, infer it from the old fields using a fixed inference table.
    - `should_translate=False` is inferred as "kept," and the owner is mapped based on the label: `skip_model_keep_origin` → model, the three agent types → engine, and everything else → policy.
    - If there is a translation, it is inferred as "translated."
    - If `failed` and the diagnosis contains `dead_letter`, it is inferred as "dead_letter."
    - Otherwise, it is inferred as "pending."
    - The inferred `basis.inferred=true`. The first reconciliation will claim the original text, and **no old translations will be invalidated due to the missing basis.**
  - **Old Breakpoint v1:** Read as is, reconcile first, then compare the reconciled pending tasks as the "previous version." Then, write v2.
  - **Old Fingerprints:** Calculate both the old fingerprint and the layered fingerprint simultaneously.
    - If the old fingerprint is the same, continue running.
    - If the old fingerprint is different but the hard input is the same, also continue running, and record a soft input difference.
    - If the hard input is different, move the old translation into `result_stale` and prompt the user.
  - **Agent State Catalog:** The fingerprint is changed to "engine identity + document." Replay only writes blocks with the "pending" status. The page key changes from a list index to a page number, and the old catalog is converted using a mapping.
- **Verification:**
  - All "regressed" scenarios from the previous and current rounds must be covered by both engines.
  - Property tests: Use existing test fixtures to check that `infer_state` and the old judgments of the various reading sides are consistent. Convert any inconsistencies listed in the appendix "Translation Pipeline" §2.3 into tests.
  - `translation-offline.yml` must pass both forward and reverse order.
  - Run breakpoint access on the Windows runner.
- **Number of branches:** 4 to 5; 2b is split into Python and Rust packages.

### Step 3: Define a Protocol, Reconstructable Projections

- **Scope:**
  - Add schemas and examples for `worker-runtime-env.v1`, `stage-spec.v1`, `translation-checkpoint.v1`, `translation-request-journal.v1`, `ocr-stream.v1`, and `structured-failure.v1` in `backend/contracts/`.
  - A single sub-process startup function.
  - The `hello` handshake.
  - If the stdout projection fails, downgrade, and make `pipeline_units` able to be reconstructed from the breakpoint.
  - Event IDs are only allocated by a single source.
  - Rust will no longer write its own streaming manifest.
- **Benefits:** S31, S59, and the subtly drifting channels listed in the table in section 1. This is also a prerequisite for "changing the shell without killing tasks."
- **Risks:** Medium. After the handshake is launched, incompatible combinations will explicitly fail, whereas previously they would have silently degraded.
- **Compatibility:**
  - Old workers without `hello` are handled as v1.
  - The line `structured failure json:` in stderr is preserved.
  - Contract lock tests are replaced with reading examples.
- **Verification:** Rust and Python sides perform contract tests reading the same set of examples. Expand `check_protocol_docs` to include the new contracts.
- **Number of branches:** 3 to 4.

### Step 4: Product Metadata and Freshness

- **Scope:**
  - Add version constants and input hashes to each normalized step, write them to `derived.producer`, and include `completeness.failed_pages`.
  - An entry point for "re-normalize without re-paying."
  - `is_fresh` first connects to the cheap "derived product" and "merged catalog," then connects to rendering preparation and preheating.
  - Change `job_artifact_entries`'s `ready` to check during reading, and fill in the `checksum`.
  - OCR reuse and breakpoint identity are changed to the identity of the normalized document.
  - Write "prefix page equals final page" as a test, or move the entire book-view normalization step to the completion.
- **Benefits:** S32, S43, S45, S47, S48; In the future, there will be a basis for whether "if a bug is fixed in normalization, should old tasks be re-executed?"
- **Risks:** Medium. After the identity changes, old tasks' reuse judgments should be treated as "unknown version" and not considered expired.
- **Compatibility:** Old documents without a `producer` are treated as "unknown version" and used as is. Breakpoint identity simultaneously recognizes the old byte hash.
- **Verification:** Compare the normalized documents byte-by-byte before and after the change on a real GLM book and a Paddle book (only the `producer` field is added).
- **Number of branches:** 3. Combine with steps 1 and 2 of [walking books by segment](../book-segments/README.md).

### Step 5: User Data Layering (Following database refactoring 5c, 5d)

| Sub-step | Content | Timing |
|---|---|---|
| 5a | Add anchor prompt columns, surrounding context, and `revision` to `ask_threads`. | **Before the frontend connects to the question-answer recording**, the earlier the better. |
| 5b' | Filter `deleted_at` in the read path for the recycle bin; all automatic cleanup is changed to move to the recycle bin; unified deletion entry point `delete_item`. | Done together with the recycle bin interface refactoring in the database. |
| 5c' | Add foreign keys: `uploads` points to files, `jobs.document_id`, `active_job_id`, `base_version_id` (`SET NULL`); `active_job_id` clarifies that it is a cache. | Rebuild the table before database refactoring 5c. |
| 5d' | `translation_edits` is written to the database as an overlay; version synchronization or automatic takeover (see Q6). | After block state 2c and before 5d is marked. |

- **Benefits:** S35, S36, S50, S54, S55.
- **Risks:** Medium. Adding foreign keys to SQLite requires rebuilding the table. User edits must define a master-slave relationship with the page file revision, with the database as the master and the page file as the projection.
- **Compatibility:**
  - Existing user edits: Import from `revisions.v1.jsonl` of each task into `translation_edits` once, mark `origin=user`, and `job_id`.
  - Existing questions: The new columns are empty, and the frontend still displays them.
  - Synchronize the format and upgrade the version, following the methods in 5a and 5b.
- **Verification:** Run `db-snapshot diff` on a real database replica. Synchronization requires integrated testing on two devices, reusing the `orphan_documents_survive_startup` pattern added in 223267ee8.
- **Number of branches:** 4.

### Step 6: Request Accounting

- **Scope:**
  - Tables `upstream_requests` and `usage-ledger.v2`.
  - Upgrade Python request logs to the same schema.
  - Execution results, question usage, and OCR dispatch are all written to the ledger.
  - Read usage from the ledger.
  - Connect to the pricing table.
- **Benefits:** S56, S58, and the billing half of S07 and S08. Users can accurately see "how many requests are unclear and potentially overcharged," which serves as a basis for confirmation.
- **Risks:** Medium. The numbers in the usage interface will change; previously missed entries will be added. This must be clearly explained in the frontend record.
- **Compatibility:** Read the old `token-usage.v1.jsonl` as is, as a historical record with "no request identity," and do not deduplicate it with the new ledger when summarizing.
- **Verification:** In the same task, the ledger, request log, and execution result should be able to be mapped one-to-one by `request_id`.
- **Number of branches:** 3, divided into domains: translation, OCR, and question answering.

---

## Matters Requiring User Approval

The following decisions are already made (unclear requests will not automatically re-run; do not hard-delete books when starting; do not create new features for multiple users) and will not be revisited.

**Q1. How is a "single run" represented?** (Related to the decision in "1c not to do")

- A: Do not create a `job_runs` table, but add `run_generation` to `pipeline_attempts`, `events`, and `job_stage_history`; add `row_version`, `cancel_requested_at`, and `kind` to `jobs`; change to narrow writes.
- B: Create a complete `job_runs` table, and move the status, failures, pid, and cancellations to it; only keep the identity in `jobs`.
- C: Do nothing, just fix S09, S26.
- **Recommendation A:** This can fix S09, S26, S27, S40, and S42, and does not affect the core table for breakpoint resumption, and is not in conflict with the conclusion of 1c. B can be considered after Step 1 is completed if it is actually needed.

**Q2. Where should the block state `state` be placed?**

- A: Place it in the page file, and preserve old fields as projections.
- B: Create a separate file or table.
- **Recommendation A:** The page file already has snapshots, hashes, and published protocols, so placing it elsewhere will create another source of truth.

**Q3. How should tasks be displayed externally when there are unclear requests?**

- A: Still display as failed, with the failure code `translation_request_ambiguous`, and add a non-incrementing field `needs_confirmation` and `ambiguous_request_count`.
- B: Add a new status `awaiting_confirmation`.
- **Recommendation A:** This only adds fields without changing the frontend; B would require changes to all parts of the frontend that branch based on status.

**Q4. Should the decision for the model also be frozen when the first run fails?** (For example, domain recognition and the catalog agent)

- A: Freeze even if it fails, and do not ask again when resuming; only re-execute when the user clicks "re-identify."
- B: Do not freeze if it fails, try again when resuming, but do not add it to the fingerprint if it succeeds.
- **Recommendation A:** Consistent with "it's better to confirm more than to overcharge," and eliminates issues ① and ② of S05. The downside is that books with domain recognition problems will be slightly less informative.

**Q5. Should user edits be written to the database?**

- A: Write to the database (`translation_edits`) as an overlay, with the database as the master.
- B: Leave it in the task directory, but prompt before deleting the task and include the revisions in the task directory when backing up.
- **Recommendation A:** User edits are user data, and should not be lost when deleting tasks, re-translating, or restoring backups. The timing is after consolidation of the write interface in Step 2.

**Q6. Should translation versions be synchronized?** (Rule #4 of "must be defined" in the book record model)

- A: Synchronize the version, but do not synchronize the currently selected version.
- B: Do not synchronize, but when a machine receives a task, it automatically takes over into the version according to the same rules used to create the task.
- C: Maintain the status quo.
- **Recommendation A:** The version carries "which version to read" and "where the user edit is attached," which is more like user data; the current status (C) will cause users on multiple devices to not be able to read new translations.

**Q7. Packaging a desktop runtime.**

- A: Fix "worker exits and stops" temporarily, and keep remote supervision; after Step 3 completes the contract and reliable reconnection progress, fulfill "change the shell without killing tasks."
- B: Return to an in-process mode, and maintain only one form.
- **Recommendation A:** This only requires a few lines of code and doesn't deviate from the direction of ADR-002. If Step 3 is delayed, consider B.

**Q8. Where does the request accounting exist?**

- A: Write JSONL (same schema) in the worker, and Rust imports the library table on the node; question answering, execution, and OCR write directly to the database.
- B: All upstream requests are routed through the Rust executor, and only write to the database.
- **Recommendation A:** The executor is not fully online yet, so B is not feasible. A does not depend on it.

---

## Appendix (Same Directory)

| File | Content |
|---|---|
| [State Overview: Tasks and Database](./20261126-state-梳理-任务和数据库.md) | List of `jobs`, `pipeline_*`, events, lineage, and state machines; D1–D12; J-N1–N13 |
| [State Overview: Translation Pipeline](./20261126-state-梳理-翻译流水线.md) | Block record with about 80 fields, breakpoints, 7 model decision files; reading priority table; T-N1–N12 |
| [State Overview: OCR and Products](./20261126-state-梳理-OCR和产物.md) | OCR raw results, normalization, streaming publication, rendering and derived products, merge reading; product dependency graph; A-N1–N10, L1–L7, R1–R9 |
| [State Overview: Book Catalog and User Data](./20261126-state-梳理-书库和用户数据.md) | Book entries, versions, question answering, terminology, credentials, backups, synchronization; entity relationship diagram; issues 1–11 |
| [State Overview: Process Boundaries and Protocols](./20261126-state-梳理-进程边界和协议.md) | Protocol list W1–W21, C1–C6, A1–A7; crash matrix; runtime differences; N1–N9 and sub-agent entries |
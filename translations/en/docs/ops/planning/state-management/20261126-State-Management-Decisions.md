> English translation of [docs/ops/planning/state-management/20261126-状态管理拍板.md](../../../../../../docs/ops/planning/state-management/20261126-状态管理拍板.md). The Chinese original is authoritative.

# Backend State Management: User Sign-off (2026-11-26)

The "Backend State Management Design" document (see [./20261126-后端状态管理设计.md]) listed 8 items for user sign-off. The user said, "There are too many things to consider at once. I can't quite wrap my head around it. Let's go through them one by one."
Therefore, we asked each question individually (requiring the user to be asked "one by one"). The conclusions are recorded below. Three of the decisions differ from the recommended approaches in the design document, and the final section discusses the impact of these decisions on the roadmap.

| ID | Question | User's Choice | Comparison to Recommendation |
|---|---|---|---|
| Q4 | Should failed model decisions (domain identification, translation agent names, etc.) be frozen? | **Yes, even if they fail.** Continue using the existing model, and don't ask the model again unless the user explicitly chooses "re-identify." | Same as Recommendation A |
| Q5 | Should edited translations be stored in the database? | **Yes.** (`translation_edits`, layered on top of the model's translation, with the database as the source of truth) | Same as Recommendation A |
| Q3 | When a request has an unclear result and requires confirmation, how should the task be displayed externally? | **Add a new status: "pending confirmation"** (`awaiting_confirmation`), alongside queued / running / succeeded / failed / canceled. | **Different from Recommendation.** (Recommendation A: still "failed" with a `needs_confirmation` field.) |
| Q6 | Should translation versions be synchronized? | **Synchronize versions, with each device choosing its own.** (Do not synchronize the currently selected version.) | Same as Recommendation A |
| Q7 | Should the desktop application stop worker processes when exiting? | **Stop the worker processes when exiting, but don't change the architecture.** (Fix `jobsd` to stop workers on exit, but retain the remote monitoring setup.) | Same as Recommendation A |
| Q1 | How should a "one-time run" be tracked? | **Add columns to the existing table.** (`run_generation` is moved to `pipeline_attempts`, `events`, and `job_stage_history`; `jobs` gets `row_version`, `cancel_requested_at`, and `kind`, with a more concise design). | Same as Recommendation A |
| Q2 | Where should the block state (`state`) be stored? | **In the database.** | **Different from Recommendation.** (Recommendation A: store it in the page file.) |
| Q8 | How should request accounting be implemented? | **Write directly to the database.** (All upstream requests are processed by the Rust executor, which writes to the database.) | **Different from Recommendation.** (Recommendation A: workers write to a JSONL file, which is then imported by Rust.) |

The following have been decided and will not be revisited: Requests with unclear results will not automatically be retried and will require user confirmation (11-26); Book deletion will not be forced during startup (already fixed); No new features will be added for multiple users.

## Impact of Three Decisions That Differ From the Recommendations

### Q3: Adding a New Task Status: "Pending Confirmation"

- The number of task statuses increases from 5 to 6: `awaiting_confirmation`.  Condition for entering this state: an upstream request has an unclear result, and the task is paused pending user confirmation.  Exit conditions: The user confirms and the task continues to `queued`; the user abandons the task and it becomes `canceled` (or `failed`, with the user choosing between the two options during confirmation).
- This is a **new enum value for external use**, and in accordance with the principle of "only adding, not changing, to the frontend," we must first ensure compatibility:
  - Add the value to the contract definitions (`contracts/` and `backend/contracts/`) for task statuses, and regenerate the frontend client. The frontend must recognize this new status in all places where it branches based on status (e.g., list filtering, progress indicators, desktop notifications, statistics). If the old frontend doesn't recognize the status, it should display it as "failed." Therefore, the backend will temporarily include a fallback field like `status_compat: "failed"` during the transition period, which will be removed once the frontend is updated.
  - The `jobs.status` column in the database (if it exists), any statistics queries, startup reconciliation, inspection, and retry entry points must also recognize this status: `awaiting_confirmation` is not considered "running." Inspection should not touch tasks in this state, and the retry interface should treat this state as "continue on confirmation."
  - The new state's entry and exit transitions should be included in the explicit state transition table (Step 1).
- This will be implemented together with Step 1 of the roadmap (consistent task run start/end and centralized reconciliation): The transition table and the `decide(facts)` reconciliation rules already need to handle "unclear results." Frontend changes will be documented in the handover process.

### Q2: Storing Block State in the Database

The original design recommended storing the block state in a page file, with the rationale being that "putting it elsewhere creates another layer of truth." The user chose to store it in the database, so the database must become the **single source of truth** for the block state. The page file will only contain the content (original text, translation, formatting fields), and we will no longer infer whether "translation is complete" from the page file fields.

- New table (draft): `translation_block_states`: `job_id`, `run_generation`, `item_id`, `state` (pending / translated / kept / dead_letter), `kept_owner` (document / policy / engine / model / user), `basis_source_sha`, `basis_unit` (member and index), `page_hash`, `failure`, `updated_at`; primary key: `(job_id, item_id)`.
- **Write path:** Python workers will not directly connect to the database (Rust is the only writer to the database). The existing `pipeline_checkpoint_v1` stdout event and `commit_pipeline_units` already submit pages with `page_hash` and `producer_generation`. This submission will include the state of each block for that page. The Rust component will write the `pipeline_units` and `translation_block_states` in the **same transaction**. This ensures that "translation written to disk" and "state written to the database" are linked by `page_hash`: the state in the database is only valid for that specific version of the page file.
- **Checkpointing and Resuming:** Checkpoints will no longer rely on the to-do list as the source of truth. When resuming, the block state will be read from the database (Rust will pass a copy of the block state to the worker during startup, or the worker can retrieve it through an internal read-only interface). The reconciliation process will compare the `page_hash` and the original text SHA to verify the consistency between the page file and the database. If they are inconsistent, the state of the page will be recalculated based on the content of the page file and written back to the database (reconciliation, without failing the entire book).
- **Cross-task Resumption:** When copying a checkpoint, the block state for the entire book will also be copied to the new task (by copying the rows in the database), instead of relying on copying the file to infer the state.
- **Cost:** This introduces a "state in the database, content in the file" boundary, which is maintained by the `page_hash`. A mock "state storage" interface will be needed in the Python unit tests. For existing tasks that don't have state in the database, a one-time inference will be performed based on the old field table in the page file, which will be written to the database and marked as `inferred`.
- "2b: unify read interface," "2c: consolidate write interfaces," and "2d: checkpoint v2" in Step 2 of the roadmap (Translation Block State) will be implemented based on this approach. The draft for "block state in the page file" is now obsolete.

### Q8: Writing Request Accounting Directly to the Database

- All upstream requests (translation, OCR, question answering, domain identification, review, etc.) must pass through the Rust model executor, which will write to the database before and after each request: the `upstream_requests` table, with the status `intent → sent → succeeded | failed_not_sent | failed_sent | ambiguous`, along with usage and cost information in the same row.
- **Prerequisite:** The model executor must be fully deployed. Currently, the executor is disabled by default, and most requests are made directly by Python (see `docs/ops/planning/model-executor-rollout.md`). Therefore, Step 6 (Request Accounting) will be moved to **after the executor is fully deployed**. Any paths that the executor doesn't cover (e.g., the OCR Python driver, the built-in agent for question answering, domain identification) must be either migrated to the executor or provided with an internal interface for writing accounting information through Rust.
- Transition period: The small fix Z1 (recording "connection failed" as `failed_not_sent` and draining in-flight requests on exit) should be implemented as described, and recorded in the existing request log. Once request accounting is online, it will replace the request log and the usage ledger.

## Next Steps

- After merging this PR (#226), begin work on Step 0 of the roadmap (small fixes for resilience, 18 items divided into 7 branches), with each branch being completed and signed off by the user. Step 0 is not affected by the three decisions above.
- Before starting Steps 1 (including the new status in Q3) and 2 (including the block state table in Q2), create a detailed plan for each.
- Step 6 (Q8) will be implemented after the model executor is fully deployed.
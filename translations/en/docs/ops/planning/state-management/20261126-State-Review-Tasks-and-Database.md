> English translation of [docs/ops/planning/state-management/20261126-状态梳理-任务和数据库.md](../../../../../../docs/ops/planning/state-management/20261126-状态梳理-任务和数据库.md). The Chinese original is authoritative.

## State Overview: Tasks and Database (2026-11-26)

> Appendix, belongs to [Backend State Management Design](20261126-Backend-State-Management-Design.md). Scope: Rust side: Task lifecycle, `jobs` rows, and `pipeline_*` tables, events, lineage, reconciliation startup.
> The original text is a read-only review of a sub-agent's code as of 2026-11-26, snapshot 076ec527a; only the local path has been removed and the title unified; the conclusions have not been changed.
> **The verification status, severity, and which step in the roadmap each issue belongs to should be based on the "Issue List" in the main file**; the "Reproduce / Read Code / Infer" in this article is a self-assessment made during the review.
> "The previous version" refers to [Translation State Review](../translation-state/20261126-Translation%20Status%20Review.md).

Original Title: State Map of Task Lifecycle and Database (Rust)

- Snapshot: Read-only checkout, detached at 076ec527a. All paths below are relative to this directory.
- Scope: `retainpdf-jobs`, `retainpdf-runner`, `retainpdf-core`'s `models/job`, `database/retainpdf-db`, `backend/jobs` (jobsd), `retainpdf-proc`.
- Read-only. Not compiled, nor any tests run; conclusions are based on code reading.
- Evidence level follows the previous review (`docs/ops/planning/translation-state/20261126-翻译状态审查.md`):
  - **Reproduce:** No reproduction attempt made this time.
  - **Read Code:** Code has been reviewed line by line, mechanisms and trigger paths are determined.
  - **Infer:** Mechanism is plausible, but the trigger conditions or actual impact are not confirmed.
- Issues that were already clarified in the previous review are not repeated, including:
  - Windows cancellation.
  - Retry chain broken breakpoints.
  - Breakpoint import failure has no solution.
  - Overwriting the entire row when restarting reconciliation.
  - Streaming resume does not add OCR output.
  - Various issues with fingerprints, guards, and block states.
- When these issues are used in the following text, write "Previous #N".

---

## 0. One-Sentence Conclusion

This code is very careful in preventing **concurrency** issues: CAS operations are used extensively, along with `run_generation`, attempt generation, and a driver registry; almost every write point has comments explaining why CAS is used.

However, the **state model** itself is missing three things:

1. **A task row is a large snapshot, overwritten as a whole row.** Multiple writers exist within the same run, and the last writer wins; task rows, attempts, events, and book entries are written in different transactions.
2. **There is no explicit state machine.**
   - `jobs.status` is directly assigned in dozens of files.
   - `cas_save_job(expected_statuses)` only checks "from which state," not "to which state."
   - Stages, attempts, and stage rows can all revert to running without validation.
3. **A run is not a first-class citizen.**
   - `run_generation` only exists on the `jobs` table.

```text
| Status | Location | True/Derived | Writer | Reader | Value and Conversion | Concurrency Control | After Crash |
|---|---|---|---|---|---|---|---|
| Attempt | `pipeline_attempts(job_id, attempt)`: `status`, `generation`, `worker_id`, `current_stage` | True | Acquired: `attempts.rs:15` (every worker spawn); Finalized: `:180` (driver final state, API cancel, reconciliation start, child task finalized); Generation increment: `stages.rs`, `units.rs`, `dispatches.rs`, `revisions.rs` (only non-running); Seed: `ocr_recovery.rs:94` | `dispatch_workflow` (`lifecycle.rs:281` selects recovery path based on `current_stage`), recovery queries, automatic resume count, revision registration | `running` → `succeeded/failed/canceled`. **No `run_generation` column**, irrelevant to which run of the job. | Generation barrier + `worker_id`; CAS `generation=?` on acquisition. | The same `running` attempt is **reused** when the job returns to `queued`. The `running` attempt of a finalized job is only scavenged when **someone cleans up the `-ocr` child task**. |
| Auto Resume Count | `pipeline_attempts.auto_resume_count/progress` | True | `auto_resume.rs:61` (reconciliation and inspection) | Circuit breaker `MAX_AUTO_RESUMES_WITHOUT_PROGRESS` | Recounts when new progress is available. | None (only written in reconciliation) | — |
| Stage | `pipeline_stages(job_id, attempt, stage_key)`: `status`, `stage_order`, `last_committed_unit_*`, `raw_stage/substage/stage_detail/progress_*`, `producer_seq`, `observation_payload_json` | Mirror (worker observation) + True (last committed) | Acquired: upsert to `running` (`attempts.rs:132-152`, **`completed` will also be changed back to `running`**); Observation (`stages.rs:16`, marks previous stage as `completed` when switching); Completed (`:236`); Finalized (`attempts.rs:229`) | Reconciliation start (`committed_render_output_path`), automatic resume progress | `running/completed/failed/canceled`; **no validation when `completed` → `running`**. | Barrier; `producer_seq` must be monotonically increasing; `max` of progress is taken for the same lane. | Follows the `attempt`. |
| Unit | `pipeline_units(..., unit_key)`: `page_hash`, `producer_generation`, `payload_json`, `status` | Mirror (page hash from Python breakpoint) | `units.rs:28` (stdout breakpoint line); `revisions.rs:102` (PATCH, reconciliation after refinement) | Real-time translation (`latest_pipeline_unit_for_page`, by `attempt DESC, generation DESC`), rendering completion judgment | `status` **only has one value: `'committed'`** (dead column). | Barrier, `producer_generation` must be monotonically increasing, `unit_order` must be unique. | File is authoritative, self-heals when read (`heal_live_translation_revisions`). |
| External Dispatch | `pipeline_dispatches`: `status`, `receipt_json`, `ambiguity_reason` | True | `dispatches.rs:17/126/163/200/241`, `ocr_recovery.rs:41` | Retries, re-run gate `ambiguous_ocr_dispatch` | See §3.5 | Barrier; recovery CAS uses `generation=?` with a tuple. | During startup, the intent of the child task is changed to `ambiguous` (`startup_recovery.rs:453`); top-level tasks only transition if the same attempt is re-acquired. |
| Model Executor | `model_sessions` (`paused`, `expires_at`), `model_operations` (status) | True | `model_requests.rs:95-310` | Executor | See §3.6. Disabled by default (`RETAIN_MODEL_EXECUTOR_ENABLED`). | State CAS (`status IN (...)`) | `recover_model_operations`: `running` → `ambiguous`, `queued` → `cancelled`. |

### 2.3 Events and Projections

| Status | Location | True/Derived | Writer | Reader | Concurrency Control | After Crash |
|---|---|---|---|---|---|---|
| Event | `events(job_id, seq)`, `event_uid` | Hybrid: pipeline events and state changes are in the same transaction (true); row diff-derived events are best-effort. | ① `job_events.rs:230` `emit_job_events_best_effort`: first read `previous` outside the transaction, then `append_event` ( `events.rs:11`, one transaction per event) after writing the row; ② `pipeline/events.rs:8/68`, written in the same transaction as the state. | Event projection, translation commit submission (`events.rs:136` `list_translation_commit_events_after`) | `seq = MAX(seq)+1`, written in an `IMMEDIATE` transaction; no `run` or `attempt` column. | Row diff-derived events may be lost; `seq` will restart from 1 after all events in the retention period are deleted. |
| Event Source Version | `event_source_versions(job_id)` | Derived (maintained by triggers) | `events_source_*` triggers, retention period cleanup | Projection to determine if a rebuild is needed. | Triggers | — |
| Event Projection | `event_feeds` (`epoch`, `revision`, `context`, `checkpoints_json`), `event_feed_items`, `event_feed_retention` | Derived (source: events, child task events, `pipeline_events.jsonl`; rebuild entire feed if `context` changes, `source revision` changes, or the file changes). | `event_feed/sync.rs:212` (**write triggered by read request**). | `/events`, live stage. | Submit using revision CAS; retry 8 times. | Can be rebuilt. |
| `logs/events.jsonl` | Job directory | Mirror (only the row diff-derived part of the events) | `job_events/jsonl.rs:13` | Only in the download link (`retainpdf-files/src/links.rs:21`); projection does not read it. | None (O_APPEND) | — |

### 2.4 Lineage and Ownership

| Status | Location | True/Derived | Writer | Reader | Notes |
|---|---|---|---|---|---|
| Derivation Relationship | `job_derivations(job_id → source_job_id)` | True | `job_derivations.rs:69`, `ocr_recovery.rs:77` | Only to prevent "only one derivative task can be running from the same source task" | **Does not read** for resume from breakpoint; reads `request_json.source.artifact_job_id` |
| Reuse Source | `request_json.source.artifact_job_id` | True | When creating a job. | Breakpoint import, OCR artifact reuse, `jobs_inherit_owner` trigger, `job.source_job_id()` | Points to **itself** during in-place re-rendering. |
| OCR Parent-Child | `jobs.parent_job_id`; numbering convention `{parent}-ocr`; `artifacts.ocr_job_id`; `artifacts.ocr_status` | `parent_job_id` is derived from numbering (`ocr_parent_job_id`); `ocr_status` is a mirror. | `parent_job_id` written in a full row (`job_writes.rs:81,131`); `ocr_*` from mirror (`support.rs:64-80`, `:246`), `create_ocr_child_job:128-131`. | Used for recovery queries (**string concatenation**) (`queries.rs:77,118,144`); inspection uses `strip_suffix("-ocr")` (`driverless_sweep.rs:87`); projection uses `ocr_job_id` (`sync.rs:58`); stage view uses `ocr_status` (`stage_view.rs:256`). | One fact in four places, `parent_job_id` column is rarely read. |
| Book Ownership | `jobs.document_id`, book library `documents.active_job_id`, `translation_versions` + `translation_version_jobs` | `active_job_id` is derived ("which task to display"). | Submission (`launcher.rs:178`), success (`lifecycle.rs:528`), returned to `queued` when failed or cancelled (`lifecycle.rs:520`, `cancel.rs:137`), starts `backfill_active_jobs`. | Book library. | All outside a transaction, best-effort. |
| Page Charge Pre-Deduction | `job_page_charges(job_id)`, `page_ledger` | True (multi-user, maintenance stopped) | `reserve_for_job`; trigger follows `jobs.status` change to `settled` or `refunded`. | Quota. | State is implicitly advanced by triggers. |

### 2.5 Memory and Locks

| Status | Location | Writer | Reader | After Crash |
|---|---|---|---|---|
| Driver Registration | `JobDriverRegistry` (`driver_registry.rs`), `job_id → run_generation` | `claim`, `guard` Drop | Deduplication, inspection to check "no driver". | Lost; relies on reconciliation start and inspection (120-second grace period) for fallback. |
| Cancel Intent | `canceled_jobs: RwLock<HashSet>` (`cancel_registry.rs`; `jobsd` mode is in `jobsd`). | API cancel, `/cancel` in `jobsd`. | Driver checkpoint, stdout read loop, queue gate. | **Lost**. When cancelling an OCR process, the API does not write to the database (`cancel.rs:58-80`), only leaves this memory marker (§5 N12). |
| Execution Slot | `Semaphore` | — | Queue gate. | — |
| Driver Run Count | task-local `DRIVER_RUN` (`job_events.rs:19`) | `with_driver_run` | `pinned_for_write` | — |
| Runtime Exclusive | `runtime_owner` lock file (`runtime_owner.rs`) | `jobsd`, shell in the process. | — | OS release. |
| Breakpoint Page Hash Cache | `stage_contract.rs:281` process-level `HashMap` | When determining if a breakpoint can be resumed. | Same as above. | — |

### 2.6 Files (Rust read, write, or copy)

| File | Owner | Rust Usage | Contract |
|---|---|---|---|
| `translated/translation-checkpoint.v1.json` and page files, snapshot of `generation-N/` | Python | ① To determine if a resume is possible: `stage_contract.rs:122` (requires non-empty `fingerprint` and matching page hash); ② Import: `translation_checkpoint_resume.rs:17` (**does not require** `fingerprint`); ③ Before rendering: `stage_contract.rs:403` (requires `complete/committed`). | `schema=translation_checkpoint_v1`. Its schema is **not** in `backend/contracts/`, Rust has three places, each with a manual check. |
| Request log (`TRANSLATION_REQUEST_JOURNAL_FILE_NAME`) | Python | Reconciliation start to determine requests with unknown results (`startup_recovery.rs:51`); retry gate. | Treat as "needs confirmation" if it cannot be read. |
| Manifest under `translated/` | Python | Requires `complete` before rendering. | Same as above. |
| `logs/pipeline_events.jsonl` | Python (`retainpdf_base/events.py:164`) | One of the sources for event projection. | `seq` continues counting from the number of lines in the file when the process starts (`events.py:179-186`). |
| Manifest of `ocr/stream/` | Python (written), Rust (adds `done/failed`) (`ocr_stream.rs`) | Signal for streamed translation exit. | — |
| `specs/refine-override.json` | Rust (API write) | Read once during rendering. | — |
| Merged reading directory `reading.json`, `.last-used` | Book library | `merged.rs:105` constructs a virtual task. | Content addressing (fingerprint), only read. |

---

## 3. State Machine

```mermaid
stateDiagram-v2
    [*] --> queued: submit_job / save_*_as_new_run\nOCR recovery create_ocr_recovery_job_state\nChild task create_ocr_child_job(upsert unconditionally)
    queued --> running: Each stage progresses (mark_parent_ocr_submitting, run_ocr_job, spawn_started_process, prepare_translation_stage…)
    running --> queued: Reconciliation start / inspection (CAS running, attempt is available for resume)\n`run_job.persist_queued_job` (CAS queued|running)
    queued --> queued: `requeue_stuck_queued_jobs` (full row overwrite, not CAS) ⚠
    queued --> canceled: `cancel_job` (CAS) / `persist_canceled_job`
    running --> canceled: `cancel_job` (CAS; OCR process will not be written if it is in the running state)\nrunner checkpoint / `settle_unstarted_ocr_child` ⚠
    queued --> failed: `persist_failed_job` / `fail_unlaunched_job`
    running --> failed: Driver error, worker failure, reconciliation start\n`recover_stale_running_job` (bare UPDATE) ⚠\n`settle_orphaned_ocr_children` (full row overwrite) ⚠
    running --> succeeded: `run_job` final state CAS\nReconciliation start: Submitted rendering output
    succeeded --> queued: `relaunch_in_place` (CAS state+generation, generation+1)
    failed --> queued: `relaunch_in_place`
    canceled --> queued: `relaunch_in_place`
    succeeded --> succeeded: Cleanup fields (CAS succeeded)
    failed --> failed: `adopt_streamed_ocr_artifacts` (CAS failed|canceled)
```

- **Conversions without explicit validation:**
  - All `cas_save_job(job, &["queued","running"])` only look at the old state; the caller arbitrarily assigns the target state.
  - It is allowed to write "running" to "queued" and "queued" directly to "succeeded" in terms of type.
  - The `status=Succeeded` of the memory snapshot is also borrowed to represent "this stage is completed" (`completion.rs:65-80`). It is not persisted and relies on each caller to consciously avoid writing it (there are a lot of comments in `translation_flow.rs` explaining why it cannot be written).
- **Places where two parties compete for the same state:**
  - Cancellation (API) for driver final state: the CAS has already stopped it.
  - Reconciliation start and inspection for driver: CAS(running) stops it.
  - `requeue_stuck_queued_jobs` (`startup_recovery.rs:505`) for cancelled: non-CAS, see the previous review.
  - OCR child task mirroring the parent task's stdout: they overwrite each other during the same run, without any barriers (`§5 N3`).
- **States that can get stuck:**
  - Child task stuck in `queued` but carries a `running` attempt: inspection's `settle_children=false`, cleaned up only when the next startup occurs (§5 N11).
  - Finalized task carries a `running` attempt (§5 N1).
- **Generation:**
  - `run_generation` only separates "this run" from "the previous run"; there are no barriers between multiple writing parties in the same run.
  - The only row-level comparison only looks at the `status` and `run_generation` columns, no `row_version`.

### 3.2 Running Generation and Driver

| Event | Row Generation | Driver Registration |
|---|---|---|
| Job Creation | 0 → 1 | `launch_job` first clears the cancel flag, then `claim(id, 1)` |
| OCR Recovery Task | **0** (not added) | `claim(id, 0)` |
| In-Place Re-run | n → n+1 (CAS) | New driver waits for the old driver to release, up to 120 seconds (`lifecycle.rs:129`); if it doesn't wait, it is handed over to inspection. |
| Auto-resume (reconciliation, inspection) | Unchanged | `spawn_job` (does **not** clear the cancel flag) |
| Task Deletion | Row disappears | CAS returns false, treated as cancelled |

### 3.3 Attempt (`pipeline_attempts.status`)

```mermaid
stateDiagram-v2
    [*] --> running: acquire (no attempt, or the latest one is finalized → attempt+1)\nOCR recovery seed (worker_id=ocr-recovery-seed)
    running --> running: acquire reuse (generation+1, change worker_id, `current_stage` keeps the value recorded in attempt)
    running --> succeeded: `finish_latest_pipeline_attempt`
    running --> failed: Same as above
    running --> canceled: Same as above
```

- **No explicit validation:**
  - `finish_latest_pipeline_attempt` finalizes the "latest running attempt of this task" without checking if it is the current run (no `run_generation` column). The caller must check in advance using `run_is_superseded`, which is a TOCTOU.
  - When `acquire` reuses a `running` attempt, the stage uses the `current_stage` recorded in the attempt, not the value the caller wants (`attempts.rs:51-53`).
- **Can get stuck:** The attempt is finalized while the stage is not finalized (two transactions). See §5 N1.

### 3.4 Stage (`pipeline_stages.status`) and Unit

- Stage:
  - `running` → `completed`: Automatically completes when switching to the next stage (`stages.rs:125-142`), or by `complete_pipeline_stage`.
  - `running` → `failed/canceled`: Written together when the attempt is finalized.
  - **`completed` → `running`**: The `acquire` upsert (`attempts.rs:138-143`) and the `observe` upsert (`stages.rs:153-166`) unconditionally write `status='running'`, which is equivalent to re-opening a completed stage without validation.
  - Stage order is only prevented from reversing by `stage_order` (`stages.rs:51`). `durable_stage_order` also counts unknown stages (pipeline) as 0, like OCR.
- Unit:
  - Only insert and update operations are possible, `status` is always `committed`.
  - The "committed" judgment is actually "whether there is this row".
  - A new attempt starts from zero, and the model is fetched by `attempt DESC`.

### 3.5 External Dispatching (`pipeline_dispatches.status`)

```
(None) --begin--> intent --receipt--> receipted (terminal state, replayable)
                   |--mark_ambiguous / re-begin when intent is found / start child task --> ambiguous --create_ocr_recovery_job_state--> resolved
                   |--discard (determined not to be dispatched) --> (deleted)
```

- The transition in `dispatches.rs` has **explicit checks**, for example, `receipt` requires the current state to be `intent`. This is the only place in the codebase that resembles a state machine.
- Gaps:
  - **Top-level** tasks (OCR-only workflows) die in the `intent` state, and are not converted to `ambiguous`, but will be picked up by the next attempt.
  - At startup, only the `-ocr` child task is processed (`startup_recovery.rs:446-459`).

### 3.6 Model Executor (`model_operations.status`, disabled by default)

- queued → running: claim, requires the session to not be paused or expired.
- queued → cancelled: session is paused, canceled, or restarted.
- running → succeeded/failed/ambiguous/cancelled: finish.
- running → ambiguous: cancellation or executor restart.
- Checks: All are written as `WHERE status IN (...)` CAS operations, with a source set.
- Gaps: The `job_id` is not differentiated during execution; running a job in place will reuse the session (`create_model_session` uses `ON CONFLICT DO UPDATE`).

### 3.7 Event Projection (`event_feeds`)

- (None) → initializing (`checkpoints.initializing=true`) → ready.
- The entire projection is rebuilt with a new epoch if any of the following occurs, invalidating the client cursor:
  - `context` changes, which includes `status`, `failure`, `error`, `request_payload`, `artifacts.job_root/ocr_job_id` (`sync.rs:97-107`);
  - the source revision changes;
  - the file changes;
  - the retention deadline changes.
- This means that the projection is rebuilt every time the task's state changes.

### 3.8 Special Handling for OCR Child Tasks (`{id}-ocr`)

- Creation: Unconditional upsert. The last terminal state row is **overwritten** in place, but its `pipeline_attempts`, `pipeline_dispatches`, and `events` are preserved (`translation_flow_child.rs:95-106`).
- Execution: Runs inline within the parent task's driver and does not register its own driver. During inspection, it checks the parent task's registration (`driverless_sweep.rs:84-90`).
- Completion:
  - The child task row is written using CAS by `persist_ocr_child_result`;
  - the attempt is finalized by `finish_ocr_child_attempt` (`translation_flow_child.rs:220`);
  - in case of an error, it is finalized by `settle_ocr_child_after_error`;
  - if the parent task is in a terminal state but the child task is not finalized, it is cleaned up by `settle_orphaned_ocr_children` **only at startup**.
- Deletion: After a re-render, `discard_stale_ocr_child` (`rerun.rs:100`) deletes the child task row. The cascading foreign key constraint deletes its attempt and dispatch records.

### 3.9 The Previous PDF (In-Place Re-render)

1. Original state: `output_pdf=X`.
2. Before storing the in-place re-render (`prepare_in_place_render_job`, `plan_previous_output_pdf_move`): `previous_output_pdf` is changed to `X.previous.pdf`, and `output_pdf` is cleared. This step only changes the snapshot and does not affect the file.
3. After storing (`apply`): The file `X` is renamed to `X.previous.pdf`.
4. Result:
   - Success: A new `output_pdf` is stored, and the old file is cleaned up.
   - Failure or cancellation: `restore_previous_output_pdf` points `output_pdf` back to `.previous.pdf`, provided that the file exists.

---

## 4. Facts Stored in Multiple Copies

| # | Fact | Copies (Who writes) | When are they inconsistent? | What is the current result when inconsistent? |
|---|---|---|---|---|
| D1 | What stage is it in, how much progress? | ① `jobs.stage/progress` (stdout rules, driver, OCR image) ② `pipeline_stages` (observation) ③ Two sets from `events`: row diff-derived `stage_transition/stage_updated` and pipeline-observed `stage_transition/stage_progress` (different `raw_source_kind`) ④ `event_feeds.checkpoints.stage_basis` ⑤ `job_stage_history` ⑥ Python's `pipeline_events.jsonl` | OCR image and translation write overlap during streaming; observation is rejected (seq regressed) but the row has already been written; the row diff-derived event is lost | View prioritizes ④, then ① if ④ is missing (`stage_view.rs:22-34`); ② is only for startup reconciliation and auto-resume counting. Comments in `checkpoint_commit.rs:79-90` mention that in November, the UI would "jump" between "236/642 batches" due to conflicting progress sources. |
| D2 | Is it finished? How? | `jobs.status`; `jobs.stage` (finished/failed/canceled); `pipeline_attempts.status`; `pipeline_stages.status`; `job_stage_history.terminal_status`; `job_page_charges.status` (trigger); `artifacts.ocr_status` (child task) | Attempt completion and row terminal state are written in two transactions; `stage` and `status` are assigned by different statements | The terminal task may have a running attempt (N1 §5); The OCR one-stop reading in `stage_view` is from the image (N3 §5) |
| D3 | What products are there? Where are they? Are they ready? | `artifacts_json`; `job_artifact_entries` (stat at the moment of writing ready/size); fallback calculation at read time; the file itself; the rendering product unit in `pipeline_units` (`path` + sha256) | The file is cleaned up, moved ( `previous_output_pdf`), or deleted externally | The registry row takes precedence over the calculated value (`registry.rs:13-25`); `ready=1` remains until the entire row is written; at startup, `output_pdf` is rewritten from the rendering unit's `path` (`startup_recovery.rs:550-559) |
| D4 | Which OCR child task is it? What is its status? | Numbering convention `{parent}-ocr`; `jobs.parent_job_id`; `artifacts.ocr_job_id`; `artifacts.ocr_status`; the child task row's `status` | When reusing artifacts, the task points the `ocr_job_id` to another task (`translation_flow_artifacts.rs:69-81` has a special patch); the image is overwritten | The projection needs to filter once more with `workflow==Ocr` (`sync.rs:52`); the resume query recognizes the number, not the `parent_job_id` |
| D5 | What task did this task come from? | `request_json.source.artifact_job_id`; `job_derivations`; `translation_versions.base_version_id`; `jobs_inherit_owner` trigger (extracted from `request_json`); `artifacts.ocr_job_id` | When re-rendering in place, the `artifact_job_id` points to itself; OCR retries only carry the `upload_id`, and the attribution is conveyed separately via `derived_from` | The resume only looks at the task pointed to by the `artifact_job_id` (previous version #5); `job_derivations` is only used to prevent concurrency |
| D6 | What version is the translation for each page? | Python breakpoint's `page_hash`, `generation` (**authoritative**); `pipeline_units.page_hash/producer_generation`; events in `pipeline_unit_committed`; `generation-N/` snapshot directory | stdout row is dropped; PATCH and refinement bypass stdout; derived tasks inherit the `published_page_hash` (previous version A group) | At read time, it self-heals and reconciles after the terminal state ( `revision_publication.rs`); self-healing is skipped when the attempt is in the running state (N1 §5) |
| D7 | Events | `events` table; `logs/events.jsonl` (only the row diff part); Python's `pipeline_events.jsonl`; `event_feed_items` | Row diff derivation is outside the transaction; JSONL append failure only logs | The frontend only reads ④; `logs/events.jsonl` can only be downloaded, and the content is incomplete |
| D8 | Failure Reason | `error`; `failure_json`; `stage_detail`; `log_tail`; `result_json.stderr`; derived `runtime.final_failure_*` | Each writing point stitches them together | The startup reconciliation has three hand-written `JobFailureInfo` (`startup_recovery.rs:219/258/375`) and a fourth from the `jobs.rs` bare SQL |
| D9 | "Which" attempt? | External `attempt` = `runtime.retry_count + 1` (`files/downloads/catalog.rs:232-236`, `views/job_types.rs:595-598`); `pipeline_attempts.attempt`; `auto_resume_count`; Python breakpoint's `attempt_id`; `run_generation` | Four counters each count independently | See N6 §5 |
| D10 | Attempts and Fences | `run_generation`; attempt/stage/unit/dispatch's `generation`; `producer_generation` (Python); `event_feeds.revision/epoch`; `event_source_versions.revision` | They are not associated with each other; the attempt does not know which run it belongs to | After an in-place re-render, they are indirectly separated by creating a new attempt, provided that the previous attempt has been finalized |
| D11 | Task Type | `jobs.workflow`; `request_json.workflow` | In-place re-rendering changes both from "book" to "render" | Book rules, version rules, and projection context all judge based on the "current workflow"; the fact that the task was originally a book can only be seen from events and versions |
| D12 | Worker Process | `jobs.pid`; `jobs.worker_identity`; child process handle in the driver | Both columns have their own writing parties | There is a dedicated check logic to catch errors (`worker_identity.rs:47`), which is considered a fix |

---

## 5. Seams with Other Directions

| Seam | Direction | Protocol | Where is it written | Version | Issue |
|---|---|---|---|---|---|
| Worker's label row (`output pdf: ...`) | Python → Rust's `jobs.artifacts` | stdout plain text | `backend/contracts/pipeline-stdout.v1.schema.json`'s `artifact_labels`; has contract lock test (`stdout_parser/contract_lock.rs`) | v1 in the filename | Ignored if the label is not recognized |
| Stage observation | Python → `pipeline_stages` + `events` | stdout JSON `pipeline_stage_observation_v1` | Same as above | `schema` + `schema_version` | **Silently dropped if the version is incorrect** (`durable_rules.rs:84` returns None); no handshake |
| Unit submission | Python breakpoint → `pipeline_units` | stdout `{"event_type":"pipeline_checkpoint","payload":{schema:pipeline_checkpoint_v1}}` | Same as above | Same as above | Same as above, silently dropped if the version is incorrect (`durable_rules.rs:73`). Python has an outbox (`committed_pages`) |
| Rendering completion | Python → rendering unit → startup reconciliation judgment | `artifact_published(output_pdf)` | Same as above | — | — |
| Breakpoint file | Python writes, Rust judges, copies, and verifies | File `translation_checkpoint_v1` | Only in Python `workflow/checkpoint/contract.py`; Rust has three places | `schema_version=1` | The "can resume" and "import" have different meanings: the former requires a fingerprint and checks `artifacts.translation_checkpoint_json`, while the latter does not require a fingerprint and checks a predefined path (`translation_checkpoint_resume.rs:43-65`) |
| Request log | Python writes, Rust reads to prevent auto-resume and retry | File | `retainpdf_core::translation_request_journal` | ? | — |
| Child task and parent task share `logs/` | Two Python processes (OCR, translation) append to the same `pipeline_events.jsonl` | File | `attach_job_paths(&mut ocr_child, parent_job_paths)` (`translation_flow_child.rs:88`) | — | Each process counts the `seq` from "the number of rows at startup", and the `seq` in the file may not be unique (speculation: will the projection drop when reading events and deduplicating?) |
| Spec | Rust → Python | `--spec <json>` + environment variable | `retainpdf-data/src/worker_command` | ? | Not in scope |
| Cancellation | API → driver | Process memory marker; jobsd mode uses HTTP `/internal/v1/jobs/:id/cancel` | `backend/jobs/src/main.rs:85` | None | Not persisted |
| Merged reading | Bookstore → jobs read path | Directory + `reading.json` | `api-base/src/job_loading/merged.rs` | — | Content addressing, read-only, no problem |

**Overall:**

- Rust has three layers of output for Python: stdout (with schema and contract lock), files (no shared schema), and the content in files (fingerprint, `published_page_hash`).
- When the version is not matched, stdout will be **silently dropped**, and the file will **cause the entire task to fail**. The two sides have opposite strategies.
- There is no handshake of "which protocols the worker supports at startup".

---

## 6. New Issues (Not Mentioned in the Previous Review)

Ranked by severity.

### N1. The terminal state of the task and the completion of the attempt are in two transactions, and the top-level task does not reconcile; the revision registration is permanently skipped, and the next in-place re-render will reuse the old attempt (reading code)

- **Location:**
  - `runner/lifecycle.rs:452-480`: Terminal state CAS, then `finish_latest_pipeline_attempt`.
  - `:328-338`, `:381-391`: Same two steps.
  - `jobs/actions/cancel.rs:91-103` + `:113`: Same.
  - `startup_recovery.rs:289-307`: Same.
  - The bare SQL fallback in `startup_recovery.rs:329` **does not complete the attempt at all**.
- **Trigger:**
  - The process exits between the two commits, such as the desktop version being shut down or crashing;
  - The second transaction fails to write;
  - The row reading fails, and the bare SQL fallback is triggered.
- **Consequence:**
  1. The revision registration `publish_page` sees that the latest row of this page belongs to a running attempt (`pipeline/revisions.rs:197,237`).
     - Translations and renderings that the user modifies manually will **never** be registered in the real-time translation;
     - Self-healing at read time will also skip this, and cannot be recovered.
  2. The next in-place re-render (`acquire_pipeline_attempt` sees that the latest one is running and **reuses** it (`attempts.rs:50-93`):
     - The `auto_resume_count` is carried forward to the new run;
     - The stage starts from the `current_stage` recorded on the attempt;
     - `dispatch_workflow` also chooses the recovery path based on it (`lifecycle.rs:281`).
  3. Only the OCR child task has a startup scan for "the parent task is in a terminal state, but the attempt is still running" (`queries.rs:136`, `startup_recovery.rs:411`); the top-level task does not.
- **Why not in the previous review:** The previous review only looked at breakpoints and translation, but not the lifecycle of the attempt.
- **Fix:**
  - Add `Db::finish_run(job, expected_statuses, run_generation, attempt_status)` to put the row terminal state and attempt completion in the same IMMEDIATE transaction;
  - Add a scan at startup for "terminal task + running attempt → clean up the state on the row".

### N2. The event does not differentiate between running and not running. After an in-place re-render, the displayed "stage" of the task may come from the previous run; every time the task changes state, the event projection rebuilds the entire thing (the problem is a speculation, but the mechanism is reading code)

- **Location:**
  - The `events` table does not have a run or attempt column (the `TABLE events` in `schema.sql`);
  - In-place re-renders do not clear or separate old events;
  - `select_main_stage_event` (`progress/live_stage/snapshot.rs:134-158`) takes the main event with the largest rank for a terminal task, and the ranks for rendering and completion are both 3 (`job/stage.rs:215`);
  - `build_job_stage_view` prioritizes it (`stage_view.rs:22-24`).
- **Trigger:**
  - A book that has successfully completed is re-rendered in place;
  - In a new run, any event with a rank ≥ 1 fails before any event is sent, such as the worker failing to start or the rendering input validation failing.
- **Result:** The task `status=failed`, but the `stage` is the `finished`/`rendering` stage left by the previous run.
  - Because `build_public_stage_snapshot` returns None for a terminal task, the impact is limited to the top-level `stage` field and the three-state views.
- **In addition:** The `context` in `event_feeds` includes `status`, `failure`, `error`, `request_payload`, and `artifacts.job_root/ocr_job_id` (`event_feed/sync.rs:97-107`), so every time the task changes state:
  - It rebuilds the entire thing with a new epoch;
  - The client's cursor `event_cursor_expired`.
- For a book with tens of thousands of events, it has to be rebuilt once. This is the design, not a bug, but it's different from the direct intuition of "only appending events", and needs to be re-designed.

### N3. During OCR-translation, the parent task's `artifacts.ocr_status` is constantly overwritten by the memory snapshot of the translation stage (reading code)

- **Location:**
  - `create_ocr_child_job` sets the `ocr_status` of the parent task's snapshot to `Queued` (`translation_flow_child.rs:130`).
  - Then, `run_ocr_and_translation_together` clones this snapshot for the translation stage (`translation_flow.rs:353`).
  - The translation worker's stdout read loop uses this memory snapshot to perform a CAS (Compare-and-Swap) write of the entire line to the parent task every 0.5 seconds (`io_support.rs:290`).
  - The OCR child task's mirror mechanism (`mirror_parent_ocr_status` in `ocr_flow/support.rs:55-117`) first reads from the database and then writes the entire line. Both operations are part of the same run, making the queued|running CAS operations valid on both sides. The write that occurs later wins.
- **Result:**
  - During the entire streaming translation process (the OCR child task has already succeeded), the parent task's `ocr_status` remains at `queued`.
  - `stage_view.rs:256` only looks at this mirrored status, so the OCR stage displays "Queued" until the translation is complete, and `sync_parent_with_ocr_child` returns (`translation_flow.rs:386/395`).
  - Due to the same mechanism, `job_stage_history` can be truncated by memory histories of different lengths: `DELETE seq >= len`, see `job_writes.rs:145`.
- **Scope:** Only affects OCR tasks that can be streamed to the page (GLM-OCR, Paddle official HTTP).
- **Root Cause:** `cas_save_job` only uses `status` and `run_generation` as barriers. In the same run, there are two full-line writes, and there are no line version numbers or column affiliations.

### N4. A write error occurs midway through reconciliation when starting, causing the entire reconciliation to halt, and jobsd fails to start (reading code).

- **Location:**
  - `startup_recovery.rs:303-311`: `finish_latest_pipeline_attempt(...)?`, `record_auto_resume(...)?`.
  - `:329`: `recover_stale_running_job(...)?`.
  - `:442`: `persist_job_with_resources(...)?`.
  - `:460`: `finish_latest_pipeline_attempt(...)?`.
- These all directly return using `?`. `jobsd` uses `.context(...)?` in `main.rs:260`, which causes `jobsd` to fail to start if an error occurs.
- **Trigger:** A write operation for a specific task attempt fails, such as a timeout due to high load or a full disk.
- **Result:**
  - Tasks that were already in the `queued` or `failed` state have their attempt completion and counting only partially done (returning to N1).
  - Subsequent tasks are not reconciled at all.
  - `jobsd` fails to start. The behavior in the in-process mode has not been verified, but it is suspected to be similar.
- **Solution:** Isolate errors for each task, log them, and continue processing the next task.

### N5. The `ready` status of artifact registration is the result of the status at the time of the write line, and the reading should be based on it (speculative).

- **Location:**
  - `job_writes.rs:44`: `collect_job_artifact_entries` stats the file during `prepare_job_write`.
  - `retainpdf-files/src/artifacts/registry.rs:13-25`: If a row exists in the database, it uses the database's value; otherwise, it calculates and adds the missing keys.
- **Trigger:** `app/cleanup.rs:229` `prune_intermediates` first deletes files and then `cas_save_job(&["succeeded"])` clears the fields. If the task is rerun in place during this period, the CAS operation fails, and the next iteration will handle it.
  - During this period: The registry says `ready=1`, the file is already gone, and `artifacts_json` still points to it.
  - At the same time, the `busy` set for the rerunning task is calculated at the beginning of the function (`cleanup.rs:214`), which also has a window.
- **Impact:** Downloading or previewing a file marked as `ready` fails to open. It will eventually self-correct with the next full-line write.

### N6. The external `attempt` is not the "execution count" (reading code).

- **Location:**
  - `JobListItemView.attempt` states "One-based execution attempt (retry_count + 1)" (`views/job_types.rs:595-598`).
  - `JobFilesView.attempt` states the same (`files/downloads/catalog.rs:232-236`).
- **Actual:**
  - `retry_count` only increments when retrying OCR result bundle downloads or MinerU retries (`ocr_flow/bundle_events.rs:30,56`, `ocr_flow/mineru_retry.rs:76,109`).
  - When rerunning in place, `runtime=None`, which resets it to zero (`rerun.rs:161`).
- **Relationship to other counters:**
  - The actual execution count is `pipeline_attempts.attempt`.
  - The number of runs is `run_generation`.
- **Impact:** If the frontend displays this as "The Nth attempt" or uses it to differentiate between runs, the number is incorrect. The external field can only be added, not modified. A new `run_generation` or `execution_attempt` field can be added.

### N7. Event derivation from line diff reads `previous` outside the transaction, and is not in the same transaction as the line write (reading code; impact is display).

- **Location:** `retainpdf-data/src/job_events.rs`.
  - `:140,155`: `db.get_job()` reads `previous`.
  - Then, a line is written.
  - `:237-241`: Each `append_event` is in a separate transaction. If it fails, only a warning is logged, and then JSONL is appended.
- **Consequences:**
  - When two writing parties interleave, such as the mirror and stdout writes in N3, duplicate `stage_transition` events are generated, or an event may be missed.
  - If the process exits after writing the line but before appending the event, a `status_changed/job_terminal` event is lost.
- **Comparison:** Events and state for the pipeline are written in the same transaction (`pipeline/mod.rs` comments). The consistency of the two event sources is different, but both live stage (N2) use them.

### N8. The run count for OCR recovery tasks is 0, which is different from all other tasks (reading code, currently harmless).

- `create_ocr_recovery_job_state` uses `persist_prepared_job` to create a new row, but does not call `bump_run_generation` (`ocr_recovery.rs:72`).
- It currently works with a value of 0. However, the assumption that "`run_generation >= 1` indicates that a run has started" will cause errors if anyone writes that in the future. In the new design, a single function should be responsible for incrementing the run count when a run starts.

### N9. When rerunning in place, the pointer to `.previous.pdf` is submitted first, and the file is moved later; a crash in the middle will result in the loss of the old PDF (speculative).

- **Location:** `submit.rs:321-323` (modifies the snapshot before committing to the database), `:369-377` (renames after committing to the database; only logs an error if it fails).
- **Trigger:** After the commit and before the `rename`, the process exits, or the rename fails (e.g., a file is locked on Windows).
- **Result:**
  - The database's `previous_output_pdf` points to a non-existent `X.previous.pdf`.
  - The old PDF is still in `X`, which is where the rendering will write. The rendering is not an atomic write, so it may be truncated or overwritten.
  - If the rendering fails again, `restore_previous_output_pdf` will not find `.previous.pdf`, and `output_pdf` will be left empty.
- The translated PDF that the user could previously access is lost. File locking on Windows is more common, and this is the same type of issue as #13.

### N10. When rerendering in place, the task type and source are changed, and the task identity changes with each run (reading code, design issue).

- `prepare_in_place_render_job` (`rerun.rs:121-180`) does four things:
  - Changes the `workflow` from "book" to "render".
  - `artifact_job_id = itself`.
  - `runtime = None`, so `job_stage_history` is cleared starting from sequence 1.
  - Clears the `ocr_*` links.
- Consequences:
  - It is only possible to indirectly determine that "this task was originally a translation task" from the version table and events.
  - `job.source_job_id()` returns itself, so `stage_view.rs` incorrectly identifies the OCR stage as "Reused".
  - The stage history from the previous run is deleted.
- This is a direct consequence of "a run is not a first-class entity."

### N11. The sweep will reset the `-ocr` child task to queued, and no one will take care of it; OCR dispatch that is not ambiguous will not be marked as ambiguous (speculative).

- **Location:** `driverless_sweep.rs:97-101` uses `reconcile_running_jobs_matching` with `settle_children=false`.
- **Trigger:** The parent task's driver panics or is lost.
  - If the child task is running and has a running attempt, it is considered resumable and is reset to queued.
  - If the parent task has not yet entered the translation stage, it has no attempt and is marked as failed.
  - The child task is then in a queued state with a running attempt:
    - Both recovery queries exclude it by ID.
    - `settle_orphaned_ocr_children` only runs at startup.
- **Consequences:**
  - The `intent` dispatch for the child task will not be marked as ambiguous (this step only occurs in `startup_recovery.rs:453`).
  - Therefore, `ambiguous_ocr_dispatch` cannot detect this, and the user will not be prompted to confirm duplicate charges when "retrying OCR".
  - Although the orphaned process has been killed, the request may have already been sent.
- This issue will not be resolved until the next startup.

### N12. The externally exposed `attempt` is not the "execution count" (reading code).

- **Location:**
  - `JobListItemView.attempt` states "One-based execution attempt (retry_count + 1)" (`views/job_types.rs:595-598`).
  - `JobFilesView.attempt` states the same (`files/downloads/catalog.rs:232-236`).
- **Actual:**
  - `retry_count` only increments when retrying OCR result bundle downloads or MinerU retries (`ocr_flow/bundle_events.rs:30,56`, `ocr_flow/mineru_retry.rs:76,109`).
  - When rerunning in place, `runtime=None`, which resets it to zero (`rerun.rs:161`).
- **Relationship to other counters:**
  - The actual execution count is `pipeline_attempts.attempt`.
  - The number of runs is `run_generation`.
- **Impact:** If the frontend displays this as "The Nth attempt" or uses it to differentiate between runs, the number is incorrect. The external field can only be added, not modified. A new `run_generation` or `execution_attempt` field can be added.

### N13. Line diff-derived events read `previous` outside the transaction, and are not in the same transaction as the line write (reading code; impact is display).

- **Location:** `retainpdf-data/src/job_events.rs`.
  - `:140,155`: `db.get_job()` reads `previous`.
  - Then, a line is written.
  - `:237-241`: Each `append_event` is in a separate transaction. If it fails, only a warning is logged, and then JSONL is appended.
- **Consequences:**
  - When two writing parties interleave, such as the mirror and stdout writes in N3, duplicate `stage_transition` events are generated, or an event may be missed.
  - If the process exits after writing the line but before appending the event, a `status_changed/job_terminal` event is lost.
- **Comparison:** Events and state for the pipeline are written in the same transaction (`pipeline/mod.rs` comments). The consistency of the two event sources is different, but both live stage (N2) use them.

### N14. OCR recovery tasks have a run count of 0, which is different from all other tasks (reading code, currently harmless).

- `create_ocr_recovery_job_state` uses `persist_prepared_job` to create a new row, but does not call `bump_run_generation` (`ocr_recovery.rs:72`).
- It currently works with a value of 0. However, the assumption that "`run_generation >= 1` indicates that a run has started" will cause errors if anyone writes that in the future. In the new design, a single function should be responsible for incrementing the run count when a run starts.

### N15. When rerunning in place, the pointer to `.previous.pdf` is submitted first, and the file is moved later; a crash in the middle will result in the loss of the old PDF (speculative).

- **Location:** `submit.rs:321-323` (modifies the snapshot before committing to the database), `:369-377` (renames after committing to the database; only logs an error if it fails).
- **Trigger:** After the commit and before the `rename`, the process exits, or the rename fails (e.g., a file is locked on Windows).
- **Result:**
  - The database's `previous_output_pdf` points to a non-existent `X.previous.pdf`.
  - The old PDF is still in `X`, which is where the rendering will write. The rendering is not an atomic write, so it may be truncated or overwritten.
  - If the rendering fails again, `restore_previous_output_pdf` will not find `.previous.pdf`, and `output_pdf` will be left empty.
- The translated PDF that the user could previously access is lost. File locking on Windows is more common, and this is the same type of issue as #13.

### N16. When rerendering in place, the task type and source are changed, and the task identity changes with each run (reading code, design issue).

- `prepare_in_place_render_job` (`rerun.rs:121-180`) does four things:
  - Changes the `workflow` from "book" to "render".
  - `artifact_job_id = itself`.
  - `runtime = None`, so `job_stage_history` is cleared starting from sequence 1.
  - Clears the `ocr_*` links.
- Consequences:
  - It is only possible to indirectly determine that "this task was originally a translation task" from the version table and events.
  - `job.source_job_id()` returns itself, so `stage_view.rs` incorrectly identifies the OCR stage as "Reused".
  - The stage history from the previous run is deleted.
- This is a direct consequence of "a run is not a first-class entity."

### N17. The sweep will reset the `-ocr` child task to queued, and no one will take care of it; OCR dispatch that is not ambiguous will not be marked as ambiguous (speculative).

- **Location:** `driverless_sweep.rs:97-101` uses `reconcile_running_jobs_matching` with `settle_children=false`.
- **Trigger:** The parent task's driver panics or is lost.
  - If the child task is running and has a running attempt, it is considered resumable and is reset to queued.
  - If the parent task has not yet entered the translation stage, it has no attempt and is marked as failed.
  - The child task is then in a queued state with a running attempt:
    - Both recovery queries exclude it by ID.
    - `settle_orphaned_ocr_children` only runs at startup.
- **Consequences:**
  - The `intent` dispatch for the child task will not be marked as ambiguous (this step only occurs in `startup_recovery.rs:453`).
  - Therefore, `ambiguous_ocr_dispatch` cannot detect this, and the user will not be prompted to confirm duplicate charges when "retrying OCR".
  - Although the orphaned process has been killed, the request may have already been sent.
- This issue will not be resolved until the next startup.

### N18. The externally exposed `attempt` is not the "execution count" (reading code).

- **Location:**
  - `JobListItemView.attempt` states "One-based execution attempt (retry_count + 1)" (`views/job_types.rs:595-598`).
  - `JobFilesView.attempt` states the same (`files/downloads/catalog.rs:232-236`).
- **Actual:**
  - `retry_count` only increments when retrying OCR result bundle downloads or MinerU retries (`ocr_flow/bundle_events.rs:30,56`, `ocr_flow/mineru_retry.rs:76,109`).
  - When rerunning in place, `runtime=None`, which resets it to zero (`rerun.rs:161`).
- **Relationship to other counters:**
  - The actual execution count is `pipeline_attempts.attempt`.
  - The number of runs is `run_generation`.
- **Impact:** If the frontend displays this as "The Nth attempt" or uses it to differentiate between runs, the number is incorrect. The external field can only be added, not modified. A new `run_generation` or `execution_attempt` field can be added.

### N19. Line diff-derived events read `previous` outside the transaction, and are not in the same transaction as the line write (reading code; impact is display).

- **Location:** `retainpdf-data/src/job_events.rs`.
  - `:140,155`: `db.get_job()` reads `previous`.
  - Then, a line is written.
  - `:237-241`: Each `append_event` is in a separate transaction. If it fails, only a warning is logged, and then JSONL is appended.
- **Consequences:**
  - When two writing parties interleave, such as the mirror and stdout writes in N3, duplicate `stage_transition` events are generated, or an event may be missed.
  - If the process exits after writing the line but before appending the event, a `status_changed/job_terminal` event is lost.
- **Comparison:** Events and state for the pipeline are written in the same transaction (`pipeline/mod.rs` comments). The consistency of the two event sources is different, but both live stage (N2) use them.

### N20. OCR recovery tasks have a run count of 0, which is different from all other tasks (reading code, currently harmless).

- `create_ocr_recovery_job_state` uses `persist_prepared_job` to create a new row, but does not call `bump_run_generation` (`ocr_recovery.rs:72`).
- It currently works with a value of 0. However, the assumption that "`run_generation >= 1` indicates that a run has started" will cause errors if anyone writes that in the future. In the new design, a single function should be responsible for incrementing the run count when a run starts.

### N21. When rerunning in place, the pointer to `.previous.pdf` is submitted first, and the file is moved later; a crash in the middle will result in the loss of the old PDF (speculative).

- **Location:** `submit.rs:321-323` (modifies the snapshot before committing to the database), `:369-377` (renames after committing to the database; only logs an error if it fails).
- **Trigger:** After the commit and before the `rename`, the process exits, or the rename fails (e.g., a file is locked on Windows).
- **Result:**
  - The database's `previous_output_pdf` points to a non-existent `X.previous.pdf`.
  - The old PDF is still in `X`, which is where the rendering will write. The rendering is not an atomic write, so it may be truncated or overwritten.
  - If the rendering fails again, `restore_previous_output_pdf` will not find `.previous.pdf`, and `output_pdf` will be left empty.
- The translated PDF that the user could previously access is lost. File locking on Windows is more common, and this is the same type of issue as #13.

### N22. When rerendering in place, the task type and source are changed, and the task identity changes with each run (reading code, design issue).

- `prepare_in_place_render_job` (`rerun.rs:121-180`) does four things:
  - Changes the `workflow` from "book" to "render".
  - `artifact_job_id = itself`.
  - `runtime = None`, so `job_stage_history` is cleared starting from sequence 1.
  - Clears the `ocr_*` links.
- Consequences:
  - It is only possible to indirectly determine that "this task was originally a translation task" from the version table and events.
  - `job.source_job_id()` returns itself, so `stage_view.rs` incorrectly identifies the OCR stage as "Reused".
  - The stage history from the previous run is deleted.
- This is a direct consequence of "a run is not a first-class entity."

### N23. The sweep will reset the `-ocr` child task to queued, and no one will take care of it; OCR dispatch that is not ambiguous will not be marked as ambiguous (speculative).

- **Location:** `driverless_sweep.rs:97-101` uses `reconcile_running_jobs_matching` with `settle_children=false`.
- **Trigger:** The parent task's driver panics or is lost.
  - If the child task is running and has a running attempt, it is considered resumable and is reset to queued.
  - If the parent task has not yet entered the translation stage, it has no attempt and is marked as failed.
  - The child task is then in a queued state with a running attempt:
    - Both recovery queries exclude it by ID.
    - `settle_orphaned_ocr_children` only runs at startup.
- **Consequences:**
  - The `intent` dispatch for the child task will not be marked as ambiguous (this step only occurs in `startup_recovery.rs:453`).
  - Therefore, `ambiguous_ocr_dispatch` cannot detect this, and the user will not be prompted to confirm duplicate charges when "retrying OCR".
  - Although the orphaned process has been killed, the request may have already been sent.
- This issue will not be resolved until the next startup.

### N24. The externally exposed `attempt` is not the "execution count" (reading code).

- **Location:**
  - `JobListItemView.attempt` states "One-based execution attempt (retry_count + 1)" (`views/job_types.rs:595-598`).
  - `JobFilesView.attempt` states the same (`files/downloads/catalog.rs:232-236`).
- **Actual:**
  - `retry_count` only increments when retrying OCR result bundle downloads or MinerU retries (`ocr_flow/bundle_events.rs:30,56`, `ocr_flow/mineru_retry.rs:76,109`).
  - When rer

| Step | Description | Affected Files | Rationale |
|---|---|---|---|
| **1 (Highest Priority, Greatest Benefit)** | **Turn run completion into a transaction with reconciliation:**  Use `Db::finish_run` (CAS on the final state, attempt completion, and `append_state_event` within a single IMMEDIATE transaction).  Replace all instances of "CAS then finish" in `lifecycle.rs`, `cancel.rs`, and `startup_recovery.rs`.  During startup, scan for "final state tasks + running attempts" and reconcile based on the current state.  Implement reconciliation for startup to isolate errors (N4).  Mark any open intents as ambiguous for top-level tasks. | `job_writes.rs`, `pipeline/attempts.rs`, `lifecycle.rs`, `cancel.rs`, `startup_recovery.rs`, `queries.rs` | This change minimizes the amount of code modification, avoids altering table structures, directly fixes N1, N4, and half of N11.  Preventing the silent failure of skipping this step during registration is crucial, and addressing it early minimizes data corruption. |
| 2 | **Write by column, avoid full row overwrites:** Add `row_version` to the `jobs` table.  Narrow down updates for runner progress, artifacts, and log tail.  Only write `artifacts.ocr_*` for OCR images, or avoid writing them altogether; views should read sub-tasks.  Change `persist_stage_history` to only append (deduplicate based on `enter_at`). | `io_support.rs`, `ocr_flow/support.rs`, `job_writes.rs` | This fixes N3 and eliminates a class of lost update issues.  Any future writer will no longer need to consider which writes might overwrite others. |
| 3 | **Persist cancellation intents:** Add the `jobs.cancel_requested_at` column.  Always write to this column when a cancellation is triggered via the API.  Both the driver and startup reconciliation processes should read this column.  Memory-based flags should only be used for notifications. | `cancel.rs`, `cancel_registry.rs`, `startup_recovery.rs` | This fixes N12. It's also part of step 5, `job_runs`, so it can be implemented before that. |
| 4 | **Attach the run to events:** Add a nullable `run_generation` column to `events`, `pipeline_attempts`, and `job_stage_history` (old data should be NULL, representing the 0th run).  Filter live stages and event feeds based on the current run.  Remove the `status` field from the `context`. | `pipeline/events.rs`, `events.rs`, `live_stage/snapshot.rs`, `event_feed/sync.rs` | This fixes N2.  Also, add a new `run_generation` field to the interface (N6), preserving the `attempt` field. |
| 5 | **Centralize state transitions:** Add a transitions table in `transitions.rs`.  Architecture checks should prevent direct assignment to the `status` field in other places.  Change the result of intermediate stages to `StageOutcome`.  Add a guard to prevent transitions from `completed` back to `running`. | Runner code that writes the status, `check_architecture.py` | This converts the implicit state machine into an explicit one.  After completing the previous steps, this step primarily involves code refactoring. |
| 6 | **Lineage table:** Replace `job_derivations` with `job_lineage`, standardize the use of `parent_job_id`, and introduce a consistent naming convention.  Add the `resume_from_job_id` column, which, in conjunction with the previous review of the "resume protocol (Rust)", consolidates several tasks. | New migration, along with `queries.rs`, `driverless_sweep.rs`, `translation_checkpoint_resume.rs` | This should be done along with steps #5 and #6 to provide a comprehensive solution. |
| 7 | **Extract `job_runs`:**  During local re-runs, create new runs instead of rewriting the `workflow`.  The `prepare_in_place_render_job` function should only construct parameters for the new run. | Significant changes to: `submit.rs`, `rerun.rs`, `stage_retry*.rs`, views | This is the largest step and should be done last.  The previous steps have already added the `run_generation` field to various tables; this step primarily moves columns from `jobs` to `job_runs`. |
| 8 | **Protocol handshake and breakpoint schema:**  `durable_rules.rs`, `stage_contract.rs`, `translation_checkpoint_resume.rs`, `backend/contracts/` and the Python side. | This is related to the design of the translation flow (block state, frozen decisions) and should be done together.  On the Rust side, consolidate the three manual validation checks into a single location, without depending on changes to the Python code, allowing for early implementation. | |

**Testing:** Each step should be accompanied by tests that simulate interleaved writes from two different sources.  Currently, tests only cover scenarios related to driver cancellations.  Examples:

- Interleaved writes for image and stdout (N3).
- Successful CAS on the final state, but failure to complete the run (N1).
- Failure of an attempt write during reconciliation (N4).

Existing files like `events_concurrency_tests.rs` and `lifecycle_tests.rs` can be used as a template.
> English translation of [docs/ops/planning/api-reorg/20261019-正确性与状态一致性审计明细/6-流水线约定.md](../../../../../../../docs/ops/planning/api-reorg/20261019-正确性与状态一致性审计明细/6-流水线约定.md). The Chinese original is authoritative.

# Conventions Between Rust and Python Pipelines (How the Runner Drives Python and How It Trusts Its Results)

This document refers to the integration worktree (`.../scratchpad/wt-int`). Paths are relative to its `backend/` unless otherwise specified.

## Conclusion

Overall, this area is relatively reliable. Success is not solely determined by the exit code: After the Normalize / Translate / Render worker stages exit with 0, the required artifacts must exist, and the translation must commit the manifest and checksum each page using SHA256. If any of these conditions are not met, the task is considered Failed. The artifact paths are derived from the `artifact_published` event in the stdout of the current run. Before rerunning, the `output_pdf` and `summary` files are cleared, making it difficult for old files to be falsely reported as successful. The most critical files on the Python side (checkpoint, pages, manifest, revision, document.v1) are temporary files with `fsync` and `os.replace`. The fingerprint of the checkpoint covers the document bytes, model, endpoint, page range, glossary, and prompt version. Cross-configuration resumption is rejected, and any copied pages will be discarded if the fingerprint doesn't match.

The main problem is concentrated in the "pipeline where Rust reads Python stdout": If the read task encounters an error, it exits, but the worker is not terminated, and a successful run may be incorrectly marked as failed. The remaining issues are lower-level vulnerabilities, inconsistencies in policies, and the risk of killing process groups based on old PIDs (see 1 and 3). No high-level issues that cause data loss without self-healing have been identified.

## Issues

### 1. If the stdout read task encounters an error, the worker is not managed, and a successful task may be marked as failed.

- Severity: Medium
- Confidence: Confirmed (The code path has been traced; there is no test coverage, and `grep read_stdout` only appears in the implementation and spawn locations)
- Scenario:
  1. The runner starts a worker and then spawns `read_stdout` (`execution.rs:106`). This task parses the stdout line by line, and performs an atomic (CAS) write to the database for each line.
  2. Any `?` in the loop will cause the task to exit with an `Err`, and the read end of the pipeline will be discarded. The following situations can trigger this:
     - `acquire_pipeline_attempt` fails (`io_support.rs:61`).
     - A CAS write to the database returns an `Err`, such as a SQLite timeout, or `to_relative_data_path` directly `bail`s if the worker reports a path "outside of DATA_ROOT". This will cause subsequent lines to fail.
     - `bail!` in `apply_durable_checkpoint` / `apply_durable_stage_observation` / `apply_durable_artifact_commit`: stage mismatch, job_id mismatch, duplicate page, the PDF is not a regular file.
     - A line is not valid UTF-8 (`lines()` returns InvalidData). Rust does not have `PYTHONUTF8` and relies solely on the external environment; it is enabled on the desktop but may not be on a bare Windows installation.
  3. At this point, `collect_process_execution` is still waiting for the subprocess in `wait_with_limits` (`execution.rs:117-126`). No code propagates the failure of the read task to this wait, nor does it terminate the worker. The task remains in a running state, with no progress updates, and the `no_output_timeout` is disabled by default.
  4. The worker will receive a `BrokenPipe` when it writes to stdout. However, if the Python side catches this exception in a retry or exception handling block, it will still complete the translation / rendering (including requests to paid models). The maximum delay is the total timeout (default 1800 seconds).
  5. After the subprocess exits, `drain_stdout` throws the `Err` as is (`execution.rs:160-161`, `180-181`), and the entire `execute_process_job` returns `Err`. `run_job` calls `persist_failed_job` (`lifecycle.rs:44-49`, `127-162`) to write the task as Failed, with an error message such as "database is locked", even if the worker actually exited 0, the artifacts are complete, and the checkpoint has been committed.
- Location: `packages/retainpdf-runner/src/job_runner/process_runner/io_support.rs:61-66, 79-110`; `execution.rs:106-126, 160-162, 180-182`; `lifecycle.rs:44-49`
- Why the existing protection is insufficient: The timeout can provide a fallback, but it takes the full total duration. The result of `persist_failed_job` is failure, not "let the worker complete and then verify the artifacts". The `validate_successful_worker_outputs` contract verification does not reach this path.
- Suggested fix: When the read task encounters an error, immediately `terminate_child_process_tree` and mark the task as resummable failure (the checkpoint remains). Alternatively, allow the read task to only log non-fatal errors and continue reading without exiting. This is a backend change with no impact on the frontend.

### 2. After importing a checkpoint from a failed task to resume, the real-time translation interface cannot see the inherited pages.

- Severity: Medium
- Confidence: Uncertain (The part about "Python will not report inherited pages" is understood; it is not confirmed whether the post-translation stage will always re-save the entire page file. If it does, these pages will only be added at the end, so the problem is only that they are not visible during the process.)
- Scenario:
  1. Task A fails halfway through, and there are several pages of `pipeline_units` in Task A's database.
  2. The user "continues translation" and creates Task B (`artifact_job_id=A`). `import_translation_checkpoint_candidate` copies the snapshot of Task A's pages and checkpoint to Task B's `translated/` (`translation_checkpoint_resume.rs:15-103`). The copied checkpoint includes the `published_page_hash` reported by each page from Task A.
  3. Task B starts, and `_replay_durable_checkpoint` only replays the last written `committed_pages` (`session.py:325-344`). In the subsequent `update()`, inherited pages with `published == page_hash` do not belong to either "changed blocks" or `stale_published_pages` (`session.py:176-187`), so they are not reported to Task B.
  4. Therefore, Task B does not have units for these pages in its database. `load_live_translation_page` retrieves pages using `latest_pipeline_unit_for_page(B, "translate", page)`, and returns `LIVE_TRANSLATION_PAGE_NOT_COMMITTED` if it cannot find a unit (`retainpdf-jobs/src/progress/live_translation.rs:100-105`, SQL is in `database/retainpdf-db/src/db/pipeline/queries.rs:271-288`).
- Location: `translation_checkpoint_resume.rs:15-103`; `backend/translation/retainpdf_translation/workflow/checkpoint/session.py:176-187, 325-344`; `live_translation.rs:100-105`
- Why the existing protection is insufficient: Resuming within the same task works (the query orders by attempt, and old attempts have units), and the test only covers copying the file, not what happens after the file is copied into the database unit. No code adds units to Task B during the import.
- Suggested fix: After importing, have Python treat all pages as un-reported in the first `update()` (clear the copied `published_page_hash` during import), or have Rust add units for Task B based on the checkpoint. This has no impact on the frontend (it only allows previously unavailable pages to be visible).

### 3. The reconciliation process kills process groups based on old PIDs in the database, without checking the process identity.

- Severity: Medium (Extremely rare, but if triggered, it will kill other user programs)
- Confidence: Confirmed (Code path; the probability of triggering depends on whether the PID has been reused by a process group leader)
- Scenario:
  1. A task is running, and the database records the PID of the worker.
  2. The machine restarts / crashes / the service is killed, and the runtime restarts. `reconcile_stale_running_jobs` reads `list_job_process_records_with_status(Running)`.
  3. It uses `kill(pid, 0)` to determine whether "it is still alive" for each record's PID (`packages/retainpdf-proc/src/lib.rs:54-64`), and if true, it considers it an orphaned worker and sends a SIGTERM to that process group, followed by SIGKILL (`packages/retainpdf-proc/src/lib.rs:157-181`, called in `startup_recovery.rs:30-45`).
  4. After restarting, the PID space is reused, and this PID may now be a process group leader for any application (`launchd` launched GUI programs on macOS). It will be killed.
  5. A similar pattern exists in `POST /internal/v1/processes/:pid/terminate` in jobsd (`backend/jobs/src/main.rs:111-135`): it can kill the process group of any PID with a token; `pid=0` becomes `kill(0, …)`, which kills the process group of jobsd itself.
- Location: `startup_recovery.rs:30-45`; `packages/retainpdf-proc/src/lib.rs:54-64, 157-181`; `backend/jobs/src/main.rs:111-135`
- Why the existing protection is insufficient: `kill(pid, 0)` can only prove that "there is a PID with this value", but it cannot prove that it is our worker. The database does not record the start time or command line of the process.
- Suggested fix: Record the worker's start time or pgid and verify it before killing it (read `starttime` from `/proc/<pid>/stat` on Linux, use `proc_pidinfo` on macOS), and consider it "dead" if it doesn't match. The jobsd interface should at least reject `pid<=1` and only accept PIDs that it has registered. This has no impact on the frontend.

### 4. Provider / Unknown worker types do not validate any artifacts when they exit with 0.

- Severity: Low
- Confidence: Confirmed
- Scenario:
  1. When using `provider-ocr` (a command-based provider, the official Paddle CLI), it is classified as `Provider` (`process_contract.rs:113-123`).
  2. `validate_successful_worker_outputs` directly returns `Ok(())` (`process_contract.rs:121`).
  3. In this path, the OCR task simply executes `execute_process_job` without the subsequent normalize stage (`ocr_flow/mod.rs:103-105`).
  4. When a worker exits with 0 but does not publish `normalized_document_json`, the pure OCR task is marked as Succeeded. The translation task only reports "OCR succeeded but artifacts are missing" in `ocr_ready_inputs_for_translation` (`stage_contract.rs:51-79`).
- Location: `process_contract.rs:121`; `ocr_flow/mod.rs:103-105`
- Why the existing protection is insufficient: The Python side `_finish_ocr_only_provider_job` reads the normalized document when writing the summary and will throw an exception if it is missing, so Python acts as a safeguard. There is no second layer of protection in Rust.
- Suggested fix: Add the same required artifact checks (at least `normalized_document_json`, `normalization_report_json`) to `Provider` as to `Normalize`. This has no impact on the frontend.

### 5. In the book task rendering stage, the `finished_at` and `result` fields in the database row still hold the values from the translation stage.

- Severity: Low
- Confidence: Confirmed
- Scenario:
  1. In the translation stage, `attach_process_result` unconditionally sets `finished_at=now` and `result=ProcessResult{success:true,…}` (`process_runner/result_support.rs:16-33`).
  2. The translation is treated as an intermediate stage, its status remains Succeeded, and then it enters `run_render_stage_after_translation`, which only changes the status back to Running and clears the progress (`translation_flow_stage.rs:191-203`), but does not clear `finished_at` / `result`. Subsequently, these changes are written to the database.
  3. During the rendering stage, which can take minutes or longer, the database shows `status=running` but `finished_at` is not null; `sync_runtime_info` uses `finished_at` as the endpoint, so it is stuck at the moment when the translation ended (`retainpdf-core/src/models/job/lifecycle.rs:55-58, 118-121`). `timestamps.duration_seconds` takes `result.duration_seconds`, which only contains the duration of the last stage (`retainpdf-jobs/src/views/job_builders.rs:73-76` has the same logic).
- Location: `translation_flow_stage.rs:170-218`; `result_support.rs:16-18`
- Why the existing protection is insufficient: `ProcessStageKind::Intermediate` only manages the `finished` history but does not manage these two fields.
- Suggested fix: When entering the next stage, set `finished_at=None` and preserve the cumulative duration. Note that if the frontend determines completion based on `finished_at != null`, this is a behavioral change and should be documented (only add, not modify: you can keep the old field and add a new `stage_finished_at`).

### 6. Automatic resumption after restart does not consider "unknown request result", but manual retry requires user confirmation.

- Severity: Low
- Confidence: Confirmed (Code path)
- Scenario:
  1. A translation worker is killed or the runtime restarts while it has an upstream LLM request that is not completed (only the dispatch is in the journal, not the terminal).
  2. Manually rerunning / retrying the stage will read the journal and determine `requires_confirmation`. It will return 409 if `accept_duplicate_risk` is not present (`actions/rerun.rs:82-88`, `actions/stage_retry.rs:101-117`).
  3. Reconciliation only checks for `has_running_pipeline_attempt` and changes the task back to Queued (`startup_recovery.rs:62-125`). The workflow is then restarted (`lifecycle.rs:95-118`), and the translation worker is restarted. Python only logs the `prior_ambiguous` to the log (`artifacts/request_journal.py:125-139`) and sends it anyway.
  4. As a result, after restarting, these requests may be sent again, potentially leading to duplicate charges, and the user does not have the opportunity to reject them. The quantity is small (at most `workers` in-flight requests), but the policy is inconsistent with the manual path.
- Location: `startup_recovery.rs:62-125`; `lifecycle.rs:88-125`; `actions/rerun.rs:82-88`
- Why the existing protection is insufficient: Only the API action performs ambiguity checks; the runner's automatic recovery path does not.
- Suggested fix: Either check the journal before automatic recovery and change the task to failed if there is ambiguity, and prompt "requires confirmation of duplicate risk"; or clearly document in the documentation that this is a trade-off in automatic recovery. This has no impact on the frontend.

### 7. The "empty result" of domain recognition timeout is cached as a permanent result in the task directory.

- Severity: Low
- Confidence: Confirmed
- Scenario:
  1. Domain recognition at the beginning of translation times out, entering `except DomainContextTimeoutError`, and `_empty_domain_context(preview_text)` is written to `translated/domain-context.json` (`llm/domain_context.py:238-250`).
  2. Subsequently, any resumption will hit the cache if `preview_text` is the same (`domain_context.py:205-208`); there is no judgment to distinguish "empty result is not a hit"; the shared cache requires `summary` or `guidance` to be non-empty, but it is not polluted.
  3. This file is also copied to the new task during checkpoint import (`translation_checkpoint_resume.rs:91-97`), and it is not deleted even when the page, manifest, and checkpoint are discarded due to a fingerprint mismatch (`checkpoint/resume.py:44-64`). Therefore, a single occasional timeout can cause the entire resumption chain to lack domain prompts, quietly degrading the translation quality, while the interface still shows "task completed".
- Location: `backend/translation/retainpdf_translation/llm/domain_context.py:195-250, 308-312`
- Why the existing protection is insufficient: The cache hit is to ensure stability (the `resolved_policy_sha256` includes `domain_guidance`, so re-inferring will invalidate the old checkpoint), so this is a trade-off, but the timed-out empty result is treated as a normal result.
- Suggested fix: Add a marker (such as `"timed_out": true`) to the timed-out empty result, so that it only applies to the cache that does not have this marker; or do not write the empty result to the cache. This has no impact on the frontend.

### 8. The local rendering entry first deletes files and then writes to the database, and there is no concurrency protection.

- Severity: Low
- Confidence: Uncertain (It is inferred from the code that two concurrent requests both pass the status check step of `resume_plan`, but there is no lock or CAS to prevent this; it has not been verified whether this actually happens in reality)
- Scenario:
  1. The user quickly clicks "continue/re-render" twice on a Failed task (or two clients call it simultaneously). Both requests read the Failed state and pass the queued/running check of `resume_plan` (`actions/rerun.rs:24-26`).
  2. Request A deletes `rendered/`, `prepare_in_place_render_job`, `relaunch_in_place` writes to the database, the driver is claimed, and the rendering starts, writing to `rendered/`.
  3. Request B executes `remove_dir_all(rendered_dir)` after the A's driver is up ( `rerun.rs:48-54`), and then uses the old Failed snapshot in its hand to `relaunch_in_place`. The latter unconditionally `persist_job_with_resources` (`lifecycle/creation/submit.rs:162-173` calls `persist_and_launch`, which contains `save_job`), which changes the row back to Queued and sets `pid=None`. `launch` does nothing because the driver has already been claimed.
  4. Result: A's rendering directory is deleted, A's worker may fail to write the PDF or fail because the directory does not exist; the row is overwritten to Queued / no PID, the cancel button cannot kill the worker, until A's next stdout line writes the status back through CAS (CAS allows queued → running, so it will self-heal).
- Location: `retainpdf-jobs/src/actions/rerun.rs:24-61`; `lifecycle/creation/submit.rs:162-198`
- Why the existing protection is insufficient: There is no lock or CAS between the status check and the write, and `relaunch_in_place` is not CAS.
- Suggested fix: Change `relaunch_in_place` to "only write to the database if the state is still the final state" (CAS), and move the file deletion to after the CAS succeeds. This has no impact on the frontend (this part may overlap with the audit in the jobs lifecycle, so it is recommended to review it together).

### 9. When importing a checkpoint, an error will cause the entire "continue" task to fail, and it will not revert to a resumable run without a checkpoint.

- Severity: Low
- Confidence: Confirmed (Code path)
- Scenario:
  1. The translation worker is killed or the runtime restarts while it has an uncompleted upstream LLM request (only the dispatch is in the journal, not the terminal).
  2. Manually retrying / retrying the stage will read the journal and determine if `requires_confirmation` is present. It will return 409 if `accept_duplicate_risk` is not present (`actions/rerun.rs:82-88`, `actions/stage_retry.rs:101-117`).
  3. Reconciliation only checks for `has_running_pipeline_attempt` and changes the task back to Queued (`startup_recovery.rs:62-125`). The workflow is then restarted (`lifecycle.rs:95-118`), and the translation worker is restarted. Python only logs the `prior_ambiguous` to the log (`artifacts/request_journal.py:125-139`) and sends it anyway.
  4. As a result, after restarting, these requests may be sent again, potentially leading to duplicate charges, and the user does not have the opportunity to reject them. The quantity is small (at most `workers` in-flight requests), but the policy is inconsistent with the manual path.
- Location: `startup_recovery.rs:62-125`; `lifecycle.rs:88-125`; `actions/rerun.rs:82-88`
- Why the existing protection is insufficient: Only the API action performs ambiguity checks; the runner's automatic recovery path does not.
- Suggested fix: Either check the journal before automatic recovery and change the task to failed if there is ambiguity, and prompt "requires confirmation of duplicate risk"; or clearly document in the documentation that this is a trade-off in automatic recovery. This has no impact on the frontend.

- **Level:** Low
- **Confidence:** Doubtful (Requires confirmation that the source task's checkpoint or snapshot is actually corrupted; normal crashes are usually handled by `snapshot_path`, and I haven't found a scenario where corruption can be triggered without disk damage.)
- **Scenario:**
  1. `import_translation_checkpoint_candidate` calls `resolve_checkpoint_page_source` for each page of the source checkpoint. If the snapshot is missing or the hash is incorrect, it returns an `Err` ( `translation_checkpoint_resume.rs:70-90`, `stage_contract.rs:191-258`).
  2. This `Err` is propagated up to `run_job` via the `?` operator in `prepare_job_from_ocr_artifacts`, causing the new job to immediately fail (`translation_flow_artifacts.rs:31-36`).
  3. The source task remains unchanged. Each time the user clicks "Resume," they encounter the same result, forcing them to abandon the checkpoint and re-translate (either by retrying OCR or creating a new task). The `stage_plan` only checks for the existence of the file; it doesn't proactively detect if the checkpoint is corrupted.
- **Location:** `translation_checkpoint_resume.rs:49-101`; `translation_flow_artifacts.rs:31-36`
- **Why existing protection is insufficient:**  Import failure is a hard error. There is no fallback mechanism to "discard the checkpoint but continue using OCR output."
- **Proposed fix:**  Upon import failure, only log the error and proceed as if there is no checkpoint (clearing any files copied to the target directory). This would have no impact on the frontend.

### 10. Security-Related: Unzipping MinerU Packages Lacks Protection Against ".." Traversal

- **Level:** Low
- **Confidence:** Confirmed (based on code); Requires the service provider to provide a malicious zip file to exploit.
- **Scenario:** `unpack_zip` directly concatenates the path using `dest_dir.join(entry.name())` without using `enclosed_name()` (`retainpdf-data/src/ocr_provider/mineru/client.rs:309-327`). This allows writing files outside of the `provider_raw_dir` if the zip file contains entries like `../../x`. The download only validates the HTTP status code, not the content.
- **Location:** `backend/packages/retainpdf-data/src/ocr_provider/mineru/client.rs:309-327`
- **Why existing protection is insufficient:**  Relies on trusting the MinerU CDN.
- **Proposed fix:**  Use `entry.enclosed_name()` instead. If it's empty, skip the entry or report an error. This would have no impact on the frontend.

## Verified and Reliable

- **Successful Determination:**
  - Prioritization is disabled.  A non-zero exit code combined with "Exception ignored in" in stderr indicates success *only if* all required outputs (render: `output_pdf` + `summary`, translate: `translations_dir` + `summary`) are present (`completion.rs:133-172`).
  - After exiting with code 0, the `validate_successful_worker_outputs` function is executed (`completion_pipeline.rs:44-53, 239-249`). For translation tasks, `ensure_translations_dir_ready` checks that the manifest exists, the checkpoint is committed, the `final_manifest` matches, the page-by-page SHA256 hashes match, and the manifest is complete (`stage_contract.rs:290-420`).
  - For translation tasks, the manifest is published before the checkpoint. If a crash occurs in between, it leaves a state of "manifest complete + checkpoint validating."  The Rust runtime rejects this state, preventing it from being treated as renderable.
  - The potential for expired files to masquerade as successful ones is largely mitigated: Paths originate only from the current stdout event.  Re-rendering moves the `output_pdf` to `previous_output_pdf` and clears the `summary` (`rerun.rs:155-165`). The `rerun.rs` script also deletes the `rendered/` and `*-ocr` directories.  While the `stage_retry` path doesn't delete directories, the artifacts are cleared, preventing the old PDF from being considered successful.
- **Timeouts and Process Termination:**
  - Independent timeouts are implemented for both total duration and idle time (`execution.rs:62-87`). After a timeout, `terminate_child_process_tree` is used to kill and reclaim the entire process tree.  Tasks have a 30-second cleanup limit to prevent child processes from blocking the runner by holding onto pipes (`execution.rs:17-28, 172-218`).  Before failing due to timeout, the system reads the database, and a canceled task will not overwrite existing data (`timeout_support.rs:82-128`).
  - The idle timeout is disabled by default, so a worker that is stuck will wait for the total timeout to expire (default `timeout_seconds=1800`).  This is a configuration issue, not a bug.
  - The rendering preparation helper process uses `kill_on_drop`. Failures and timeouts only generate logs and do not affect the state (`render_prepare.rs`).
- **Atomicity of Python Writes:**
  - Checkpoints (`checkpoint/store.py:83-104`), page files (`core/payload/translations.py`), manifests, revision chains (with rollback, `workflow/revision.py`), normalized output `document.v1.json` and reports (`save_json_atomic`), prewarm/prepare caches, fit/QA/refine reports all use a tmp file + `fsync` + `os.replace` pattern.  Rust-side imports and copies, as well as refinement operations, also use a tmp file and rename.
  - The non-atomic `save_json` function (`base/retainpdf_base/io.py:10-33`) is used for `pipeline_summary.json`, `translation_diagnostics.json`, `translation_review.json`, `translation_debug_index.json`, and the `normalized_json` file in the provider path (`mineru_provider/job_flow.py:51`, `local_command_driver.py:259`). These files are published via stdout *after* they are written, so if a process is terminated, only a partial file will be left, and it will not be considered a valid output.  The final PDF is directly saved to the成品 path using `doc.save` (`render/document/pdf_ops.py:14, 29`), and it is also only published after being saved.
  - For book tasks, the `artifacts/pipeline_summary.json` file is shared between translation and rendering, with rendering overwriting the translation's version.  The reading side prioritizes the manifest and falls back to the summary (`summary_loaders/shared.rs:92-107`), so this does not affect the display.
- **Checkpoint Resumption Does Not Mix Configurations:**
  - Fingerprints cover normalized document SHA256, start and end pages, mode, math mode, batch size, model, base URL, rules and custom rules, post-parsing policy hashes, context/glossary/memory mode, the complete glossary, prompt file hashes, and protocol/policy versions, as well as the hash of the Rust execution environment (`checkpoint/identity.py`, `core/engine_identity.py`).
  - Mismatches within the same attempt result in an immediate error. Mismatches across attempts (imported checkpoints) cause the copied pages, manifest, and checkpoint to be discarded, and the process restarts from the beginning (`checkpoint/resume.py`, `session.py:134-140`).
  - The fingerprints of workers and API keys do not affect the translated text. The reviewer's model is only used for final refinement before rendering and does not alter the translated pages.
  - Imports only accept Failed/Canceled source tasks. If a target already has a checkpoint, it is not overwritten. The checkpoint is the last thing to be published, so an interruption during the copy process will prevent it from being considered resumable (`translation_checkpoint_resume.rs`, with tests).
- **Crash Recovery and Mutual Exclusion:** The `committed_pages` list in the checkpoint acts as an outbox, replaying the last written stdout event during the next startup (`session.py:325-344`). If the page file is older than the checkpoint, the snapshot is used for recovery (`store.py:106-138`). The `.translation-checkpoint.lock` file uses `flock` to prevent two workers from writing to the same directory simultaneously.
- **Specification and stdout Protocol Drift:**  Python strictly validates the `schema_version` in the stage specification; the default value for `batch_size` is aligned and tested on both sides (`stage_specs.py:40-60`). The `contracts/pipeline-stdout.v1.schema.json` file and the `stdout_parser/contract_lock.rs` file are mutually locked.  Event lines that fail to parse are silently discarded (using `.ok()?`), so the system is not sensitive to "field type drift." However, this is a form of error masking, as "drift without anyone knowing" is a risk. This is currently mitigated by contract tests.
- **Rendering Output Crash Recovery:** After the `output_pdf` event is received, Rust calculates the SHA256 hash of the PDF, submits the `output-pdf` unit, and ends the rendering stage (`startup_recovery.rs:262-318`). If a crash occurs after this, the system will directly consider the task successful based on the submitted output (`startup_recovery.rs:262-318`). The cost is that "post-rendering translation QA" will be skipped, and the QA report might be outdated, but this has a minimal impact.
- **Cancellation/Termination Coverage:**  CAS (compare-and-swap) operations are used before and after the child process is started, during stage transitions, and for each stdout line logged, and each has its own tests (`startup.rs:42-74`, `io_support.rs:101-110`, `translation_flow_stage.rs:161-167, 207-216`).
- **Output Sanitization:** The `attach_process_result` function sanitizes stdout/stderr before storing them; API keys are only passed to workers via environment variables.
> English translation of [docs/ops/planning/api-reorg/20261019-运行代次与无主任务巡检.md](../../../../../../docs/ops/planning/api-reorg/20261019-运行代次与无主任务巡检.md). The Chinese original is authoritative.

# Run Generation and Driverless Task Inspection

This branch, `fix/runner-run-generation`, addresses issues related to task state consistency (audit 1-#3, #7, #8) and event/progress tracking (audit 4-#1).

It focuses solely on backend changes; there are no modifications to the frontend. API status codes, fields, and error messages remain unchanged.

## Issues

1.  The runner's CAS (compare-and-swap) only checks the `status` field, making it unable to distinguish between different run attempts. When a task is canceled, it's immediately re-executed from the same position. This causes:
    *   The new run overwrites the old one's CAS update (expecting `queued/running`), effectively "burying" the old run's `Canceled` status.
    *   The old driver's registration remains, but the new execution fails to be "claimed," leaving the task stuck in the `queued` state.
2.  Cancellation markers are only registered in memory based on the task ID. Tasks without a driver have their cancellation markers "consumed" without anyone processing them. The next time a driver attempts to start from the same position, it's immediately canceled.
3.  When the API cancels a task and wins the CAS for the final state, the runner's `!updated` branch and the `persist_failed_job` logic don't finalize the pipeline attempt. The attempt remains in the `running` state, and the translation registration remains in a pending state.
4.  Executions can be lost due to various reasons:
    *   Claim failure.
    *   Failure to forward the execution to `jobsd` (only a log message is generated).
    *   Driver errors that cause write operations to fail and be silently dropped by `let _`.
    There's no self-healing mechanism during runtime; errors are only detected upon the next startup.

## Decisions

*   **Run Generation**: Introduce `jobs.run_generation` as a new column (idempotent, no migration number impact). Both task creation and re-execution will use `Db::save_job_as_new_run` (writes the entire row to the database and increments the run generation number within the same transaction). Other write operations will not modify this column. `cas_save_job` requires that the snapshot generation number matches the current generation number in the database; if they don't match, the operation will fail. `JobRecord.run_generation` is only populated by `get_job`; list queries read the generation number from a fixed column, without adding it to the `JOB_SELECT_SQL`. This ensures that the snapshot generation number displayed in the list is 0 and is not used in CAS operations.
*   **Driver Locks Run Generation**: When a job is launched, `spawn_job` reads the run generation number from the row. The entire future (including the `tokio::spawn` task for reading stdout) runs within `with_driver_run`, and all write operations for this task use the locked run generation number. Deep-level code that calls `get_job` will read the new run generation number, preventing the old driver's writes from succeeding. OCR subtasks have a different task ID and are not affected.
*   **Prevent Lost Executions**: A `JobDriverRegistry` tracks the mapping between `task ID` and `run generation`. When a new execution is launched and an older driver (still finishing its work) is registered, the new execution is not lost. Once the old driver releases its registration, the new execution takes over (polling every 50ms, with a maximum timeout of 120 seconds; if the timeout is reached, the inspection process takes over). Duplicate executions with the same run generation are deduplicated. Drivers that are replaced are checked at the `run_job` entry point and after queuing. If a driver detects that it has been replaced, it exits immediately without canceling the task or finalizing the attempt.
*   **Cancel Markers Cleared on Run Start**: A new function, `launch_job`, is introduced. For new or re-executed executions (in-process closures and the `jobsd` launch interface), the cancellation marker for the task is cleared before starting the driver. The `spawn_job` function used for recovery and inspection does not clear the marker (as it might be a genuine cancellation).
*   **Finalize Attempts Even with Foreign Terminal States**: When the API cancels a task and wins the CAS for the final state, the `cancel_job` function finalizes the attempt (even if the driver is not present). On the runner side, if the `!updated` branch, `persist_failed_job`, or `persist_canceled_job` logic fails, or if the driver exits due to an error and sees that the final state has already been written by someone else, the `close_attempt_after_foreign_terminal` function is called (which finalizes the attempt based on the final state in the row, is idempotent, and does not affect replaced runs).
*   **No More Silent Drops**: If a driver fails and the write operation fails, the system attempts the write operation up to 3 times and logs the error. If the launch forwarding from the shell to `jobsd` fails, it is retried 3 times (with intervals of 300ms, 1s, and 3s). If it still fails, the task is marked as failed with the message "The task could not be handed off to the task runtime" (`fail_unlaunched_job`, only for tasks that are still in the `queued` state and do not have a driver).
*   **Runtime Inspection**: The `driverless_sweep` process runs every 30 seconds (`DRIVERLESS_SWEEP_INTERVAL_SECS`) in processes that maintain the driver registry (rust_api for in-process mode, `jobsd` for remote mode). It checks if the `updated_at` timestamp is more than 120 seconds (`DRIVERLESS_GRACE_SECS`) in the past and if there is no driver registered for the task (considering the `{parent}-ocr` subtasks based on the parent task). If these conditions are met, the task is treated as if it were undergoing a recovery process (isolating orphan workers, attempting to resume if possible, otherwise failing; `reconcile_running_jobs_matching`). This process only recognizes `running` tasks and sets them back to `queued`. The two recovery functions have filtering parameters to specify which tasks to process, avoiding duplication. The shell does not perform inspection in remote mode to avoid redundant checks with `jobsd`.

## Unimplemented / Known Limitations

*   **Concurrent Re-executions (Audit 1-#3 Scenario C)**: If two re-execution requests read the final state and then attempt to write their updates, the second request will increment the run generation number and overwrite the first. The first driver will then become an old driver, and its write will fail. However, the issue of deleting `rendered/` before writing in `rerun.rs` is not addressed by this branch.
*   **Re-execution after being moved to `queued`**: After the inspection process moves a task from `running` to `queued`, a new execution will not occur until the next round (since the `updated_at` timestamp has just been modified, and another grace period is required).
*   **Inspection only checks `updated_at` and registry**: The inspection process only checks the `updated_at` timestamp and the registry; it does not verify whether the worker process belongs to us (audit #9 will address this separately).

## Frontend

No frontend changes. The `run_generation` column is not exposed in any API responses. Task attempt finalization and execution failures are converted to the `failed` state (with a reason provided in the `error` field), using existing fields.
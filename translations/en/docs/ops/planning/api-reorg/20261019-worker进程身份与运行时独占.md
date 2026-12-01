> English translation of [docs/ops/planning/api-reorg/20261019-worker进程身份与运行时独占.md](../../../../../../docs/ops/planning/api-reorg/20261019-worker进程身份与运行时独占.md). The Chinese original is authoritative.

# Worker Process Identity and Runtime Exclusivity

Branch: `fix/worker-process-identity`. Addresses consistency audit tasks #6 and #9, and pipeline conventions #3 (including the `jobsd` terminate interface, step 5).
Only changes the backend; no changes to the frontend.

## Problem

1. **Second runtime kills the first worker:** In the in-process mode, the `rust_api` reconciles running jobs (`reconcile_stale_running_jobs`) before binding the port in the `build_state` function.  A second instance is started on the same `data/` directory (e.g., a different worktree's backend or an instance with a different port). It identifies the first instance's tasks as "orphaned," kills the worker process, changes the status to "queued/failed," and then fails to bind. If the port is changed, the bind operation does not fail. `jobsd` relies on "bind before reconciliation," which only prevents the same port from being used.
2. **Killing by old PID without identity check:**  Reconciliation, runtime checks, and cancellations all use the PID stored in the database (`kill(-pid)`). It only uses `kill(pid, 0)` to check if the process "is alive."  If the process crashes for a long time, or the machine is restarted, this PID might be reused by another process (e.g., GUI processes started by `launchd` on macOS are process group leaders), and the entire process group can be killed. The window for cancellation shows "worker has exited, but the PID has not been cleared from the database."
3. **`jobsd`'s terminate interface kills any PID:** The `POST /internal/v1/processes/:pid/terminate` endpoint, when provided with a key, can kill any PID. `pid=0` becomes `kill(0, …)` (the `jobsd` process group), and `pid=1` becomes `kill(-1, …)` (signals to all processes of the current user).

## Decision

### Runtime Exclusivity: Use file locks based on the task database, without changing the startup order.

- **Use file locks instead of "bind before reconciliation":**  The port only represents "the same configuration," but it cannot prevent a second instance with a different port or worktree from pointing to the same `data/` directory. The task database is what's actually being contended for. The lock file is located next to the task database: `jobs.db.runtime-owner.lock` (by default, `DATA_ROOT/db/jobs.db.runtime-owner.lock`).  It uses `std::fs::File::try_lock` (which is `flock(LOCK_EX|LOCK_NB)` on Unix and `LockFileEx` on Windows). If the lock cannot be acquired, it immediately returns an error and exits. It does not reconcile. The lock is released when the file is closed, regardless of how the process exits (including `SIGKILL` or OOM). The lock file itself is harmless.
- **Who acquires the lock:**  In the in-process mode, the `rust_api` acquires the lock in `serve_with_shutdown` before `build_state` (`acquire_owned_runtime_lock` in `app/jobs.rs`), and holds it until the service exits. `jobsd` acquires the lock after binding but before reconciliation (binding still comes before, so a second instance with the same port will still fail to bind). Both sides use the same lock, so the in-process `rust_api` and `jobsd` can block each other when pointing to the same database. The shell in remote mode does not acquire the lock: it is supervised by `jobsd` that manages it.
- **Testing impact:** The lock is only acquired at the real service entry points. Unit tests directly call `build_state`, and multiple `AppState` instances (either shared or with separate temporary directories) within the same test process do not encounter the lock. `flock` is mutually exclusive for two openings of the same file in the same process, so another "holder" in the same process will also be rejected, which simulates "another runtime" for testing purposes.

### Worker Process Identity: Record at spawn time, verify before killing.

- **What to record:** `retainpdf_proc::process_identity(pid)` → `<pid>@<fingerprint>`. On Linux, it reads the 22nd field (`starttime`, the number of ticks since boot) from `/proc/<pid>/stat` and includes `/proc/sys/kernel/random/boot_id` (as `linux:<boot_id>:<ticks>`). On macOS, it uses `proc_pidinfo(PROC_PIDTBSDINFO)` to get the boot time (`darwin:<seconds>.<microseconds>`). Other platforms cannot read this information, so it records NULL. The same process reads the same value each time, but the PID will be different if reused.
- **Where to store:** `jobs.worker_identity TEXT`, as an idempotent column (`ensure_jobs_column`, similar to `run_generation` and does not affect migration number). Only `Db::record_worker_identity` writes to it; the task row upsert (`save_job`, etc.) does not modify it. `spawn_started_process` records the new PID in the task row **before** the CAS write of the new identity, so if there's a crash in between, the database will still have the old PID (usually NULL), which will not be misidentified as the new identity. If the PID is cleared, the identity column is not cleared, because the identity string includes the PID, so if the PID doesn't match the next PID, it's considered invalid.
- **How to verify** (`retainpdf-runner`'s `worker_identity.rs`, used for startup reconciliation, runtime checks, cancellations, and `jobsd`'s terminate):
    - If `pid <= 1` or the process does not exist: It's gone (`Gone`), and only the PID is cleared.
    - If there's identity information and the PID matches: If the fingerprints match, it's ours (`Ours`); otherwise (including if the current process's fingerprint cannot be read), the PID has been reused (`NotOurs`): Do not kill it, but clear the PID.
    - If there's no identity information (see below): Make a rough judgment based on the start time.
- During startup reconciliation, a new explanation is recorded for `NotOurs` instances ("the PID recorded in the database now belongs to another process (PID has been reused), and it has not been terminated"), with the failure category still being `worker_process_missing` (same as for a worker that no longer exists), and tasks with a retry attempt still get queued.
- For cancellation (including force deletion, following the same path), `cancel_job` now calls `runtime_gateway`'s `terminate_job_worker`, which verifies the identity first. Only if it's `Ours` does it call `terminate_runtime_process`; otherwise, it just logs a line and returns success, and the cancellation proceeds as usual. In remote mode, `jobsd` will re-verify before responding to a terminate request.

### Old rows without identity information: Make a rough judgment based on start time, and do not kill or spare unconditionally.

For running rows written before the upgrade, or rows written on platforms where the identity cannot be read, there is no `worker_identity` information. There are three options:

| Approach | When PID is reused | When worker is truly gone |
|---|---|---|
| Kill unconditionally | Kills the entire process group (the problem to be fixed) | Kills the worker |
| Kill only the single PID | Still kills that process | Kills only the worker's child processes (OCR, rendering processes) |
| Do not kill unconditionally | Safe | Worker continues to run; a new worker and the same task directory are written when the task is re-queued |

Python workers are not supervised by `RETAIN_SUPERVISOR_PID`, so they will continue to run even if they crash, so "do not kill unconditionally" is worse in the most common scenario (upgrade and restart after a runtime crash). "Kill only the single PID" is not ideal either. The fourth option is chosen: **If the process start time can be read, and the process started later than the last write time of the task row (`updated_at`) by more than 30 seconds, it is considered that the PID has been reused and should not be killed; otherwise, kill the entire process group.** If the start time cannot be read (on platforms that do not support it), the entire process group is killed.

The reasoning is: A true worker must have started before the PID was recorded in the database (the `updated_at` written during that record operation is the moment before the spawn, and is only precise to the second, so there's a 30-second margin). A process that reuses a PID must have started after the worker died and the process was no longer writing to that row (especially after a machine restart). This rule only applies to rows without identity information, and after the upgrade, this type of running row will no longer exist after the first startup reconciliation is complete.

### `jobsd`'s terminate: Kill only registered workers.

- If `pid <= 1`: Respond with 400 and `{"accepted": false, "reason": "invalid_pid"}` without checking the database or sending a signal.
- If the PID is not registered in the database with a running task, or if it is registered but the identity check fails: Respond with 404 and `{"accepted": false, "reason": "not_a_registered_worker"}` without sending a signal. "Registered" means "the PID in the running task and the identity recorded at spawn time." The worker's PID and identity are written by `jobsd`'s own runner, so there is no need to maintain a separate in-memory registry (which would be lost on a restart and would need to be reconciled with the database). If there's a database check failure, treat it as an unaccepted request, even if it delays the cancellation.
- The shell (`runtime_gateway`'s Remote implementation) treats 404 as "no worker to kill" and returns success with a log line. Other non-2xx responses are treated as errors. The `contracts/jobs-control.v1.schema.json` schema (and the image in `backend/contracts/`) and the `AckResult.reason` have been updated accordingly.
- As a defense-in-depth measure, `retainpdf_proc::terminate_job_process_tree(_blocking)` also rejects PIDs less than or equal to 1 and PIDs greater than `i32` (overflow if negative), so all calling parties (including the AI's restricted execution environment) will not send `kill(0)` or `kill(-1)`.

## Testing

- Second instance in-process: `backend/api/tests/api_process_startup_recovery.rs`'s `second_in_process_api_on_the_same_data_exits_without_touching_live_workers` (starts two `rust_api` instances with different ports), and `backend/jobs/tests/terminate_endpoint.rs`'s `jobsd_exits_without_reconciling_when_another_runtime_owns_the_db`.
- Identity verification: The runner's `startup_recovery_does_not_kill_a_process_that_reused_the_recorded_pid`, `startup_recovery_spares_a_legacy_pid_that_started_after_the_row_was_last_written`, `startup_recovery_still_kills_its_own_orphan_worker`, and `startup_records_worker_identity_with_the_pid`. The `rust_api`'s `cancel_and_force_delete_spare_a_process_that_reused_the_recorded_pid`.
- `jobsd` terminate: `terminate_rejects_pid_zero_instead_of_killing_its_own_process_group` and `terminate_only_kills_workers_jobsd_registered`. The test for `pid=1` is only in the pure function unit test (`terminate_rejects_pid_zero_and_one_before_any_lookup`) - the version that kills all processes of the current user when run on the real interface. The integration test for `pid=0` also puts `jobsd` in its own process group. The guardian also only tests the guardian function itself.
- `build_state_terminates_and_fails_running_jobs_with_live_pid`: The task row's `updated_at` is hardcoded to a past time, which is modified to record the identity like a real spawn.

## Not Implemented / Known Limitations

- There's still a very short window of time between identity verification and sending the signal (the worker might exit after the identity is verified but before the signal is sent, and the PID might be reused immediately), which cannot be eliminated on both platforms using something like `pidfd`.
- The AI's restricted page execution environment (`retainpdf-ai`'s `document_operations/executor.rs`) kills processes based on the PID in the dispatch index file, which is a similar pattern. This time, only the `retainpdf-proc`'s PID <= 1 guard is used as a fallback, and identity verification is not added.
- The shell in remote mode does not acquire the runtime lock. If two shells in remote mode point to the same database, the `jobsd` that starts later will fail to acquire the lock and exit (similar to how it failed to bind with the same port before), and the shell's supervisor will handle the restart according to its own restart policy.

## Frontend

None. The `worker_identity` does not appear in any interface responses. Only the shell calls the `jobsd` terminate interface.
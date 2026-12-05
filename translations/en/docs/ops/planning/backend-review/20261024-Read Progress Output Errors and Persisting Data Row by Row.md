> English translation of [docs/ops/planning/backend-review/20261024-读进度输出出错与逐行落库.md](../../../../../../docs/ops/planning/backend-review/20261024-读进度输出出错与逐行落库.md). The Chinese original is authoritative.

# Reading Progress Output Errors and Line-by-Line Data Persistence

2026-10-24. Addressing issues in the M2 and M1 components related to [Server-Side Engineering Review](20261024-Backend%20Engineering%20Review.md). Both components involve reading worker stdout from the runner using `process_runner/io_support.rs` and waiting for the process using `execution.rs`. The branch `fix/runner-stdout-reader` is based on `fix/docker-placeholder-api-key` (this directory was created for that branch).

## M2: Task Reading Errors, Worker Unattended

Previously, any of the `?` operators within the `read_stdout` loop (e.g., when the attempted, stage observation, checkpoint, or worker ID don't match; a "database is locked" error; or a line is not UTF-8) would cause the reading task to exit with an `Err`. The waiting process (`wait_with_limits`) was unaware of this, causing the worker to continue running (potentially completing the translation but incurring charges for the translation and model), until it exited itself or timed out. Only during the cleanup phase (`drain_stdout`) would the error be raised, leading to a failed task – even if the worker exited with code 0 and produced all expected artifacts. This issue is documented in `api-reorg/20261019-正确性与状态一致性审计明细/6-流水线约定.md`, problem 1.

Decision:

- **Stop the worker on error:** When the reading task exits with an `Err`, set `reader_failed`, return a new `ReaderFailed` from `wait_with_limits`, terminate the process tree and reclaim resources (similar to `RowGone`), and then `drain_stdout` will raise the error, resulting in a failed task (the checkpoint remains, allowing the task to be retried).
- **Errors that should not cause the reading task to exit:**
  - Non-UTF-8 bytes: Instead of exiting, read the line byte by byte, replace the characters during decoding (handle stderr similarly), and do not report an error.
  - Line-by-line task data persistence (`cas_persist_job_with_resources`): This is only for mirroring progress and should be considered a non-fatal error. Log the failure, retry on the next line, and only consider it a fatal error after **three consecutive** failures.
  - Stage observations, checkpoints, and rendered artifacts: These three types of persistence operations should still cause the reading task to exit if an error occurs because they are crucial for retries and successful validation. Losing them is unacceptable.

## M1: Rewriting the Entire Task for Each Line of stdout

Previously, `cas_persist_job_with_resources` was called for every line read: the old line was used to calculate the diff, all columns were rewritten (including the request, command, and log tail), all artifacts were `stat`ted, then `job_artifact_entries` were deleted and re-inserted, and a single IMMEDIATE transaction with `fsync` was performed. This caused significant overhead on the database and disk, especially for books with thousands of log lines.

Decision: **Throttle the process without losing events.**

- Each line represents a persistence key: state, stage, stage description, progress, error, failure, result, and artifacts. Derived events (`derive_events`) only consider the first few of these fields. When the key changes, it is written immediately, ensuring that the derived events are the same in number and order as before.
- Lines with unchanged keys (e.g., only a new log line, or `updated_at` and `runtime` changes) are written at most once every 500ms. The polling frequency for the progress page is 750ms, and the log tail is updated within a maximum delay of 0.5 seconds.
- **The last few lines must not be lost** (as suggested by the frontend team: the `log_tail` on the task failure page displays the last few lines to help identify the cause of the failure):
  - If the worker exits with a non-zero code: Use the task's final state from the memory returned by the reading task during cleanup, which includes the complete log.
  - If the reading task encounters an error or times out while draining stdout: Re-read the task from the database during cleanup. Therefore, before the reading task exits (either at the end of the file or due to an error), it should first write any unwritten lines. If there are unwritten lines, wait for the next line for up to the window's end. If that time expires, write the unwritten lines. The worker will not be silent (even if it's stuck or a child process is holding the pipe) and the data will be written to the database within 0.5 seconds. The next line can be interrupted by this timeout: any remaining bytes in the buffer will be retained for the next read.
- Forced deletions and the discovery of final states by others are detected using CAS writes, with a maximum detection time of 500ms. The worker will still be stopped (as existing tests pass).
- Not implemented: The review suggestion to "update only a few columns with a narrow write" and "recalculate artifact registration only when publishing artifacts." After throttling, pure log lines are written in full at most twice per second. Monitor the performance and make further optimizations at the database level if necessary.

## Testing

- `a_failing_stdout_reader_stops_the_worker_right_away`: A worker reports a stage observation with a mismatched job ID and then simulates a 12-second delay. The driver cleans up within 5 seconds, the task fails with the reason `job mismatch`, and the worker is killed. This test fails (as confirmed) if the `ReaderFailed` branch is removed.
- The same test confirms that the `boom: the real reason` message read before the error is present in the `log_tail` of the failed task (fails if the writing before exiting is removed, as confirmed).
- `last_lines_before_a_failing_exit_reach_log_tail`: The worker writes the last line and then immediately exits with code 3. After the task fails, the `log_tail` includes this line.
- `a_quiet_worker_still_gets_its_last_line_persisted`: The worker writes a line and then sleeps for 3 seconds. This line is written to the database within 1.5 seconds (fails if writing at intervals is removed, as confirmed).
- `non_utf8_stdout_does_not_fail_the_job`: A line with invalid UTF-8 characters does not cause the job to fail; the log displays the replaced characters.
- `lossy_lines_strip_line_endings_and_replace_bad_bytes`, `persist_gate_merges_log_only_lines_but_not_visible_changes`: These tests verify line decoding and throttling logic.
- The existing runner tests related to forced deletions, cancellations, and concurrent slots remain unchanged and pass.

No frontend changes are required: The interface and events remain the same, and the maximum delay for the log tail is 0.5 seconds.
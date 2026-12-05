> English translation of [docs/ops/planning/backend-review/20261024-派生产物的生成进程用进程包来杀.md](../../../../../../docs/ops/planning/backend-review/20261024-派生产物的生成进程用进程包来杀.md). The Chinese original is authoritative.

# Killing Processes Responsible for Output Generation with Process Packages

This is a part of the server-side engineering review L8 (see [Server-Side Engineering Review](20261024-Backend%20Engineering%20Review.md)).

## Before

When generating file packages (PDF, Word, page previews, cover), a timeout would trigger `libc::kill(-pid, SIGKILL)` (from `side_by_side.rs`'s `kill_process_tree`) to terminate the process. The `retainpdf-proc` package was not used (this package is intended to centralize process tree management). On non-Unix systems, `child.kill()` was used, which only kills direct child processes. On the Windows desktop version, child processes such as those started by Word for Node.js or Typst (grandchild processes) would remain alive.

(The review also mentioned lines 352-359 in `preview.rs`, which are tests that check and clean up processes, and are not part of the core functionality.)

## Now

- `retainpdf-proc` is now used with `kill_std_child_process_tree`: This provides a way for the caller to immediately terminate a process that holds a synchronized `std::process::Child`, without any delay.
  On Unix systems, a `SIGKILL` signal is sent to the process group (requiring that processes be spawned in their own group, as the generation command already uses `process_group(0)`). On Windows, `taskkill /T /F` is used, similar to the task worker, to kill all child processes, including grandchildren. If neither of these methods works, `child.kill()` is used as a fallback.
- The `kill_process_tree` function in the file package generation has been updated to call the new function. The behavior remains the same on Unix systems.

## Not Implemented

- There is no Job Object on Windows: When the rust_api itself is forcefully terminated, the child processes it started will not be terminated (on Unix systems, this is handled by process groups and the monitoring of process exits). Using the Windows API for this would require a separate implementation.

## Testing

All 42 file package tests pass as before. The tests that involve killing all child processes, including grandchildren (in `side_by_side_tests` and `preview` for rendering hangs), now use the new function. All 14 process package tests also pass. Because this machine does not have Windows, the Windows branch has not been run. The implementation was simply copied from the existing `terminate_job_process_tree_windows` function.
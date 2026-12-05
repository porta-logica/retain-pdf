> English translation of [docs/ops/planning/backend-review/20261028-Windows上用JobObject让子进程跟着走.md](../../../../../../docs/ops/planning/backend-review/20261028-Windows上用JobObject让子进程跟着走.md). The Chinese original is authoritative.

# Ensuring Child Processes Follow Suit on Windows Using Job Objects (2026-10-28)

This section covers the second half of the server-side engineering review (the first half can be found in [Using Process Groups to Manage Child Processes](20261024-Kill%20Derived%20Artifact%20Generation%20Processes%20as%20a%20Process%20Group.md)).

The `configure_child_process` function in `retainpdf-proc` is currently an empty function on Windows. The entire process tree is terminated using `taskkill /T`. While this works for normal exits, it doesn't handle situations where the process is forcefully terminated (e.g., by the Task Manager, desktop shell crash, power outage). In such cases, the child processes (grandchildren) like pipeline workers, rendering components, and AI services, remain active, consuming CPU resources and writing to the task directory. User requested this functionality on 2026-10-28.

## Implementation

- A new function `kill_descendants_on_exit()` is added to `retainpdf-proc`:
  - **Windows:** A job object is created using `CreateJobObjectW`. The `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` flag is set to ensure that all processes associated with the job are terminated when the job is closed. The current process is assigned to the job using `AssignProcessToJobObject`.  All subsequently created child processes (including grandchildren) are automatically added to this job. The handle to the job object is intentionally not closed, as the system will close it when the parent process exits, automatically terminating all processes within the job. This is only created once (using `OnceLock`), and the result of the first call is returned. The parent process can also already be part of another job (job nesting is supported in Windows 8 and later).
  - **Unix:** No action is taken. Child processes are managed within their own process groups, and the supervisor process (e.g., a worker) is responsible for monitoring the child processes using `wait_for_supervisor_exit`.
- The `main` function (after initialization of logging) in `rust_api` and the `run` function in `retain-jobsd` are each called once at the beginning. If the operation fails, a warning is logged, and the program continues to start normally.
- Dependencies: `windows-sys 0.60` (this version is already present in the lock file, and only the `JobObjects`, `Threading`, `Security`, and `Foundation` features are enabled). This dependency is only included during compilation on Windows.

## Why "Killing Everything" is the Right Approach

After reviewing all the places where processes are started in the backend, including pipeline workers, rendering preparation, PDF comparison, Word comparison, page previews, PDF repair, AI services, `jobsd`, model executors, fonts, and hostnames, there are no applications opened directly by the user (opening files using the default application, or opening folders, are handled by the desktop shell Electron and are not part of this job). Therefore, if the parent process exits, all processes it started should also be terminated. `jobsd` is started by `rust_api`, and if `rust_api` exits, `jobsd` should also exit, which aligns with this approach.

## What Was Not Implemented

- The cleanup process during a normal exit remains unchanged: `rust_api` continues to terminate owned workers (`stop_owned_workers_after_shutdown`) before exiting, and they will be restarted during the next startup. The job object is only a safety net for unexpected exits.
- Using a job object to replace `taskkill /T` for terminating the entire process tree of a single task: Terminating a single task should only kill the processes in that specific tree. A job object represents an entire process, which is a coarser granularity than what is needed. Therefore, `taskkill` is still used.
- The desktop shell (Electron) does not create its own job objects: It starts `rust_api`, and `rust_api` is responsible for managing the processes below it.

## Verification

- `retainpdf-proc` tests passed on macOS (14 tests total). Since the new function does nothing on Unix, this verifies its absence.
- `cargo check -p retainpdf-proc --tests --target x86_64-pc-windows-msvc`: 0 errors; 7 warnings were pre-existing (there were 8 warnings in the `main` function check), and are not related to the new code. The `retain-jobsd` and `rust_api` cannot be fully tested on macOS (due to C dependencies like SQLite and ring that require a Windows toolchain). After pushing to `main`, the CI's Desktop Rust Cache Warmup will compile the entire workspace on Windows.
- A new test `windows_job_tests::children_started_afterwards_are_in_the_job_and_calling_twice_is_fine` (compiled and run only on Windows): This test verifies that calling the function twice is safe, and that all child processes are added to the job. The CI does not run tests on Windows, so this test needs to be run manually on a Windows machine. There is no automated test to verify that grandchildren are terminated when the parent process is forcefully killed (this would require killing the test process itself).
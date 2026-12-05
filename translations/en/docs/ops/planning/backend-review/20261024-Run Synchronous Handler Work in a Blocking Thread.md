> English translation of [docs/ops/planning/backend-review/20261024-处理函数的同步活进阻塞线程.md](../../../../../../docs/ops/planning/backend-review/20261024-处理函数的同步活进阻塞线程.md). The Chinese original is authoritative.

# Synchronous Operations in Handler Functions to Avoid Blocking Threads

2026-10-24. Working on the backend engineering review ([./20261024-服务端工程审查.md](20261024-Backend%20Engineering%20Review.md)) for the H2 interface. This branch, `fix/routes-blocking-io`, builds upon `fix/runner-stdout-reader`.

## Problem

Handler functions in `async fn` directly interact with SQLite (which can take up to 5 seconds with `busy_timeout` if a new connection is needed and the library is locked), read report files, and delete task directories, all while occupying Tokio worker threads. With a number of worker threads equal to the number of cores, these requests, along with backups, synchronization, and running tasks, can slow down `/health` checks, downloads, and progress streams. The quality and usage of dictionaries, credentials, glossaries, fonts, task lists, details, and reports have already been improved in the past (e.g., [Incorrect Dictionary Reading and Thread Blocking](../api-reorg/20261019-library-read-errors-and-blocked-threads.md), settings and platform auditing A6/B9/C6). This change completes the remaining work.

## Solution

- A new, generic approach in `routes/common/blocking.rs`: `run_state_blocking(&state, "<name>", move |state| …)`. This takes a copy of `AppState` (all `Arc`), creates dependencies, and calls services within a blocking thread. The return values and errors remain unchanged; only panics within the blocking task itself result in a `500 <name> task failed` error. Existing, dedicated versions for dictionaries and credentials are not modified.
- This change applies to 23 handler functions (none of which contain `.await` within the function body, making the entire segment synchronous):
    - Task operations: perform actions, resume, retry, retry stages, OCR ambiguity resolution, resume plan (6).
    - Translation entries: lists, single entries, modification history (3).
    - Task creation (reading uploads, writing to the database, creating directories); task deletion (checking for sub-tasks and deleting rows, deleting directories, each with one entry into a blocking thread, with asynchronous cancellation during forced deletion) (2).
    - Layout and single-page views for translation (2).
    - Reports: failure diagnosis, translation diagnosis, translation quality control, formatting and scaling, and polishing (5).
    - `/health` and `/ready` (both require pinging the library and counting tasks) (2). The return type of handler functions has been changed to `Result`, with the response unchanged in normal cases.
    - Books: metadata suggestion list, application suggestions, translating the book (3).
- The following were *not* modified:
    - Functions that already contain asynchronous calls: cancellation (which requires notifying `jobsd`), modifying and re-translating a translation (calling the model), task and book file downloads ( `open_named` is asynchronous), backups and synchronization (which already use dedicated blocking threads within the service), and merchant validation (HTTP). Uploads (M5) are handled separately.
    - AI-related components: document operations, public document operations, conversations, agent calculations, running sessions, capability tokens, and model executor requests. User feedback indicates that AI features should be postponed for now.
    - The runner part of H2 (synchronously writing to the database on Tokio threads through line-by-line storage and queue polling): Line-by-line storage is already throttled (see [Line-by-Line Storage and Progress Output Errors](20261024-Read%20Progress%20Output%20Errors%20and%20Persisting%20Data%20Row%20by%20Row.md)). Queue polling will be addressed in M7.
    - Database connection pool and `synchronous=NORMAL`: Database-level changes will be addressed separately.

## Testing

- `routes::common::blocking`: In single-threaded runtime, the 400ms blocking operations do not prevent the 20ms timers from running concurrently. Errors are returned as is, and panics are converted to `Internal("<name> task failed")`.
- This change only modifies the outer layer of handler functions; the service calls and returns remain unchanged. All existing rust_api tests (which execute the entire route) pass. Two types of tests were modified:
    - **Development default model** (`DevDefaultsGuard`) is set per thread and not passed into the blocking thread. This caused two tests for "translating the book" to report `base_url is required`. A test-specific `carry_dev_defaults_override` has been added to the task package. In the `#[cfg(test)]` context, `run_state_blocking` uses `test_support::blocking::carry_test_overrides` to pass the override value (the routing layer cannot directly access services due to architecture checks). This affects only tests and does not impact production code, which reads process environment variables.
    - **Four tests that immediately assert `Queued`** after submission (resume, retry, re-render, and re-polish): Previously, submission was completed synchronously within the handler function, preventing the newly launched driver from running in the single-threaded test runtime. Now, when the handler function enters the blocking thread, the driver continues to run, immediately making the task a "running" state. These four tests only verify the submission content. They have been modified to set the execution quota to 0 using `hold_job_drivers`, stopping the driver in the queue, and the assertion remains unchanged. The submission interface already returns `queued` directly without reading the database.

The interface behavior remains unchanged, so no frontend changes are required.
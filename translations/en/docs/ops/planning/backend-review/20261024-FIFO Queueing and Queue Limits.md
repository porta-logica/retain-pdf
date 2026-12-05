> English translation of [docs/ops/planning/backend-review/20261024-排队先来先跑和排队上限.md](../../../../../../docs/ops/planning/backend-review/20261024-排队先来先跑和排队上限.md). The Chinese original is authoritative.

# Queueing: First-Come, First-Served and Queue Limits

Server-side engineering review M7 (see [Server-side engineering review](20261024-Backend%20Engineering%20Review.md)).

## Previously

In `execution_queue.rs`, `wait_for_execution_slot`: One driver per queued task, polled every 250ms (`RUST_API_QUEUE_POLL_INTERVAL_MS`).
It reads entire rows of tasks (`db.get_job`, including JSON deserialization), and attempts to acquire a slot once.

- The driver that wakes up first gets the available slot, regardless of queue order.  In testing, five queued tasks would have their execution order repeatedly scrambled (tested three times, and it was random each time).
- When submitting hundreds of books, the number of times an entire row is read per second is multiplied by the queue length.
- All submissions are accepted, with no upper limit.

## Currently

- Continuously waits on `Semaphore::acquire_owned` (Tokio's semaphore releases in order of waiting).  `select!` is used to wake up once per polling interval to check for cancellation flags and status changes.
- If a task is cancelled, deleted, or transitioned to a terminal state, the wait is dropped (it exits the wait queue, freeing up a slot).  The availability of a slot is checked again at the moment the slot is acquired, and the slot is immediately released if it has just been cancelled.
- Only the status column (`Db::job_status`) is read, without decoding the entire row.  A "job not found" error is still reported if the task row is missing.
- A new configuration `RUST_API_MAX_QUEUED_JOBS` (`JobRunnerConfig.max_queued_jobs`, default 1000, `0` means no limit) is introduced.  An incorrect value will prevent the service from starting (M12).
- When the number of queued jobs reaches the configured limit, `submit_job` and `relaunch_in_place` return a 429 error after checking the disk but before persisting to the database.
- `error.details.reason = "queue_full"` (a new `AppError::too_many_requests_because`, consistent with existing 429 errors except for the additional `reason` field).
- Jobs that are already running are not counted towards the queue limit. The count is based on the number of rows in the database, and is the same for both in-process and jobsd modes.
- The default value of 1000 is a compromise: the recommended `max_running_jobs * 50` (default 200) is too close to "submitting 200 books at once"; 1000 is a reasonable default that is rarely reached, and only prevents runaway scripts.
- If two requests simultaneously reach a point where the queue is one slot away from being full, they will both enter the queue.  A few extra requests are acceptable.

## Not Done

- The driver for each queued task still reads the database once per polling interval (only reading the status column): cancellation is detected with an in-process flag, while deletion and state changes (by another process, synchronized) are only detected by reading the database.
- To completely eliminate polling, these checks would need to be implemented as notifications, which is a separate issue.
- The cancellation and deletion checks mentioned in the review are not implemented using `select!` to interrupt the polling: the cancellation flag still takes effect within the polling interval (as before).

## Testing

- `retainpdf-runner` `lifecycle_tests::queued_jobs_start_in_the_order_they_were_queued`: This test occupies a single slot, queues five tasks with a 70ms offset, and verifies that the execution order matches the queue order after releasing the slot (passes consistently when run five times).  The old `try_acquire` polling mechanism consistently failed three out of three times.  Existing test cases for cancellation, re-submission, and re-running after cancellation continue to pass.
- rust_api `api_tests::queue_limit`:  With a limit of 2, queuing 2 tasks and running 2 tasks, attempting to create a new task results in a 429 `queue_full` error, and no new row is created. With a limit of 3, the same database still allows the creation of new tasks (running tasks are not counted). The check within `submit_job` fails (passes consistently in testing).
- `retainpdf-api-base`: The 429 error with a reason is consistent with standard 429 errors in all fields, except for the addition of the `reason` field.
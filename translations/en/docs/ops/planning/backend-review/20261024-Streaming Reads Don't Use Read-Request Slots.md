> English translation of [docs/ops/planning/backend-review/20261024-边翻边看的流不占读请求的槽.md](../../../../../../docs/ops/planning/backend-review/20261024-边翻边看的流不占读请求的槽.md). The Chinese original is authoritative.

# Optimization of Read Request Slots for Live Streaming Progress Updates

2026-10-24. Addressing the most critical issue identified during the [Backend Engineering Review](20261024-Backend%20Engineering%20Review.md). Branch: `fix/live-stream-own-slots`, built on top of `fix/shutdown-drain-timeout`.

## Problem

The live streaming progress update endpoint (`GET /jobs/:id/progress/stream`) checks for new updates every 750ms for each client, using the `run_job_query`.  The `query_execution` executor has only 2 slots, which are shared by all regular read requests, including job listings, details, and events.  Having multiple live streaming tabs open causes these regular read requests to queue up behind the polling requests.

## Decision

- **Migrate the polling for progress updates (initial query and subsequent checks) to the `run_state_blocking` thread pool (blocking thread pool), which will no longer consume those 2 slots.** The trade-off is that multiple tabs for the same job and cursor will no longer be merged into a single query.  However, this results in small queries every 750ms on a single machine, which is not a significant issue.
- **Do not implement a global request timeout (`TimeoutLayer`):**  Validating a single entry can take up to 20 seconds (model and provider validation, reading the full normalized documentation for book metadata).  A blanket timeout would disrupt legitimate requests.  Hanging situations are rare in single-machine deployments.  If necessary, timeouts can be added on a per-interface basis.
- **Do not proactively close the stream when a job reaches its final state:**  The browser's EventSource automatically reconnects when disconnected.  Closing the connection on the server causes it to reconnect repeatedly, creating a loop.  Instead, we should agree on an end-of-stream event with the frontend.  A fallback mechanism is in place to limit the number of connections during shutdowns [shutdown connection limits](20261024-Connection%20Drain%20Timeout%20and%20Stopping%20Workers%20on%20Exit.md).
- **Not implemented:**  Instead of polling, the runner would send a completion event internally, eliminating the need for polling (the runner in remote mode is already in the `jobs` service and requires polling as a fallback).

## Testing

- `api_tests::live_translation::live_events_do_not_wait_for_the_shared_read_slots`: This test fills the 2 slots with queries that never return.  Then, it starts a live stream.  It should receive a response and the submitted page within 3 seconds.  This test fails (turns red) when reverted to using `run_job_query`.
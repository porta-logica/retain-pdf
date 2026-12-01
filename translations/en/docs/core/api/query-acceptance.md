> English translation of [docs/core/api/query-acceptance.md](../../../../../docs/core/api/query-acceptance.md). The Chinese original is authoritative.

# API Query Modification: Isolated Acceptance

This page documents the local acceptance method as of 2026-09-14. It is not equivalent to a production release, real-world OCR/translation, vendor acceptance, or Reader/PDF visual acceptance. The frontend and backend need to be coordinated according to the [events v2](event-feed-v2.md) contract for the upgrade; this iteration does not modify the user database, does not commit to Git, and does not deploy.

## Reproducible Tools

- `backend/api/examples/query_acceptance.rs`: A real `build_state` / `build_app` HTTP service, built in release mode; creates a new, isolated database and does not start any workers or service supervisors.
- `backend/api/scripts/query_acceptance.py`: Performs real HTTP queries, assertion of correctness, timing, and a local web proxy that only allows GET requests. Does not fabricate API results. (The bookshelf `/library/books` was removed on 2026-10-22; the script's list load tests were changed to only measure `/jobs`, and the search test was changed to `/jobs?q=`; the numbers for the bookshelf below represent the results at the time).
- `backend/api/scripts/test_query_acceptance.py`: Performs statistical calculations, directory and fixture range checks.

In the repository's root directory, in terminal A, execute:

```sh
cargo build --locked --release -p retainpdf-api --example query_acceptance
ACCEPTANCE_ROOT=$(mktemp -d /tmp/retain-api-acceptance.XXXXXX)
mkdir "$ACCEPTANCE_ROOT/runtime"
printf '%s\n' "$ACCEPTANCE_ROOT"
target/release/examples/query_acceptance "$ACCEPTANCE_ROOT/runtime" 42831
```

Wait for `READY`, in terminal B, set `ACCEPTANCE_ROOT` to the path that was just printed, and then run:

```sh
python3 backend/api/scripts/query_acceptance.py bench "$ACCEPTANCE_ROOT/runtime"
```

The database contains 12,006 synthetic tasks, five of which have events. Measure 1,000 / 10,000 / 100,000 historical entries, initially half from SQLite and half from Python JSONL. For each group, establish a projection with the first 500 requests, then measure 40 empty polls and 10 single-item appends. Each item in the list is measured 15 times (100 and 500-item pages are timed separately); also measure 16 client-concurrently issued 32 different event queries to avoid single-flight combining the same requests into one, which would mask queuing. Use nearest-rank for p95; the timing includes local HTTP connections and JSON parsing, and the returned byte count does not include HTTP headers.

**For each cold start benchmark, you must use a completely new directory:** The first query will persist the projection, and append tests will also increase the number of source events. Do not repeatedly measure in the same directory and call it a cold start. The example rejects initialization on non-empty directories; if another process's health check reports success, it indicates a port conflict, not a successful start.

## Browser Acceptance

Using the current frontend build and the real API, run this with data from the isolated fixture above. If you do not want to modify the web build output in your workspace, copy the official build script to a temporary tree:

```sh
ACCEPTANCE_REPO=$(pwd)
mkdir -p "$ACCEPTANCE_ROOT/web/scripts" "$ACCEPTANCE_ROOT/web/dist/css"
cp frontend/web/scripts/build-js-bundle.mjs "$ACCEPTANCE_ROOT/web/scripts/"
ln -s "$ACCEPTANCE_REPO/frontend/web/src" "$ACCEPTANCE_ROOT/web/src"
ln -s "$ACCEPTANCE_REPO/frontend/web/node_modules" "$ACCEPTANCE_ROOT/web/node_modules"
ln -s "$ACCEPTANCE_REPO/node_modules" "$ACCEPTANCE_ROOT/node_modules"
# First, make sure the workspace packages' dist matches the current source code; the daily command is:
npm --workspace frontend/web run prepare:workspace
node "$ACCEPTANCE_ROOT/web/scripts/build-js-bundle.mjs"
node_modules/.bin/tailwindcss -i frontend/web/src/styles/entries/home.css -o "$ACCEPTANCE_ROOT/web/dist/css/home.css" --minify
node_modules/.bin/tailwindcss -i frontend/web/src/styles/entries/detail.css -o "$ACCEPTANCE_ROOT/web/dist/css/detail.css" --minify
python3 backend/api/scripts/query_acceptance.py web "$ACCEPTANCE_ROOT"
```

Access `http://127.0.0.1:42832/`. The web proxy only injects the local API address and the公开 test key `local-acceptance-only`; it does not read any private configurations from an existing `runtime-config.local.js`. The proxy only prints event request patterns, status codes, and counts, not cursors or credentials. This build process only covers the CSS for the home page and detail page and is not a Reader style acceptance.

The actual acceptance path is:

1. `detail.html?job_id=acceptance-ui`: Open the page without loading any events; click "Load on demand" and observe the head 500 → cursor 500 → cursor 200, and the event popup showing all 1,200 entries.
2. Home → Task Center → `acceptance-ui` → Open Details: Load the tail 500 initially, then poll for an empty cursor. The Task Center itself currently has a frontend safety limit of 2,000 entries.
3. Run the following command and observe that only 1 event is added, and the translation progress changes from 92% to 96%:

```sh
python3 backend/api/scripts/query_acceptance.py append "$ACCEPTANCE_ROOT/runtime"
```

4. Modify the SQLite events that have already been consumed and observe that the cursor 410 → tail 500 → an empty cursor automatically recovers, and the existing progress does not revert:

```sh
python3 backend/api/scripts/query_acceptance.py invalidate "$ACCEPTANCE_ROOT/runtime"
```

5. After the real `Db.save_job` successfully saves the final state and appends an end event (do not fabricate a PDF or `terminal_reason=done`), observe that the complete history is filled in and the main polling stops:

```sh
target/release/examples/query_acceptance "$ACCEPTANCE_ROOT/runtime" --terminal
```

The final state acceptance revealed and fixed contract gaps: the modern backend returns `status=succeeded` and `stage_snapshot=null`; the normal runtime reason is `succeeded`, but the old frontend only accepted `done/completed` or the final PDF, causing successful tasks without a PDF to continue polling. The modern explicitly determines the final state, and the old format's ambiguous success signal needs to be judged separately; you cannot inject fake products into the fixture just to pass the test.

The test results for the final pagination are **head 500 → cursor 500 → cursor 202**, which completes the original 1,200 entries, adds 1 progress, and adds 1 end event. After closing the对照 pages with the old build, the event request count for the new page remains unchanged; the new regression also verifies that the main polling stops and the old timer cannot be revived, and the head only requests once. The new page was checked and no console errors/warnings were found.

## Local Results (2026-09-14)

Apple M1 Max, 64 GiB, macOS arm64; release build. The following are single benchmarks after the new database, browser acceptance, and test processes have completed. During cold queries, a health check is performed approximately every 50 ms, and the overhead of this check is included in the measurement conditions. This is not a continuous stress test, and there is no pre-modification baseline for the same conditions.

| Number of Historical Events | First tail build projection (ms, 1x) | Empty poll p50 / p95 (ms) | Single-item append p50 / p95 (ms) | Empty poll response body (B) |
|---|---|---|---|---|
| 1,000 | 63.27 | 5.86 / 6.36 | 7.42 / 8.07 | 280 |
| 10,000 | 559.14 | 5.81 / 7.79 | 6.30 / 7.20 | 284 |
| 100,000 | 7,325.91 | 5.43 / 6.16 | 6.23 / 6.86 | 288 |

During the 100,000 cold queries, all 101 `/health` requests returned 200, p50 17.61 ms, p95 29.87 ms, and a maximum of 55.91 ms. This indicates that the cold build projection did not cause the health interface to wait for 7 seconds, but it does not mean that other database-related queries are not affected by competition.

| Query | Sample size | p50 / p95 (ms) | Average response body size (Bytes) |
|---|---|---|---|
| jobs, 100 entries | 15 | 350.36 / 677.07 | 87,431 |
| library/books, 100 entries | 15 | 345.00 / 365.03 | 51,734 |
| Full library search exceeding the old 10,000 truncation position target | 15 | 62.26 / 76.18 | 566 |
| 16 clients concurrently issuing 32 different event queries | 32 | 88.15 / 105.58 | 15,904 |

All 15 samples of the list search hit the unique `acceptance-library-00000`, and all concurrent queries returned 200. The first sample in the list contains tasks with projections that have not yet been loaded, and this overhead has not been removed from the results.

Regression results:

- Rust workspace: 814 passed, 4 ignored, 0 failed (`npm run test:api`).
- Frontend: 1,369 passed, 2 skipped, 0 failed; 6 new final state contracts were added.
The new tests had 5 failures before the fix, and all passed after the fix.
- API Python architecture/test filtering/acceptance tools: 39 passed.
- Rust architecture, fmt, and diff checks passed; domain/frontend TypeScript, domain package type and import checks passed.

The original JSON from this machine is: `/tmp/retain-query-benchmark-final.json`; regression logs are:
`/tmp/retain-query-acceptance-workspace-tests.log`,
`/tmp/retain-job-terminal-all-tests.log`,
`/tmp/retain-query-acceptance-python-tests.log`. These are temporary evidence and are not repository dependencies.
Browser event request evidence is in `/tmp/retain-acceptance-http.log` and
`/tmp/retain-acceptance-http-current.log`; a BrokenPipe from the client disconnecting only indicates that the client has disconnected, not that the API query has failed.

## Not Covered and Subsequent Hotspots

- The pre-modification baseline data is not available for the architecture/event transformation in the first round; the following comparison only measures the subsequent list batching round.
- The first access to a large history still requires building a persistent projection; a small response for a warm cursor does not mean that the first open is also fast.
- List's repeated database reads have been batched in the subsequent optimization mentioned above. When a large number of tasks are initially building event projections simultaneously, or when there are new events in each poll, these workloads need to be measured separately.
- Production DB backup and restore drills, real vendor calls, real PDF/Reader acceptance, continuous stress testing, and production releases have not been performed; do not consider this page as evidence that these items have been completed.

## Subsequent Optimization: List Batch Projection (2026-09-14)

This iteration batches list queries from a task-by-task, repeated state query to a request-level batch read, covering task lists, document task history, and library lists. It reads up to two queries for each task and the direct OCR sub-task, and retrieves event versions, pipeline authority, retention cutoffs, and feed checkpoints in the same short read transaction. After the transaction, check the identity, length, modification time of the JSONL file; if there are any changes or errors, revert to the existing synchronization process. There is no cross-request TTL caching here, and real-time events are not ignored for speed. Tasks that have no events will no longer create empty feeds just because they are in the list.

Added 3 database tests, 6 projection/list tests: over 1,100 IDs still take up to 2 queries; DB append/modify/delete, file append/half line/truncate/replace/delete, sub-task creation/append/unbind, authority/status changes, retention cleanup, retries that do not revive history, and task/document/library list main progress and background stage consistency.

The comparison method is to keep the modified release binary, use a completely new fixture directory for each, and execute the same `bench` command on the same M1 Max machine in sequence. The page has 5 running tasks, and the rest are failed tasks with no events; therefore, this group's benefits mainly reflect the batch reading of common historical lists, and does not represent the same delay for 500 active tasks that are continuously generating increments. The returned number of entries and response body size for all list samples are the same as before the optimization; the semantic verification is done by the regression test.

| Query | Pre-optimization p50 (ms) | Post-optimization p50 (ms) | Post-optimization p95 (ms) |
|---|---|---|---|
| jobs 100 entries | 323.95 | 4.75 | 110.66 |
| library/books 100 entries | 323.49 | 4.42 | 4.76 |
| jobs 500 entries | 1,627.94 | 18.64 | 19.41 |
| library/books 500 entries | 1,627.59 | 16.80 | 17.88 |
| Full library search exceeding the old 10,000 truncation position | 59.89 | 56.16 | 58.88 |

Each item was measured 15 times. The p95 for jobs 100 entries includes the first access to a task with a projection that has not yet been built; this cold request overhead has not been removed from the results. The subsequent 500-item page adds tasks that do not require an empty projection. The full library search still needs to scan and match candidates, so there is no proportional improvement.

The event increment path has not been rewritten in this iteration: the p50 for 100,000 empty polls is 4.83 ms; the initial build projection still takes 7,027.31 ms (compared to 6,623.21 ms), **this iteration does not claim that the cold build projection has been optimized**.
All 32 different event queries returned 200. The performance results are local synthetic data baselines, and are not production SLAs.

Only the list can be re-tested (no need to refresh, cannot be used as a cold event baseline):

```sh
python3 backend/api/scripts/query_acceptance.py lists "$ACCEPTANCE_ROOT/runtime"
```

The local comparison evidence is preserved in `/tmp/retain-query-comparison.y1QnQX/`, including `before.json`, `after.json`, the pre-modification binary, and the database/projection/complete workspace test logs.
After the complete regression, run `lists` separately again: jobs 100/500 entries have p50 of 5.63/19.26 ms respectively, library 500 entries is 17.80 ms, and is recorded in `after-warm-repeat.json`.

## 2026-09-14 Decoupling Initial View and Historical Events

This optimization decouples the initial view of the list from the history of events.

- Added optional `include_live_stage=false` to `/api/v1/jobs` and `/api/v1/library/books`.
  Only use the persisted task summary and do not import event history; the stage and progress are the saved snapshot and do not include backend stages derived from events. If you omit or pass `true`, it will maintain the original complete real-time projection. The detail, document task history, and event cursor protocol remain unchanged.
- For the first batch of 50 tasks in the Task Center, explicitly provide "Load more tasks", up to 2000 entries; the count only represents the current loaded range. Only queued/running tasks that have been loaded asynchronously fetch details, with a maximum of 2 concurrent requests; overdue old page responses do not override new pages, and failure of a single task does not lose the status of other tasks.
- On the home page, `/documents` first displays the card and marks "Loading status..."; after the task projection and OCR-only backfill are complete, the status is updated. Existing cards will be preserved during refresh, and failures to backfill the status will not hide the books.

### Interface Timing (Not Browser LCP)

This is a local release sample `/tmp/retain-api-acceptance.UzlSTh/runtime`, with 12,006 tasks, 100,000 of which have historical events. First request the lightweight list, then request the complete list; the lightweight path does not create an event projection (there is a separate Rust regression assertion to ensure that the JSONL read byte count remains unchanged).

| Request | First time (ms) | Repeatedly (ms) |
|---|---|---|
| jobs 50, `include_live_stage=false` | 32.92 | 4.45 |
| jobs 50, complete projection | 13577.54 | 6.79 |

This is a local comparison sample, and is not a statistical performance guarantee. The cost of the initial complete projection still exists.

Real bookshelf local debug API, each item is run 5 times consecutively, and the original library cache is not cleared:

| Request | Number of entries | p50 (ms) |
|---|---|---|
| documents initial view | 24 | 3.58 |
| New tasks initial view, lightweight projection | 50 | 29.55 |
| Original tasks request, complete projection | 179 | 293.57 |

The above task initial view comparison includes both page size reduction and projection simplification, so it cannot be attributed to a single optimization point.
The actual browser verification shows that the home page first displays the card and the "Loading status...", and then restores the real status; in the Task Center, the first entry shows 50 entries, and loading continues to reach 100, 150, and 179, and then the "Load more" button is removed; there are no errors in the console. The original library still has 40 documents and 179 tasks, and the SQLite quick_check is ok.
Because Chrome DevTools performance tracking was not configured, no FCP/LCP is reported, and it is not claimed that the entire browser initial view only takes 30 milliseconds.

Verification: Frontend 1380 passed / 1 skipped; Rust workspace in
`uv run --project backend --locked --all-extras cargo test --locked --workspace`
passed 824 / 4 ignored; TypeScript, Rust fmt, and API architecture checks passed.
Running the Rust tests in a shell without an activated backend Python environment will cause 4 PDF execution tests to fail; all tests pass in the above environment.
The existing nested selectors are still reported as warnings during CSS build, and they have not been modified in this iteration.

The final regression results for this iteration: `npm run test:api` **823 passed, 4 ignored, 0 failed**. 39 Python tests, Rust architecture, fmt, and diff checks passed. The frontend was not modified in this iteration, and the previous browser/PDF/vendor acceptance was not re-run; it was not submitted or deployed, and the isolated test service was shut down after completion.
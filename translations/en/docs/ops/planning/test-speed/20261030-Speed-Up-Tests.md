> English translation of [docs/ops/planning/test-speed/20261030-测试提速.md](../../../../../../docs/ops/planning/test-speed/20261030-测试提速.md). The Chinese original is authoritative.

# Speeding Up Tests (2026-10-30)

User: "Why are the tests so slow? Can we optimize them?" "I suggest focusing on the code sections, as there are likely many unnecessary tests."
Conclusions from the 5-way review (Rust API, Rust packages, Python translation, Python rendering, Python - other, read-only, actual runtime):
The slowness isn't due to the number of tests, but rather a few root causes that are slowing everything down. Approximately 40 unnecessary tests can be removed, but this won't save much time.

## Root Causes and Solutions (ranked by impact)

| # | Root Cause | Actual Runtime | Solution |
|---|---|---|---|
| 1 | The built-in SQLite library's default memory statistics feature uses a global lock for every allocation. Each library operation creates a new connection, re-parses the table structure, and all tests run sequentially. | `rust_api`: 557 tests, the same slow performance in parallel and serial. Disabling this reduces the time from 109 seconds to 27 seconds. `retainpdf-db`: 25 seconds to 5 seconds. `retainpdf-data`: 57 seconds to 33 seconds. | Before opening the connection for the first time, use `sqlite3_config(SQLITE_CONFIG_MEMSTATUS, 0)` (this setting works in all build configurations).  The ideal solution is to reuse connections for `Db` (this is also done in production, incurring the same overhead), requiring a separate approach. |
| 2 | The architecture checker parses the same file approximately 10 times. Some tests re-run the entire checker. | This test accounts for 60% of the rendering test time (excluding Typst). | Cache the parsing results by path. |
| 3 | The translation agent tests, the OCR viewer examples, and each use case rebuilds the system. The example generator submits the page every time a line of text is drawn. | Approximately 90 CPU seconds for 51 use cases. | Share examples across modules. Submit the page only once per page. |
| 4 |  Realistic retry waits: WebDAV synchronization backoff, translation probe backoff. Test factors for ending workers become zombie processes, each waits for 3 seconds.  Manually created 10,000 events. | Approximately 30-40 seconds. | Make the wait time a parameter and set it to 0 in the tests.  Recycle child processes. Reduce the number of events to what's necessary. |
| 5 | Typst compiles each sample individually. The translation integration tests run each use case 3 times, creating a subprocess for each parameter combination. | Typst: 22 seconds. Translation integration: approximately 65 seconds. | Compile a multi-page document. Combine parameters and share subprocesses. |

Other identified issues:
*   `tests/performance/pipeline/tools/analysis/audit_prompts.py` only recognizes old filenames: `page-*-deepseek.json`.
*   `test_word_html_fit.py` reads the latest jobs from the local `data/jobs` directory (which is currently red on the local machine).
*   Temporary directories for Rust tests are never cleaned up (resulting in 89,000 files in the system's temporary directory).

## User Defined (10-30)

*   Implement the solutions in the order listed (1 → 2 → 3 → 4 → 5), fix the three identified issues, and remove unnecessary tests. Create a separate branch for each step and merge them after verifying.
*   Before merging, only run the unit tests for the translation in the reverse order.  Integration tests run each use case in a new process, so the order doesn't matter, and running them in reverse order is a waste of time (modified in `CLAUDE.md`).

## Progress

| Step | Branch | Result |
|---|---|---|
| 1 SQLite Memory Statistics | `perf/sqlite-memstatus` | `configure_sqlite_process` is set once before opening the connection.  The same command and machine, but with different load: `retainpdf-db`: 158 tests, 30.7 seconds → 3.2 seconds. `rust_api`: 557 tests, 153.8 seconds → 31.1 seconds.  Created a standalone test program `tests/sqlite_memstatus.rs` that hangs (based on historical maximum usage, it turns red when statistics are enabled, and this has been verified). |
| 2 Architecture Check Cache | `perf/architecture-check-cache` | Cache parsing results by (path, modification time, size).  Reduces the number of parsing operations from 9708 to 2181.  Removed 5 tests that re-run the entire check in pytest. |
| 3 Sample Builders | `perf/sample-builders` | `agent_lab + ocr_viewer`: 236 seconds → 44 seconds.  The example generator's approach of submitting the page every time a line of text is drawn was not changed (as this affects text rendering). |
| 4 Remove Real Waits | `perf/no-real-waits` | Set the WebDAV retry interval to 0.  Convergence tests use 2 seeds by default.  Worker termination has a 1-second grace period.  Translation probe backoff is disabled (uses polling instead of sleeping).  The event cursor was not modified (to prevent reverting to the old limit). |
| 5 Translation Tests | `perf/translation-tests` | Only run the unit tests for the translation in reverse order (modified in `CLAUDE.md`).  Concurrency for integration tests is set to 1.  Typst samples are compiled together.  The production contract test creates a subprocess for each combination (running in the same process would hit the translation cache). |
| Fix Test Hygiene | `fix/test-hygiene` | `audit_prompts` now recognizes new filenames.  Removed the test that reads from the local `data/jobs` directory.  Rust API test directories are placed per process and dead processes are cleaned up. |
| Remove Duplicate Tests | `test/remove-duplicates` | Approximately 40 duplicates were identified.  After careful review, the following tests are truly duplicates: translation worker protocol tests, one rendering mode, one line spacing constant, and 6 old address tests for `rust_api` (plus the 5 from step 2). |
| Fix Flaky Tests | `fix/flaky-revise-tests` | After merging into `main`, 4 tests for `retainpdf-jobs` failed: newly written scripts require a security scan on macOS before the first execution, which takes over 2-3 seconds in parallel.  Run them once before the main test run.  The `rust_api` shutdown test has another occasional failure (1 out of 5), which needs to be investigated. |

## Runtime After Merging into `main` (10-30, same machine, development environment running)

| Check | Before | After |
|---|---|---|
| Pipeline Tests (excluding Typst) | 157 s | 77 s |
| Pipeline Typst Tests | 22 s | 10 s |
| Translation Tests (forward) | 56 s | 30 s |
| Translation Tests (reverse) | 57 s | 10 s (only run unit tests) |
| `rust_api` (557 tests) | 83–154 s (depending on machine load) | 31–51 s |
| `retainpdf-db` (158 tests) | 25–31 s | 3 s |
> English translation of [docs/adr/0005-shell-and-backends.md](../../../../../docs/adr/0005-shell-and-backends.md). The Chinese original is authoritative.

# ADR-002: Shell + Backend Process Group

> Status: Accepted (2026-07-24). **Partially rejects** ADR-001's statement about "not increasing the number of resident processes."
> Pain Points: A single line of API code change requires a restart of the entire backend, killing any ongoing translation tasks
> ( `state_recovery` terminates orphaned workers and marks `worker_orphaned_after_restart`).

> Current Implementation Notes (2026-09-02): The backend source code has been moved to `services/`, with the main program name remaining
> `rust_api`. The official development entry point is `python3 ops/development/dev_stack.py`. The fixed test numbers and performance figures in this document are a historical snapshot from when ADR was created and are not the current acceptance criteria. The early wording "SQLite single writer" only describes the topology at that time; in remote mode, the API and `jobsd` now access the same database via `retainpdf-data` and WAL.

> Current Status (2026-10-17): The backend source code directory is `backend/` (the `services/` in the previous note was an intermediate, old name); the paths like `backend/api/src/services/jobs/…` in the main body refer to the location at that time. The task domain is now an independent package: `backend/packages/retainpdf-jobs` ( `runtime_gateway.rs`, cancellation, and real-time progress are all under its `src/`), and the process supervisor is located in `backend/api/src/runtime/` (`ai_supervisor.rs`, `jobsd_supervisor.rs`); `db.rs` is in `database/retainpdf-db/src/db.rs`; the container assembly is in `ops/deployment/docker/backend/Dockerfile.app`.

## Why Reject Part of ADR-001

ADR-001's judgment was based on the **deployment scenario** (a single-machine, single-user setup doesn't need service-based scaling), which remains valid.
However, it didn't anticipate two things:

1. **`rust_api` has evolved into a 22.3k-line monolithic application with four functions:** HTTP gateway + SQLite single writer +
   task scheduler + AI agent. The change frequency of these four components differs by an order of magnitude - routes are changed daily, while the task scheduler is only modified once every few weeks - but they are all bound to the same process lifecycle.
2. **The pain point is at the development granularity, not the deployment granularity.** Changing a route restarts the process, causing the child worker processes to be terminated, resulting in 10 minutes of translation work being wasted. This is because the process boundaries are incorrectly defined, not a question of "whether to use microservices."

Conclusion: **Split processes based on change frequency, not business domains.** Even after splitting, the topology remains a local, single-user setup, without introducing service discovery, message queues, or database splitting - all other constraints from ADR-001 are preserved.

## Target Topology

```
desktop (Electron)
  └─ rust_api :41000          ← HTTP gateway + library/document CRUD + AI agent + supervisor
       ├─ retain-jobsd :41002 ← Task scheduler + worker supervisor (internal HTTP, listens only on 127.0.0.1)
       │    └─ pipeline workers (child processes, process group isolation)
       └─ retainpdf-ai :41100 ← Python AI agent
```

By separating the shell, only the shell is restarted, leaving the `jobsd` and its workers unaffected, allowing translation to continue.
Only changes to the `job_runner` require a restart of `jobsd` - and at that point, you are already working on that code.

## Feasibility Proof (Measured on 2026-07-24, not inferred)

| Aspect | Conclusion | Basis |
|---|---|---|
| Interface Size | **3 operations, 58 lines** | All exposed interfaces in `backend/api/src/services/jobs/runtime_gateway.rs`: `JobRuntimeLauncher::launch`, `RuntimeControl::{request_cancel, clear_cancel}`, `terminate_runtime_process` |
| Injection Point | **Existing** | The launcher is already an `Arc<dyn Fn(String)>` strategy object, which can be replaced with an implementation without modification. |
| Call Point | **2 locations** | `backend/api/src/app/jobs.rs` (assembly), `backend/api/src/services/jobs/control.rs` (cancellation/termination) |
| Real-time Progress | **Already fully uses the DB** | `backend/api/src/services/jobs/live_stage/combined_events.rs` reads `db.list_job_events`. The shell requires no in-memory state to serve SSE/queries. |
| Shared Memory State | **Can be moved entirely** | `canceled_jobs` and `job_slots` are only consumed by the `job_runner`; `downloads_lock` is owned by the shell. |
| Data Layer | **No modifications required** | SQLite already uses `journal_mode=WAL` + `busy_timeout` (`backend/packages/retainpdf-data/src/db.rs`), and multi-process access to the same library is a supported configuration for SQLite. |

## Internal Contract: jobs-control.v1

`backend/contracts/jobs-control.v1.schema.json`, four operations corresponding to the existing interfaces:

| Operation | Endpoint | Meaning |
|---|---|---|
| launch | `POST /internal/v1/jobs/{job_id}/launch` | Launch and forget (same semantics as the current closure) |
| cancel | `POST /internal/v1/jobs/{job_id}/cancel` | Write cancellation registration |
| clear cancel | `DELETE /internal/v1/jobs/{job_id}/cancel` | Clear any lingering race conditions |
| terminate | `POST /internal/v1/processes/{pid}/terminate` | Kill the entire process tree |

Only listens on `127.0.0.1`, authentication reuses `RETAIN_API_KEYS` from a single source.

## Migration Strategy: Dual Implementation, Default Zero Change

The two types of `runtime_gateway` are changed to a dual implementation:

- **InProcess** (default): Current behavior, directly calls `spawn_job` in a closure, running in a single process.
- **Remote**: HTTP calls `jobsd`, enabled by `RUST_API_JOBS_MODE=remote`.

The benefit is that this change **provides a gradual migration**: When the switch is off, the test and runtime behavior remains identical byte-for-byte. Only when the switch is turned on does the new path become active. Development and desktop can choose independently, and rollback only requires changing one environment variable.

## Phased Rollout

- **Phase 1 - Implemented (2026-07-24)**: Contract + `backend/jobs` binary + dual implementation interfaces. Default is InProcess, with zero behavior changes.
  - Interface modification: The `JobRuntime` enum (InProcess / Remote) consolidates the four operations;
    `JobRuntimeLauncher` remains an `Arc<dyn Fn>`, but only the closure in `backend/api/src/app/jobs.rs` changes based on the mode - the upper layers (routes / services/jobs) remain **unchanged**.
  - `jobsd` owns its own `canceled_jobs` / `job_slots`; the shell no longer needs these in-memory states in remote mode.
  - Contract locking on both ends: `backend/jobs/src/contract_lock.rs` on the `jobsd` side (endpoints and HTTP methods are bidirectionally equal, bound only to the loopback), and `backend/api/src/api_tests/jobs_control_contract.rs` on the shell side (paths are bidirectionally equal to the contract, each operation can be traced back to the function it replaces, the default mode must be in-process).
  - Acceptance: `cargo test --workspace` 331/331 (323→331: +2 configuration, +3 `jobsd` locks, +3 shell locks); architecture check passed; `jobsd` four endpoints + authentication passed on a real machine; the shell and `jobsd` start side-by-side with `RUST_API_JOBS_MODE=remote`, and both have healthy status.
  - **Not yet verified**: A real task (upload PDF → OCR → translation) runs end-to-end in remote mode, requiring real PDF and provider credentials, to be manually run after the Phase 3 dev script is ready.
  - Pitfall: `auth.local.json` takes precedence over the `RUST_API_KEYS` environment variable - the smoke test used the environment variable key, which was silently ignored (this also proves that the shell and `jobsd` keys are inherently the same).
  - Pitfall: The architecture gate is a text scan, and the presence of the word `AppState` in doc comments will cause it to be flagged as out of bounds; change the comment wording instead of loosening the gate.
- **Phase 2 - Implemented (2026-07-24), but the goal was refuted and restructured by actual measurement**
  - **Original goal obsolete**: Actual measurements show that changing the shell takes 1.67-1.87 seconds, and changing the `job_runner` takes 1.64-1.66 seconds, which are almost the same - the benefit of "changing the shell does not rebuild the task stack" has already been realized by ADR-001's crate splitting (when the shell code is touched, `retainpdf-runner` does not participate in recompilation; the remaining 1.7 seconds is the shell itself compiling and linking 22k lines of code). Adding a new `cargo feature` would only increase build complexity and provide almost no benefit, so it is not done.
  - **The real problem is ownership, not compilation**: `configure_child_process` / `worker_process_exists` / `terminate_job_process_tree(_blocking)` are pure OS process operations with zero task semantics, but they reside in the `job_runner` - causing the `ai_supervisor` (which supervises the Python AI service and has nothing to do with tasks) to depend on the entire task execution stack to kill a process tree.
  - **Actual solution**: Extract `backend/packages/retainpdf-proc` (containing only `anyhow + libc + tokio`), and re-export in the `job_runner` to keep the `job_runner::` path unchanged; the shell directly accesses it via `crate::process::`. The shell's references to `job_runner::` are therefore reduced from **5 files to 2**. And these two locations are exactly where the InProcess implementation is: `backend/api/src/app/jobs.rs` (spawn_job + ProcessRuntimeDeps) and `backend/api/src/services/jobs/runtime_gateway.rs` (cancellation registration).
  - **Boundary hardened**: A new `check_job_runner_boundary` is added to `backend/api/scripts/check_architecture.py`. Any reference to `job_runner::` in the shell, except for the above two files, will result in an error. It has been verified that this **actually works** (exits 1 during probing and exits 0 after reverting) - a gate that only allows green code is useless.
  - Acceptance: `cargo test --workspace` 331/331, the 2 tests for the process tools have been moved to `retainpdf-proc` (not lost); the architecture check passed.
- **Phase 3 - Implemented (2026-08-18)**
  - **Dev script**: The current official entry point is `ops/development/dev_stack.py`, which one-click starts `rust_api:41000 + retain-jobsd:41002 + retainpdf-ai:41100`. It explicitly enables `remote + supervised`; `backend/api/scripts/dev-remote.sh` is only a compatible forwarding entry point. The original Rust configuration does not go through this startup process and defaults to `InProcess`.
  - **Desktop-end supervisor wiring**: `backend/api/src/services/jobsd_supervisor.rs` reuses the pattern in `backend/api/src/services/ai_supervisor.rs`. The desktop assembly is located in `frontend/desktop/src/main/backend-env.js`, `frontend/desktop/main.js`, and `frontend/desktop/scripts/prepare-app.mjs`; the container assembly is in `ops/deployment/docker/Dockerfile.app`.
  - **Health and Observability**: Public probes are `/health` and `/ready`; the health view reports the status of both `jobsd` and the `ai_service`. 41002 and 41100 are internal loopback ports, not public APIs.
  - Acceptance: Should run the workspace tests and architecture gates, and the historical fixed test numbers are not the success criteria.
  - Remaining: A real PDF end-to-end (upload → OCR → translation → rendering) still needs to be manually run in `remote + supervised` with real credentials; if the requirement to have worker processes survive a `jobsd` restart in the future, the B-scheme output takeover can be extended.

## Relationship to Existing Debt

- **The B scheme has been replaced by the durable resume part**: In remote mode, changing the shell does not directly kill its workers, but failures of `jobsd` or workers still require recovery using the attempt, unit, event, and pipeline checkpoint in SQLite.
- The `RUST_API_AI_SUPERVISE=1` switch on the desktop side can be done together with the `jobsd` supervision in this ADR (Phase 3).

## Current Recovery Boundary

- In remote mode, the HTTP shell restart does not directly kill its workers, but failures of the `jobsd` / worker still require recovery using the attempt, unit, event, and pipeline checkpoint in SQLite.
- Only durable committed units can be reused; worker in-memory state and unsubmitted output are not recoverable states.
- When a provider dispatch is issued but the response is unclear, an explicit ambiguity resolution process must be entered, and silent re-submission of remote OCR requests is not allowed.
- The workspace database, API, and `jobsd` process-level recovery tests jointly lock the core invariants: durable committed units continue to be preserved after re-queueing, new workers promote the generation when taking over, and submitted running tasks from old workers are rejected by fencing; any remaining running tasks without durable attempts will clearly fail.
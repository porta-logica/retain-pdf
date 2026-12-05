> English translation of [docs/ops/planning/state-management/20261126-状态梳理-进程边界和协议.md](../../../../../../docs/ops/planning/state-management/20261126-状态梳理-进程边界和协议.md). The Chinese original is authoritative.

# State Assessment: Process Boundaries and Protocols (2026-11-26)

> Appendix, part of [Backend State Management Design](20261126-Backend-State-Management-Design.md). Scope: Protocols between runners and workers, crash matrix, operational states, billing.
> This is a read-only assessment from 2026-11-26 by a proxy, snapshot 076ec527a. Only local paths have been removed, the title has been unified, and the conclusions have not been changed.
> **The verification status, severity, and roadmap steps for each issue are specified in the "Issue List" of the main file.** The "Reproduce / Read Code / Speculate" entries here are self-assessments made during the review.
> "Previous version" refers to [Translation State Review](../translation-state/20261126-Translation%20Status%20Review.md).

Original Title: Process Boundaries, Cross-Language Protocols, Crash Recovery, and Operational States (2026-11-26)

Snapshot: Read-only, detached at 076ec527a. Read-only, no repository changes, no Rust compilation, no cost incurred.

The following issues, previously documented in `docs/ops/planning/translation-state/20261126-翻译状态审查.md`, are not repeated here:
- `worker_process_exists` is always false on Windows.
- Atomic writes do not have retries.
- `PYTHONUTF8`.
- Requeuing of reconciliation tasks is not implemented using CAS (Compare-and-Swap).
- Breakpoints are lost in retry chains.
- Streaming GLM automatically resumes execution.

The following items from `docs/ops/planning/api-reorg/20261019-…/5-上游调用凭据额度.md` are confirmed to still be relevant.

## How the Assessment Was Performed

| Component | Assessor | Reproduction Script |
|---|---|---|
| stdout protocol, stage spec, OCR streaming manifest, event files, durable submissions, reconciliation tasks | Myself | Temporary directory (not committed to the repository) |
| Model executor, usage ledger, request logs | Proxy L | Temporary directory (not committed to the repository) |
| ACP bridge, ask-agent, pi, `retainpdf mcp` | Proxy G | Temporary directory (not committed to the repository) |
| jobsd, in-process components, desktop components, Docker | Proxy J | None |

- I have verified the key conclusions in the proxy reports by examining the code, including:
  - J's E1: `app/jobs.rs:37`, `jobs/src/main.rs:290-300`, desktop `backend.js:295`.
  - L's D1, D2: `executor_context.py:97`, `client.py:94-99`.
  - G's D1: `server.py:373-379`.
- Evidence Levels:
  - **Reproduced**: Results were obtained by running the function with real data on a minimal dataset.
  - **Read Code**: The code was reviewed line by line.
  - **Speculated**: The mechanism is plausible, but the triggering conditions have not been confirmed.

---

## 1. Protocol List

Path Abbreviations:
- `runner/` = `backend/packages/retainpdf-runner/src/job_runner/`
- `db/` = `database/retainpdf-db/src/db/`
- `base/` = `backend/base/retainpdf_base/`

### 1.1 Between Runner and Python Worker

| # | Name | Direction | Format and Version | Definition Location | Sender | Receiver | Drop/Duplicate/Out of Order | Tests on Both Sides? |
|---|---|---|---|---|---|---|---|---|
| W1 | Stage specification file `specs/{translate,render,normalize,provider,render-prepare,domain-prewarm}.spec.json` | Rust → Py | JSON; `schema_version` is a string, e.g., `translate.stage.v1`. The receiving side strictly requires equality. | Two separate definitions: Rust `json!` (`retainpdf-data/src/worker_command/stage_specs.rs:21-26,72-483`), Py dataclass (`pipeline/.../foundation/shared/stage_specs.py:14-30,121,265,391`) | `stage_specs.rs:106,185,301,339,374,483` (using `fs::write`, not an atomic write) | `stage_specs.py:*.load` | The entire stage is overwritten with each startup. Failure if the version is not recognized. | **Partially Tested**: Only the `params` key set of the "translate" stage is compared against a hardcoded fixture (`worker_command/tests.rs:213-249`, `devtools/tests/test_stage_spec_contract.py`). The other 5 spec files, field types, and default value semantics are not tested. |
| W2 | argv | Rust → Py | `python -m <entry_point> --spec <path>` | `worker_command/entrypoints.rs` | `worker_process.rs:175` | Various entry points' `argparse` | - | Command assembly tests exist. |
| W3 | Environment variables: Paths and Credentials | Rust → Py | `RUST_API_DATA_ROOT`, `RUST_API_OUTPUT_ROOT`, `OUTPUT_ROOT`, `RETAIN_OCR_PROVIDER_CONFIG`, `RETAIN_USAGE_LEDGER`, `RETAIN_USAGE_JOB_ID`, `PYTHONUNBUFFERED` | No shared definition | `worker_process.rs:177-193`; Two sidecar processes each write their own copy (`domain_prewarm.rs:96-103`, `render_prepare.rs:88-96`, **without ledger**) | Py reads `os.environ` in various places | Silent degradation if not provided. Example: Warming up without logging usage (see L-D5). | None |
| W4 | Environment variables: Credentials and Executor | Rust → Py | `RETAIN_TRANSLATION_API_KEY` etc., `RETAIN_TRANSLATION_TRANSPORT=legacy|rust`, `RETAIN_MODEL_{EXECUTOR_URL,JOB_ID,CAPABILITY,WAIT_SECONDS,CONNECTION_FINGERPRINT}` | No shared definition | `worker_process.rs:194-224` | `executor_context.py`, `execution_policy.py` | Only one happy path test: `api_tests/model_executor.rs:186` |
| W5 | Environment variables: Inherited Behavior Switches | External → Py | Approximately 25 `RETAIN_*` variables that change the output, e.g., `RETAIN_TRANSLATION_OPTIMIZATION`, `RETAIN_AGENT_STRUCTURE`, `RETAIN_RENDER_*` | Scattered throughout Py | Rust **does not clean up or log** these, they are inherited as is | Py | Different values may be read during the same task, in different states, and after resuming. They are not included in the fingerprint. | None |
| W6 | stdin | - | Not set, inherits from parent process. Sidecar processes are set to null. | - | `worker_process.rs:175-189` | Not used. | - |
| W7 | stdout label lines `label: value` | Py → Rust | 16 labels, no version number | `backend/contracts/pipeline-stdout.v1.schema.json` (single truth) | Py in various places using `print` | `stdout_parser/artifact_rules.rs:14-23`, `artifact_fields.rs:29-58` | Later arriving lines overwrite earlier ones. The "output pdf" will be missing if the line is dropped, leading to "worker succeeded but required artifact missing". | **Partially Tested**: `stdout_parser/contract_lock.rs` (Rust) + contract tests on the Py side. |
| W8 | `artifact_published` JSONL | Py → Rust | `{event_type, payload:{artifact_key, path}}`, no version number | Same as above | `base/events.py:584-607` (writes event file + `print`) | `artifact_rules.rs:36-71`; The `output_pdf` in the render stage also triggers a durable submission (`process_runner/io_support.rs:332-371`) | Duplicate: The same hash is idempotent. Dropped: If the rendering stage does not submit, a restart will require re-rendering. | Key sets are tested. |
| W9 | `pipeline_stage_observation_v1` | Py → Rust | JSON line, `schema`, `schema_version=1`, `seq`, `job_id`... | Same as above, `stage_observation_event` | `base/events.py:244-296` (appends to file, then `print`) | `durable_rules.rs:79-95` → `io_support.rs:394-433` → `db/pipeline/stages.rs:16` | **Out of order or sequence reversed: the entire task fails** (`stages.rs:88` is a bail, reading the task will cause the worker to be killed). Dropped: Only one progress entry is missing. | Example is tested; the source of the sequence number is not tested (see N1). |
| W10 | `pipeline_checkpoint_v1` + `committed_pages` | Py → Rust | `{event_type:"pipeline_checkpoint", payload:{schema, schema_version=1, stage, phase, status, producer_generation, committed_pages[], progress}}` | Same as above, `checkpoint_event` | `translation/.../workflow/checkpoint/session.py:296-313` (writes to disk, then `print`) | `durable_rules.rs:66-77` → `process_runner/checkpoint_commit.rs:9-93` → `db/pipeline/units.rs:28` | **Dropped**: Recovered through the outbox. **Duplicate**: Idempotent for the same generation and unit. **Generation reversed, or different content for the same generation, or stage does not match the cursor's stage**: The entire task fails (`units.rs:81,120`, `checkpoint_commit.rs:14`) | Example is tested; outbox replay has Py unit tests. |
| W10' | outbox: `committed_pages_event` in the checkpoint file | Py file → Py itself → Rust | Same as W10 | `session.py:333-353` | Resends the durable checkpoint during resumption | Same as W10 | If the process dies after writing to disk but before `print`, the next resumption will resend it once. **This design is correct.** | Same as above. |
| W11 | Metric lines, provider status lines, `upload done:` prefixes | Py → Rust | Regex (`metric_rules.rs:8-17`), `batch X: state=…` (`stage_rules.rs:24-30`) | Contracts in JSON | MinerU etc. | `stage_rules.rs` | Free text. Any line starting with `batch` or `task` that contains `: state=` will change the `job.stage`. | Example is tested. |
| W12 | Structured failure `structured failure json: {...}` | Py → Rust, **sent to stderr** | `StructuredFailure` dataclass, no version number | Py `structured_errors.py:16,49-72`, Rust `retainpdf-core/src/job_failure.rs:26,90-106` | - | Found from `log_tail` (`job_failure.rs:96-106`) | The entire segment is dropped if stderr exceeds 30 seconds (`execution.rs:301-324`). | A catalog check covers the failure codes (`check_failure_catalogue_covers_python_codes`); the fields are not tested. |
| W13 | `retain_failure_code` (exception property) | Py internal → W12 | String | `ocr/provider_failures.py:37`, `llm/shared/upstream_resilience.py:78-138`, `rust_executor.py:43-61`, `agent_flow.py:132-156` | - | `structured_errors.py:482` | The same set of codes is declared in several places. | Same as W12. |
| W14 | OCR streaming manifest `ocr/stream/manifest.json` + `document.v1.json` | Py OCR → Py translation; Rust adds a "failed" or "done" tag | `schema=ocr_stream_v1`, `seq`, `ready_page_indices`, `done`, `failed`, `error`, `upstream` | Same as above, `stage_observation_event` | `paddle_chunked.py:304`, `glm_ocr_driver.py:573`, `ocr_stream.rs:17,49` | `execution.py:109-111`, `execution_plan.py:85`, `translation_stage.py:105` | The two sides atomically rename the file. You always see the complete version. **The `seq` is generated from 0 for each process on the writing side** (`ocr_stream.py:70`); no one cleans up the directory (see N7). | Rust unit tests use hardcoded JSON; there is no shared example. |
| W15 | Event file `logs/pipeline_events.jsonl` | Py writes; Rust reads the event stream by byte offset increment | Each line is a JSON object | `base/events.py:164-296` | Same as W9; **two processes write to the same file when OCR is running in parallel** (see N1 note). | `retainpdf-jobs/src/progress/event_feed/sync.rs:328-372`. Stages observed in the past are skipped; the rest goes into the event stream. | Dropped lines are skipped (`:341`); the sequence number determines the next process (`:342`). | None. |
| W16 | Translation checkpoints, page files, `.translation-checkpoints/` | Py owns, Rust imports and reads | See previous version. | - | - | `translation_checkpoint_resume.rs`, `live_translation` | See previous version. | - |
| W17 | Translation revisions `revisions.v1.jsonl` + intent files | Py writes, Rust reads and registers self-healing | See previous version. | - | - | `runner/revision_publication.rs:27-62`, API `heal_live_translation_revisions` | The file is the authority, the library is a projection, and it can be replayed. | Has tests. |
| W18 | Request log `translated/translation-request-journal.v1.jsonl` | Py writes, Rust reads and copies | Each line is `{"v":1}`; **no request identity** | Two separate definitions: `request_journal.py:69-113`, `retainpdf-core/src/translation_request_journal.rs:51-200` | - | `startup_recovery.rs:51-66`, `translation_request_recovery.rs`, `translation_checkpoint_resume.rs:106` | A dispatch without pairing is an unknown result; it blocks automatic resumption (see N2, L-D2). | None. |
| W19 | Usage ledger `artifacts/token-usage.v1.jsonl` | Py writes, Rust reads | Each line is `{"v":1}`, **no request identity** | `base/usage_ledger.py:113-132` | `client.py:387-393,520-545`, `glm_ocr_driver.py:249`, `agent_flow.py` | `retainpdf-jobs/src/reports/usage/mod.rs:239-269` | Duplicate counts as double, dropped counts as less; there is no deduplication key. | None (the `token-usage.v1.schema.json` only defines the HTTP view). |
| W20 | Model executor HTTP | Py → Rust (loopback) | `POST/GET …/internal/model/jobs/:job_id/requests[/:op]`, `deny_unknown_fields`, the path contains v1 | Rust `model_executor/policy.rs:120-131`; Py hand-written `rust_executor.py:205-292` | - | - | Failure for a single operation will cause the entire request to fail (see L-D4). | A single happy path. |
| W21 | Signal | Rust → Py | SIGTERM to the process group, SIGKILL after a grace period; Windows uses `taskkill /T /F` + Job Object | `retainpdf-proc/src/lib.rs:36-60` | `worker_process.rs`, `shutdown_workers.rs:22-44`, `startup_recovery.rs:108-123` | Py converts SIGTERM to an exception only during revision; **during translation, the default handling is used, which directly kills the process**. | See N2. | Has Unix tests. |

### 1.2 Control Plane Between Processes

See proxy J for details. Here is a list of names only.

| # | Name | Direction | Format and Version | Definition Location | Sender → Receiver | Consequence | Tests |
|---|---|---|---|---|---|---|---|
| C1 | jobsd control plane `/internal/v1/*` | Shell → jobsd | JSON `{accepted, reason?}`, loopback + `X-API-Key` | `contracts/jobs-control.v1.schema.json`, has a mirror | `retainpdf-jobs/src/runtime_gateway.rs:148-243` → `backend/jobs/src/main.rs:90-213` | Launch retries 4 times. Cancel will only log, and jobsd will automatically resume the task if it comes back. The intent of the cancellation is lost. | Only compares the literal path ( `jobs/src/contract_lock.rs:54-61`), and does not test the return body or semantics. |
| C2 | `/healthz` | Shell → jobsd | `{ok:true}`, does not report version, does not report library path | `main.rs:202` | `jobsd_supervisor.rs` | If the shell dies, jobsd will immediately `exit(0)`, and all workers will be killed. | Mock service test |
| C3 | Shared SQLite | Bidirectional | `jobs`, `pipeline_attempts/stages/units/dispatches`, `model_sessions/operations` | `database/retainpdf-db/schema.sql` | Both sides write | The main writing uses CAS (Compare-and-Swap). **No owner, lease, or heartbeat columns.** | Schema snapshot |
| C4 | `RETAIN_SUPERVISOR_PID` | Shell → jobsd | Environment variable, polled every second | `retainpdf-proc/src/supervisor_watch.rs:21,44` | - | If the shell dies, jobsd will immediately `exit(0)`, and all workers will be killed. | Unit test |
| C5 | Runtime exclusive lock `jobs.db.runtime-owner.lock` | Between processes | flock / LockFileEx | `runtime_owner.rs:42` | Only the process that acquires the lock can perform reconciliation. | Unit test |
| C6 | `~/.retainpdf/run/backend.json` | rust_api → CLI, MCP | Global file, written only when `RUST_API_WRITE_RUNTIME_FILE=1` is set | `server.rs:200-206` | → `cli/mcp.rs:60-75` | If there are multiple backends in the same HOME directory, the one that started last will be recorded (G-D2). | None |

### 1.3 Ask Agent

See proxy G for details.

```
| # | Name | Direction | Format and Version | Definition Location | Sender → Receiver | Consequence | Test |
|---|---|---|---|---|---|---|---|
| A1 | Browser ↔ ACP Bridge | WebSocket, one JSON-RPC frame per message | ACP v1 | Frontend SDK | `frontend/packages/ask/src/acp/socket.ts` ↔ `api/src/routes/ai.rs:53-125` | Agent terminated on disconnection; in-flight answers and usage lost; no sequence number, cannot resume | Echo test |
| A2 | Bridge ↔ Agent Subprocess | stdio JSON-RPC | Same as above | Bridge only sends `session/new` cwd and mcpServers (`acp/bridge.rs:85-110`) | ↔ `ask-agent/.../server.py:180-227` | `loadSession=false`, session only in memory | Test each side separately |
| A3 | `RETAIN_ASK_*` (9 items), `RETAIN_OPENUI_*` (4 items, **4 copies**) | Backend → Agent | Environment Variables | `acp/mod.rs:38-47,268-291`, `openui.rs:31-34`, `cli/mcp_openui.rs:20-23`, `openui.py:54-57`, `pi/openui.ts` | — | Silent degradation if one copy is missed | No test |
| A4 | Anchor text in prompts | Frontend → Agent | Natural Language + Regular Expression | `ask-context.ts:16-26`; `tools.py:63,72`, `book.ts:40,48` | — | Frontend changes the format, agent cannot retrieve context | No test |
| A5 | `retainpdf mcp` | External Agent ↔ CLI | MCP 2025-06-18 | `cli/mcp.rs:30-95` | — | Relies on C6 on the backend | Has test |
| A6 | openui-check | Caller → Checker | stdin program, stdout JSON, exit code 0 or 2 | Three call sites | — | — | Only CLI uses the fixture |
| A7 | Ask usage | Frontend → Library | `ask_messages.usage_json`, frontend stores what it sends | `ask-threads.v1` | — | Usage not recorded on errors or cancellations (G-D1, reproduced) | Key set |

### 1.4 Summary

* Only W7–W10 have schemas and locked-down tests on both sides (`pipeline-stdout.v1`).
* W1, W14, W18, W19, W20, A3, and A4 are manually copied in two or more places.
* Five versioning schemes are used:
    * String: `translate.stage.v1`
    * `schema` + integer: `schema_version`
    * Field: `"v":1`
    * Path: `v1`
    * None (W7, W8, W12)

---

## 2. Crash Matrix

Example: Book task (OCR → Translation → Rendering). Translation uses the default legacy direct connection. "Dead" has three meanings:
* **K**: Backend is killed, or power failure.
* **Q**: Desktop exits normally. In process mode, worker is terminated; packaged desktop uses jobsd + supervisor, **worker is not terminated** (J-E1).
* **W**: Only worker dies.

| # | Time | State of each component after death | What happens on restart | Correct? |
|---|---|---|---|---|
| 1 | After submit, driver hasn't started | Library: `queued`, no attempt. File: Uploaded piece | `requeue_stuck_queued_jobs` resends ( `startup_recovery.rs:478-523`) | Correct (problem with covering entire line is already mentioned) |
| 2 | Driver is CASed to running, worker hasn't spawned, or spawned but PID hasn't been stored ( `process_runner/startup.rs:44-79`) | Library: `running`, no PID, no attempt.  A **worker might be running without registration** | No PID + no attempt means task fails (`worker_process_missing`); unregistered worker is not killed, waits for EPIPE after writing stdout | Mostly correct. Window is small |
| 3 | **During serial OCR**, Rust native MinerU/Paddle has submitted, received acknowledgement, and is polling | Parent task: `running`, no PID, **no attempt** (attempt is only created in translation and rendering worker's `read_stdout`, `io_support.rs:164`). Child task: `running`, has attempt, acknowledgement is in `dispatches` | Parent task fails (cannot resume); child task is first changed back to `queued`, then `settle_orphaned_ocr_children` marks it as failed (`:411-467`). Acknowledgement is only valid for the same attempt, **cannot be reused**. Retries resubmit and pay OCR fees again | **Incorrect**, see N3 |
| 3' | Same as above, but OCR uses Python worker (GLM-OCR, Paddle official CLI, command-line provider, all streaming OCR) | No dispatch intent (`ocr_flow/mod.rs:127-129` directly `execute_process_job`) | Same as above, fails. **Not blocked by `ocr_request_ambiguous`**, retries silently | **Incorrect**, see N4 |
| 4 | During parallel OCR + translation (streaming) | Parent task's attempt is created, `current_stage` is pushed to translate by translation worker. Child task has its own attempt. Checklist stops at `done=false` | Parent task automatically resumes, goes to `resume_translation_stage_from_durable_state`, doesn't use streaming, needs complete normalization documentation, **fails if not found** (`translation_flow_stage.rs:76-85`) | Incorrect. Already speculated, confirmed by reading the code: parent task's attempt stage comes from the observation of the translation worker |
| 5 | During translation, model request is in-flight (K or Q) | Checkpoint file: last submitted. Request logs: multiple dispatches without terminal. Ledger: requests that have returned have a line | `ambiguous_translation_requests` result is unclear, task **fails**, user must retry with "accept duplicate risk" (`startup_recovery.rs:160,203-244`) | **Contradicts exit strategy**, see N2 |
| 6 | During translation, **checkpoint is saved, stdout not yet emitted** | Checkpoint file: generation is G. Library: `pipeline_units` stops at G-1 | Automatically resumes (same attempt, generation+1 for isolation), Python `_replay_durable_checkpoint` resends G, Rust accepts | **Correct**, outbox design works |
| 6' | Same as 6, but event file has a partial line (SIGKILL, power failure) | Number of lines in file is 1 less than used seq | This resume is normal; **resume again in the same attempt, the first stage observation will judge seq as reversed, task fails** | **Incorrect**, see N1 (reproduce) |
| 7 | During translation, Rust's stdout reading task exits due to protocol error (seq reversed, stage mismatch, generation conflict, job_id mismatch) | Checkpoint is valid | Worker is killed, task **fails**, does not automatically resume. Manual retry creates a new attempt, which naturally resolves these conflicts | "Entire book failure" is too harsh. Most of these are projections where Rust lags behind |
| 8 | Translation succeeds, Rust writes an intermediate state (doesn't reach final state) before rendering worker starts | Attempt is still running, stage=translate, units are complete | Resumes translation ( `lifecycle.rs:283`) | Correct, one more empty run |
| 9 | During rendering | Attempt stage=render | Resumes rendering (`lifecycle.rs:283`) | Correct |
| 10 | Rendering has published `output_pdf` (durable submission, `io_support.rs:332-371` ), before CAS to final state | `pipeline_stages.render=completed`, library is `running` | `restore_committed_render_output` immediately judges as successful (`startup_recovery.rs:525-561`) | Correct |
| 11 | After CAS to final state, before `finish_latest_pipeline_attempt` | Library: final state, attempt still running | Next start doesn't scan the final state line, attempt remains running; `close_attempt_after_foreign_terminal` only adds to errors | Minor: running attempts left behind will be restarted as resumable. Restart is currently only for rendering |
| 12 | Rust execution path, at various times | See L report B section | Only "jobs daemon dies, executor is alive" can self-heal with `operation_id`; otherwise, the session is paused and cannot be recovered | See L-D3 |
| 13 | Ask agent, at any time | Session only in agent memory; usage in frontend memory | Nothing is recovered, no remaining running. Usage is lost | Designed this way, usage loss is wrong (G-D1) |

**Definition locations:**
* Task lines: `startup_recovery.rs:73-353`. Runtime sweep `driverless_sweep.rs` uses the same rules.
* OCR child tasks: `startup_recovery.rs:411-467`.
* Rendering output: `startup_recovery.rs:525-561`.
* Translated page: Python resume checks itself, see previous review.
* Revision: self-healing on read, `revision_publication.rs` + API.
* Event stream: `event_feed/sync.rs`, its own checkpoint.
* Executor operations: `recover_model_operations`.
* Criteria for request logs: **two places**, Rust `translation_request_journal.rs`, Py `request_journal.py`.

At least 7 places, no single table.

---

## 3. Runtime Form Differences Table

| | In-process (Docker, non-packaged desktop, `cargo run`) | Remote jobsd + shell supervisor (packaged desktop mac / Linux, development stack) | Remote jobsd, no supervisor | Windows desktop |
|---|---|---|---|---|
| Who runs driver, who checks | rust_api (`app/jobs.rs`) | jobsd (`jobs/src/main.rs:260-284`), shell skips checking | jobsd | Same as the runtime |
| Credentials | Runtime lock + memory's `JobDriverRegistry` | Same as above, in jobsd | Same as above | Same as above |
| Cancellation path | Memory flag + direct kill | Shell POSTs to jobsd to set flag, POSTs to kill process. **If jobsd is down, returns 503, task is still running, jobsd resumes after coming back** | Same as above | Cannot kill (mentioned above), OS-level protection |
| Normal exit | Stops Tokio first, then kills ( `shutdown_workers.rs`) | **Doesn't stop** the worker: shell exits, jobsd `exit(0)` after 1 second, worker becomes an orphan, writes stdout and exits with EPIPE (J-E1) | Unaffected, keeps running | `taskkill /T` + Job Object, kills the entire tree |
| After exit, next start | Resumes if there's a checkpoint and journal is clean. In reality, there's almost always an in-flight request, so **judged as failed** (N2) | Same as above | Same as above | Same as above |
| "Shell doesn't kill tasks" | Not applicable | **Cannot achieve**: jobsd dies with the shell (J-E2) | Only possible, but no configuration is used | — |
| Executor | Requires `RETAIN_MODEL_EXECUTOR_ENABLED=1`, inside rust_api | Worker is started by jobsd, connects back to rust_api port. jobsd cannot start the executor task if it cannot read `RETAIN_MODEL_EXECUTOR_URL` | Same as above | Same as above |
| Data directory | Docker `/data`; local `data/` | Desktop `userData/data`; development stack's main tree `data/` (shared by all worktrees) | Both resolve `RUST_API_DATA_ROOT`; **opens two libraries if a relative path is used (J-E5)** | — |
| Python | Docker `python3`; local uses venv | Desktop uses built-in Python (`PYTHONHOME`) | — | Built-in |
| `PYTHONUTF8` | Not set | Desktop sets, inherited down; not set in development stack | — | Only in desktop |
| Behavior switches `RETAIN_*` (W5) | From container environment | From desktop `backend-env.js` + user shell | From jobsd startup environment | — |
| Concurrency limit | Process semaphore, default 4 | In jobsd; shell also creates one, unused | — | — |
| Ask agent | Docker listens on 0.0.0.0: local agent, pi, and pre-installed agents are all disabled, uses main key when no dedicated key is set | Desktop: pi is unavailable (not in the package); MCP relies on `backend.json` | — | — |
| PID 1 and zombie | Docker: rust_api is PID 1, no init (J-E6, speculated) | — | — | — |

---

## 4. New Issues

Ranked by severity. Issues prefixed with J, L, and G are from sub-agents, and I've checked the ones marked with ✓.

### Tier 1: Entire book failure, wasted money, violates established policies

**N2. If the app (or Docker stop) exits while a translation is in-flight, the task is judged as failed and will not automatically resume (read code + existing unit tests).**
* Evidence:
    * Python translation doesn't handle SIGTERM, in-flight requests have fsync'd dispatches (`request_journal.py:24-26`), but no terminal;
    * Rust considers un-matched dispatches as ambiguous (`translation_request_journal.rs:104-114`; unit test `unmatched_dispatch_requires_confirmation…`, `:259`);
    * Startup checks therefore prevent resuming, resulting in `translation_request_ambiguous` (`startup_recovery.rs:160,203-244`).
    * Concurrency is typically 8 to 32 threads, so there's almost always an in-flight request when exiting.
    * Contradicts the stated policy of "on exit, stop workers and resume if there's a checkpoint".
    * In packaged desktop versions, workers are not stopped (J-E1 ✓): workers write stdout and exit with EPIPE or are killed on the next start, in-flight requests still have no terminal, and the result is the same.
    * L-D2 ✓ exacerbates it: connection refused is also marked as ambiguous (`client.py:94-99`).
* Reproducible
* Addresses the same issue as `shutdown_workers.rs:16-17` which states "On startup, resume automatically if there's a checkpoint".

**N3. During serial OCR, restarting causes the paid OCR result to be discarded, and OCR fees are charged again. (read code)**
* Reason: The parent task does not have an attempt during the OCR phase (attempt is only created in `io_support.rs:164`), so it's directly judged as failed (`startup_recovery.rs:155-157`).
* The child task only marks **unacknowledged** intents as ambiguous (`:449-460`, `db/pipeline/dispatches.rs:241`).  The submission that has received an acknowledgement (service provider task ID) is not reused:
    * `rerun` and `stage_retry` create new tasks or attempts;
    * Only `ocr_ambiguity.rs` can manually bind acknowledgements, and this is only for ambiguous dispatches.
* Trigger scenario: A book with hundreds of pages requires several minutes of MinerU/Paddle OCR. The user exits the desktop version during this process, or the server restarts.
* Implication: "No reuse path" wasn't found in `retainpdf-jobs/src/actions`, but that doesn't mean it doesn't exist.

**N4. OCR using Python workers (GLM-OCR, Paddle streaming and official CLI, command-line provider) completely bypass the dispatch gate. (read code)**
* `ocr_flow/mod.rs:82,127-129`: When `run_provider_worker` is true, it directly `execute_process_job` without calling `begin_ocr_dispatch`.
* After a crash:
    * `mark_open_dispatch_intents_ambiguous` has nothing to mark;
    * The `ambiguous_ocr_dispatch` gate in `rerun.rs` cannot block;
    * Retries silently resubmit, and GLM-OCR charges per page.
* Combined with N3: "OCR not recharged" only applies to the initial submission of native MinerU/Paddle.

**J-E1 ✓.  In packaged desktop versions (mac, Linux), workers are not stopped, wasting model costs. (read code)**
* Location: `app/jobs.rs:37` (remote mode returns directly), `jobs/src/main.rs:290-300` (jobsd `exit(0)` after 1 second if it receives a signal), desktop `backend.js:295` (packaged default is remote).
* Violates the defined policy of "stop workers on exit".

**L-D3 ✓ (L read code). The usage for executor tasks is always 0.**
* The token in the acknowledgement is stored in `model_operations.result_json`, but the ledger only reads JSONL. The executor is by default disabled.

**L-D4 (L read code). A single local timeout ( `timeout=(2,5)`, no retry) on the executor client causes the entire book to fail.**

### Tier 2: Entire task fails, but trigger requires conditions

**N1. The task fails if there's a partial line at the end of the `pipeline_events.jsonl` file (reproduce).**
* Mechanism:
    * Python's seq is the number of non-blank lines in the file (`base/events.py:184`);
    * Appending doesn't check for a newline (`:290`);
    * A partial line and the next record are merged, so the number of lines is one less than the used seq, and it's always one less after that;
    * Rust requires `seq` to strictly increase within the same (task, attempt, stage) ( `db/pipeline/stages.rs:88`);
    * `bail` causes the reading task to fail, killing the worker ( `io_support.rs:222-226`, `execution.rs:202-207`).
* Reproducible: Temporary script `seq_partial_line.py` (not in repository).
    * A sends seq 1-5;
    * Simulate A being killed while writing line 6;
    * B sends 7-9;
    * C's first line is 9, `9 <= 9` fails;
    * File has 9 lines, 1 is broken.
* Trigger: SIGKILL or power failure happens while writing that line (after the `terminate_*` grace period), and then the same attempt is resumed.
* Contrast: Writing a request doesn't truncate the line (`request_journal.py:75,54-56`), but the event file doesn't have that check.
* Note: In parallel OCR, the workspace for the OCR child process is the parent task's directory (`ocr_flow/mod.rs:100-105`, `workspace.rs:27-28`), so two processes append to the same event file with their own counters.
    * The number of lines will only increase, not decrease;
    * But the seq in the file might be repeated;
    * Two `write` calls in text mode could interleave if the buffer is exceeded (speculation).

**N5. Any inconsistency in the stdout projection will cause the entire book to fail.**
* Involved: All `bail` in `apply_durable_stage_observation`, `apply_durable_checkpoint`, `apply_durable_artifact_commit` (seq reversed, stage mismatch, generation conflict, job_id mismatch, cursor expired, `output_pdf` not a regular file) are propagated by `?`, causing the reading task to fail and the worker to die (`io_support.rs:218-235`).
* These errors mostly indicate "Rust's projection doesn't match the worker," not that the translation is bad; the checkpoint file is the authority, and can be replayed.
* There's no "discard this projection, log a diagnosis, and continue" downgrade, nor a "rebuild the projection from the file on the next start" path.
* Also, the `stage` in the checkpoint must equal the stage of the cursor (`checkpoint_commit.rs:14`), but the initial value of the cursor comes from `job.stage` (`io_support.rs:156`). This depends on the

- **L-D5 ✓.** Domain prewarming (`domain_prewarm.rs:96-103`) and replay (`replay.rs:37-62`) do not record `RETAIN_USAGE_LEDGER`, and model calls are not accounted for. Replays also directly connect to the executor task.
- **G-D1 ✓ (Reproduced).** When there is an error or cancellation in a question-answering session, the accumulated usage is not carried over (`server.py:373-379`), and it is not saved when the connection is dropped or the page is closed. Tokens that have been charged on the model side cannot be found in RetainPDF.
- **L-D7 ✓.** The ledger entries do not request an identity, so the three records of the ledger, request log, and executor response cannot be reconciled.
- **L-D6 (Speculation).** Multiple threads using `O_APPEND` to append to the ledger concurrently on Windows will overwrite each other.
- **N6. The side process is not cleaned up outside of any ledger, PID record, or Job Object. (Code reading)**
  - Domain prewarming and rendering preparation only rely on `kill_on_drop` (`domain_prewarm.rs:107`, `render_prepare.rs:100`), and process groups are not configured (the `configure_child_process` function is not called).
  - They become orphaned when the backend receives SIGKILL; only the PID on the task line is checked for reconciliation, and they are not visible.
  - Prewarming calls a paid model (a single request), which has a small impact.
  - Similarly, the agent subprocesses of the ACP bridge (G-D4) only kill direct child processes and do not use process groups.
- **N7. The OCR streaming manifest is written with each process starting from `seq=0` (`ocr_stream.py:70`), and no one cleans up the `ocr/stream/` directory. (Code reading, now unreachable)**
  - Currently, only new task directories use streaming; local reruns are only for rendering (`rerun.rs`), so they are not encountered.
  - In the future, if there is "local OCR rerun" or streaming continuation, the `failed=true` status of old manifests will cause the translation to exit immediately, and the `done=true` status will cause the translation to read the old document.
  - The Rust `mark_ocr_stream_failed` function is a read-modify-write operation and does not have mutual exclusion with the writing side, relying on the premise that "the subprocess has died."
- **N8. Stage specs are overwritten locally using `fs::write` (`stage_specs.rs:106,185,…`), not atomically. (Code reading)**
  - If a crash occurs, a partial spec will be left behind, and the entire spec will be rewritten before the next launch of the same stage, so it only affects diagnostics and replays, which has a small impact.
  - This, combined with W5, indicates that **the true input for a single stage run (spec + environment variables) is not completely and immutably recorded.**
- **J-E3, J-E4 (Speculation).** Repeated launches will first clear the cancellation flag before retrying (`lifecycle.rs:64` to `:91-101`); in remote mode, `fail_unlaunched_job` checks the empty registration table of the shell itself.
- **J-E5 (Code reading).** The control plane lacks a handshake, and `/healthz` does not report the library path. When the data directory is written as a relative path, both sides may open two libraries, and the task will always remain in the queued state.
- **G-D2 (Code reading).** `retainpdf mcp` relies on the global `backend.json` to find the backend, which will cause conflicts when there are multiple backends in the same HOME directory.
- **G-D7 (Code reading).** Question-answering record PATCH is a complete deletion and re-insertion, without a version number, and when arriving out of order, the old ones overwrite the new ones.
- **N9. `attach_untranslated_content_warning` constructs `data_root/jobs/<id>/artifacts/translation_diagnostics.json` itself (`completion_pipeline.rs:96-101`).**
  - It bypasses `storage_paths::resolve_translation_diagnostics` and is not blocked by the `KNOWN_ARTIFACT_PATH_READERS` rule.
  - Currently, `output_root` is fixed as `data_root/jobs` (`config/paths.rs:79`), which is consistent, but it is a hidden risk.

---

## 5. Design Suggestions

### 5.1 Protocol: Should we have a schema with versions, and generate code or perform consistency tests on both sides?

**Yes. But first, create "a schema + shared golden examples + tests that read examples on both sides" before rushing into code generation.**
- Reason: Currently, the main issues are **semantics and fields**, not types.
- Examples:
  - The stage spec only defines the `params` key for translation.
  - There are two different criteria for the request log.
  - There are four copies of the environment variable names.
- Code generation should provide toolchains for Rust, Python, and TypeScript. The benefit of having a "one schema per contract with `<name>.vN.schema.json` + `contracts/fixtures/<name>/*.json` and tests that read the same examples on both Rust and Python" is higher than having a toolchain for each. `pipeline-stdout.v1` already does this; just replicate it.

**Prioritized by benefit:**
1. **Environment variables and runtime input** (W3-W6, A3).
   - Define a `worker-runtime-env.v1` that lists each variable injected by Rust, who reads it, and whether it is a secret.
   - All subprocesses (stage workers, prewarming, rendering preparation, replay, AI diagnosis, question-answering agent) should use the **same startup helper function** to obtain the environment, which will fix L-D5 and N6.
   - The inherited `RETAIN_*` behavior switches (W5) should be snapshotted at spawn time and written to the spec or attempt record, instead of silently inheriting.
2. **Request log + ledger** (W18, W19). See 5.4.
3. **Stage spec** (W1).
   - Include all 6 types of specs in the schema, covering all fields.
   - Change the spec to atomic writes and include `attempt` and `generation`.
   - Keep an immutable copy of each attempt (N8).
4. **Structured failure** (W12, W13).
   - Give `StructuredFailure` a schema and version.
   - Change from stderr text to write a file `logs/failure.v1.json` (atomically), and keep the stderr line for compatibility.
   - This prevents the ending of stderr from being lost.
5. **Standardize version numbers as `schema` + integer `schema_version`.** If the reading side encounters a **new** version, it should report "please upgrade" instead of treating it as nonexistent. OCR manifests and event observers currently silently treat new versions as nonexistent.

### 5.2 Reconciliation: Should we centralize it into a single module?

**Yes**, but centralize the **rules and order**, not move the code into a single file.

There are currently at least 7 reconciliation points (see the end of section 2), which have sequential dependencies on each other. For example, "the OCR subprocess must complete before the parent task is determined." It is recommended to add a `reconcile` module to the runner:

1. **Input:** A "task observability facts" table, one per task, read-only:
   - Task line.
   - Attempts, stages, units, dispatches.
   - Worker identity and liveness.
   - Breakpoint file summary (generation, number of completed pages).
   - Request log summary.
   - Executor operation summary.
   - OCR subprocesses.
   - Rendering artifacts.
2. **Rules:** A pure function `decide(facts) -> Action`. Action is: resume (from which stage, with what input), success, failure (which failure code), needs user confirmation, complete subprocess, kill process.
   - Rules should be written as a table, with unit tests for each row.
   - All existing rules scattered in various places should be moved in.
   - Add the rules for N2, N3, N4, and L-D3.
3. **Execution:** CAS apply each action in sequence. Starting reconciliation, runtime inspection, and the manual "retry" entry all call the same `decide` function.
   - Currently, `resume_plan` (API) and `startup_recovery` (runner) have different criteria for "whether to resume," which is an example of L-D3.
4. **N2 requires defining a product rule first:** If the number of requests with unclear results exceeds K (e.g., ≤ concurrency), and it is caused by a normal exit, then it will automatically resume and record "may be charged repeatedly ≤ K times" on the task. If it exceeds K or the reason is unknown, the user needs to confirm.
   - The Python side should stop dispatching new requests when it receives SIGTERM, wait for in-flight requests to return within a grace period, and write the terminal state. This allows most exits to be disambiguated.

### 5.3 Event sourcing and snapshots: How to choose?

The current structure is:
- Files are the authority: breakpoints, page files, revisions, request logs, ledgers.
- Libraries are projections: `pipeline_units`, event streams, `model_operations`.
- They are connected by stdout and aligned by "producer outbox + consumer idempotence."

This direction is correct. W10's outbox is a good example. It is recommended:

- **Do not do full-fledged event sourcing.** Page files and breakpoints are large snapshots, and the cost of reconstructing them from events is too high. The information produced by the model is also uncertain.
- **Do "snapshot with acknowledgment + small event log":**
  1. Each authoritative snapshot (breakpoint, page file) includes `generation` and content hash.
  2. Only "changes in facts across processes" are written as events, and events include the producer's identity (attempt, generation) and a **monotonic sequence number**.
     - The sequence number is remembered by a single writing side using a file (refer to the half-line writing of request logs), which fixes N1.
     - Or, Rust can pass the starting sequence number at spawn time instead of counting lines.
  3. Libraries **must be able to reconstruct from snapshots:**
     - If the projection is incorrect, record a diagnosis and mark it as "projection needs to be rebuilt" instead of causing the task to fail (fixes N5).
     - Reconstruct from the file during the next startup or read.
     - The revision system already does this ( `revision_publication.rs` + self-healing on read), and it should be extended to `pipeline_units`.
- **States that should exist but do not:** cancellation intent (`cancel_requested_at`), runtime identity and lease (`runtime_id` + heartbeat), side process registration. The reason is that they must be readable even after the process dies. (Same suggestion as J).
- **stdout should be downgraded to a notification channel and should no longer be the sole source of truth.** Progress should be reconnectable: the worker writes events to a file with a sequence number, and stdout only sends "new things." The new runner can continue reading from the file, making it possible to say "the shell can be changed without killing the task" and "the restarted worker can resume the still-alive worker."

### 5.4 Billing: How to achieve zero overpayment and zero loss?

- **A single request ledger as the sole source of truth** (same as L's suggestion 1):
  - One line per upstream request, with identity as "stable unit ID + purpose + count."
  - Status: `intent → sent → succeeded | failed_not_sent | failed_sent | ambiguous`.
  - Usage and acknowledgment are on the same line.
- The ledger, request log, `model_operations`, OCR's `pipeline_dispatches`, and question-answering usage are projected from it or mutually reference it using the same identity.
- Currently, OCR (Rust, library), translation (Python, file), and executor (Rust, library) have three separate implementations:
  - First, standardize the **identity and status set**.
  - Storage can be temporarily ununified.

- The decision of whether a request was sent or not should only use a single decision table, with both languages using the same golden examples (fixes L-D2 and unifies `transport.rs:136` and `client.py:94-99`).

### 5.5 Migration: How many steps, which step first?

| Step | Content | Why |
|---|---|---|
| 0 (Immediately, small changes) | ① Truncate half a line when writing events (following the request log's `_load_existing_state`), fixes N1. ② The remote jobsd should stop the worker according to the process's rules (J-E1). ③ Add the side process to the ledger with environment variables (L-D5). ④ The `client.py` should record "new connection failed" as `failed_not_sent` (L-D2) | Each is a few lines, and it directly stops wasting money and causing entire failures. |
| 1 | **Centralize reconciliation rules:** `decide(facts)` pure function + rule table + unit tests; Add N2 (automatically resume requests with unclear results + stop dispatching new requests when receiving SIGTERM), N3 (the parent task creates an attempt for the OCR stage or reuses the acknowledgment across attempts), N4 (Python OCR also writes a dispatch intent), and L-D3 as new rules. | **Highest benefit:** The main path for desktop users "exiting and reopening" goes from "failure, requires confirmation" to "automatic resume." |
| 2 | **Complete the contract:** `worker-runtime-env.v1` + a single startup helper function for all subprocesses; the request log and ledger share a schema + golden examples; all 6 types of specs are included in the schema; change the spec to atomic writes and include `attempt` and `generation`. | Stops the silent drift that is currently happening and lays the foundation for step 3. |
| 3 | **Projections can be rebuilt:** If the stdout projection fails, downgrade instead of causing an entire failure (N5); `pipeline_units` can be reconstructed from the breakpoint; events have a monotonic sequence number. | Eliminates a large class of "entire failures due to mismatched states." |
| 4 | **归属入库，进度通道可重连** (`runtime_id` + lease, `cancel_requested_at`, side process registration); Change the progress to be reconnectable: the worker writes events to a file with a sequence number, and stdout only sends "new things." | At this point, jobsd becomes meaningful (change the shell without killing the task, and resume the still-alive worker). Otherwise, it is recommended to acknowledge the current situation, package the version in-process, and reduce the number of forms. |
| 5 | **Unify billing (5.4)** | The largest step, implement it in phases by domain after the previous steps are stabilized. |

Step 1 and the "freeze the model output decision" and "reconcile the entry point" from the previous review can be combined into a single document: that document's reconciliation entry point manages the page state within the Python process, while this `decide` function manages the task state across processes, and the two interfaces connect at the point of "where to start resuming and what input to bring."
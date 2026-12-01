> English translation of [docs/ops/planning/api-boundary-migration.md](../../../../../docs/ops/planning/api-boundary-migration.md). The Chinese original is authoritative.

# Rust API Business Directory and Boundary Unification Migration Plan

Status: Batches 1-3 of positional changes have been accepted; Batch 4 is being advanced by sub-tasks, and completion has not been officially declared.
Written Date: 2026-09-07.
Execution Location: Root directory of the repository.

## 1. Goals and Scope

Guiding Principles: **One business per directory, one clear application entry point, one clear resource owner.**

This migration primarily adjusts the internal organization of `backend/api/src` without changing the top-level responsibility directories of the repository.
First, define the entry and exit points, then allow independent evolution of the business logic internally; completion will not be judged solely on the number of files or directories.

Includes:

- Consolidating scattered business implementations and `*_api.rs` files into a single business directory.
- Clarifying the dependencies between routing, application entry points, business logic, and runtime management.
- Tightening public interfaces, configuration sources, shared resource ownership, and test dependencies.
- Incorporating new rules into existing architecture checks.

Excludes:

- Changes to HTTP paths, request fields, response schemas, error codes, and authentication permissions.
- Migration of database schemas, data catalogs, credential storage formats.
- Frontend, Docker, desktop packaging, or algorithm refactoring.
- Rewriting Python AI services, replacing model vendors, or automatically running paid model tests.
- Creating repository traits for each module or forcing all operations to use service objects.
- Splitting modules solely based on file size or merging different businesses solely based on similar names.

## 2. Current Baseline and Implementation Prerequisites

Current baseline merged into `main`:

- Upload logic has been extracted from jobs into `services/uploads/`.
- Independent upload, OCR submission, and bundle submission share the application-owned upload service.
- The agent calculation interface has reduced the complete configuration dependency to the database and data catalog.
- Merge commit: `2f679649`; Upload and calculation boundary commit: `8c978a02`.

At the time of writing this document, the workspace contains uncommitted changes to the AI gateway and disconnection handling:

- Gateway client and configuration are now held by the application instance.
- Response header wait times, response body availability, and runtime configuration timeouts are handled separately.
- Python timeout categorization and response lifecycle adjustments have been removed.
- The health status of the AI supervisor is still based on process-level status and has not been fully migrated.

These changes must be separated from this directory migration to establish a baseline:

1. Inspect the working tree to identify and preserve unrelated changes.
2. Complete the review and validation of existing AI changes and, after obtaining commit authorization, record them separately.
3. Record the actual starting commit, test commands, and results of the migration, and then begin moving the code.

Existing test results are only for reference and do not replace post-migration acceptance testing. Real models returning answers in the old process cannot be used as evidence that the new code's start or stop behavior has been accepted.

## 3. Target Organization Structure

```text
backend/api/src/
├── app/                     # Startup, route registration, dependency injection
├── routes/                  # HTTP parameter extraction and response adaptation
├── services/
│   ├── uploads/
│   │   ├── mod.rs           # Module declaration, minimal visibility
│   │   ├── api.rs           # Application entry point for HTTP clients
│   │   ├── service.rs       # Upload business logic and shared resources
│   │   ├── capacity.rs
│   │   ├── staging.rs
│   │   ├── pdf.rs
│   │   ├── error.rs
│   │   └── tests/
│   ├── ai/
│   │   ├── mod.rs
│   │   ├── api.rs
│   │   ├── gateway.rs       # Python sidecar HTTP transport
│   │   └── tests/
│   ├── jobs/
│   ├── credentials/
│   └── …                    # Other modules to be consolidated in batches
├── runtime/                 # Supervised processes and lifecycle implementations to be migrated after review
├── auth.rs
├── error.rs                 # Global HTTP error envelope
├── api_tests/               # Entry, exit, and cross-HTTP boundary acceptance tests
└── test_support/            # Test data constructors; does not provide a generic AppState
```

This is a responsibility template, not a mandatory file list. Small modules can retain only `mod.rs + api.rs`;
Pure functions do not need to be wrapped in objects; complex modules can continue to be divided into directories based on clear sub-responsibilities.
The same module should not retain both `feature.rs` and `feature/mod.rs`.

The database remains in `database/`, shared configurations/models remain in `backend/packages/`,
Python AI and pipelines remain in `backend/ai/` and `backend/pipeline/`, respectively.

## 4. Unified Dependency Rules

### 4.1 Application Assembly

The `app` directory is the location for shared resource assembly:

- Parses configurations and constructs clients, capacity controllers, and runtime handles at startup.
- `AppState` holds services that need to be shared across requests.
- Services do not directly re-read environment variables or search for clients through global variables.
- Credential dynamic resolution, configuration revision, and controlled updates continue to follow their respective protocols;
  A "startup configuration snapshot" does not mean pinning all keys in memory until the next restart.

Do not pass the entire `AppState/AppConfig` to business logic implementations.
Existing exceptions that have not been migrated must be documented and cannot be used as exceptions for this migration.

### 4.2 Routing and Application Entry Points

The unified import entry point is `services::<business>::api`:

- Routing handles HTTP parameters, authentication contexts, and responses, but does not orchestrate file/database transactions.
- `api.rs` is responsible for the application call entry point, necessary view transformations, and error mapping.
- All internal symbols should not be re-exported through `api.rs`.
- HTTP types can exist in routing and HTTP adaptation entry points, but should not spread to internal implementations such as capacity,
  file processing, or model transmission parsing.

Pure transparent entry points do not need to add manual logic; stable exports can be retained.
Whether to wrap a function depends on whether it is necessary to isolate the implementation, transform the contract, or limit dependencies.

### 4.3 Two Legitimate Dependency Forms

| Scenario | Form | Example |
| --- | --- | --- |
| With connection pools, concurrency limits, or background tasks | Application holds shared services, and the caller borrows a handle | UploadService, AiGateway |
| Only requires a small amount of data access or pure computation | Narrow dependency object, directory reference, or ordinary function | Font query, Agent calculation product reading |

Do not unify to "create a new service for each request," otherwise it will break shared rate limiting and connection pools.
Also, do not unify to "all modules hold the entire AppState."

### 4.4 Cross-Business Calls

- Use `api` for routing; business-to-business communication uses clearly defined non-HTTP capability interfaces in that module.
- Do not access implementation details such as `capacity/staging` across directories.
- Multi-business collaboration is orchestrated by existing application processes, such as jobs calling uploads, which then create tasks.
- uploads cannot depend on jobs; file downloads should not secretly trigger task execution.
- If a dependency loop is found, adjust the responsibilities first; do not use re-export or import aliases to hide the loop.

Visibility is prioritized as `pub(crate)`; internal visibility is prioritized as private or `pub(super)`.
Tighten existing `pub` by searching for calls from other crates, bins, and tests in the repository.

### 4.5 Error Handling

The goal is "each link maps only once," not "rewrite all `AppError` at once":

- Business errors express the reason for failure, but do not directly determine the HTTP status code.
- Map to `AppError` in the business application entry point or a unified application error transformation.
- The global `error.rs` continues to be responsible for existing HTTP envelopes.
- Existing upload error consolidation can be retained; do not repeat implementations for directory symmetry.
- Temporarily keep existing `AppError` in irrelevant modules and tighten it later during migration.

No changes are allowed to error messages, status codes, sanitization rules, 404/500 judgments, or streaming termination semantics during this migration.
If security or semantic defects are found, create a separate fix commit and regression test.

### 4.6 Runtime Management

The `runtime/` directory contains implementations of "how to start, supervise, and shut down processes" and does not contain model business logic or task rules.

The supervisor has been moved to `runtime/{ai_supervisor,jobsd_supervisor}.rs`, but `services/runtime_gateway.rs` also has
task execution interfaces and cannot be moved just by its name. It should first be distinguished:

- Stable task start/control capabilities at the higher level.
- In-process or remote execution adaptation.
- Child process health, restart, shutdown, and status holder.

This batch will not modify the choice between in-process/remote or the behavior of "sidecars can be started externally when shutting down."
Health status instantiation should be independent of the file movement acceptance.

## 5. Path Migration List

The following lists the path before and after migration; the actual completion status is based on Section 6 and acceptance records.

| Current Entry/Implementation | Target | Timing |
| --- | --- | --- |
| `services/upload_api.rs` | `services/uploads/api.rs` | First batch of templates |
| `services/ai_proxy_api.rs` | `services/ai/api.rs` | First batch of templates |
| `services/ai_proxy.rs` | `services/ai/gateway.rs` | First batch of templates |
| `services/font_api.rs + fonts.rs` | `services/fonts/{api,service}.rs` | Small module batch |
| `services/credentials_api.rs + credentials.rs` | `services/credentials/{api,service}.rs` | Small module batch; do not modify vault |
| `services/agent_calculation_api.rs + agent_calculations.rs` | `services/agent_calculations/{api,service}.rs` | Small module batch |
| `services/glossary_api.rs + glossaries*` | `services/glossaries/` unified entry point | Small module batch |
| `services/ai_supervisor.rs + jobsd_supervisor.rs` | Corresponding module in `runtime/` | Lifecycle batch |
| jobs, library, document_operations, model_requests, etc. | Stay within the business ownership, consolidate the entry point for each in batches | Complex module batch |

Public document operations and internal document operations will not be merged;
The two have different authentication and calling objects and need to verify the permission boundary first.

When moving, synchronize `mod.rs`, `#[path]`, use/re-export, test paths,
architecture check scan range, and related documentation links. You cannot just let the compilation pass, but also let the check miss the new directory.

## 6. Batch Execution

### Current Execution Record (2026-09-07)

- Starting point is `main@2f679649` plus uncommitted AI gateway and disconnection fixes; existing changes are preserved,
  and the migration or AI fixes have not been submitted separately. The existing pipeline README remains unchanged.
- Batch 1 is complete with wiring and Rust API lib validation: 412 passed, 2 ignored,
  log file `/tmp/retainpdf-migration-wave1.log`; architecture checks and 13 rule tests passed.
- Batch 2 is complete with wiring; the new entry points, private implementations, and model facades of small modules are covered by the extended rules.
- Final Rust workspace: 709 passed, 0 failed, 4 ignored, in 19 test suites,
  log file `/tmp/retainpdf-migration-final-rust.log`; architecture checks and 16 rule tests passed.
- The function declaration sorting results for the entire `src` are the same as the baseline before migration (65,433 bytes),
  and full regression tests were performed to verify that test functions were not lost due to the move; `git diff --check` passed.
- This batch did not modify Python; existing Python fixes have historical test coverage and are not counted as re-validation in this batch.
- This batch did not restart the current service, call paid models, push, or trigger Actions.

### Batch 0: Establish Baseline and Migration Rules

- [x] ~~Record the current AI fix baseline and preserve unrelated working tree changes.~~ **Not executed; consequences have occurred**
- [x] Confirm the modules to be migrated and their public symbols and callers.
- [x] Record the entry/exit test list, known limitations, and baseline failures.
- [x] Prepare positive and negative examples for the architecture check for the new path.

Output: The entry and exit points are clearly defined, and there are no undocumented changes.

**This batch did not execute the plan, and the consequences are recorded (2026-09-08)**

The first item was skipped: The AI gateway fix did not establish a baseline separately, but was parallelized with the directory migration. As a result, `services/ai/gateway.rs` is both "the `ai_proxy.rs` moved to a new location" and "configuration changes to instance ownership + new `idle_timeout` + `api_key trim`" - the old file has 65 lines, the new file has 84 lines, and 127 lines are different, and the old file has been deleted, and the new file has not been tracked, so even a rename cannot be recognized by git.

After the fact, a "intermediate state file" of "behavior that has been moved but not fixed" needs to be manually rebuilt, which is an archaeological task and cannot verify whether that state actually existed. Therefore, the division is abandoned: the Rust-side AI gateway fix is included in the migration commit, and it is noted in the commit message. The Python side (backend/ai/**) has no dependencies on Rust and has been submitted separately ( `725dc5b4`).

Therefore, the first item in this batch's definition of "behavior changes must be recorded separately" is not fulfilled. For parallel behavior fixes in future batches, the first item of this batch must be completed.

### Batch 1: Uploads and AI Templates

- [x] Move entry points and gateways according to the table above and update callers.
- [x] Preserve service instances, capacity, HTTP clients, and configuration lifecycles.
- [x] Ensure that private implementations do not leak through new entry points.
- [x] Existing architecture constraints cover new locations, and old path references are cleared (migration table preserves historical mappings).
- [x] Verify shared capacity, cancellation, upload release, and AI HTTP/SSE contracts.

Output: The two modules can be used as a reference for subsequent tasks; this batch does not adjust default timeouts or business logic.

### Batch 2: Small Module Unification

- [x] Fonts, credentials, agent calculation, and glossary are migrated in batches.
- [x] The first round of templates are verified and then integrated into small modules and related use cases and full workspace verification.
- [x] Check test dependencies and collect them, and preserve existing minimal `test_support` without adding test-specific private dependencies.

Output: Callers only depend on stable entry points, and response and storage behavior remains unchanged.

### Batch 3: Runtime Management Placement

- [x] Clearly define the owners and consumers of supervisors, health checks, and shutdowns: the app/server handles startup and shutdown, the app/state injects AI status functions, and the health_api is responsible for HTTP projection.
- [x] Complete the positional migration separately without rewriting the supervision state machine; do not move the task control `runtime_gateway`.
- [ ] Optional subsequent: If the health status is further instantiated, create a separate implementation commit and cancellation/shutdown test, and keep the atomic global status for this batch.
- [x] Use temporary services to verify startup, restart, port release, and no residual child processes: add a new jobsd real temporary HTTP child process test, and preserve the AI startup timeout restart and shutdown tests.

This round of special verification: `cargo test --locked -p rust_api runtime:: --lib -q`, 3 passed;
architecture checks and 18 rule tests passed. The new child process test only runs on Unix,
and Windows child process recycling has not been verified in this round. The instantiation of the health status is independent of the file movement acceptance.
The production functions of both supervisors remain unchanged, and two unused test status setters are removed.
Complete Rust workspace regression: 710 passed, 0 failed, 4 ignored,
log file `/tmp/retainpdf-runtime-final-rust.log`.

Output: The task execution point, health degradation, and shutdown semantics are not changed.

### Batch 4: Complex Business Consolidation

- [ ] The jobs will retain the command/query separation, and first clarify cross-business orchestration.
- [ ] Review the library, document operations, and model requests separately to avoid responsibility confusion.
- [ ] Introduce domain errors as needed and do not perform a full warehouse error type replacement.
- [ ] Delete temporary exports and update the current architecture documentation.

Output: The modules in this batch meet the same boundary rules; a clear list of modules that have not been migrated will be available.

#### Batch 4 Pre-Review Results (2026-09-07)

The dependency definition of the first sub-task has been split: `jobs/creation/context.rs` is moved to
`jobs/deps/{command,query,replay}.rs`, and the original constructor, fields, and owned/borrowed behavior are preserved.
`jobs/facade.rs` is consolidated into `jobs/facade/mod.rs`, and the existing command/query partitioning is preserved,
and no second facade is introduced. The architecture check prohibits query dependencies from carrying upload/submit/runtime control capabilities.
The library and book_projection cross-domain dependencies are still to be processed later and are not part of this batch.
First, stabilize the jobs capability facade and the minimum download/readiness types,
then move the implementation files; do not mechanically split files in this batch, and do not change the task execution point.

First handle the seams of jobs facade/query/command, then handle `library_api` and document operations.
The current biggest risk is not the file size, but that `library/{ocr,translate}` directly depends on `JobsFacade`,
`book_projection` depends on jobs readiness, and multiple download routes depend on the jobs type export.
Therefore, the next batch should first extract the stable jobs capability facade and the minimum download/readiness type,
then move the implementation files; do not split files mechanically in this batch, and do not change the task execution point.

## 7. Testing and Acceptance

| Level | Acceptance Content |
| --- | --- |
| Business testing | Rules, state changes, capacity release, temporary file cleanup; use minimal dependencies |
| HTTP contract | Method/path, authentication, request fields, status code, complete response and error envelope |
| Stream lifecycle | Incremental start, normal done, timeout, interruption without fake done, and disconnection release upstream |
| Runtime integration | Temporary port and directory startup/shutdown; does not depend on services currently running |
| Architecture check | Correct paths are allowed; cross-implementation imports, complete state dependencies, and hidden global reads are rejected |

Execute related module tests, architecture checks, and `git diff --check` for each batch.
After the candidate commit is finalized, execute the Rust full workspace; if Python code is affected, run the corresponding Python full set.
Record "which tests were executed" and do not use compilation success as a substitute for running acceptance testing.

```sh
python3 backend/api/scripts/check_architecture.py
python3 -m unittest discover -s backend/api/scripts -p test_check_architecture.py -q
PATH="$PWD/backend/.venv/bin:$PATH" cargo test --locked --workspace --no-fail-fast -q
backend/.venv/bin/python -m pytest backend/ai/tests -q
git diff --check
```

The above commands are run from the root of the repository. Cargo is executed sequentially by the integrator to avoid multiple agents
competing for the same build directory. Real model tests require separate authorization and are not part of the default migration gate.

The following behaviors must be maintained:

- The three upload entry points share capacity, and releasing the upload license should not be preempted during execution.
- Even if the upload and document release are successful, subsequent task creation failures should not delete the released files.
- If the SSE has sent the response header, interruption should not be disguised as a normal done or rewritten as another HTTP status.
- HTTP disconnection only cancels the belonging request and does not affect other concurrent requests.
- The credential references, revision conflicts, and controlled restart semantics of the runtime-config remain unchanged.

## 8. Parallel Collaboration and Submission Strategy

This batch uses 4 sub-agents and a main agent, and file ownership does not cross:

1. Business A: First batch of uploads; second batch of fonts and agent calculation, including internal tests for each module.
2. Business B: First batch of AI Rust gateway; second batch of credentials and glossary, including internal tests for each module.
3. Test C: `api_tests/` and `test_support/`, collect entry/exit use cases, and cross-review.
4. Architecture D: Architecture check scripts, positive and negative test cases, and migration/directory documentation.
5. Main agent: app/routes, public declarations, other business callers, and shared assembly tests, sequential Cargo verification.

Each batch first exchanges public symbols and pending call points, and then the main agent integrates; the second batch is started after the first batch is accepted.

Clearly define file ownership and interface signatures before starting; all parties retain the changes of others.
Shared assembly files should not be edited simultaneously by multiple workers. Migration and behavior fixes are submitted separately.

Temporary exports are only for cross-batch bridging: they must be annotated with the caller, the batch to be deleted, and the check rules,
and cannot permanently expose internal implementations through compatibility layers. Path changes within the same batch should be completed.

This plan does not authorize commit, push, restart the currently running backend, or modify CI;
these actions are executed after user authorization on a per-attempt basis.

## 9. Rollback and Completion Definition

Each batch is a unit of independent submission for rollback:

- Uncommitted changes are rolled back to the confirmed file scope; unrelated
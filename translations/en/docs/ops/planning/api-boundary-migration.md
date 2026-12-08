> English translation of [docs/ops/planning/api-boundary-migration.md](../../../../../docs/ops/planning/api-boundary-migration.md). The Chinese original is authoritative.

# Rust API: Business Directory and Boundary Unification Migration Plan

Status: Batches 1-3 location migrations have been accepted; Batch 4 is being implemented in a sub-job and is not yet claimed to be fully complete.
Written Date: 2026-09-07.
Execution Location: Root directory of the repository.

## 1. Goals and Scope

Guiding Principles: **One business, one directory; one clear application entry point; one clear resource owner.**

This migration primarily focuses on reorganizing the internal structure of `backend/api/src` without changing the top-level responsibility directories of the repository.
The goal is to first stabilize the entry and exit points, and then allow independent evolution within the business logic; the completion criteria will not be based on the number of files or the symmetry of directories.

Includes:

- Consolidating scattered business implementations and `*_api.rs` files into the same business directory.
- Clarifying the dependencies between routing, application entry points, business logic, and runtime management.
- Enforcing stricter control over public endpoint, configuration sources, shared resource ownership, and test dependencies.
- Incorporating new rules into existing architectural checks.

Excludes:

- Changes to HTTP paths, request fields, response schemas, error codes, or authentication permissions.
- Migration of database schemas, data catalogs, or credential storage formats.
- Modifications to the frontend, Docker, desktop packaging, or translation algorithms.
- Rewriting the Python AI service, replacing model vendors, or performing paid model testing by default.
- Creating repository traits for each module, or forcing all operations to be implemented as service objects.
- Splitting files solely based on their size, or merging different businesses solely based on similar names.

## 2. Current Baseline and Implementation Prerequisites

The following has already been merged into `main`:

- The upload logic has been extracted from a job and moved to `services/uploads/`.
- Independent upload, OCR submission, and bundle submission share the upload service provided by the application.
- The Agent calculation endpoint has reduced the complete configuration dependency to the database and data catalog.
- Commit for merging: `2f679649`; Commit for upload and calculation boundary: `8c978a02`.

At the time of writing this document, there are other AI gateway and disconnection handling changes in the workspace that have not yet been committed:

- The gateway client and configuration are now held by the application instance.
- Response header waiting, response body availability, and runtime-config timeout are handled separately.
- Python timeout classification and response lifecycle adjustments have been removed.
- The health status of the AI supervisor is still based on process-level status and has not been fully migrated.

These changes must be separated from this directory migration and a baseline must be established separately:

1. Verify the working tree, identify, and preserve any irrelevant changes.
2. Complete the review and validation of existing AI changes and record them separately after obtaining commit approval.
3. Record the actual starting point of the migration (commit), test commands, and results before moving any code.

Existing test results are only for reference and do not substitute for post-migration acceptance testing. The actual model in the old process returns
answers, and this cannot be used as evidence that the new code has been successfully started or that behavior has been accepted.

## 3. Target Organizational Structure

```text
backend/api/src/
├── app/ # Startup, route registration, dependency injection
├── routes/ # HTTP parameter extraction and response adaptation
├── services/
│ ├── uploads/
│ │ ├── mod.rs # Module declaration, minimal visibility
│ │ ├── api.rs # Application entry point for HTTP clients
│ │ ├── service.rs # Upload business logic and shared resources
│ │ ├── capacity.rs
│ │ ├── staging.rs
│ │ ├── pdf.rs
│ │ ├── error.rs
│ │ └── tests/
│ ├── ai/
│ │ ├── mod.rs
│ │ ├── api.rs
│ │ ├── gateway.rs # Python sidecar HTTP transport
│ │ └── tests/
│ ├── jobs/
│ ├── credentials/
│ └── … # Other modules will be gradually incorporated
├── runtime/ # Supervisor and process lifecycle implementations, moved in after review
├── auth.rs
├── error.rs # Global HTTP error envelope
├── api_tests/ # End-to-end and cross-HTTP boundary acceptance tests
└── test_support/ # Test data builders; does not provide a generic AppState
```

This is a responsibility template, not a mandatory file listing. Smaller modules can only include `mod.rs + api.rs`;
Pure functions do not need to be wrapped as objects; complex modules can continue to be organized into subdirectories based on specific responsibilities.
Do not include both `feature.rs` and `feature/mod.rs` within the same module.

The database remains in `database/`, shared configurations/models remain in `backend/packages/`,
and the Python AI and pipeline remain in `backend/ai/` and `backend/pipeline/`, respectively.

## 4. Unified Dependency Rules

### 4.1 Application Assembly

The `app` directory is the location for assembling shared resources:

- During startup, it parses configurations, constructs clients, capacity controllers, and runtime handles.
- `AppState` holds services that need to be shared across requests.
- Services do not independently re-read environment variables, nor do they find clients through global variables.
- Dynamic parsing of credentials, configuration revisions, and controlled updates continue to follow their respective protocols;
a "startup configuration snapshot" does not mean fixing all keys in memory until the restart.

Do not pass the complete `AppState/AppConfig` to business implementations.
Any existing exceptions that have not been migrated must be documented, and no new exceptions can be added during this migration.

### 4.2 Routing and Application Entry Points

The unified import path for entry points is `services::<business>::api`:

- Routes handle HTTP parameters, identity context, and responses, but do not orchestrate file/database transactions.
- `api.rs` is responsible for the application entry point, necessary view transformations, and error mapping.
- Not all internal symbols should be indiscriminately re-exported through `api.rs`.
- HTTP types can exist in both routes and HTTP adapter entry points, but should not be exposed to internal implementations such as capacity management, file processing, model transmission parsing, etc.

Purely transparent entry points should not have artificial logic added; stable exports can be preserved.
Consider whether wrapper functions are needed to isolate implementations, transformation contracts, or limit dependencies.

### 4.3 Two merge Dependency Forms

| Scenario | Form | Example |
|---|---|---|
| With connection pools, concurrency limits, or background jobs | The application holds shared services, and the caller borrows a handle. | UploadService, AiGateway |
| Requiring only a small amount of data access or pure computation | Narrow dependency objects, directory references, or regular functions. | Font query, Agent calculation artifact reading |

Avoid making it "new a service for each request," as this would break shared rate limiting and connection pools.
Also, avoid having "all modules hold the entire `AppState`."

### 4.4 Cross-Service Calls

- Routes use the `api`; services communicate through explicitly exposed non-HTTP capabilities (endpoints) provided by this module.
- Access to implementation details such as `capacity/staging` is not allowed across directories.
- Collaboration between multiple services is orchestrated by existing application workflows, such as jobs calling uploads, and then creating a job.
- `uploads` should not depend on `jobs`; file downloads should not silently trigger job execution.
- When a dependency cycle is detected, adjust responsibilities first; do not use re-exports or import aliases to mask the issue.

Prioritize `pub(crate)` for external visibility; prioritize private or `pub(super)` for internal access.
Before making something `pub`, search for calls from other crates, binaries, and tests within the repository.

### 4.5 Error Handling

The goal is "map each link only once," not "rewrite all `AppError`s at once":

- Business errors should express the reason for failure, but should not directly determine the HTTP status code.
- Map to `AppError` in the application entry point or in a unified application error transformation.
- The global `error.rs` continues to be responsible for existing HTTP envelopes.
- Existing centralized error transformations can be preserved; avoid redundant implementations in each directory.
- Temporarily keep existing `AppError` in irrelevant modules, and tighten them up gradually during migration.

During migration, do not change error messages, status codes, anonymization rules, 404/500 judgments, or streaming termination semantics.
If security or semantic defects are found, submit a fix and regression tests separately.

### 4.6 Runtime Management

The `runtime/` directory contains implementations for "how to start, supervise, and shut down processes," not model business logic or job rules.

The supervisor has been moved to `runtime/{ai_supervisor,jobsd_supervisor}.rs`, but `services/runtime_gateway.rs` also includes
job execution endpoints, so it cannot be simply moved based on its name. It should be first separated into:

- Stable job start/control capabilities at the higher level.
- In-process or remote execution adapters.
- Child process health, restart, shutdown, and status holders.

In this iteration, the choice between in-process/remote will not be changed, nor will the behavior of "using an external startup sidecar when the supervisor shuts down." Health state instantiation should be independent of the file movement acceptance criteria.

## 5. Migration Checklist

The following lists the source and target paths before migration; the actual completion status is based on Section 6 and acceptance records

| Current Location/Implementation | Target | Timing |
| --- | --- | --- |
| `services/upload_api.rs` | `services/uploads/api.rs` | Initial prototype |
| `services/ai_proxy_api.rs` | `services/ai/api.rs` | Initial prototype |
| `services/ai_proxy.rs` | `services/ai/gateway.rs` | Initial prototype |
| `services/font_api.rs + fonts.rs` | `services/fonts/{api,service}.rs` | Small module batch |
| `services/credentials_api.rs + credentials.rs` | `services/credentials/{api,service}.rs` | Small module batch; do not modify vault |
| `services/agent_calculation_api.rs + agent_calculations.rs` | `services/agent_calculations/{api,service}.rs` | Small module batch |
| `services/glossary_api.rs + glossaries*` | Unified entry point within `services/glossaries/` | Small module batch |
| `services/ai_supervisor.rs + jobsd_supervisor.rs` | Corresponding modules under `runtime/` | Lifecycle batch |
| jobs, library, document_operations, model_requests, etc. | Maintain business ownership; gradually add a unified entry point for each | Complex module batch |

Public document operations and internal document operations will not be merged;
They have different authentication and calling objects, so permission boundaries need to be verified first.

When moving, synchronize the handling of `mod.rs`, `#[path]`, use/re-export, test paths,
architecture check scan range, and related documentation links. It's not enough for the compilation to pass; the checks must also scan the new directories.

## 6. Phased Implementation

### Current Execution Record (2026-09-07)

- The starting point is `main@2f679649`, incorporating fixes for existing AI gateway issues and disconnections. Existing modifications are preserved, and the migration or AI fixes are not being submitted separately at this time. The README for the unrelated pipeline remains unchanged.
- Batch 1: Wiring and Rust API lib validation are complete: 412 passed, 2 ignored. Log: `/tmp/retainpdf-migration-wave1.log`. Architecture checks and 13 rule tests passed.
- Batch 2: Wiring is complete; the extended rules cover new entry points for four small modules, private implementations, and model facades.
- Final Rust workspace: 19 test suites, 709 passed, 0 failed, 4 ignored. Log: `/tmp/retainpdf-migration-final-rust.log`. Architecture checks and 16 rule tests passed.
- Function declarations in the entire `src` directory are sorted and match the pre-migration baseline (65,433 bytes). The merge of the full test regression suite confirms that no test functions were lost due to the migration. `git diff --check` passed.
- No changes were made to Python. Historical fixes for Python are not considered part of this re-validation.
- This run did not restart the current service, call paid models, push, or trigger Actions.

### Batch 0: Baseline and Migration Rules

- [x] ~~Independently record the current AI fix baseline, keeping unrelated worktrees separate.~~ **Not executed, with consequences.**
- [x] Confirm that the modules to be migrated expose public symbols and that all callers are identified.
- [x] Document the list of entry/exit tests, known limitations, and failure baselines.
- [x] Prepare positive and negative examples for architecture checks for the new paths.

Output: The migration starting point is clear, and unverified fixes are not included in the migration commit.

**This batch was not executed as planned, and the consequences are documented (2026-09-08).**

The first item was skipped: The AI gateway fix was not established with a separate baseline first, but was instead advanced in parallel with the directory migration within the same workspace. The result is that `services/ai/gateway.rs` simultaneously represents both "moving `ai_proxy.rs` to a new location" and "changing the configuration to instance ownership + adding `idle_timeout` + API key trimming"—a difference of 65 lines in the original file, 84 lines in the new file, and 127 lines overall. The old file has been deleted, and the new file is not tracked, so even a git rename is not recognized.

Attempting to split this after the fact would require manually recreating an intermediate state file of "moved but not fixed" behavior, which is essentially archeology and cannot be verified to have actually existed. Therefore, the split was abandoned: The Rust-side AI gateway fix is committed along with the migration and is noted in the commit message. The Python side (backend/ai/**) has no dependencies on Rust and has already been submitted separately (commit `725dc5b4`).

Therefore, item 9 of the definition, "all behavior changes are independently documented," does not apply to the AI gateway portion, and this documentation serves as a substitute. In subsequent batches, if parallel behavior fixes occur again, the first item of this batch must be completed first.

### Batch 1: Uploads and AI Template

- [x] Move entry points and gateways as per the table above, and update callers.
- [x] Preserve service instances, capacity, HTTP clients, and configuration lifecycles.
- [x] Prevent private implementations from being inadvertently exposed through new API entry points.
- [x] Ensure that existing architectural constraints cover the new location, and that old path references are zeroed out (the migration table preserves historical mappings).
- [x] Validate shared capacity, cancellation, upload publishing, and AI HTTP/SSE contracts.

Output: These two modules can serve as references for future work. This batch does not adjust default timeouts or business logic.

### Batch 2: Small Module Standardization

- [x] Migrate fonts, credentials, agent calculation, and the glossary one by one.
- [x] First, validate the template, then integrate the small modules and complete the related use cases and full workspace validation.
- [x] Verify test dependencies and collection, preserving the existing minimal `test_support` and avoiding new test-specific private helper dependencies.

Exports: The caller only relies on stable interfaces, and the response and storage behavior remains unchanged.

### Batch 3: Runtime Management Handover

- [x] Clearly define the owners of the supervisor, health check, and shutdown functionalities, and who consumes them: The app/server manages startup and shutdown, the app/state injects AI state functions, and the health_api handles HTTP projection.
- [x] Complete the location migration separately, without rewriting the supervision state machine at the same time; do not move the job control from runtime_gateway.
- [ ] Optional follow-up: If the health status is further instantiated, implement separate submission and cancellation/shutdown testing; this batch will still retain the atomic global state.
- [x] Use temporary services to verify startup, restart, port release, and the absence of lingering child processes: A new jobs real-time HTTP child process test has been added, and the AI startup timeout restart and shutdown tests are retained.

This round of specific verification: `cargo test --locked -p rust_api runtime:: --lib -q`, 3 tests passed;
Architecture checks and 18 merge rules tests passed. The new child process test only runs on Unix.
It uses a temporary directory, a temporary port, and the local Python standard library, and does not call model or operational development services.
Windows child process cleanup has not been verified in this round. Health status instantiation has not been implemented.
The production functions of the two supervisors remain unchanged, and only two unused test state setters have been removed.
Complete Rust workspace regression: 710 passed, 0 failed, 4 ignored, 19 test suites.
Logs: `/tmp/retainpdf-runtime-final-rust.log`.

Exports: Does not change the job execution location, health degradation, and shutdown semantics.

### Batch 4: Complex Business Closure

- [ ] The jobs component should retain the command/query separation, and cross-business orchestration should be clarified first.
- [ ] The library, documentation operations, and model requests should be reviewed separately to avoid overlapping responsibilities.
- [ ] Introduce domain errors only when necessary, and do not replace all error types.
- [ ] Remove transitional export features and update the current architecture documentation.

Exports: The modules involved in this batch meet the same boundary rules; a clear list of items that have not been migrated is available.

#### Batch 4 Preliminary Results (2026-09-07)

The first child job dependency definition has been split: `jobs/creation/context.rs` has been moved to
`jobs/deps/{command,query,replay}.rs`, maintaining the original constructors, fields, and owned/borrowed behavior.
`jobs/facade.rs` has been consolidated into `jobs/facade/mod.rs`, preserving the existing command/query implementation partitioning,
and no additional traits or second-level facades have been introduced. Architecture checks prevent query dependencies from carrying upload/submit/runtime control capabilities.
Cross-domain dependencies between the library and book_projection still need to be addressed in the future and are not considered complete for this round.

First, address the seams between the facade/query/command of `jobs`, and then address the `library_api` and documentation operations.
The current biggest risk is not the file size, but that `library/{ocr,translate}` directly depends on `JobsFacade`,
`book_projection` depends on jobs readiness, and multiple download routes depend on the type exports of jobs.
Therefore, the next round should first extract the stable jobs capability facade and the minimum download/readiness types,
and then move the implementation files; this round will not mechanically split files, nor will it change the job execution location.

## 7. Testing and Acceptance

| Tier | Acceptance Criteria |
| --- | --- |
| Business Testing | Rules, state changes, capacity return, temporary file cleanup; using minimal dependencies |
| HTTP Contract | Methods/paths, authentication, request fields, status codes, complete responses and error envelopes |
| Stream Lifecycle | Initial incremental updates, normal completion, timeout, interruption without spoofing, disconnection releases upstream |
| Runtime Integration | Temporary ports and start/stop within directories; no dependency on currently running services |
| Architecture Check | Correct path forwarding; cross-implementation imports, complete state dependencies, hidden global reads are rejected |

For each batch, at least perform relevant module tests, architecture checks, and `git diff --check`.
Before submitting, run the entire Rust workspace. If Python code is affected, run the corresponding Python test suite.
Record "which tests were executed"; do not use "compilation successful" as a substitute for running acceptance tests.

```sh
python3 backend/api/scripts/check_architecture.py
python3 -m unittest discover -s backend/api/scripts -p test_check_architecture.py -q
PATH="$PWD/backend/.venv/bin:$PATH" cargo test --locked --workspace --no-fail-fast -q
backend/.venv/bin/python -m pytest backend/ai/tests -q
git diff --check
```

The above commands are run from the repository root. Cargo is executed serially by the integration team to avoid multiple agents competing for the same build directory. Testing of real-world models requires separate authorization and is not part of the default migration gate.

The following behaviors must be maintained:

- The three upload endpoints share capacity; when releasing, do not prematurely release parsing permissions that are still in progress.
- After successful upload and documentation publication, subsequent failures to create a job must not delete already published files.
- After the SSE has sent the response header, interruptions must not be disguised as normal completion or rewritten as another HTTP status.
- HTTP disconnections only cancel the associated request and do not affect other concurrent requests.
- The credentials referencing `runtime-config`, revision conflicts, and controlled restart semantics remain unchanged.

## 8. Parallel Collaboration and Submission Strategy

This round uses 4 sub-agents and one main agent, with no overlapping file ownership:

1. Business A: First-round uploads; second-round fonts and Agent calculations, including internal module tests.
2. Business B: First-round AI Rust gateway; second-round credentials and a glossary, including internal module tests.
3. Test C: `api_tests/` and `test_support/`, verifying input/output examples, cross-reviewing.
4. Architecture D: Architecture check scripts, positive and negative tests, and migration/directory documentation.
5. Main agent: `app/routes`, public declarations, other business callers, and shared assembly tests, serial Cargo verification.

Each round starts by handing over public symbols and pending call points, followed by integration by the main agent; the second round only begins after the first round of acceptance tests is passed.

Clearly define file ownership and endpoint signatures before starting; everyone retains the right to modify others' work.
Shared assembly files cannot be edited simultaneously by multiple workers. Migration and behavior fixes should be submitted separately.

Temporary compatibility exports are only for inter-batch bridging: they must clearly state the caller, the batch to be deleted, and the check rules. The internal implementation should not be permanently exposed through compatibility layers. Pure repository internal path changes should be completed within the same batch.

This plan does not authorize commit, push, restart running backends, or modify CI;
These actions are executed with user authorization for each instance.

## 9. Rollback and Completion Definition

Each batch is considered a rollback unit based on an independent submission

- Unreleased modifications are reverted based on the confirmed file scope; they should not affect unrelated working trees.
- Published migrations prioritize reverse commits and should not force-push or overwrite the shared main history.
- When rolling back production modules, ensure that corresponding rollbacks are performed for assemblies, test paths, and architecture scan adjustments.
- Since no data migration is planned, there should be no database recovery steps required. If schema/data migration is necessary, the process should be paused and a separate plan established.

The migration is considered complete when:

- [ ] All modules listed in this plan have been migrated, or the reasons for any delays are clearly documented.
- [ ] Ownership of routing entry points, cross-service endpoint, and shared resources can be directly identified from the code.
- [ ] There are no remnants of old paths, no indefinite compatibility layers, or any attempts to bypass architecture checks using aliases.
- [ ] The entry and exit contracts have not changed; any behavioral changes are documented separately.
- [ ] Each batch has verification records; any unrelated failures have not been hidden.
- [ ] The current architecture documentation is consistent with the code, and then this document can be marked as complete and linked to the acceptance records.

## 10. Related Documents

- [Engineering Plan Index](README.md)
- [Rust API Architecture Entry Point](../../core/rust_api/README.md)
- [Rust API Implementation Documentation](../../../backend/api/docs/README.md)
- [Record of Existing Repository Responsibility Migration](../reports/repository-layout-migration.md)

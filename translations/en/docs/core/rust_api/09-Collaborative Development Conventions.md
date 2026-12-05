> English translation of [docs/core/rust_api/09-协同开发约定.md](../../../../../docs/core/rust_api/09-协同开发约定.md). The Chinese original is authoritative.

# Collaborative Development Guidelines

This document outlines boundary agreements for collaborative backend development, rather than serving as an API documentation.

The goal is simple:

- When multiple developers work on `backend/api` simultaneously, ensure that each developer works on their assigned areas, avoids stepping on each other's toes, and prevents the codebase from becoming disorganized.

## 1. Module Responsibilities

The current default collaboration boundaries are as follows:

In this document, `services/<domain>/…`, `job_runner/*`, and `models/*` represent logical paths. The actual code resides in separate packages: `services/<domain>` is located in `backend/packages/retainpdf-<domain>/src`, `job_runner` is in `backend/packages/retainpdf-runner`, and `models` is in `backend/packages/retainpdf-core`.

- `routes/*`
  - Only acts as an HTTP adapter.
  - Responsible for request parsing, authentication, entry point, and response packaging.
  - Not responsible for business logic aggregation or directly constructing job commands.
- `services/jobs/*`
  - Responsible for the business logic within the task domain.
  - Includes query processing, presentation, creation, and control.
  - This is the primary area for most business logic changes.
- `services/jobs/lifecycle/snapshot_factory.rs`
  - Responsible for job snapshot/command assembly.
- `services/jobs/lifecycle/launcher.rs`
  - Responsible for job persistence and execution launch.
- `services/jobs/runtime_gateway.rs`
  - Provides a gateway for services to access runtime capabilities.
- `job_runner/*`
  - Responsible for runtime execution.
  - Includes queuing, cancellation, process startup, OCR subtask integration, and render/translate execution chains.
- `models/*`
  - Contains only DTOs, input/output models, and persistence models.
  - No new business orchestration or file system reading logic should be added here.

## 2. Dependency Rules

Default dependency direction:

- `routes -> services -> job_snapshot_factory / job_launcher / runtime_gateway / db`
- `job_runner -> db / config / runtime state`
- `models` should not have reverse dependencies on `routes` or `services`.

Defaults that are prohibited:

- Writing complex business logic directly within `routes`.
- Introducing file reading or failure diagnosis aggregation logic in return types (e.g., view packages `views/`, file packages `artifacts/links_view.rs`).
- Direct use of `AppState` in helper functions.

## 3. `AppState` Usage Guidelines

Places where `AppState` is allowed:

- Route entry points
- Lifecycle entry points
- Runtime modules that genuinely need to coordinate cancellation, execution slots, and process startup.

Prioritize reducing dependencies:

- Command construction
- Snapshot assembly
- Upload validation and storage
- Read-only view aggregation
- Helpers that only perform database operations/event logging.

If a function only requires the following resources, do not pass `AppState`:

- `&Db`
- `&AppConfig`
- `&Path`
- `&RwLock<HashSet<String>>`
- `&Arc<Semaphore>`

## 4. Rules for New Feature Implementation

When multiple developers are collaborating, first determine which type of feature is being implemented, and then implement the code accordingly:

- Adding query fields, detail displays, or product views:
  - Prioritize modifying `services/jobs/presentation` or the corresponding class in `services/jobs/<class>/queries.rs`.
- Adding creation parameters, submission processes, or bundling logic:
  - Prioritize modifying `services/jobs/lifecycle/creation`.
- Adding execution phases, subtask integration, or cancellation semantics:
  - Prioritize modifying `job_runner/*`.
- Adding common response fields or input fields:
  - Modify `models/*`.
- Only HTTP input/output parameters change:
  - Modify `routes/*`, but try to avoid placing business logic within the route.

## 5. Common Anti-Patterns

The following are common ways to create a disorganized codebase when collaborating:

- Reading the database, assembling views, assembling commands, or making file system decisions directly within a route.
- Writing HTTP-specific logic directly within the `services` layer.
  - For example, directly handling headers, multipart requests, or responses.
- Adding new `AppState` passthrough helpers within submodules of `job_runner`.
- Adding "convenience" file reading aggregation logic within `models`.
- Combining multiple responsibilities into a single, monolithic function to save time.

## 6. Minimum Checks Before Committing

If you modify `backend/api`, you must perform at least the relevant checks below before committing (commands are executed from the root of the repository):

- `cargo check --manifest-path backend/api/Cargo.toml --quiet`
- If you modified `creation / job_snapshot_factory / job_launcher`: add corresponding service tests.
- If you modified `process runner / lifecycle`: add corresponding runner tests.
- If you modified `query / presentation`: add corresponding query or presentation tests.

If a change causes a lower-level helper to directly depend on `AppState`, you should explain in the code review why this is necessary.
> English translation of [docs/core/backend/ARCHITECTURE.md](../../../../../docs/core/backend/ARCHITECTURE.md). The Chinese original is authoritative.

# RetainPDF Backend Architecture

> Current snapshot: 2026-09-14. This document describes the current `backend/` backend. See [ADR-0005](../../adr/0005-shell-and-backends.md) for the decision-making process behind the architecture split.

## Deployment Boundaries

RetainPDF is designed for local desktop and self-hosted Docker deployments and is not microservice-based. The code is decoupled through clear package, crate, process, and protocol boundaries, with persistent state managed centrally within a single backend data root.

```text
frontend/web or frontend/desktop
  └─ rust_api
       ├─ :41000  Full HTTP API, downloads, SSE, health and readiness checks
       ├─ :42000  /health and /ready endpoints only
       ├─ retain-jobsd :41002 (remote mode, localhost only, optional supervision)
       │    └─ Python pipeline workers
```

(RetainPDF's own AI service `retainpdf-ai :41100` was removed on 2026-11-03. Only the AI features of Studio remain in the product.)

The default Rust configuration uses an in-process jobs runtime and disables jobsd supervision. The main development entry point, `python3 ops/development/dev_stack.py`, explicitly selects `remote + supervised` mode, where `rust_api` supervises `jobsd`. The default Docker image uses an in-process jobs runtime unless explicitly enabled by the deployer.

| Deployment Mode | Jobs Runtime | Description |
|---|---|---|
| Running `rust_api` directly | Default in-process | Can be changed via environment variables |
| `ops/development/dev_stack.py` | remote, Rust supervises jobsd | The current main development entry point |
| Packaging with Electron | remote, Rust supervises jobsd | Configuration is injected during the packaging process for the desktop main application |
| `ops/deployment/docker/backend/Dockerfile.app` | Default in-process | The jobs binary is included, but not started by default |

The `/health` endpoint always provides diagnostic information, while `/ready` only lists database and "supervised" sub-services as required components. Port 41002 must remain on the localhost address. Any API deployment outside of localhost must explicitly configure strong random `RUST_API_KEYS`; the default keys from the development launcher cannot be used.

## Modules and Responsibilities

| Directory | Responsibility |
|---|---|
| `backend/api/` | Rust HTTP API, persistence, task orchestration, recovery, downloads, and security boundaries |
| `backend/packages/retainpdf-core/` | Configuration, common models, paths, and error handling contracts |
| `database/retainpdf-db/` | SQLite persistence ( `retainpdf-data` re-exports as `db`)|
| `backend/packages/retainpdf-data/` | OCR provider, worker commands, credentials, and persistent adaptation for product reading |
| `backend/packages/retainpdf-<domain>/` | 8 domain packages (accounts, files, glossaries, ingest, jobs, library, platform, providers) and the shared base `retainpdf-api-base`; `backend/api`'s `src/services/mod.rs` only handles connecting these packages |
| `backend/packages/retainpdf-runner/` | Worker lifecycle and pipeline execution state machine |
| `backend/jobs/` | Optional standalone jobs runtime process |
| `backend/packages/retainpdf-proc/` | Process groups and OS process utilities |
| `backend/pipeline/` | OCR normalization, translation, repair, rendering, and PDF processing |
| `backend/config/` | Rust/Python shared provider configuration |
| `backend/contracts/` | Schema definitions used by independent backend packages |

The main crate exposes lower-level crates through a facade to maintain compatibility and ensure unidirectional dependencies. Architectural gates are located in `backend/api/scripts/check_architecture.py` and `backend/pipeline/devtools/check_pipeline_architecture.py`.

## State Ownership

The API maintains a modular monolith: read models (`JobQueries`) only depend on the database and data root, commands are still handled by `JobsFacade`; `JobDownloads` independently holds the capabilities required for downloads and product generation. Synchronous read operations are bounded by a `QueryExecution` pool, and downloads use a separate scheduler. This only reduces in-process dependencies, without introducing microservices or message brokers.

Ordinary/OCR event queries use SQLite-rebuildable projections, source checkpoints, and cursor v2; its delivery sequence does not equal the original event sequence, nor the translation SSE sequence. Protocol, retention policies, and collaboration requirements are detailed in [Event v2](../api/event-feed-v2.md).

- The Rust backend is the authoritative source for document, credential, job, pipeline attempt/unit state (the conversation and document operation tables previously used by AI are no longer accessible via services).
- In remote mode, the API shell and `jobsd` access SQLite through the same `retainpdf-data` data layer; the browser cannot directly write to the database.
- Pipeline workers emit constrained events upon generation of artifacts and checkpoints; Rust manages lifecycle, attempts, generations, units, and event projections.
- SSE and similar notifications are refresh hints. After reconnecting, the consumer must re-read the task or committed translation snapshot from Rust.
- Page translations are only visible when the checkpoint file hash matches the durable committed unit; worker memory, uncommitted files, and model token streams are not recoverable states.

### Data Root Layout

`RUST_API_DATA_ROOT` is the common root for persistent data. The development launcher defaults to the repository root (`data/`), Docker uses `/data`, and the desktop application uses the application data directory; the `backend/` directory within the repository does not contain persistent data.

| Path | Owner and Semantics |
|---|---|
| `db/jobs.db` | Rust/retainpdf-data's authoritative SQLite state; remote `jobsd` accesses the same library via WAL |
| `jobs/<job_id>/` | Stage specifications, provider snapshots, checkpoints, and published artifacts |
| `uploads/`, `downloads/` | Managed inputs and derived downloads |
| `secrets/credentials.json` | Credentials vault managed by Rust; located outside the SQLite database and requires restricted permissions, with no plaintext display. The file format (version, size limit, numbering rules, pre-read security checks) is defined only in `retainpdf-data::credentials` and used by the task runtime for reading keys and the API credential service for writing |

Restoring requires the database state and matching job/checkpoint files, so backups or migrations must cover the entire data root and cannot simply copy `jobs.db`.

Multi-device synchronization (`retainpdf-data::sync`; application service in the platform package `retainpdf-platform`'s `sync`, scheduled by `rust_api`, configured in "Settings -> Sync", interface see `docs/api/09-sync`) exchanges the library using a "sync folder" (a directory synchronized by a cloud client or WebDAV) without requiring any service to run on either end. The unit of synchronization is an entity: uploads, books (including title status and title suggestions), collections, collection members, favorites, completed tasks (rows + product registration + pipeline records + events + files; rendering intermediate files and Word downloads are not included, but the formatting checklist required for reading pages is included), glossaries, favorite screenshots, AI conversations (including messages; the conversation progress bar is not included), AI computations, and AI document modifications and versions. Triggers are added to tables v17 and v19 to record any process writes to the database in `sync_dirty`, and business code does not need to notify synchronization; increase `SYNC_SEED_VERSIONS` when adding new types, and devices that have already started synchronization will register the old content of that type. The maintenance of the synchronization folder (format 3, `sync/maintain.rs`): each device merges changes into the last record for each entity and registers `base` at most once per day - unused packages are deactivated after 7 days and repackaged if half are not used; the state of maintenance for each device is in `devices/<device_id>/state.json`, read once every ten minutes. The merge is based on fields: each field has a mixed logical clock, with the new one winning; deletions also have a clock, so they will not be resurrected by old changes. The format and rules are in `backend/packages/retainpdf-data/src/sync.rs`; use `cargo run -p retainpdf-data --example sync_cycle -- <data directory> <sync folder>` for debugging.

Database backups (`retainpdf_db::db::backup`; scheduled in the platform package `retainpdf-platform`'s `backup`, interface see `docs/api/10-backup`): a daily `VACUUM INTO` snapshot is placed in `<data directory>/backups/db/`, compressed with gzip, and retained for each type; a copy is automatically created before structure upgrades (during the first connection and when the version is lagging). To restore, use the online backup interface of SQLite to write the entire library into the currently used library, without needing to restart; before restoring, save a copy, reject if there are running tasks, and reset the synchronization ledger to "re-add with old data" during downtime.

This boundary allows the API shell to restart without terminating the worker in the remote `jobsd`, and allows the service to restart and recover from durable attempts/units and matching translation checkpoints. Uncommitted model outputs will not be masqueraded as completed states; remote provider requests that are in an uncertain state still require explicit disambiguation and cannot be automatically re-submitted.

## Protocol Truths

| Boundary | Protocol Truths | Key Gates |
|---|---|---|
| Web/desktop ↔ Rust API | `docs/api/` (external API documentation; internal design in `docs/core/api/`) | Rust API contract tests, frontend API tests |
| Monorepo wire DTO | `contracts/*.schema.json` | `npm --prefix contracts test` |
| Independent backend schema mirror | `backend/contracts/*.schema.json` | `python3 backend/contracts/check_parity.py --require-upstream` |
| Rust ↔ jobsd | `jobs-control.v1.schema.json` | shell/jobsd dual-end contract lock |
| Rust ↔ pipeline stdout | `pipeline-stdout.v1.schema.json` | retainpdf-runner and pipeline dual-end contract tests |
| Rust ↔ pipeline stage input | Versioned stage specifications and corresponding Rust/Python models | Stage-spec checks and worker tests |
| Paddle raw ↔ `document.v1` | [PaddleOCR official layout labels and normalization baseline](../paddle_ocr_api/layout-labels.md) | Adapter mapping, normalization reports, and full-label contract tests |
| MinerU raw ↔ `document.v1` | [MinerU official output types and normalization baseline](../../reference/mineru_api/output-types.md) | Block/span directory, de-duplication of levels, bbox, and adapter contracts tests |

When modifying a schema, update `contracts` first, synchronize the `backend/contracts` mirror, and then ensure that all producer, consumer, and parity gates pass. API details cannot be inferred solely from the schema; paths, authentication, errors, recovery, and download behavior are governed by the Rust API specification and implementation contract tests.

## AI Module Boundaries (Removed)

This section was removed on 2026-11-03 along with RetainPDF's own AI service. Only the AI features of Studio remain in the product.

## Current Verification Commands

Run from the repository root:

```bash
python3 backend/api/scripts/check_architecture.py
uv run --project backend --locked --all-extras cargo test --locked --workspace
PYTHONPATH=backend/pipeline uv run --project backend python backend/pipeline/devtools/check_pipeline_architecture.py
uv run --project backend python -m pytest backend/pipeline/devtools/tests -q
python3 backend/contracts/check_parity.py --require-upstream
npm --prefix contracts test
```

The fixed test count is not a contract, and the documentation only records the suites that should be executed. Live OCR/translation/Agent validations requiring real provider credentials must be reported separately and cannot be replaced with offline unit tests.
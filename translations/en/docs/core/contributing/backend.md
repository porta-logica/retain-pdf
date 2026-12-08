> English translation of [docs/core/contributing/backend.md](../../../../../docs/core/contributing/backend.md). The Chinese original is authoritative.

# Rust API Contribution Guide

## Package Names

Starting October 17, 2026, all Rust packages will be named `retainpdf-*`, following the same convention as Python's `retainpdf-math` and `retainpdf-pipeline`.
The directory names under `backend/packages/` and `database/` represent the package names. The application directories (`backend/api`, `backend/jobs`, `backend/cli`) and executable file names have not been changed:

| Directory         | Package Name (`cargo -p`) | Crate Name (`use`) | Executable   |
|-------------------|---------------------------|--------------------|---------------|
| `backend/api`    | `retainpdf-api`           | `retainpdf_api`    | `rust_api`    |
| `backend/packages/retainpdf-api-base` | `retainpdf-api-base`      | `retainpdf_api_base` |               |
| `backend/packages/retainpdf-accounts`  | `retainpdf-accounts`      | `retainpdf_accounts` |               |
| `backend/packages/retainpdf-files`     | `retainpdf-files`        | `retainpdf_files`    |               |
| `backend/packages/retainpdf-glossaries`| `retainpdf-glossaries`   | `retainpdf_glossaries`|               |
| `backend/packages/retainpdf-ingest`    | `retainpdf-ingest`       | `retainpdf_ingest`    |               |
| `backend/packages/retainpdf-jobs`      | `retainpdf-jobs`         | `retainpdf_jobs`      |               |
| `backend/packages/retainpdf-library`   | `retainpdf-library`      | `retainpdf_library`    |               |
| `backend/packages/retainpdf-platform`  | `retainpdf-platform`     | `retainpdf_platform`    |               |
| `backend/packages/retainpdf-providers` | `retainpdf-providers`    | `retainpdf_providers`    |               |
| `backend/packages/retainpdf-core`      | `retainpdf-core`         | `retainpdf_core`      |               |
| `backend/packages/retainpdf-data`      | `retainpdf-data`         | `retainpdf_data`      |               |
| `database/retainpdf-db`              | `retainpdf-db`           | `retainpdf_db`        |               |
| `backend/packages/retainpdf-config`   | `retainpdf-config`       | `retainpdf_config`    |               |
| `backend/packages/retainpdf-proc`     | `retainpdf-proc`         | `retainpdf_proc`      |               |
| `backend/packages/retainpdf-runner`   | `retainpdf-runner`       | `retainpdf_runner`    |               |
| `backend/jobs`                     | `retainpdf-runnerd`      |                       | `retain-jobsd`|
| `backend/cli`                      | `retainpdf-cli`           |                       | `retainpdf`   |
| `backend/relay` | `retainpdf-relay` | `retainpdf_relay` | `retainpdf-relay` |

`backend/relay` (created 2026-11-27) is a relay service that sells translation per page. It is deployed separately on an overseas server, is not part of the desktop installer, and does not depend on rust_api or the other packages; see [`backend/relay/README.md`](../../../../../backend/relay/README.md).

The Python translation agent package is `retainpdf-translation-agent` (`backend/translation-agent`, created on October 29, 2026). It translates entire pages at once, performs block-wise validation, and adheres to requirements for rearrangement agents. It uses only standard libraries. The test system is located at `backend/pipeline/devtools/agent_lab/`. A separate `retainpdf-layout-agent` will be created for future rearrangement agents.
When the task uses `translation.engine=agent`, it's called by the connector `retainpdf_translation_agent_engine/agent_flow.py` (see [Translation Layer Explanation](../python/translation.md)). The runtime image also includes it. On November 20, 2026, the connector was moved from the translation package to this package (previously, the translation package depended on the agent package; now, the connector depends on the translation package, so install `retainpdf-translation-agent[engine]`). The core still only uses standard libraries.
The Python standard translation engine package is `retainpdf-translation-classic` (`backend/translation-classic`, split from the translation package on November 20, 2026). It translates in batches, performs block-wise translation, includes fallback mechanisms, pre-processing, refinement, and editorial processes. It has the same directory structure as the translation package, depends on the translation package, and the translation package is lazily loaded by the engine registration table `workflow/engines.py` and is not imported directly.
The refined translation before rendering is taken from `retainpdf_translation_classic.public`.
The Python table agent package is `retainpdf-table-agent` (`backend/table-agent`, split from the standard translation engine package on November 25, 2026). It uses a limited loop for each table, performs cell-by-cell validation, and preserves the original text for incomplete tables. The core `retainpdf_table_agent` uses only standard libraries (the prompts are also in the package). The connector `retainpdf_table_agent_engine` calls the translation base model. The table translation stage in the pipeline (`retainpdf_pipeline/translate/tables_stage.py`) directly imports both of these.
The Python package for the reading page question agent is `retainpdf-ask-agent` (`backend/ask-agent`, created on November 25, 2026). It uses stdio for ACP communication, and the backend ACP bridge uses `python -m retainpdf_ask_agent`. The core uses only standard libraries, and the connector `retainpdf_ask_agent_engine` handles three types of streaming requests (the request body uses the translation base's `model_wire`).
The Python package for the table of contents agent is `retainpdf-toc-agent` (`backend/toc-agent`, created on November 25, 2026). It translates the entire table of contents at once and checks each entry. The translated name is linked to the corresponding title in the document. This "pre-translated" table of contents is provided to the translation engine (the table of contents and the main text are identical, and these blocks no longer trigger requests). The core `retainpdf_toc_agent` uses only standard libraries, and the connector `retainpdf_toc_agent_engine` calls the translation base model and retrieves entries and titles from `document.v1`. The pipeline `translate/toc_stage.py` passes this to the translation request when `translation.toc=agent`, and the base `workflow/fixed_translations.py` runs it during plan creation and domain identification.
The Rust base package `retainpdf-api-base` and the Python base package `retainpdf-base` (`backend/base`, created when the translation package was split) are different. `retainpdf-api-base` (created on October 16, 2026) is the base for all domain packages in the API:
It includes error types (`AppError`) and the ability to load jobs by ID (`job_loading`), located in the `services` subdirectory.

## Layering

Default dependency direction:

```text
rust_api app/router -> routes -> services (facades for 8 domain packages)
domain packages (retainpdf-jobs, etc.) -> retainpdf-api-base + retainpdf-core + retainpdf-data (job packages also use retainpdf-runner and retainpdf-proc)
retainpdf-runner -> retainpdf-core + retainpdf-data + retainpdf-proc
retain-jobsd -> retainpdf-runner + retainpdf-data
```

Basic rules:

- `src/app/router/*` is only for routing. `src/routes/*` is only for HTTP adapters, extractors, and response wrappers.
- Application use cases, facades, and security projections are placed in the 8 domain packages (`backend/packages/retainpdf-<domain>`); `src/services/mod.rs` simply connects them into `crate::services::<domain>`, and they do not directly own the worker lifecycle.
- `backend/packages/retainpdf-core` only contains domain types, configurations, and stable DTOs that are used across crates. It does not have reverse dependencies on HTTP, SQLite, or the runner.
- `database/retainpdf-db` owns SQLite (`retainpdf-data` re-exports it as `db`); `backend/packages/retainpdf-data` owns artifact/credential reading, worker commands, and provider data boundaries.
- `backend/packages/retainpdf-runner` owns the queue, stage orchestration, process launching, cancellation, OCR dispatch, and recovery.
- `backend/packages/retainpdf-proc` only provides generic, safe, low-level primitives for subprocesses; `retain-jobsd` is the independent job supervision entry point.
- Avoid passing `AppState` to helper functions that only need `Db`, `AppConfig`, `Path`, or a semaphore.

See [Rust API Collaboration Development Guidelines](../rust_api/09-Collaborative%20Development%20Conventions.md) for more detailed rules.

## API Changes

- When adding new public API fields, use stable views/models. Do not directly expose internal `JobSnapshot` fields.
- When adding or changing interfaces, events, product manifests, reader metadata, diagnostics, or resume behavior, update the [API documentation](../api/index.md) or the corresponding rust_api documentation.
- API responses should prioritize output from the view/projection layer. Avoid temporarily assembling JSON in the route.
- For frontend-dependent interfaces such as downloads, previews, Range, ETag, and reader regions, maintain field stability and backward compatibility.
- When changing shared protocol specifications, update `backend/contracts`, `contracts`, and producer/consumer contract tests simultaneously.
- Use only `credential_ref` for public credentials. Raw secrets should not appear in responses, logs, events, or stage specifications.

## Common Checks

```bash
BACKEND_ROOT="$(python3 .github/scripts/resolve_backend_source.py --print-path)"
cargo fmt --manifest-path "$BACKEND_ROOT/api/Cargo.toml" --check
cargo test --locked --workspace --manifest-path "$BACKEND_ROOT/api/Cargo.toml"
python3 "$BACKEND_ROOT/api/scripts/check_architecture.py"
```

The backend is a self-contained package within the product repository. See [Embedded Backend Package](./backend-package.md) for path and validation rules.

## PR Description

PRs that involve the Rust API must include:

- Which endpoints or internal services are affected.
- Whether the job, artifact, reader, library, resume, or diagnostics contracts are changed.
- Whether the frontend, desktop, or API documentation needs to be updated.
- Which Rust checks have been run, and the reason if any checks were not run.
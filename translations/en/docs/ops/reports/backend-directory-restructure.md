> English translation of [docs/ops/reports/backend-directory-restructure.md](../../../../../docs/ops/reports/backend-directory-restructure.md). The Chinese original is authoritative.

# Backend Directory Migration History

> Status: Completed. This document records historical migrations and no longer considers the old `backend/` path as the primary location for executable documentation.
> The current root directory for the backend source code is `services/`, and the repository root's `backend-package.json` also declares this boundary with `"source_path": "services"`.

## Current Directory Structure

```text
services/
  api/          # Rust HTTP API, authoritative state for SQLite, jobsd and worker orchestration.
  ai/           # Python AI question answering and Agent runtime.
  pipeline/     # OCR, translation, typesetting, and checkpoint producers.
  contracts/    # Schema definitions for backend packages that can be extracted.
  config/       # Shared runtime configuration for the backend.
  fonts/        # Rendering fonts.
  docker/       # Container build and orchestration.
  scripts/      # Backend development/operations entry points.
  testdata/     # Golden job fixtures that can be distributed with standalone backend packages.
```

The root directory `backend/` is no longer the root of the backend source code. Any remaining content within it should be considered historical compatibility data or legacy test entry points. New code, commands, and documentation should not continue to use it as the current implementation location.

## Historical Path Mapping

| Historical Path      | Current Path        |
|----------------------|---------------------|
| `backend/rust_api/` | `backend/api/`      |
| `backend/ai_service/`| `backend/ai/`       |
| `backend/pipeline/` | `backend/pipeline/` |
| `backend/contracts/`| `backend/contracts/`|
| `backend/config/`   | `backend/config/`   |
| `backend/fonts/`    | `resources/fonts/`  |

Some Rust, desktop, or container orchestration code may still recognize the old paths for reading legacy installations or packaged artifacts. These are compatibility layers and do not change the fact that `services/` is the current and correct location. They should not be duplicated in new implementations.

## Current Boundaries

- `backend/api/` is the authoritative source for documentation, jobs, credentials, pipeline attempts/units, operation candidates, and commit states.
- `backend/ai/` is responsible for session orchestration and runtime adaptation, persisting state through the Rust API. It should not establish a second set of documentation or operation truths.
- `backend/pipeline/` generates OCR/translation/typesetting artifacts and checkpoints. Only the state of durable commits is available for recovery or real-time display.
- `contracts/*.schema.json` represents the upstream schema definitions for the monorepo; `backend/contracts/*.schema.json` is a byte-for-byte mirror for backend packages that can be extracted.

## Acceptance Commands

Run from the repository root:

```bash
python3 backend/api/scripts/check_architecture.py
cargo test --locked --workspace --manifest-path backend/api/Cargo.toml
PYTHONPATH=backend/pipeline uv run --project backend \
  python backend/pipeline/devtools/check_pipeline_architecture.py
uv run --project backend python -m pytest backend/ai/tests \
  backend/pipeline/devtools/tests -q
python3 backend/contracts/check_parity.py --require-upstream
npm --prefix contracts test
```

The number of tests may vary with code changes. Acceptance is based on the exit status of the commands and the details of any failures, not a historical fixed count.
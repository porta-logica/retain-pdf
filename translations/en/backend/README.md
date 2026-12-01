> English translation of [backend/README.md](../../../../../backend/README.md). The Chinese original is authoritative.

# RetainPDF backend workspace

The `backend/` directory contains the backend services and shared implementation. The Rust workspace is rooted at the repository root, while Python is rooted here. Source archives preserve the necessary root manifests, database, and resources alongside this directory.

The workspace includes:

- `api/`: Rust HTTP API.
- `jobs/`: Rust job process entry point.
- `packages/`: Shared Rust crates for the backend.
- `pipeline/`: Python OCR, translation, and rendering package.
- `config/`: Runtime configuration shared by Rust and Python.
- `contracts/`: JSON contract mirror and monorepo parity check.

Shared fonts are located in `../resources/fonts`, database code in `../database`, deployment tools in `../ops`, and project-level fixtures and smoke tests in `../tests`. Module-specific tests and tools remain with their respective owners.

## Starting the backend locally

From the monorepo root, the launcher prepares the locked Python environment and Rust binaries, starts `rust_api`, and lets Rust supervise the job processes:

```bash
python3 ops/development/dev_stack.py
```

For the default loopback launch, the script injects a development key when `RUST_API_KEYS` is not set.  Set an explicit, non-default key before using `--host 0.0.0.0` or any other non-loopback bind address; both the launcher and Rust reject the default development key on non-loopback listeners.

Explicit values for `RUST_API_KEYS`, `RUST_API_SIMPLE_PORT`, and `RUST_API_MAX_RUNNING_JOBS` override the `api/auth.local.json` file. The launcher sets the key and listener ports explicitly (including its loopback development default); use `RUST_API_KEYS` to select a different key. When these environment variables are absent, raw Rust launches still use the local file.

Startup succeeds only after `http://127.0.0.1:41000/ready` indicates that the database and supervised services are ready. `Ctrl+C` stops the entire process tree. Use `--no-sync --no-build` for a prepared checkout, or `--prepare-only` to install/build without starting services.

The launcher uses the full API on port `41000`, the internal jobs service on loopback port `41002`, and the second listener on port `42000` (which serves only `/health` and `/ready`). Raw Rust configurations default to in-process jobs and disabled child supervision; the launcher explicitly selects `remote + supervised` for the complete development stack.

(Deleted: RetainPDF's own AI services (FX / OpenAI-compatible runtime, Agent end-to-end tools) were removed on 2026-11-03, with only the AI features of Studio remaining.)

`/health` is a liveness/diagnostic endpoint. `/ready` is the startup gate for the database and locally supervised backend components. The legacy `backend/api/scripts/dev-remote.sh` entry point forwards to the same launcher.

## Local verification

Run Python commands from this directory, or pass `--project backend` from the monorepo root:

```bash
uv sync --locked --all-extras
uv run retainpdf-pipeline --help
uv run python -c "import retainpdf_pipeline"
uv run cargo test --locked --workspace --manifest-path ../Cargo.toml
python3 api/scripts/check_architecture.py
PYTHONPATH=pipeline uv run python pipeline/devtools/check_pipeline_architecture.py
uv run python -m pytest pipeline/devtools/tests -q
```

Rust integration tests launch Python helpers and therefore require the locked Python environment in the `PATH`. From the monorepo root, `npm run test:api` sets this up using `uv run --locked --all-extras`.

From the monorepo root, the extraction smoke test builds a clean Git snapshot of the explicit backend delivery file set and verifies that it does not import source files from the parent checkout:

```bash
python3 ops/release/check_standalone.py
python3 backend/contracts/check_parity.py --require-upstream
```

Contracts use the local `contracts/` mirror. Golden regression data is located in `../tests/fixtures/golden-jobs`. Standalone validation verifies the archive without accessing the original checkout.

## Backend container

Build the backend image from the repository root as a Docker context:

```bash
docker build -f ops/deployment/docker/backend/Dockerfile.app -t retainpdf-app:local .
```

The image contains `rust_api`, `retain-jobsd`, and the Python pipeline. (The Python AI services and the `retainpdf-agent` command-line tool included in the image were removed on 2026-11-03, along with the `/api/v1/ai/*` endpoints.)
The current container leaves the jobs runtime in its default in-process mode; the included `retain-jobsd` binary is used only when the deployment configuration explicitly selects remote jobs mode and supervision.

## Durable state ownership

The Rust backend manages durable documents, credentials, job state, and pipeline state. Pipeline workers manage artifact and checkpoint file creation; Rust records lifecycle information, attempts, units, and events. Frontends treat Rust projections as the source of truth and use SSE events only as refresh hints. (The tables for AI conversations and PDF document operations remain in the database, but the services that read and write them were removed on 2026-11-03 along with the AI services.)

## Runtime data root

`RUST_API_DATA_ROOT` is the single runtime storage root. The development launcher defaults it to the product-level `data/` directory; the container uses `/data`; and desktop packaging provides its application-data directory. The important subdirectories are:

- `db/jobs.db`: SQLite database for documents, jobs, and pipeline attempts/units/events. (The tables for AI conversations and document operations are no longer present.)
- `jobs/<job_id>/`: Stage specifications, provider snapshots, checkpoints, and published artifacts.
- `uploads/` and `downloads/`: Managed ingress and derived downloads.
- `secrets/credentials.json`: The Rust-owned credential vault, stored outside the SQLite database with restrictive file permissions and never returned as plaintext.

Do not consider `services/data/` or a worker's memory as authoritative runtime locations. Recovery and live views may expose only committed database state and matching durable checkpoint files.

## Source archive

Create a provenance-stamped archive containing only the tracked backend tree:

```bash
python3 scripts/build_source_archive.py
```

This command refuses to create an archive from a dirty tracked backend state by default, validates the archive layout, embeds `SOURCE.json` with the Git revision and services tree hash, and writes a matching `.sha256` sidecar file.
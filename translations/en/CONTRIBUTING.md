> English translation of [CONTRIBUTING.md](../../../../../CONTRIBUTING.md). The Chinese original is authoritative.

# Contribution Guidelines

Thank you for your interest in contributing to RetainPDF. This project includes a Rust API, a database, a Python OCR/translation/rendering pipeline, a static frontend, a desktop application, and Docker deployments. When contributing, it's crucial to have clear boundaries, verifiable changes, and reproducible issues.

## Areas of Contribution

- **Frontend and Desktop:** Task status, side-by-side reading, terminology UI, download experience, and Electron bundle synchronization.
- **Rust API:** Task management, library interfaces, artifact download, event streams, a reader component, breakpoint recovery, and permission boundaries.
- **Database and Persistence:** Job/artifact/event/glossary records, schema compatibility, data recovery, and storage paths.
- **Python Pipeline:** OCR normalization, translation consistency, formula preservation, rendering, PDF processing, and failure diagnosis.
- **Quality Assurance:** Real-world sample regression testing, boundary case testing, fixture creation, automated scripts, performance benchmarks, and acceptance checklists.
- **AI-Assisted Development:** Utilize Codex or Claude Code to break down tasks based on project boundaries, generate tests, conduct code reviews, and update documentation.
- **Docker, CI, Documentation, and Release Processes:** Contributing to these areas is also welcome.

## Sub-Documents

- [Frontend and Desktop Contribution Guide](docs/core/contributing/frontend.md)
- [Rust API Contribution Guide](docs/core/contributing/backend.md)
- [Database and Persistence Contribution Guide](docs/core/contributing/database.md)
- [Python Pipeline Contribution Guide](docs/core/contributing/python-pipeline.md)
- [Embedded Backend Package](docs/core/contributing/backend-package.md)
- [Testing Contribution Guide](docs/core/contributing/testing.md)
- [AI-Assisted Development Guide](docs/core/contributing/ai-development.md)
- [Issue Management, Pull Requests, Code Style, and Release Notes](docs/core/contributing/process-and-style.md)

We also recommend reading:

- [README](README.md)
- [Local Setup and Configuration](docs/core/api/local-dev.md)
- [Runtime Storage Structure](docs/core/api/storage.md)
- [Main Documentation](docs/core/README.md)

## Minimal Local Setup

Backend:

```bash
python3 ops/development/dev_stack.py
```

This command prepares the `backend/.venv` environment and Rust binaries, and starts the `rust_api` and `retain-jobsd` services in `remote + supervised` mode. You can add `--no-sync --no-build` to skip the checkout process.

Frontend:

```bash
npm ci
npm run build:web
python3 -m http.server 40001 --bind 0.0.0.0 --directory frontend/web
```

All formal JavaScript workspaces share the `package-lock.json` file in the root directory. Avoid running independent installations that generate sub-lock files within `frontend/*` or `frontend/packages/*`. When adding or updating dependencies, run `npm` from the repository root.

Default Ports:

- Rust API: `41000`
- Secondary Port (only for `/health` and `/ready`): `42000`
- Web Frontend: `40001`

The local launcher also uses a loopback port for internal backend communication: `retain-jobsd` uses `41002` (previously `41100`, which was used by the AI service and is now removed as of 2026-11-03).

Docker deployments also use the same set of ports by default. If you have Docker Web running locally, you can temporarily change the local static frontend to another unused port. Changing the port only affects the browser access point and does not change the default port for the Rust API.

## Minimum Requirements Before Submitting

- Explain what you changed, why you changed it, and which modules are affected.
- Run the appropriate tests or checks based on the scope of your changes.
- If any checks fail, explain the reason in the pull request description.
- Do not submit local keys, tokens, real user files, `data/db/jobs.db`, `data/jobs/*`, `tmp/*`, or large experimental output files.
- When modifying APIs, events, database schemas, artifact structures, module boundaries, or deployment methods, update the documentation accordingly.

## Directory Structure

- Application entry points go in `frontend/`; frontend shared libraries go in `frontend/packages/`.
- Backend services go in `backend/`; backend shared libraries go in `backend/packages/`.
- Cross-platform contracts go in `contracts/`; data layer code goes in `database/`; project-level tests go in `tests/`.
- Development, deployment, and release tools go in `ops/`; security guidelines and checks go in `security/`; and formal documentation goes in `docs/`.
- Module scripts are placed with their owners, e.g., `frontend/web/scripts/`, `backend/api/scripts/`.
- Repository-level CI tools go in `.github/scripts/`.
- Do not recreate the root directories `apps/`, `packages/`, `services/`, `doc/`, `scripts/`, or `src/` as entry points for source code.
- The `data/` and `tmp/` directories are only for storing local runtime and diagnostic data and should not be used as entry points for code or documentation.

Maintenance releases, Docker deployments, and online operations are not included in the main contribution flow. See the [Operations and Process Documentation](docs/ops/README.md) and Docker documentation for details.
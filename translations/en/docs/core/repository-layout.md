> English translation of [docs/core/repository-layout.md](../../../../../docs/core/repository-layout.md). The Chinese original is authoritative.

# Repository Directory Responsibilities

The repository is divided into sections based on responsibilities, with modules further organized by function. Directory migrations do not change package names, public APIs, task protocols, the internal layout of desktop installation packages, or the location of user data.

| Directory | Responsibility |
|---|---|
| `frontend/web`, `frontend/desktop` | Web and desktop entry points |
| `frontend/packages` | Shared frontend UI, Reader, client, and display models |
| `backend/api`, `backend/jobs` | HTTP boundary and task process scheduling |
| `backend/pipeline` | Standalone document pipeline (AI service `backend/ai` - removed on 2026-11-03) |
| `backend/packages` | Shared Rust libraries within the backend |
| `database/retainpdf-db` | Data access implementation, migration, and testing (does not include actual database files) |
| `contracts` | The single source for cross-platform JSON Schema and DTO generation |
| `backend/contracts` | Byte-level protocol mirroring for backend source packages, which does not evolve independently |
| `tests` | Project-level performance tests and fixed samples |
| `ops/development`, `ops/release`, `ops/deployment` | Local environment, delivery tools, and deployment configurations |
| `security` | Security standards, checks, and testing guidelines |
| `resources` | Static resources shared across modules (e.g., fonts) |
| `docs` | Architecture, development, reference materials, and operational records |
| `experiments` | Experiments that are not dependencies of production code |

## Dependencies and Ownership Rules

- Module-specific resources, unit tests, and development tools belong to the module. Only cross-module tests are placed in the root `tests` directory.
- Applications depend on their own shared libraries. The frontend should not reference backend implementations, and the backend should not reference frontend implementations.
- Cross-platform protocols should not depend on business implementations. After modifying the upstream, synchronize the mirror and run parity checks.
- The pipeline should not depend on HTTP request context or the interface and must be independently callable via offline commands.
- The data layer should not depend on API routes, task scheduling, or model calls. Security checks are still performed by the business entry point.
- Workspace manifests, lock files, and `.github` should remain in their designated locations. Do not use permanent, old directory copies or symbolic links that are incompatible with the source code path.

## Data and Validation

Local API authentication configurations are by default located in `backend/api/auth.local.json` and should not be added to Git. File permissions should be restricted to read and write access for the current user only. The explicit `RUST_API_ROOT` still determines the location of custom configurations; the desktop application uses its existing user directory. By default, the new layout no longer reads `services/api/auth.local.json`.
Explicitly defined `RUST_API_KEYS`, `RUST_API_MAX_RUNNING_JOBS`, and `RUST_API_SIMPLE_PORT` take precedence over configuration files; if not set, the file values are used. Explicitly empty keys or corrupted files will result in a clear error, and will not be silently bypassed. The development launcher explicitly sets the key and port; non-loopback listening will reject the default development key.

This migration only involves source code: existing `data/`, `tmp/`, credentials, and task output paths remain unchanged.
`var/` is a candidate for future normalization of runtime artifacts, but is not the new root directory for the runtime in this iteration. Test fixtures are versioned inputs, and test outputs should not be written back to the fixture or committed to the repository.

Protocol checks: `python3 backend/contracts/check_parity.py --require-upstream`.
The frontend, backend, translation, source code archiving, and desktop validation should be reported separately. Static path checks do not indicate that a real release, Windows installation, or paid model call has passed.
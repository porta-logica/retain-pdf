> English translation of [docs/core/contributing/backend-package.md](../../../../../docs/core/contributing/backend-package.md). The Chinese original is authoritative.

# Embedded Backend Package

RetainPDF maintains only one official product repository. The Rust API, AI service, Python pipeline, contracts, runtime resources, and the app Dockerfile are all part of a self-contained backend package located in the `backend/` directory. This package does not depend on any other GitHub repositories, cross-repository tokens, or the MCP.

The `backend-package.json` file in the root directory defines the package location:

```json
{
  "schema_version": 1,
  "source_path": "backend"
}
```

The Git commit itself locks the same version of the frontend, backend, and contracts. The backend no longer maintains a second set of repository/revision/source-tree locks.

## Unified Resolution Entry Point

Local scripts and CI should use the `.github/scripts/resolve_backend_source.py` script to obtain the backend path. Avoid hardcoding `backend/` directly in command executions. The resolver verifies:

- That the package is located within the current product Git repository.
- That all required Rust, Python, configuration, and Docker files are present.
- That the package used by the CI or release command does not have any uncommitted changes.
- That the current product revision and the backend subtree tree are output, for use in caching and artifact naming.

To view the current package:

```bash
python3 .github/scripts/resolve_backend_source.py --json
```

For local development, use the wrapper script to test uncommitted backend changes:

```bash
python3 .github/scripts/run_with_backend_source.py -- \
  cargo test --locked --workspace --manifest-path {backend}/api/Cargo.toml
```

The wrapper allows for in-progress changes within the current `backend/` directory while still performing package path and layout validation. The CI workflow `.github/actions/prepare-backend-source` does not allow for "dirty" packages (packages with uncommitted changes).

## Code and Release Boundaries

- The Python packaging, Rust workspace, source archiving, and Docker builds for backend components remain independently verifiable.
- Product and backend contract schemas must be checked for parity within the same pull request.
- The Docker image, desktop application, and local runtime all consume the same version of `backend/` included within the current product commit.
- CI only checks out the current product commit and then validates and consumes the `backend/` locally.
- Local copies of the backend outside of the product repository can be used for self-contained verification, but they are not inputs to the product build or a second release source.

When adding new backend capabilities, modify the `backend/` directory directly, and synchronize updates to tests, contracts, and documentation. Do not manually copy changes from local verification copies to the product artifact directory. Any necessary changes must be committed to the product Git history.
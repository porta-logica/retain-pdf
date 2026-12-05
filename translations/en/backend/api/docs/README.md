> English translation of [backend/api/docs/README.md](../../../../../backend/api/docs/README.md). The Chinese original is authoritative.

# Rust API Documentation

This section contains implementation documentation and compatibility entry points for the `backend/api` directory.

External HTTP APIs, library interfaces, task interfaces, product downloads, event streams, and deletion semantics are all covered under:

- [docs/api/](../../../docs/api/README.md) (The only source of truth for external API specifications; the [interface directory](../../../docs/api/00-API%20Index.md) is generated from the interface registry).

Internal design (runtime, configuration, storage, events, implementation notes) is documented in:

- [docs/core/api/](../../../docs/core/api/README.md)

`API_SPEC.md` and the `api-spec/` directory will no longer be updated after November 24, 2026. They will only contain references to the two sections mentioned above.

For backend implementation and collaboration boundaries, see:

- [Rust API Architecture Entry Point](../../../docs/core/rust_api/README.md)
- [Current Running Main Chain](../CURRENT_API_MAP.md)
- [Stage Execution Contract](../STAGE_EXECUTION_CONTRACT.md)
- [OCR Provider Contract](../OCR_PROVIDER_CONTRACT.md)
- [Rendering Parameter Contract](../RENDER_OPTIONS_CONTRACT.md)
- [Directory Boundaries](../RUST_API_DIRECTORY_MAP.md)
- [Business Directory and Boundary Unified Migration Plan and Execution Status](../../../docs/ops/planning/api-boundary-migration.md)

Principles:

- `docs/api/` is the sole source of truth for external APIs. Any changes to API behavior must be made in the corresponding sections there (starting November 24, 2026).
- `docs/core/api/` contains only internal design documentation: implementation details for Rust/Python orchestration, diagnostics, and recovery.
- No further content will be added to `backend/api/API_SPEC.md` or the `backend/api/docs/api-spec/` directory.
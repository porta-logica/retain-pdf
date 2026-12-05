> English translation of [backend/api/API_SPEC.md](../../../../backend/api/API_SPEC.md). The Chinese original is authoritative.

# Rust API Specification (Entry Point Moved)

As of November 24, 2026, the API documentation is located at `docs/api/`. This location will no longer contain API content.
(The decision can be found at [API Documentation to use docs/api](../../docs/ops/planning/api-reorg/20261124-use-docs-api-as-source-of-truth-for-interface-documentation.md)):

- **External API Usage** (envelope, authentication, error codes, request and response formats for each API): [docs/api/](../../docs/api/README.md).
  A complete list of APIs can be found in [API Directory](../../docs/api/00-API%20Index.md) (generated from the endpoint registration table `src/app/endpoints.rs` and the routing tables).
- **Internal Design** (Rust/Python division of labor, configuration, storage, events, implementation notes): [docs/core/api/](../../docs/core/api/README.md).
- The previously domain-specific `docs/api-spec/*.md` files have been cleared, leaving only a [README](docs/api-spec/README.md).

This file is retained because the `scripts/check_architecture.py` script's `check_protocol_docs` function reads it to check for outdated protocol specifications.

## Other Backend Documentation

- [Service documentation index](README.md)
- [Current runtime API map](CURRENT_API_MAP.md)
- [Rust API architecture](RUST_API_ARCHITECTURE.md)
- [Stage execution contract](STAGE_EXECUTION_CONTRACT.md)
- [OCR provider contract](OCR_PROVIDER_CONTRACT.md)
- [Render options contract](RENDER_OPTIONS_CONTRACT.md)
- [Rust API directory map](RUST_API_DIRECTORY_MAP.md)

## Rules for Writing API Documentation

- The routing is based on the endpoint registration table (`src/app/router/*.rs`, specifically the `endpoints!` table, which is generated into `docs/api/00-接口目录.md`). The list of APIs in the documentation is for navigation purposes only and does not represent additional or planned APIs.
- A rule that applies across multiple domains should be written in only one place, with links provided elsewhere. Do not copy and paste.
- When moving documentation, the external HTTP addresses and schema identifiers must remain unchanged.
- When modifying the data structures of a worker or stage, the schema and the contract tests for both the producer and the consumer must be updated simultaneously. Documentation changes should not alter the protocol.
- Examples should not include secrets, absolute runtime paths, signing addresses, or the original request body from the service provider.
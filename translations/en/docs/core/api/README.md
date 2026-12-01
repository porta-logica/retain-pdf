> English translation of [docs/core/api/README.md](../../../../../docs/core/api/README.md). The Chinese original is authoritative.

# Internal Design of the Backend API

**For information on the external API usage, please refer to [docs/api/](../../api/README.md):** This document contains the only official description of the external API (fields, request/response formats, error codes, and endpoints). The API directory is also generated from the API registration table and is located there. This directory contains only internal design details: architecture, implementation approach, configuration, storage, and the rationale behind the design. If you need to change the API behavior, modify the corresponding section in `docs/api`. If you need to change the implementation or internal conventions, modify this document. The final decision is based on the API documentation, which is `docs/api` (updated 2026-11-24).

- [Service Overview](./overview.md): Ports, main workflows, and providers.
- [Runtime and Implementation Notes](./runtime.md): Division of labor between Rust and Python, stage contracts, module boundaries, configuration and environment variables, handling uploads, internal interfaces of the model executor, production requirements (to be reviewed during development), and implementation of backup and recovery.
- [Job Query, Retry, and Translation Revision: Internal Design](./jobs-internals.md)
- [Library, Credentials, and Glossary: Internal Design](./library-internals.md)
- [Event Cursor v2](./event-feed-v2.md): How events are stored, how sources are merged, and how they are reconstructed and preserved.
- [Isolation and Acceptance of Query Refactoring](./query-acceptance.md)
- [Local Startup and Configuration](./local-dev.md)
- [Storage Structure](./storage.md)
- [Troubleshooting](./troubleshooting.md)
- [Rust API Architecture Boundaries](../rust_api/README.md)

`index.md` used to be the main entry point for the external API. Now, it only contains a mapping table ("old section → current location") (frontend code comments still reference its section numbers). Do not add any new content to it.
`backend/api/docs/api-spec/` will only contain a README file pointing to `docs/api` starting from 2026-11-24.
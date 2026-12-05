> English translation of [backend/api/docs/api-spec/README.md](../../../../../../backend/api/docs/api-spec/README.md). The Chinese original is authoritative.

# api-spec (Maintenance Discontinued)

This section previously contained English-language specifications for various sub-domains within the `rust_api` project (task submission, querying, retries, artifacts, credentials, glossary, metadata recommendations, incremental processing, reading,
runtime and events, errors, and storage...).  No new content will be added here after November 24, 2026.  Only this README file will remain.

- **External API Usage** (fields, request/response formats, error codes, addresses): Refer to [docs/api/](../../../../docs/api/README.md).  This is the only source for external API documentation.
  A directory listing of all APIs is available at [Interface Directory](../../../../docs/api/00-API%20Index.md), generated from the interface registry.
- **Internal Design** (runtime, configuration, storage, how events are stored, and the rationale behind the design): Refer to [docs/core/api/](../../../../docs/core/api/README.md).

To find where the content from the original articles has been moved, see [Interface Documentation, adhering to the docs/api structure](../../../../docs/ops/planning/api-reorg/20261124-use-docs-api-as-source-of-truth-for-interface-documentation.md).
Do not create new files in this directory when modifying interfaces.
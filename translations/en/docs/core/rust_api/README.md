> English translation of [docs/core/rust_api/README.md](../../../../../docs/core/rust_api/README.md). The Chinese original is authoritative.

# Rust API Documentation

This set of documents describes the backend implementation and collaboration interfaces of RetainPDF.

If you want to integrate with the HTTP API, please refer to:

- [RetainPDF Backend API Overview](../api/index.md)

If you just want to find answers quickly, please follow this order:

1. [01-Basic Contracts](./01-基础契约.md)
2. [02-Task Details and Events](./02-任务详情与事件.md)
3. [03-Products and Downloads](./03-产物与下载.md)
4. [04-Collaboration and Boundaries](./04-协作与边界.md)

## Main Documents

- [01-Basic Contracts](./01-基础契约.md)
  - Response formatting, lists, Provider validation, basic read operations
- [02-Task Details and Events](./02-任务详情与事件.md)
  - Task details, timeline, event stream, lifecycle, failure handling
- [03-Products and Downloads](./03-产物与下载.md)
  - Product list, download links, artifact boundaries, troubleshooting
- [04-Collaboration and Boundaries](./04-协作与边界.md)
  - Collaboration agreements, layered boundaries, landing rules, large model permission boundaries
- [12-job_runner Boundaries](../../../../../docs/core/rust_api/12-job_runner 边界.md)
  - Module responsibilities of the backend runtime execution layer, landing rules, boundary separation

## Legacy Documents

The old, individual documents from `01-11` will be kept for backward compatibility, but will no longer be the primary entry points. In the future, please refer to the 4 main documents listed above.
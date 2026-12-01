> English translation of [docs/core/contributing/README.md](../../../../../docs/core/contributing/README.md). The Chinese original is authoritative.

# Contribution Guidelines

This section provides role-specific guidelines for contributors to RetainPDF. The root directory [CONTRIBUTING.md](../../../CONTRIBUTING.md) offers a brief introduction, while this section provides more detailed instructions.

## Getting Started

- [Frontend and Desktop Applications](./frontend.md)
- [Rust API](./backend.md)
- [Database and Persistence](./database.md)
- [Python Pipeline](./python-pipeline.md)
- [Embedded Backend Package](./backend-package.md)
- [Testing Contributions](./testing.md)
- [AI-Assisted Development](./ai-development.md)
- [Issue Tracking, Pull Requests, Code Style, and Release Notes](./process-and-style.md)

## How to Read

First, read the contribution guidelines in the root directory. Then, navigate to the relevant sub-document based on the module you want to modify. For changes that span multiple modules, you must read the documentation for all relevant modules.

When working with HTTP or worker queues, you must also read the documentation in [`docs/api/`](../../api/README.md) (for external API specifications) and [`contracts/README.md`](../../../contracts/README.md).  Do not only update the prose; ensure compatibility with the API and contracts.
> English translation of [docs/README.md](../../../../../docs/README.md). The Chinese original is authoritative.

# RetainPDF Documentation

Please refer to the root directory of the repository ([README](../README.md)) for information on installation, download, and Docker deployment.  For instructions on how to use the software after installation, see the [User Manual](../frontend/web/guide/README.md) (which is included with the software and can also be accessed by clicking "User Manual" within the software).
This directory is the sole documentation root for the repository.  Do not create any parallel `doc/` directories or documentation directories outside of the modules.

## Entry Points

- [User Manual](../frontend/web/guide/README.md):  Written for users, organized by frontend module.  This is the document that opens when you click "User Manual" at the bottom of the software.
- [Repository Directory Structure](./core/repository-layout.md):  Describes the six main responsibilities, sharing protocols, and dependency rules.
- [Main Development Documentation](./core/README.md):  Covers the current architecture, integration testing, development, and operational conventions.
- [API Wiki](./api/README.md):  An API navigation organized by API capabilities.
- [Architectural Decision Records (ADRs)](./adr/README.md):  Key technical decisions that are valid for the long term.
- [Reference Materials](./reference/README.md):  External services, design and delivery information, and special topic documentation.
- [Operations and Process Records](./ops/README.md):  Includes plans, reports, post-mortem analyses of issues, and migration records.

## Reading Guidelines

When adding new documentation, please first select one of the categories above and create an entry point from the corresponding README file.  Module-specific implementation details can be retained within the module, but cross-module or collaborative documentation should be navigated from here.
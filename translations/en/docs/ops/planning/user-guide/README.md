> English translation of [docs/ops/planning/user-guide/README.md](../../../../../../docs/ops/planning/user-guide/README.md). The Chinese original is authoritative.

# User Manual (Effective November 2026)

The user manual for this software is located at [frontend/web/guide/](../../../../frontend/web/guide/README.md) (previously located at docs/guide/). This document outlines the process for writing and maintaining the manual.

- [20261123-User Manual](20261123-User%20Guide.md): This section describes how the user manual is organized by user tasks, how screenshots are automatically generated using mock data, and the two-step process for creating it.
- [20261123-Modular Pagination](20261123-Paginate%20by%20Module.md): Each frontend module has its own page. Module names are registered and linked with a "?", and test coverage is checked.
- [20261123-Integrating the User Manual into the Software](20261123-Include%20the%20Manual%20in%20the%20Software.md): This section explains how the user manual has been moved to frontend/web/guide/ and how the "User Manual" button at the bottom of the interface, along with the settings "?", opens the manual within the software.
- [20261123-Adding Animations and Icons](20261123-Add%20Icons%20to%20Animations.md): This section describes the use of animation for the operations at the top of the page, the use of icons for each step, and the ability to collapse detailed information. The `guide:media` script is used to record animations and generate icons.
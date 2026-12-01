> English translation of [security/README.md](../../../../../security/README.md). The Chinese original is authoritative.

# Security Responsibilities and Verification

This directory structure manages project-level security specifications and provides navigation for security checks, but does not centralize the implementation of business-specific security measures.

- HTTP authentication and request validation are handled by the entry point in `backend/api`.
- Model credentials, runtime configuration, and network access restrictions are the responsibility of the corresponding backend services.
- Desktop runtime isolation and inter-process communication (IPC) boundaries are managed by `frontend/desktop`.
- Security unit tests are implemented alongside the code, and cross-service security scenarios are covered by project-level tests.
- Do not commit API tokens, passwords, real databases, user PDFs, or un-sanitized model requests.
- When adjusting permissions, credentials, or network boundaries, ensure that module tests and architectural documentation are updated accordingly. Directory migrations should not change existing security policies or environment variable priorities.

Refer to the [repository directory responsibilities](../docs/core/repository-layout.md) for details on directory ownership. The `checks/` directory will be created with actual, independent verification tools. Empty directories are not pre-created, and existing authentication logic is not copied.
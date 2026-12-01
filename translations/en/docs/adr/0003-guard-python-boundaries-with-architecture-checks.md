> English translation of [docs/adr/0003-guard-python-boundaries-with-architecture-checks.md](../../../../../docs/adr/0003-guard-python-boundaries-with-architecture-checks.md). The Chinese original is authoritative.

# 0003 Enforcing Python Module Boundaries with Architectural Checks

> Current Status: The decision remains valid. At the time this decision was made, `backend/scripts` has been migrated to `backend/pipeline`; the current access control script is located at `backend/pipeline/devtools/check_pipeline_architecture.py`.

## Background

As OCR, translation, rendering, the desktop client, and the Rust API continue to grow, relying solely on human memory is unsustainable for maintaining module boundaries. The sheer number of files is not the problem; the real issues are cross-layer imports, circular dependencies, and the leakage of private fields from providers.

## Decision

Use the `backend/pipeline/devtools/check_pipeline_architecture.py` script within the repository to enforce the core boundaries of the Python backend and integrate it into the CI process.

In the long term, we can evaluate introducing tools like `tach`, `import-linter`, or `grimp`, but we will not add new dependencies without first validating their benefits.

The key areas we must maintain:

- `runtime/pipeline` should only orchestrate and should not directly depend on provider raw data, translation internals, or rendering internals.
- `translation` and `rendering` should not consume raw JSON data from providers.
- `typst` should not import `redaction`.
- `layout` should not import `source_pdf`, `typst`, or `redaction`.
- `ocr_provider` should not depend on translation or rendering.

## Consequences

- Structural violations will result in failures in the architectural checks.
- New modules must either fit within existing boundaries or require updates to the architecture documentation and check rules.
- We will not enforce all boundaries at once; we will focus on the most critical areas that are prone to degradation.

## Alternatives

- Relying solely on README files and conventions. This approach has low implementation costs, but it will likely become ineffective over time.
- Immediately introducing a comprehensive third-party dependency management tool. This approach is more systematic, but it requires an initial assessment of configuration costs and CI stability.
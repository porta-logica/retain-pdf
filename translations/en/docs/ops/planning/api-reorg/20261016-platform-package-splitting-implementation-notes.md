> English translation of [docs/ops/planning/api-reorg/20261016-平台拆包实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-平台拆包实现记录.md). The Chinese original is authoritative.

# Platform Decomposition Implementation Log

> Date: 2026-10-16
> Branch: `refactor/crate-platform` (following `refactor/crate-glossaries`)
> Approach: Followed the "template for extracting a domain package" outlined in the "[Implementation Log for Glossary Extraction](20261016-glossary-package-splitting-implementation-notes.md)" document.

## What was done

The platform domain was split into a second domain package, `retain-pdf-platform`, located in `backend/packages/retain-pdf-platform`, and encompasses the following functionalities:
- Multi-device synchronization (`sync`);
- Database backup (`backup`);
- Fonts (`fonts`);
- Health check API (`health_api`).

Following the template:
- The entire directory was moved, and `mod.rs` was renamed to `lib.rs` to serve as the facade.
- Paths were modified to directly reference the package name.
- In `rust_api`, `pub(crate) use retain_pdf_platform as platform;` was added to integrate the new package.
- The new package was added to `EXTRACTED_DOMAINS`, workspace members, `Dockerfile.app`, and `cargo test` was run before the merge.

## Difference from the glossary extraction: Health check reads process supervisor

Previously, the health check directly read the status of two supervisors (AI service and `jobsd`) from the `runtime` within `rust_api`. The existing rules had the following restrictions:
- `runtime` must not depend on business domains.
- Reading supervisor status is limited to "assembly code" and "explicit health check consumers."

The new arrangement is as follows:
- **Status codes moved to the base package:** `retain_pdf_api_base::supervisor`, including the status codes and corresponding descriptions.
  - The `AI_STATUS_*` and `JOBSD_STATUS_*` values are now sourced from this location.
  - The health check now uses the descriptions from this location, eliminating redundant `match` statements.
  - Both `runtime` and the platform now depend on this base package, avoiding circular dependencies.
- **Current status passed in by the caller:**
  - `HealthApiDeps::new` now accepts two additional parameters (the current status of the AI service and `jobsd`).
  - `routes/common/health.rs` now retrieves the status from `runtime` during dependency construction and passes it in. This was already the behavior for each request, so the return value remains unchanged.
- **Whitelist update:** The file `services/platform/health_api.rs`, which was previously on the whitelist for reading supervisor status, has been replaced with `routes/common/health.rs`.
  This dependency construction function for the health check now handles reading the status, preserving the original intent of the rule.
- **Removed functions:** The functions `ai_service_status_label` and `jobsd_status_label` in `runtime` are no longer used and have been removed.
  The test that previously verified the descriptions has been updated to call `supervisor_status_label`.

## How to ensure no change in behavior

- The health and readiness API tests (`api_tests/health.rs`) still pass.
- The three snapshots remain unchanged.
- Apart from the changes related to reading the status as described above, no other code has been modified in the function bodies.

## Next steps: Order based on dependency direction

A package can only depend on packages that have already been extracted and cannot depend on `rust_api`. Therefore, domains that are dependencies must be extracted first. The dependency relationships between domains are defined in `ALLOWED_DOMAIN_DEPENDENCIES`:

| Domain | Dependencies |
|---|---|
| Ingest | Accounts |
| Accounts | Service Providers |
| Jobs | Accounts, Files, Glossaries, Ingest, Service Providers |
| Library | Files, Jobs |

The extraction order based on this dependency graph is:
1. Service Providers (providers): No dependencies on other domains.
2. Accounts (accounts);
3. Ingest (ingest);
4. Files: No dependencies on other domains.
5. AI: No dependencies on other domains.
6. Jobs (jobs);
7. Library: It depends on Jobs, **must be placed after Jobs**.

This differs from the planned "Jobs extracted last," so this order takes precedence.
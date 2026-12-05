> English translation of [docs/ops/planning/api-reorg/20261016-AI拆包实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-AI拆包实现记录.md). The Chinese original is authoritative.

# AI Domain Extraction Record

> Date: 2026-10-16
> Branch: `refactor/crate-ai` (following `refactor/crate-files`)
> Approach: Based on the "template for extracting a domain package" in the [Glossary Extraction Record](20261016-glossary-package-splitting-implementation-notes.md); AI is the fifth item in the list.
> Sequence: See the [Platform Extraction Record](20261016-platform-package-splitting-implementation-notes.md) for the order.

## What was done

The AI domain was extracted into a new package, `retain-pdf-ai`, located in `backend/packages/retain-pdf-ai`. This package handles the following:
- Question answering gateway `gateway` and API `api`: Transfers question answering and runtime configuration from the reading assistant to the Python AI service.
- Agent calculations `agent_calculations`, capability tokens `agent_capabilities`, and runtime sessions `agent_runtime_sessions`.
- Document operations `document_operations`: A restricted page program executor, a state machine, and a browser-visible projection `public_document_operations`.

The extraction followed the established template:
- The entire directory was moved, and `mod.rs` was renamed to `lib.rs` to serve as the facade.
- Paths were changed to directly reference the package name:
  - `retain_pdf_api_base::error`
  - `retain_pdf_core::config`
  - `retain_pdf_data::db`
- Items exported by the facade were already `pub`; only the `base_url` in the gateway was changed to `pub` (used by `rust_api`).
- In `rust_api`, `pub(crate) use retain_pdf_ai as ai;` was added. The existing `crate::services::ai::…` line was not modified in routing or assembly.
- Included `EXTRACTED_DOMAINS`, workspace members, two stages in `Dockerfile.app`, and performed `cargo test` before merging.

Dependencies were checked before extraction:
- No dependencies on other domains; `ALLOWED_DOMAIN_DEPENDENCIES` did not need to be changed.
- In addition to the base package, `retain-pdf-core`, and `retain-pdf-data`, `retain-pdf-proc` is used: This package terminates document operation worker processes (checks if a process exists and terminates the entire process tree).
- It already directly references `retain_pdf_proc::…` without going through `rust_api`.

## Differences from previous extractions

**1. The gateway no longer references the supervisor from `rust_api`.**
- Previously, the gateway returned 503 directly when the AI service was unhealthy, comparing it to `crate::runtime::ai_supervisor::AI_STATUS_UNHEALTHY`.
- `runtime` is in `rust_api`, which is inaccessible within the package.
- This constant was already equal to `retain_pdf_api_base::supervisor::SUPERVISOR_UNHEALTHY` (which was "sunken" during platform extraction). It now directly compares to this value, which remains unchanged.
- The current status is still passed in during assembly (`status: fn() -> u8`), so the gateway does not read the supervisor itself.

**2. Test-specific exports are now placed under a feature.**
- `api_tests/document_operations.rs` in `rust_api` directly drives document operations and uses three test-specific exports:
  - The program hash `canonical_program_sha256`.
  - The controller `DocumentOperationControl`.
  - The executor `RestrictedPageProgramExecutor`.
- Previously, these were exported using `#[cfg(test)]`, making them invisible across packages.
- Now, they are exported using `#[cfg(any(test, feature = "test-fixtures"))]`.  `rust_api`'s `[dev-dependencies]` enables this feature, following the same approach as the test PDFs in the entry package.
- A formal build check (`cargo tree -e normal,features`) showed that `rust_api` only enabled the `default` feature for the AI package, not `test-fixtures`.
- This approach is documented in `CLAUDE.md` and `BOUNDARIES.md`. Future packages will follow this pattern for test-specific exports.

## Architecture Check

| Rule | Original Check | Current State |
|---|---|---|
| AI gateway does not read configuration or health status itself (`check_ai_gateway_dependencies`) | `services/ai/`'s `mod.rs`, `api.rs`, and `gateway.rs` are not allowed to use `from_env`, read environment variables, `Lazy`, or `ai_service_status()`. | Changed to check `lib.rs`, `api.rs`, and `gateway.rs` in the AI package. The prohibited patterns remain the same. |
| Agent calculations use only narrow dependencies (`check_agent_calculation_dependencies`) | `services/ai/agent_calculations` is not allowed to use `AppConfig`, `AppState`, or `api_tests`. | Changed to check `agent_calculations/` in the AI package.  `AppConfig` is in `retain-pdf-core`, which the package can reference, so it still needs to be checked. |
| Supervisor is only accessible to assembly and health checks (`check_runtime_ownership`) | `services/ai/gateway.rs` is on the whitelist. | This line was removed: The gateway no longer references the supervisor, and the package cannot access `crate::runtime`. |
| Private submodules of AI are not accessible from the outside (`check_business_private_modules`) | Only `ai::gateway` and `agent_calculations::service` are allowed. | This entire line was removed: Submodules are private in other packages, and the compiler prevents access. |
| Service models must be imported through the facade (`check_service_model_facade_boundaries`) | `services/ai` and `services/ai/agent_calculations` | These two lines were removed: The package writes `retain_pdf_core::models`. This rule only recognizes `crate::models`. |

After the changes:
- Intentional violations of the rules were introduced into the real code, and two violations were detected:
  - The `gateway.rs` file in the AI package reads environment variables.
  - `agent_calculations/service.rs` references `AppConfig`.
- The number of unit tests decreased from 62 to 58:
  - 4 tests were removed: private gateway, AI model facade, private paths in small modules, and model facade in small modules. The rules or items they tested have been removed.
  - 2 tests for the gateway and agent calculations were moved to a temporary directory in the AI package.

## Frontend

- The frontend does not test reading source files from this domain.
- The only mention of `services/ai/api.rs` is in a comment in `frontend/web/scripts/serve_same_origin.py:218`. The new location is `backend/packages/retain-pdf-ai/src/api.rs`. The frontend team has been notified of the change.

## Ensuring No Behavioral Changes

- Three snapshots have not changed.
- Only one section of the function body was modified: The state constant compared by the gateway was changed to the same value in the base package. All other changes were limited to paths and visibility.
- The total number of tests remains the same (see development log).

## Next Steps

After extracting the AI domain, the `services` directory still contains tasks (jobs) and the library. The "tasks" are the largest, and it's not yet decided which package they should belong to (see [Entry Package Extraction Record](20261016-entry-point-package-splitting-implementation-notes.md)).
Ideally, before extracting "tasks," we should pause, weigh the costs and benefits of extraction versus not extracting, and then decide.
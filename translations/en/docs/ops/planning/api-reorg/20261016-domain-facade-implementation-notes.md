> English translation of [docs/ops/planning/api-reorg/20261016-领域门面实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-领域门面实现记录.md). The Chinese original is authoritative.

# Domain Facade Implementation Record

> Date: 2026-10-16
> Branch: `refactor/api-facades`
> Plan: [Modular Monolith Decomposition Plan](20261015-modular-monolith-package-splitting-plan.md) Section 3 (9 packages), and the second part of Section 6, Step 5: "Only one facade per domain."

## Previous State

- The `services/` directory contained 35 top-level modules, each in its own directory or file, making it difficult to determine which modules belonged to the same domain.
- It was possible to access internal components from outside the domain. For example:
  - `crate::services::jobs::progress::live_stage::load_live_stage_snapshots`;
  - `crate::services::derived_artifacts::preview::ensure_page_preview`.
- When decomposing, each of these paths had to be modified, and it was unclear what each domain exposed.

## Current State

**The code was reorganized into 9 domain directories according to Section 3 of the plan, with each domain eventually being split into a separate package:**

| Domain      | Included Modules                     |
|-------------|--------------------------------------|
| `accounts`  | Existing `accounts`; `platform_settings` |
| `providers` | `credentials`, `provider_probe`, `provider_api`, `model_executor`, `model_requests_api`, `model_provider_headers` |
| `ingest`    | `uploads`                            |
| `files`     | `artifacts`, `derived_artifacts`, `download_generation`, `download_names` |
| `jobs`      | Existing `jobs`; `query_execution` moved to the root directory; `quality` and `usage` moved to `reports/` |
| `library`   | Existing `library`; `merge`             |
| `glossaries` | Unchanged                            |
| `ai`        | Existing `ai`; `agent_*`, `document_operation*`, `public_document_operations*` |
| `platform`  | `sync`, `backup`, `fonts`, `health_api`     |

The `document_pages` function was simply a wrapper for a function in `retain_core` and has been removed. The `library/merge` functionality now directly uses `retain_core`.

**Each domain's `mod.rs` file serves as its sole facade:**
- All submodules are private (`mod x;`), and attempting to access them from outside the domain with `crate::services::<domain>::<submodule>::…` will result in a compilation error. This is enforced by the compiler.
- Publicly accessible functionality within each domain is marked with `// facade` in the `mod.rs` file and exported using `pub(crate) use`.  Opening the `mod.rs` file for a domain reveals all of its public interfaces.
- Exports specifically for testing are marked with `#[cfg(test)]`.
- There are no restrictions on internal references within a domain.
- All previously scattered code has been refactored to import from the domain's root. For example, the route `crate::services::platform::fonts::api::list_fonts` is now `crate::services::platform::list_fonts`.
- Approximately 100 import statements were changed, with no modifications to function bodies.

**Three new architecture checks have been added (in `check_architecture.py`, with 5 unit tests each, for a total of 58 unit tests):**

| Check                    | What it checks                                     |
|-------------------------|----------------------------------------------------|
| `check_service_domains` | Ensures that the `services/` directory contains only the 9 defined domain directories, and that new modules are placed within one of them. |
| `check_domain_facades`  | Prevents the use of `pub mod` within a domain's `mod.rs` file, preventing developers from making submodules public and bypassing the facade. |
| `check_domain_dependency_direction` | Requires that dependencies between domains are registered in `ALLOWED_DOMAIN_DEPENDENCIES`.  Any unregistered dependencies, or dependencies that are registered but not used, will result in an error. |

Additionally:
- The dependency cycle check (`check_service_dependency_cycles`) remains enabled. Nodes are now based on domains, so cycle detection will be based on packages.
- The code was intentionally modified with violations to test the new checks. These violations included making a submodule `pub(crate)`, adding a `services/billing.rs` file, and creating a dependency from `files` to `library`.  All three checks reported the violations.

## Dependencies Between Domains (Current State, Listed From Top to Bottom)

```
library ─▶ jobs ─▶ ingest ─▶ accounts ─▶ providers
   │        ├────────────────▶ accounts
   │        ├────────────────────────────▶ providers
   │        ├─▶ glossaries
   └────────┴─▶ files
```

**Difference from the planned diagram:** The hierarchical diagram in Section 3 of the plan places the provider service above the accounts service, but in reality, the accounts service uses the provider service. The `platform_settings` are placed within the `accounts` domain as planned, and they call the provider service to test connectivity. Therefore, `accounts` is above `providers`. There is no circular dependency. The `ALLOWED_DOMAIN_DEPENDENCIES` list and the current state are the definitive source of truth, and the plan document will not be modified.

## Items Removed

The following items, which were previously public, were made private and then removed because they were not used:
- **Items that were unused and removed:**
  - `artifact_resource_path` (constructed old address based on artifact name);
  - `require_upload_path`;
  - `wait_for_terminal_job` (a local function with the same name in `api_tests`, but not the same function);
  - More than 20 unused exported items, such as `find_registry_artifact`, `DeepSeekBalanceInfoView`, and `sync_root_for`.
- **Items that were only used for testing and marked with `#[cfg(test)]`:**
  - `validate_registry` (self-check of the task data registry);
  - `job_usage_ledger_path`;
  - `reconcile_unreceipted`;
  - Types used for model calls, such as `Deadlines`.

## Route Import Allowlist Refinement

The `ROUTE_SERVICE_IMPORT_ALLOWLIST` previously allowed imports of submodules, such as allowing `routes/fonts.rs` to import only `services::fonts::api::`.  Now, it only allows imports of the domain facade, such as allowing `routes/fonts.rs` to import only `services::platform`.

- **Change:** Routes can now access elements on the facade that are intended for assembly.  For example, `BackupService`.
- **No Change:**
  - Routes can still only import what is listed in the allowlist.
  - Specific names remain specific. For example, `routes/common/uploads.rs` can still only import `services::ingest::UploadApiDeps`.
- **Future:** During the package decomposition in Step 7, routes will be moved into their respective packages (as documented in Section 4 of the plan), and this allowlist will no longer be necessary.

## Ensuring No Behavioral Changes

- The changes were implemented in two separate commits: first, the directory structure and paths were moved, and then the facades were implemented.
- After both commits, the code compiled cleanly (`cargo check -p rust_api --all-targets`), and all tests passed.
- Snapshots were taken before and after the changes of the interface list, file exports, and task entry points to ensure that there were no unintended consequences.

## Frontend Changes (Comments Only, No Impact on Runtime)

The following comments in four files refer to the download filename rules, which were previously located in `backend/api/src/services/download_names.rs` and are now located in `backend/api/src/services/files/download_names.rs`:

| File                                        | Location               |
|---------------------------------------------|------------------------|
| `frontend/web/src/features/book-detail/domain/download-names.ts` | Line 2 comment         |
| `frontend/web/src/platform/utils/downloads.ts` | Line 310 comment       |
| `frontend/web/tests/book-detail/download-names.test.mjs` | Line 1 comment         |
| `frontend/web/tests/shared/download-filename.test.mjs` | Line 2 comment         |

## Remaining Tasks

- **Entry and exit points remain in `jobs`:**
  - The plan includes the creation of tasks in `ingest` (e.g., `jobs/lifecycle/creation`), which is currently only handling uploads.
  - Task file exports are also located in `jobs/files/`, and remain there.
  - These components interact with other parts of the task system, and will be moved to separate packages in Step 7.
- **Step 6:** Refactor the task structure into a "question-and-answer" method.
- The old rules for `check_business_private_modules`, which were based on submodule names, are still in place and enforced by the compiler.  They will be removed later.
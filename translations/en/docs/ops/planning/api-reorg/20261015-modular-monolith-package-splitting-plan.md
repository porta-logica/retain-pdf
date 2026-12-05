> English translation of [docs/ops/planning/api-reorg/20261015-模块化单体拆包规划.md](../../../../../../docs/ops/planning/api-reorg/20261015-模块化单体拆包规划.md). The Chinese original is authoritative.

# Rust API: Modular Monolith Decomposition Plan

> Date: 2026-10-15
> Status: **Plan finalized** (All pending items from Section 7, as of 2026-10-15, have been decided based on the recommendations). Code refactoring has not yet begun.
> Related: [Task and File Interface Organization](20261015-Organize%20Job%20and%20File%20APIs.md)

## 1. Problem

- The `rust_api` has 187 interfaces, and the `services/` directory contains 45,000 lines of code. Any change often requires modifications in many places ("the butterfly effect").
- Only one person is maintaining it, making it impossible to manage such a large and dispersed codebase.

## 2. Conclusion: Modular Monolith, Not Microservices

**A single program, a single database, and a single deployment, but the code is divided into several independent Rust packages (crates) based on domain boundaries.**
Dependencies between packages are enforced by the compiler: a package cannot use internal code from another package if it hasn't declared a dependency on it.

### Why Not Microservices?

Microservices solve the problem of "multiple teams independently releasing and scaling," which is not a requirement for this project. It would only introduce unnecessary complexity and overhead:

| Cost | Specific Manifestation in This Project |
|---|---|
| Database Decomposition | All business logic shares a single SQLite database, relying on transactions and triggers (approximately 87) to ensure consistency. For example, refunding page credits after a failed task is completed within a single transaction spanning multiple tables. Splitting the database would require writing custom compensation logic, which is prone to errors and difficult to debug. |
| Later Detection of Errors | Currently, the compiler identifies all affected areas when an interface is changed. With microservices, this would become a network call, meaning errors would only be detected at runtime. |
| Doubled Maintenance Effort | Each service would require separate deployments, monitoring, logging, login state management, and version compatibility. This would be impossible for one person to manage. |
| Already Independent Components | Task scheduling (jobsd), AI services, and the Python pipelines for each document are already independent processes. Breaking down the remaining Rust API would not provide any additional benefits. |

### Comparison of Two Approaches

| | Microservices | Modular Monolith |
|---|---|---|
| Who Enforces Boundaries | Network | Compiler |
| When Errors are Detected | Runtime | Compile Time |
| Deployment | Each service deployed separately | Single program, no deployment changes |
| Database Consistency | Custom compensation logic | Existing transactions and triggers |
| Manageability | More difficult | Easier, only one package needs to be open at a time |

## 3. Which Packages to Create?

The `rust_api` itself only handles assembly: reading configuration, creating the `AppState`, and registering interfaces from each package as routes (a few hundred lines).

| Package | Responsibility | Current Code (in `services/`) | External Interface |
|---|---|---|---|
| `retain-pdf-accounts` | Accounts, login sessions, page quotas (including credit/debit ledger), invitation codes, admin panel, platform settings | `accounts` (including `page_quota`), `platform_settings` | `/auth`, `/account`, `/admin` |
| `retain-pdf-providers` | Model and OCR service providers, credentials, model invocation, connectivity testing | `credentials`, `provider_probe`, `model_executor`, `model_provider_headers`, `provider_api`, `model_requests_api` | `/providers`, `/credentials` |
| `retain-pdf-ingest` (Entry Point) | Uploads, validation, quota deduction, task creation, startup | `uploads`, `jobs/creation`, `jobs/validation`, `jobs/launcher`, `jobs/snapshot_factory`, `jobs/runtime_gateway`, `jobs/ocr_artifact_reuse` | `POST /uploads`, `POST /jobs`, `POST /documents/:id/translate`, `POST /documents/:id/ocr` |
| `retain-pdf-files` (Output) | All files: finished products, previews, intermediate products, original text and cover of books | `artifacts`, `derived_artifacts`, `download_generation`, `download_names`, `jobs/downloads` | `/jobs/:id/files/…`, `/documents/:id/files/…` |
| `retain-pdf-jobs` | The remaining parts of tasks: querying, operations, progress, reporting, reading, translation, data, model token usage | The remaining parts of `jobs`, `job_data`, `quality`, `query_execution`, `document_pages`, `usage` | Everything under `/jobs` except `files` |
| `retain-pdf-library` | Books, bookshelves, collections, full-text search | `library` (including `book_projection`, `collection_workspace`), `merge` (pending, see Section 5) | `/documents`, `/library`, `/collections`, `/search` |
| `retain-pdf-glossaries` | Glossaries | `glossaries` | `/glossaries` |
| `retain-pdf-ai` | AI Q&A, Agent, calculations, document operations (global shutdown for multi-user mode) | `ai`, `agent_*`, `document_operations`, `public_document_operations*` | `/ai`, `/internal`, `/assets` |
| `retain-pdf-platform` | Synchronization, backup, fonts, overall usage aggregation, health check | `sync`, `backup`, `fonts`, `health_api` | `/sync`, `/backups`, `/fonts`, `/usage`, `/health`, `/ready` |

Some clarifications:

- **Glossaries should be in a separate package:** Task creation requires reading the glossary (`resolve_task_glossary_request`), so the entry point depends on the glossary. Similarly, "translating a book" requires calling the entry point from the library. If the glossary were placed in the library package, it would create a cycle: Library → Entry Point → Library.
- **Usage is two separate things:** `usage` tracks model token usage, and the data comes from the ledger files in each task directory, so it belongs with the task package. The three addresses (task reporting, book usage, overall aggregation) all call the task package's facade. Commercial versions use page quota debit and credit, which is tracked in the account package's ledger, and is a different thing.
- **The entry point should be a separate package:** It's a fixed point, and being a separate package ensures that the entry point contract is enforced by the compiler.

### Naming Convention: `retain-pdf-<domain>`

All new packages will start with `retain-pdf-` (decided on 2026-10-15). Existing packages have inconsistent names (e.g., `retain-core`, `rust_api`, `retain-jobsd`, `retainpdf-cli`), so it's recommended to change them to the same prefix:

| Current Name | New Name | Explanation |
|---|---|---|
| `rust_api` | `retain-pdf-api` | Only responsible for assembly |
| `retain-core` | `retain-pdf-core` | Shared types, path rules |
| `retain-data` | `retain-pdf-data` | Events, credentials format, synchronization |
| `retain-db` | `retain-pdf-db` | Database |
| `retain-config` | `retain-pdf-config` | Configuration |
| `retain-proc` | `retain-pdf-proc` | Subprocess tools |
| `retain-jobs` | `retain-pdf-runner` | **Rename is more than just adding a prefix:** It's the task runner (`job_runner`). Changing it prevents conflicts with the new `retain-pdf-jobs` (task interface). |
| `retain-jobsd` | `retain-pdf-runnerd` | Task scheduling process |
| `retainpdf-cli` | `retain-pdf-cli` | Command-line interface |

- **Only change package names, not executable file names:** The executables `rust_api`, `retain-jobsd`, and `retainpdf` are referenced by startup scripts, Docker, and the desktop version. Keep the original names using `[[bin]] name` to avoid deployment issues.
- The renaming of existing packages is a simple mechanical replacement (`retain_core::` → `retain_pdf_core::`, approximately 40 files; `retain_data::`, approximately 50 files) and requires changing the package names in the CI system (`cargo test -p`). This should be done in a separate commit to avoid mixing it with other changes.

### Dependency Direction (Only Downwards, No Cycles)

```
                     rust_api（assembly）
                           │
          ┌────────────────┼──────────────────┐
         ai            platform             （remaining packages）
          │
       library ──────────┐
          │              │
         jobs ───────▶ files
          │              │
       ingest            │
          │              │
      glossaries         │
          │              │
      providers          │
          │              │
       accounts ◀────────┘
          │
  retain-pdf-core / -data / -db / -runner（existing底层packages, renamed; "reading a task by ID" moves down to this layer)
```

- Upper layers can depend on lower layers, but lower layers cannot depend on upper layers. Layers at the same level cannot depend on each other.
- Cross-package dependencies can only go through the facade of each package (only the `lib.rs` file exposes the facade). Internal functions are not accessible.
- The compiler enforces these rules: if they are violated, the code will not compile, eliminating the need for separate check scripts.

## 4. How Can One Person Manage This?

### Narrow the Scope of What You Need to Worry About

| Access Policy (Multi-User Mode) | Count | Explanation |
|---|---|---|
| Website accounts available | 93 | **This is what needs to be maintained on a daily basis.** |
| Only for administrators | 37 | Admin panel, credentials, backup - changes are less frequent. |
| Disabled | 52 | AI, Agent, internal interfaces, old aliases |
| No login required | 5 | Login/registration, health check |

### Let Machines Enforce Rules, Not Humans

1. **Interface Registry:** Each package has its own `endpoints.rs` file, with one entry per interface, specifying the method, path, handler function, access policy, and a one-sentence description. Route registration and access control are generated from this registry.
2. **Automatically Generated Interface Directory:** This aggregates all entries into a single document, allowing you to see all interfaces, who can use them, and which package they belong to.
3. **Contract Snapshot Tests:** The external interface definitions and return formats are locked down. If something changes unexpectedly, the tests will fail.
4. **Frozen Domains:** Packages that are not being actively developed (e.g., `retain-pdf-ai`, which is already disabled in multi-user mode) can be "frozen" with snapshot tests.
5. **Only Open One Package at a Time:** If the facade of other packages hasn't changed, you don't need to look at them.

## 5. Problems to Solve Before Decomposing

1. **Dependency Cycle Between Tasks / Merge / Derived Artifacts:** `jobs ↔ merge ↔ derived_artifacts`. This cycle must be broken before the components can be moved into separate packages. This corresponds to batch 3 in the `services` refactoring.
2. **The `files` package needs to "load tasks":** Currently, downloading code calls `jobs::query::load_supported_job`. This will create a reverse dependency from `files` to `jobs`.
   **Decision:** Move the functionality of "reading a task by ID and confirming the format is supported" down to a lower layer. This function is heavily used by the `tasks`, `files`, and `library` packages. It's essentially a database read and not part of the task's business logic. Moving it down eliminates the cycle, as the `files` package will depend on this lower layer, and the `tasks` package remains the top-level dependency.
3. **Where does `merge` (book merging) belong?** It both generates merged catalogs (like files) and serves book reading (like the library). The decision on where to place it will be made during cycle breaking.
4. **Task structure is being directly accessed everywhere:** 42 files and 343 places directly access `job.request_payload.*.*`. Before decomposing, this needs to be refactored into "question" methods to reduce dependencies.
5. **Shared return types:** `models::api` is referenced by 117 files. Before decomposing, this needs to be separated into domain-specific types.

## 6. Order of Operations

Each step should be merged separately, so stopping halfway won't cause more problems.

| Step | Task | Status |
|---|---|---|
| 0 | Interface registry snapshot + prevent dependency cycles between services | Merged (`refactor/api-freeze-baseline`) |
| 1 | `services` batch 1: Move modules only used by tasks to `jobs/`, and page quotas to `accounts/` | Merged, see above |
| 2 | `services` batch 2: Move bookshelf projections and collection workspaces to `library/`, keep only one copy of book title and page rules | Merged, see above |
| 3 | Output: Standardize file interfaces according to the [interface organization plan](20261015-Organize%20Job%20and%20File%20APIs.md), with a single `open(task, filename)` for internal access | Merged (`refactor/api-files`), see [File Output Implementation Notes](20261015-File%20Export%20Implementation%20Notes.md) |
| 4 | Entry Point: Keep only one submission function | Merged (`refactor/api-entry`), see [Entry Point Implementation Notes](20261015-Entry%20Point%20Implementation%20Notes.md) |
| 4.5 | Categorize the remaining 8 classes under `/jobs` according to the [interface organization plan](20261015-Organize%20Job%20and%20File%20APIs.md), with new addresses, routes, handler functions, and `services/jobs/` business logic divided into 9 categories | Merged (`refactor/api-categories`), see [Task Interface Categorization Implementation Notes](20261016-task-interface-categorization-implementation-notes.md) (This step was missed in the original plan, added on 2026-10-16) |
| 5 | `services` batches 3-5: Break dependency cycles, with only one facade for each domain | Merged (breaking dependency cycles: `refactor/api-cycles`), creating facades: `refactor/api-facades` |
| 6 | Refactor task structure into "question" methods, add checks to prevent regression | Merged (`refactor/job-questions`), see [Task Question Method Implementation Notes](20261016-task-QA-method-implementation-notes.md) |
| 6.5 | Rename existing packages to `retain-pdf-*`, in a separate commit | Merged (`refactor/package-rename`), see [Package Renaming Implementation Notes](20261016-package-renaming-implementation-notes.md) |
| 7 | Decompose into independent packages by domain, starting with `retain-pdf-files` (most independent, also the one just reorganized in step 3) | 2026-10-15: The order was changed to start with the glossary package first, and the task package last (see the decision in the README of the directory); create the base package `retain-pdf-api-base` (`refactor/api-base`), see [Base Package Implementation Notes](20261016-foundation-package-implementation-notes.md); the glossary package is `refactor/crate-glossaries`, see [Glossary Package Decomposition Implementation Notes](20261016-glossary-package-splitting-implementation-notes.md); the platform package is `refactor/crate-platform`, see [Platform Package Decomposition Implementation Notes](20261016-platform-package-splitting-implementation-notes.md); the providers package is `refactor/crate-providers`, see [Providers Package Decomposition Implementation Notes](20261016-provider-package-splitting-implementation-notes.md); the accounts package is `refactor/crate-accounts`, see [Accounts Package Decomposition Implementation Notes](20261016-account-package-splitting-implementation-notes.md); the ingest package is `refactor/crate-ingest` (only the upload part is decomposed, task creation is kept in the task package), see [Ingest Package Decomposition Implementation Notes](20261016-entry-point-package-splitting-implementation-notes.md).  The `files`, `ai`, and the first 6 packages above have been merged. The files package is `refactor/crate-files`, see [Files Package Decomposition Implementation Notes](20261016-file-package-splitting-implementation-notes.md); the AI package is `refactor/crate-ai`, see [AI Package Decomposition Implementation Notes](20261016-AI-package-splitting-implementation-notes.md). The files and AI packages have been merged. The preparation for decomposing the tasks package is merged (`refactor/jobs-crate-prep`), see [Task Package Preparation Implementation Notes](20261016-task-package-splitting-preparation-implementation-notes.md); keeping task creation in the task package, see [Decision to Keep Task Creation in the Task Package](20261016-decision-to-put-task-creation-in-task-package.md); the task package is `refactor/crate-jobs`, see [Task Package Decomposition Implementation Notes](20261017-task-package-splitting-implementation-notes.md); the library package is `refactor/crate-library`, see [Library Package Decomposition Implementation Notes](20261017-library-package-splitting-implementation-notes.md). All 9 domain packages have been decomposed. |
| 8 | Create the interface registry and automatically generate the interface directory | 2026-10-17: The plan is for users to implement this as originally planned, in two separate branches: the registry and the directory are in `refactor/endpoint-registry`, see [Interface Registry](20261017-interface-registry.md); access control will be changed to check the registry in `refactor/access-from-registry`, see [Access Control Implementation Notes: Checking the Registry](20261017-implement-access-control-registry-lookup.md) |

## 7. Decisions on Pending Items

All pending items from 2026-10-15 have been decided:

- [x] The `ingest` (entry point) **should be a separate package**.
- [x] Existing packages **should be renamed** to `retain-pdf-*`: This will be done in a separate commit before starting the first new package (`refactor/api-freeze-baseline`). Only the package name will be changed; the executable file names will remain the same.
- [x] The `glossaries` (glossary) **should be a separate package** (placing it in the library would create a cycle). The total number of packages will be 9.
- [x] `usage` (model token usage) **should be in the task package**. Page quota ledger should remain in the accounts package.
- [x] The function to "load tasks" **should be moved down to a lower layer**.
> English translation of [docs/ops/planning/plugin-architecture/20261112-后端插件化总方案.md](../../../../../../docs/ops/planning/plugin-architecture/20261112-后端插件化总方案.md). The Chinese original is authoritative.

# Backend Plugin Architecture

**Status:** Defined plan, to be implemented one branch at a time.
**Date:** 2026-11-12
**Scope:** Extension points for the backend (Rust modular monolith + Python pipeline), with frontend changes documented and handled by the frontend team.

## 1. Motivation

Following the DeepSeek Harness philosophy ("Everything is a Plugin"), we are aiming to plugin-ify as much of the backend as possible.

Currently, we have a problem: the same functionality is duplicated in multiple places across the codebase. This leads to maintenance headaches, increased risk of bugs, and difficulty in adding new features.

| Extension Point | Files Modified for a New Implementation | Existing Issues |
|---|---|---|
| OCR Service Providers | 39 Rust files, 25 frontend files | 4-5 different definitions for service providers; GLM OCR not recognized by the command line; missing `glm_ocr` in the `job-status` contract; "piecewise result delivery" relies on `provider == "glm_ocr"`, leading to display bugs during parallel processing. |
| Translation Interface and Provider Presets | ~20 files | The same protocol has been implemented 4 times (Python official call, Rust probe, Rust executor, translation agent); the preset table in Rust states "consistent with the frontend" but has already diverged. |
| Pipeline Stages/Substages | 15-20 new stages | The list of substages is different between Rust and Python. |
| Failure Classification | 4-6 categories | The Rust fallback category is missing `billing`; rate limiting is written as `rate_limited` (Python uses `upstream_rate_limited`). |
| Rendering Engine | ~18 files | Default value `rpr_fit`; Python functions use the default parameter `"typst"`. |

A complete list of extension points can be found in the [Extension Point Inventory](20261112-Extension-Point-Inventory.md).

## 2. Learning from DeepSeek Harness (and what not to)

While Cordis, a component of DeepSeek Harness, can only run in JavaScript and uses runtime plugin loading, which is not suitable for our Rust and Python environments (desktop shell main process 10-22 has already been tested with Cordis, see [desktop-cordis-pilot](../../../../../../docs/ops/planning/desktop-cordis-pilot/README.md)), we can adopt its principles.

**What to learn:**

1. **A capability is defined by a single definition, implemented by multiple providers, and consumed based on the definition, not the provider's name.** Consumers are unaware of the underlying implementation.
2. **Capabilities are listed in a manifest, and code should query capabilities, not provider names.**  The code should not contain checks like `provider == "glm_ocr"` outside of the plugin directory.
3. **An interface is created only when there is a second implementation.** If there is only one implementation and it is unlikely to change, it should not be plugin-ified.
4. **Configuration is validated before startup, with clear error messages and paths.** Configuration is layered (default < deployment < task-specific), and the final effective configuration can be printed.
5. **Stable error codes are used for cross-language communication, and code tables are used for consistency.**
6. **Each extension point has a reusable contract test suite.** Each implementation passes a factory to run the tests; test stubs are regular implementations with pre-recorded responses.
7. **Shutdown is done in a specific order:** First, stop accepting new work, then complete existing work, and finally, shut down resources (the restart on 11-02 killed 620 tasks because of this missing step).

**What not to learn:**

* Runtime hot-swapping and automatic rebuilding of dependencies after they disappear: We are dealing with batch tasks, and assembling them once at startup is sufficient.
* Granularity of "everything is a plugin": They have 374 packages, and a single capability requires at least 3 packages.
* Generic event bus: They acknowledge its lack of intuitiveness and difficulty in reasoning about ownership.
* Scripting expressions in configuration; silent failures due to missing dependencies; silent skipping when patch matching fails.
* Plugin marketplace and user-installed plugins: Multi-user and commercial versions were discontinued on 10-16.

## 3. Boundaries

| Plugin-ified (Multiple Implementations) | In-Kernel (Single Implementation) |
|---|---|
| OCR Service Providers, OCR Result Converters | Task creation, queuing, retries, failure recovery |
| Translation Interface Protocols, Provider Presets, Translation Engines | Storage paths, product output |
| Key Validation Probes | Databases, interface routing and registration tables |
| Rendering Engines and Modes | Child process spawning and termination |
| Export Formats | Accounts and permissions |
| Pipeline Stages and Substages (registered, not pluggable processes) |  |
| Failure Classifications, Terminology Sources |  |

## 4. What a Plugin Looks Like in Our System

### 4.1 Manifest: A Single Definition for Each Extension Point, Read by All Languages

*   **Location:** `backend/config/<extension_point>.json` (OCR already has `ocr_providers.json`), formatted according to JSON Schema defined in `contracts/`.
*   **Rust: Embedded at compile time** (`include_str!`), eliminating handwritten "fallback definitions" when the file is not found. Deployment can include an overlay file that merges on a per-item basis (whole-line replacement, adding new items), with validation at startup and clear error messages indicating which field in which item is invalid.
*   **Python: Reads the same file** (bundled with the package), also without handwritten fallback definitions.
*   **Command-line tools** read the manifest via Rust packages, and the **frontend** reads it via an API (e.g., `GET /providers/ocr`), instead of maintaining its own copy.
*   The manifest contains **capabilities** (e.g., whether to deliver results piecewise, page limits, key requirements, whether to use a translation key, key validation), which the code should query.

### 4.2 Interfaces and Registration Tables

*   **Rust:** One trait per extension point, with a single registration table. The registration is written in a single, explicitly listed file (not using link-time magic like `inventory` for easier maintenance). Consumers use `&dyn Trait` instead of `match` statements on enumerations.
*   **Python:** Existing registration mechanisms like `register_ocr_provider_driver` and `register_ocr_adapter` are extended to other extension points.
*   **Security:** An architectural check is added: concrete implementations are not allowed outside the plugin directory (allowed locations are defined in the registration). The manifest, contract enumerations, and registration tables must be consistent (tested for consistency).

### 4.3 Contract Tests

Each extension point has a test suite in `backend/pipeline/devtools/tests/<extension_point>/contract/` (Python) or the corresponding Rust package's `tests/` (Rust). The test suite uses "an implementation" as a parameter. Adding an implementation involves adding a row to the implementation list in the tests and providing a pre-recorded response.

### 4.4 External Plugins (Final Step)

The only clean plugin format that works across languages is an **out-of-process plugin**: a standalone program that reads input and writes output according to a JSON contract. Command-line OCR service providers (like GLM-OCR) already work this way. Once the initial steps are finalized, this will be formalized into a protocol and extended to other areas like export formats.

## 5. Steps

Each step will be implemented in one or more branches, merged incrementally, without breaking existing behavior, and with no changes to interfaces. Steps that are no longer valuable can be stopped, and completed parts can be used independently.

| Step | Description | Frontend Coordination | Completion Criteria |
|---|---|---|---|
| P0 | This plan and the extension point inventory | - | Merged |
| **P1** | **OCR Service Providers** (split into 5 branches) | Yes | Add a command-line service provider by only modifying: one manifest entry, one Python driver, one converter, one set of replay data, and one test. |
| P2 | Translation Interface Protocols and Provider Presets: One table for protocols, one for presets, consumed by Python, Rust probes, and Rust executors. | Yes (presets read from API) | Rust executor uses the `openai_responses` preset; only one preset table exists. |
| P3 | Pipeline Stage Registration: Stage specifications are included in the contract; the list of substages has only one source. | Possibly (progress display) | Rust and Python substage lists are generated from the same manifest or are compared for consistency. |
| P4 | Failure Classification: Rust and Python use the same failure code table. | No | Rust fallback categories and Python values are consistent, and tested for consistency. |
| P5 | Rendering Engines and Modes, Export Formats, Key Validation Probes | Yes | Only one location for default values; adding an export format only requires modifying a manifest entry and implementing the functionality. |
| P6 | Translation Engines, Terminology Sources | Minimal | Same as above. |
| P7 | External Plugin Protocol (out-of-process plugin) | No | An OCR program outside the repository runs according to the protocol. |

### P1 OCR Service Provider Branches

1.  **P1a: Manifest as the sole source of truth:** The `ocr_providers.json` file adds capability fields (piecewise delivery, page count limits, key requirements, key validation, document links) and a schema. Rust embeds the manifest, Python reads the same file, and handwritten fallback definitions are removed. Command-line service provider tables read the manifest (and add GLM-OCR).
2.  **P1b: Capability-based determination:** Checks for capabilities like `ocr_streams_pages` and key borrowing are changed from name-based checks to manifest lookups. The `GET /providers/ocr` API returns capabilities and limits (X2 in the API review); an architectural check prevents concrete implementations from appearing outside the plugin directory. The frontend changes to read this API and removes its own `providers.ts` file.
3.  **P1c: Rust-side integration:** Rust-specific service providers (MinerU, Paddle self-built services) are integrated into a single trait, and the scattered `match` statements in ~12 files are replaced with registration table lookups. The `job-status` service provider field in the contract is generated from the manifest.
4.  **P1d: Contract tests:** A contract test suite for OCR drivers and converters, running each implementation with replay data.
5.  **P1e: Key validation probe registration:** The `/providers/<provider>/validate-token` API is driven by the registration table, and GLM-OCR is added (X5 in the API review).

## 6. Agreements

*   **Frontend: Only additive changes:** Existing fields and addresses are preserved. Frontend changes are documented in `docs/core/frontend/backend-changes-handoff.md`, and the frontend team is notified before each merge.
*   Each branch follows the full set of pre-merge checks in `CLAUDE.md`. Translation tests are run in both directions when the translation package is modified.
*   After each step is completed, a record of the implementation is added to this directory (`YYYYMMDD-<step>_implementation_record.md`), and this file is not modified.
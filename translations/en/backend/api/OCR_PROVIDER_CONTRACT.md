> English translation of [backend/api/OCR_PROVIDER_CONTRACT.md](../../../../backend/api/OCR_PROVIDER_CONTRACT.md). The Chinese original is authoritative.

# OCR Provider Contract

This document addresses a single question:

**Within `rust_api`, what responsibilities does the OCR provider layer have, and what does it *not* have?**

Related documentation:

- Overall architectural boundaries:
  [`RUST_API_ARCHITECTURE.md`](RUST_API_ARCHITECTURE.md)
- Current API map:
  [`CURRENT_API_MAP.md`](CURRENT_API_MAP.md)
- Stage runtime contract:
  [`STAGE_EXECUTION_CONTRACT.md`](STAGE_EXECUTION_CONTRACT.md)
- Paddle OCR API summary:
  [`../packages/retainpdf-data/src/ocr_provider/paddle/API_SUMMARY.md`](../packages/retainpdf-data/src/ocr_provider/paddle/API_SUMMARY.md)

## 1. Goals

The goal of the `ocr_provider` layer is *not* to execute the complete OCR process, but rather to provide:

- Provider identity recognition
- Provider capability declaration
- Provider transport client
- Provider state mapping
- Provider error classification

In other words:

- "Who is this provider?"
- "What does it support?"
- "What does its reported status mean?"
- "How should its failures be categorized?"

## 2. Current Directory Structure

- [../packages/retainpdf-data/src/ocr_provider/mod.rs](../../../../backend/packages/retainpdf-data/src/ocr_provider/mod.rs)
- [../packages/retainpdf-data/src/ocr_provider/types.rs](../../../../backend/packages/retainpdf-data/src/ocr_provider/types.rs)
- [../packages/retainpdf-data/src/ocr_provider/catalog.rs](../../../../backend/packages/retainpdf-data/src/ocr_provider/catalog.rs)
- [../packages/retainpdf-data/src/ocr_provider/mineru](../../../../backend/packages/retainpdf-data/src/ocr_provider/mineru)
- [../packages/retainpdf-data/src/ocr_provider/paddle](../packages/retainpdf-data/src/ocr_provider/paddle)

## 3. Responsibilities

### 3.1 `types.rs`

This module is responsible for shared data structures used by providers:

- `OcrProviderKind`
- `OcrProviderCapabilities`
- `OcrProviderDiagnostics`
- `OcrTaskStatus`
- `OcrProviderErrorInfo`

Rules:

- This module contains shared contracts only.
- It does not contain provider-specific transport logic.

### 3.2 `catalog.rs`

This module is responsible for registering provider metadata:

- `provider_definition`
- `provider_capabilities`
- `is_supported_provider`
- `ensure_provider_diagnostics`

Rules:

- When adding a new provider, register it here first.
- The `capabilities` should be summarized in a single location, which must be here.
- The initialization logic for `diagnostics` should not be scattered throughout the runner.

### 3.3 `<provider>/client.rs`

This module is responsible for provider communication:

- Constructing requests
- Calling external APIs
- Parsing responses

This module is *not* responsible for:

- Job lifecycle
- Routing
- Translation/render decisions

### 3.4 `<provider>/status.rs`

This module is responsible for mapping provider-specific states to a unified state:

- For example:
  - Provider raw state -> `OcrTaskState`
  - Provider raw message -> stage/detail

### 3.5 `<provider>/errors.rs`

This module is responsible for mapping provider-specific errors to a unified error classification:

- For example:
  - Invalid token
  - Expired token
  - Upload failed
  - Poll timeout

## 4. Dependencies

Allowed:

```text
job_runner -> ocr_provider
ocr_provider/catalog -> ocr_provider/<provider>
ocr_provider/<provider> -> ocr_provider/types
```

Prohibited:

```text
ocr_provider -> routes
ocr_provider -> services/jobs/presentation
ocr_provider -> translation/render logic
```

## 5. Current Runtime Conventions

The `job_runner` side should only consume provider metadata through these unified entry points:

- `parse_provider_kind`
- `require_supported_provider`
- `provider_definition`
- `provider_capabilities`
- `ensure_provider_diagnostics`

Specifically:

- The initialization of `OcrProviderDiagnostics` should not be written manually in multiple modules.
- It is currently unified into `ensure_provider_diagnostics`.

## 6. Minimal Steps for Adding a New Provider

If we need to integrate a third provider, the minimal steps should be:

1. Create a new directory: `../packages/retainpdf-data/src/ocr_provider/<provider>/`
2. Implement:
   - `client.rs`
   - `status.rs`
   - `errors.rs`
3. Register in `catalog.rs`:
   - `kind`
   - `key`
   - `capabilities`
4. Expose the provider module in `mod.rs`
5. Integrate the transport dispatch in `job_runner/ocr_flow`

Things to avoid:

- Do not add provider-specific checks in `routes`.
- Do not add provider-specific checks in `services/jobs/facade`.
- Do not add provider initialization logic in `process_runner`.

## 6.1 Boundary with `job_runner/ocr_flow`

The responsibilities of `ocr_provider` and `job_runner/ocr_flow` are divided as follows:

- `ocr_provider`:
  - Responsible for provider client, state mapping, error classification, and capability declaration.
- `job_runner/ocr_flow`:
  - Responsible for orchestration of OCR subtasks, workspace management, provider raw/result persistence, and normalization.

More specifically:

- `ocr_flow/mod.rs`:
  - Is the single orchestrator for OCR sub-processes.
- The construction of the provider client and the selection of local/remote transport branches must be handled in `ocr_flow/mod.rs`.
- Other sub-modules in `ocr_flow/*` should not become a second orchestrator.
- The understanding of the provider raw token should be as concise as possible in a dedicated helper, such as the Paddle Markdown artifact helper.

## 7. Boundaries and Constraints

### Boundary 1

The provider layer does not perform complete job orchestration.

### Boundary 2

The provider layer does not make translation decisions.

### Boundary 3

The provider layer does not return HTTP view models.

### Boundary 4

Provider capabilities can only be registered in one place; we should not have `match kind` statements scattered everywhere.

The current registration point is:

- [catalog.rs](../../../../backend/packages/retainpdf-data/src/ocr_provider/catalog.rs)
> English translation of [backend/packages/retainpdf-data/src/ocr_provider/TASK.md](../../../../../../../backend/packages/retainpdf-data/src/ocr_provider/TASK.md). The Chinese original is authoritative.

# MinerU Provider Refactoring Task

Goal:

- Establish an independent OCR provider API layer within `rust_api`.
- Implement the `MinerU` provider first.
- Avoid further coupling of MinerU API details into the current translation/rendering workflow.
- Organize the provider's state, errors, and original artifact information into stable Rust structures for easier debugging and future integration with other OCR APIs.

## Scope

This refactoring only affects the Rust API workspace.

Allowed changes:

- `services/api/crates/retainpdf-data/src/ocr_provider/**`
- Supplement the corresponding sections in `docs/api/` (external interface documentation; `API_SPEC.md` will no longer be updated after 2026-11-24).

Do not modify:

- The Python translation pipeline.
- The Python rendering pipeline.
- The `document_schema` core contract.

## Directory Structure Goal

Maintain an independent provider layer under `services/api/crates/retainpdf-data/src/ocr_provider/`.

Recommended structure:

- `ocr_provider/mod.rs`
- `ocr_provider/types.rs`
- `ocr_provider/mineru/mod.rs`
- `ocr_provider/mineru/client.rs`
- `ocr_provider/mineru/models.rs`
- `ocr_provider/mineru/status.rs`
- `ocr_provider/mineru/errors.rs`

Minor adjustments to the structure are allowed, but the following requirements must be met:

- MinerU API code must be placed in a separate folder.
- State mapping must be independent.
- Error mapping must be independent.
- Avoid further embedding MinerU HTTP calls in `routes/` or `job_runner.rs`.

## Mandatory Goals

### 1. Define Base Types for the OCR Provider Layer

At least the following types are required:

- `OcrProviderKind`
- `OcrTaskState`
- `OcrTaskHandle`
- `OcrTaskStatus`
- `OcrArtifactSet`
- `OcrProviderCapabilities`

Requirements:

- `OcrTaskState` is an internal unified state and does not directly expose the raw MinerU state literals.
- However, `OcrTaskStatus` must retain the provider's raw state fields for debugging purposes.

Recommended unified states should include at least:

- `Queued`
- `WaitingUpload`
- `Running`
- `Converting`
- `Succeeded`
- `Failed`
- `Unknown`

### 2. Implement Mapping from MinerU Raw State to Internal State

This should cover states explicitly mentioned in the README:

- `waiting-file`
- `pending`
- `running`
- `converting`
- `done`
- `failed`

Requirements:

- Preserve the original state string.
- Provide a corresponding internal unified state.
- Provide an entry point to generate human-readable stage/detail descriptions.

### 3. Implement MinerU Raw Errors to Internal Error Classification

At least the following error types should be handled:

- HTTP status errors
- Authorization errors
- Upload link request failures
- Upload failures
- Polling timeouts
- Provider returning a "failed" status
- Result download failures
- Result unpacking failures
- Provider returning a structure with missing fields

Requirements:

- Error types should not be just strings.
- The provider's original message, code, trace_id, and other context must be preserved.
- Errors should be easily returned as clear errors by the API layer.

### 4. Create an Independent Client for MinerU API Calls

At least the following functionalities should be extracted:

- Requesting an upload link
- Uploading a file
- Querying batch/task status
- Downloading results

Requirements:

- `job_runner.rs` should no longer directly handle MinerU API semantics.
- The routing layer should only be responsible for receiving requests and returning responses.
- The provider client should handle HTTP calls and response parsing.

### 5. Provide State and Original Information Output for Debugging

This is a key requirement; simply making it "work" is not enough.

At least the following information should be provided:

- Provider's raw state
- Provider's task_id / batch_id
- trace_id
- Original error code / error message
- Availability of `full_zip_url`
- Status of each stage (upload link request, upload, polling)

If appropriate, this information can be attached to:

- Job's extended artifacts / diagnostics fields
- Or a new provider diagnostics structure

Requirements:

- The frontend and debugging interfaces should be able to directly consume this information.
- Avoid relying on lengthy logs for debugging in the future.

### 6. Add Minimal Tests

At least the following tests should be added:

- State mapping tests
- Error mapping tests
- Key response parsing tests

If time allows, add:

- Provider state description tests

## Out of Scope

The following should not be modified in this refactoring:

- The Python `ocr/mineru_provider/` directory
- The `document_schema` core contract
- Moving the entire workflow to Rust
- Starting to integrate a second OCR provider

## Engineering Principles

- This is only the provider API layer, not the business workflow layer.
- MinerU is an implementation of a provider, not a system-level contract.
- Other OCR APIs should also be able to reuse this layer of abstraction.
- You are not just writing "MinerU support"; you are writing "the first draft of a framework for multiple OCR providers."

## Delivery Requirements

Upon completion, please provide:

1. A list of files that were added/modified.
2. A list of stable types within the current provider layer.
3. A list of MinerU states that have been covered.
4. A list of error classifications that have been covered.
5. A list of tests that were run and the results of `cargo check`.
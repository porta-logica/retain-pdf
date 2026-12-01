> English translation of [backend/pipeline/retainpdf_pipeline/services/pipeline_shared/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/services/pipeline_shared/README.md). The Chinese original is authoritative.

# Pipeline Shared Explanation

The `services/pipeline_shared/` directory contains components that are shared across different stages of the pipeline but do not belong to any specific provider.

During the translation packaging process (see `docs/ops/planning/translation-package/`), the three essential components used for translation have been moved to the base package (`backend/base/README.md`) (specifically, `retainpdf_base`). This directory now only contains a summary of those components:

- `retainpdf_base.events` (formerly `events.py`)
  A unified Python worker for writing stage events. All fine-grained OCR/translation/rendering events should be written to `logs/pipeline_events.jsonl` through this module.
- `retainpdf_base.contracts` (formerly `contracts.py`)
  Defines the standard output labels and summary file names used by provider/translation/rendering workers.
- `retainpdf_base.io` (formerly `io.py`)
  A neutral JSON file writing helper.
- `summary.py`
  Contains the pipeline summary generation and printing logic shared by the main worker (requires reading the OCR normalization report, so it remains in the pipeline).

Design Boundaries:

- This directory only contains stage-level shared protocols and does not include provider-specific semantics like those found in MinerU or Paddle.
- It only contains general capabilities required by the main pipeline and does not include translation strategies, rendering implementations, or OCR adaptation details.
- The `ocr/mineru_provider/` directory can continue to maintain compatibility wrappers, but new main pipeline dependencies should preferably point to this directory.
- The core meaning of events must be written as top-level fields and should not be hidden within the `payload`.
- The `message` field is for human consumption only; the frontend and Rust API should not rely on it to determine the stage.

## Event Field Conventions

Python raw events must consistently include the following fields:

- `user_stage`: `ocr | translation | render | done`
- `stage`: Python internal machine stage
- `substage`: Machine-readable sub-stage
- `stage_detail`: User-readable description
- `event_type`: Raw event type, e.g., `stage_progress`
- `semantic_event_type`: Semantic event type, e.g., `progress`
- `progress_current`
- `progress_total`
- `progress_unit`
- `payload`

Currently stable sub-stages include:

- `ocr_processing`
- `normalizing`
- `translation_prepare`
- `domain_inference`
- `page_policies`
- `continuation_review`
- `translation_batches`
- `translation_tail_retry`
- `garbled_repair`
- `agent_repair`
- `final_untranslated_recovery`
- `render_prepare`
- `render_prewarm`
- `render_pages`
- `render_compile`

When adding new sub-stages, the Rust mappings must be updated accordingly:

- `backend/packages/retainpdf-core/src/models/job/stage.rs`
- `backend/packages/retainpdf-jobs/src/progress/live_stage/canonical_events.rs`

For a more complete specification, see:

- `docs/core/rust_api/11-阶段事件与失败协议.md`

The goal of this layer is not to add another layer of abstraction, but to consolidate capabilities that were previously located under `ocr/mineru_provider/*` and are actually used throughout the entire process into neutral modules, making it easier to evolve the backend into a "modular monolith."
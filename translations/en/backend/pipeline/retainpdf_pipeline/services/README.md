> English translation of [backend/pipeline/retainpdf_pipeline/services/README.md](../../../../../../backend/pipeline/retainpdf_pipeline/services/README.md). The Chinese original is authoritative.

## Internal Shared Services for the Pipeline

This directory, `retainpdf_pipeline/services/`, is for services within the Python package and is not the root directory of the migrated, older `services/` directory. Currently, only [pipeline_shared](pipeline_shared/README.md) is retained: this provides pipeline summaries that are shared across stages. Stage events, stdout protocols, and JSON IO have been moved down to the base package [retainpdf-base](../../../base/README.md).

## Current Module Assignments

| Responsibility | Actual Location |
|---|---|
| OCR provider, MinerU, document structure and adaptation | [ocr](../ocr/ocr_provider/README.md), [document_schema](../ocr/document_schema/README.md), [mineru](../ocr/mineru_provider/README.md) |
| Translation strategies, model invocation, and result backfilling | Separate package [retainpdf-translation](../../../translation/README.md); only the worker wrapper [translate](../translate/README.md) remains within the pipeline. |
| Layout, rendering, and PDF output | [render](../render/README.md) |
| Workflow orchestration | [runtime/pipeline](../runtime/pipeline/README.md) |
| Common configurations and basic tools | [foundation/config](../foundation/config/README.md), [foundation/shared](../foundation/shared/README.md); those shared by the pipeline and translation are in the base package [retainpdf-base](../../../base/README.md). |

The descriptions previously listed in this directory are now outdated. Do not recreate copies of `services/translation`, `services/rendering`, or provider implementations.

## Boundaries

- `pipeline_shared` does not contain provider-specific semantics, translation strategies, or rendering implementations.
- Raw OCR output is first transformed into a standardized input by the document adaptation layer before being passed to subsequent stages.
- When modifying cross-stage protocols, synchronize both upstream and downstream consumers and tests. Do not change protocols by moving directories.
- Module-specific testing and development tools remain with the corresponding module; no new common library layers are introduced here.
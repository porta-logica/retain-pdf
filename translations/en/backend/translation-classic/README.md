> English translation of [backend/translation-classic/README.md](../../../../backend/translation-classic/README.md). The Chinese original is authoritative.

# retainpdf-translation-classic

A standard translation engine (`import retainpdf_translation_classic`), separated from the `retainpdf-translation` translation package on 2026-11-20.
(The rationale for splitting the translation package into a base and two engines is described in [this document](../../docs/ops/planning/translation-package/20261120-Split%20the%20Translation%20Package%20into%20a%20Base%20Layer%20and%20Two%20Engines.md)).
This engine is used when the task's `translation.engine` is set to `legacy` (default).

- Responsibilities: Batch processing in chunks (`workflow/book_flow.py`, `workflow/batching/`, `workflow/scheduling/`, `llm/shared/orchestration/`),
  streaming translation following OCR (`workflow/streaming_flow.py`), handling garbled characters and providing fallback solutions (`services/agents/`, `services/postprocess/`),
  pre-translation preparation (`services/preparation/`, `workflow/preparation_step.py`), refinement and editing (`services/refine/`, `services/editorial/`),
  table translation (`services/tables/`), task memory (`services/memory/`), result caching (`llm/shared/cache/`).
- Directory structure: The directory structure is the same as the original package.  For example, `retainpdf_translation.workflow.book_flow` is now `retainpdf_translation_classic.workflow.book_flow`.  Follow this pattern for other paths. Components that remain in the base package (e.g., rule checker, review summary, memory updater protocol, concurrency parameters) are still located within the translation package.
- Dependencies: This package depends on the base package (for document reading, paragraph continuation, page policies, backfilling, breakpoints, checklists, quality checks, request layer, and prompts), but the translation package does *not* depend on this package.
  The entry point for execution is registered in the engine registry `retainpdf_translation.workflow.engines` using a "module:function" string for lazy loading. Prompts are located in the translation package's `prompts/` directory.
- Public API: The public API is provided by `retainpdf_translation_classic.public` (including pre-rendering refinement (`run_refine_for_render`) and table translation).
- Boundaries: The boundaries are checked by the pipeline architecture validation script `backend/pipeline/devtools/architecture_checks/translation_engines.py`.
  This script checks which modules belong to this engine (`CLASSIC_MODULES`), whether the modules are placed in the correct package, and whether the translation package imports this package. Other translation rules (layering, private symbols, etc.) are also handled.
  This package is considered part of the overall translation package, so the rules remain the same, and are written as `retainpdf_translation.X`.
- Testing: Behavioral tests are run together with the translation package in `backend/pipeline/devtools/tests/translation` (`run_translation_tests.py`).
  The `tests/` directory within this package only contains smoke tests.
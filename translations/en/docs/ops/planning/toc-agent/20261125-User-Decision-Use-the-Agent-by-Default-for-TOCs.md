> English translation of [docs/ops/planning/toc-agent/20261125-用户定：目录默认用agent.md](../../../../../../docs/ops/planning/toc-agent/20261125-用户定：目录默认用agent.md). The Chinese original is authoritative.

# User Request: Default to using the "toc agent" for catalogs

2026-11-25. After reviewing the [actual results from line 1](./20261125-line1: toc agent translation.md) (7 books, catalog translated in one go, consistent terminology throughout the book, fewer requests; incorrectly split entries were flagged and rejected, reverting to regular translation), the user requested: "Change to using the agent."

## What was changed (same branch: feat/toc-agent)

- The `translation.toc` parameter in the pipeline now defaults to "agent" (`DEFAULT_TOC_MODE` in `translate/toc_stage.py`, default values for all three specifications and entry points). Older specifications that don't have this key will also default to "agent."
- The `translation.toc` parameter has been added to the Rust task parameters (`TRANSLATION_TOC_MODES = translate / agent`, default is "agent"): This is included in job creation validation, task details display, and the provider specifications used by the pipeline.  The Rust value mapping and the Python `TOC_MODES` are tested to ensure consistency and default values.
- The contracts `create-job.v1`, `library-documents.v1`, and `job-status.v1` have been updated to include "toc," and the backend contracts image has been synchronized. The TypeScript code has been regenerated.  The two specifications for the "golden" fixtures have also been updated to include "toc."
- No changes are required on the frontend (it defaults to "agent" if not specified). This has been documented in the handover notes.

## Impact

- For new tasks and re-runs of existing translations: Books that have catalog entries extracted at the text level (these require a re-run after OCR normalization to generate the entries) will initially generate several requests for the catalog agent. Catalog entries and corresponding text headings will no longer be requested separately. Books without catalog entries will remain unchanged.
- To disable: Set `translation.toc = "translate"` when creating a new task.
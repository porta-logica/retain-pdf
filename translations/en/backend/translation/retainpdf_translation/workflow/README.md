> English translation of [backend/translation/retainpdf_translation/workflow/README.md](../../../../../../backend/translation/retainpdf_translation/workflow/README.md). The Chinese original is authoritative.

# Workflow Boundaries

`retainpdf_translation.workflow` is the orchestration layer for the entire translation process.
It is responsible for bringing together stable protocols, strategy/context preparation, LLM execution, result feedback, persistence, diagnostics, and event handling,
but no single file should be responsible for all of these functions.

## Entry Points and Overall Flow

- `execution.py`:
  Provides the external entry point and handles request objects.
- `shutdown_drain.py`:
  During translation, when a SIGTERM signal is received (indicating runtime termination, cancellation, or timeout), this script first drains any pending requests: it stops accepting new requests, waits for up to 2 seconds for any in-flight model requests to complete, writes the final state, and then exits.
  If any requests fail to return, their results are considered unknown (2026-11-26, state management Z1).  The `execution.py` module wraps the entire translation process.
- `execution_plan.py`:
  Generates an immutable execution plan based on OCR JSON, strategy configuration, glossaries, context, and provider diagnostic configuration.
- `execution_runner.py`:
  Executes the execution plan and writes out aggregated outputs such as manifests, reviews, and diagnostics.  If the entire book has not been translated, it includes the most common upstream errors in the error message.
- The overall book flow is no longer located here (moved out in 2026-11-20).  Instead, for each task, the `translation.engine` is used to load the appropriate engine via `engines.py`:
  - For standard translation: `retainpdf_translation_classic.workflow.book_flow` (default) and `streaming_flow` (for parallel OCR and translation).
  - For agent-based translation: `retainpdf_translation_agent_engine.agent_flow` (using `backend/translation-agent`), which passes each page to the agent core, with the rest of the process remaining the same.
- `engines.py`:
  A registry of translation engines (moved out in 2026-11-20). It provides the entry point for each engine, and the execution plan is looked up based on the task's `translation.engine`.  The "module:function" string is lazily loaded, and the base module does not import the engines. The boundaries are enforced by `devtools/architecture_checks/translation_engines.py`.
- `prepare.py`:
  Contains the common initial part of the `prepare_book_payloads` function used by both engines (reading templates, handling continuation segments, page policies, and context window). This was moved from `book_flow.py`.
- `preparation_step.py`:
  Performs pre-translation preparation for the standard translation engine (terminology pre-scanning, review, style guide). The execution plan is accessed via `engines.py`.
- `stages.py`:
  Aggregates stage functions from the `phases/` directory, and `book_flow` and `streaming_flow` use functions from here.

## Subdirectories

- `phases/`:
  Contains the various stages of the book translation process: batch translation, continuation, page policies, error correction, and event handling.
- `batching/`:
  Defines the rules for batch construction: de-duplication, low-risk batching, fast-path planning and pending unit selection, and batch execution.
  It does not handle provider transport or page file persistence.
- `scheduling/`:
  Handles queue allocation, tail retries, fallback mechanisms for failures, page ordering, and metrics. `batch_runner.py` uses this to run batches in parallel or sequentially.
- `checkpoint/`:
  Implements checkpointing for resuming translations: identity (verification), preparation, resumption, pre-submission checks, and storage.
  The fingerprint for resuming (calculated by `identity.py`) is determined only by the input (original text, page range, mode, rules, glossary, model, and engine). The domain recognition result (`domain_context`) and any user-defined translations are *not* included in the fingerprint (2026-11-26): these are outputs of the model, and changing them would invalidate the fingerprint, potentially causing a "fingerprint mismatch" error that would require re-translating the entire book. Existing checkpoints are re-evaluated using the old algorithm ( `legacy_translation_identities`), which guesses several old domain recognition results and whether user-defined translations were used. If a match is found, the translation is resumed normally, and a new fingerprint is recorded. If a cross-task resumption fails to match, a warning-level stage event is triggered (payload `resume_checkpoint_discarded`), including the reason for the failure, instead of just a single line in stdout.

## Other Files

- `pages.py`, `page_policies.py`, `page_range.py`:
  Handle reading page payloads, page policies and continuation reviews, and page range management.
- `translation_workflow.py`:
  Defines the filename convention for each translated page (`page_translation_path`).
- `refine.py`, `editorial.py`:
  Perform post-submission refinement (error correction and targeted modifications) and multi-round editorial revisions on the submitted translations.
- `revision.py`:
  Writes revisions back to the translated text: validation, atomic payload modification, checkpoint advancement, and revision record appending.
- `recovery.py`:
  Moves completed translations to a new, unpublished task replica.

## Boundary Rules

- Workflows can orchestrate services, but should not contain provider-specific HTTP logic.
- Workflows can emit pipeline events, but the event contracts must be stable, and the stage should not be inferred from log messages.
- Batch scheduling should not dictate translation quality policies; it should only execute pre-prepared units and expose structured failures.
- Result flushing should not rebuild the global translation-unit state unless explicitly requested by the caller.
- Rendering preheating is part of the rendering preparation stage of the pipeline, and the translation package should not import rendering modules.
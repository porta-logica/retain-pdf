> English translation of [backend/translation/README.md](../../../../../backend/translation/README.md). The Chinese original is authoritative.

# retainpdf-translation

This package (`import retainpdf_translation`), along with the pipeline `retainpdf-pipeline`, the math package `retainpdf-math`, and the base package `retainpdf-base`, are siblings.
It performs a single task: transforming OCR payloads into translatable results that can be persisted, backfilled, and rendered.

- Dependencies: `retainpdf_base` (stage events, JSON persistence, paths, keys), `retainpdf_math` (formula rules), `requests`, `urllib3`, `PyMuPDF`.
  **Do not import the pipeline** (the pipeline depends on the translation package, which creates a circular dependency; gatekeepers: `check_translation_library_self_contained`, `tests/test_package.py`).
- The worker shell is located in the pipeline at `backend/pipeline/retainpdf_pipeline/translate/`.  In Rust, it's started with `python -m retainpdf_pipeline.translate --spec ...`.
  The shell reads the stage specification, creates a task directory, writes events and stdout logs, and then calls `retainpdf_translation.public`.
- Testing:  Behavioral tests for translation are located in `backend/pipeline/devtools/tests/translation` (which requires tools from the devtools package).  `run_translation_tests.py` runs the full test suite.  The `tests/` directory within this package contains only the package's own smoke tests (does not import the pipeline, uses package-specific prompts, and `public` can be imported separately).

This package does not handle PDF reading and writing, nor does it handle MinerU unpacking.

## Stage Boundaries

The formal inputs and outputs for the Translation stage are fixed:

- Inputs:
  `document.v1.json`, translation strategy parameters, translation output directory
- Outputs:
  Per-page translation payloads, translation summaries, translation diagnostics

Explicitly excluded responsibilities:

- Directly consuming provider raw JSON, zip files, or unpacked directories.
- Handling source PDF page writing, layout overrides, and final PDF delivery.
- Managing OCR provider uploads, polling, downloads, and normalization.

## Default Translation Strategy

The default strategy is designed to mimic a human translation process, rather than feeding the entire page information to the model:

1. Current block priority:
   Each translation uses the original text of the current item as the sole output. Context, terminology, and document memory can only辅助理解 and cannot be translated into the current block.
2. Terminology injection based on matches:
   User glossaries and automatic document memory are not fully injected into the prompt. The main translation chain first matches the source text of the current item or current batch with terminology, and only injects the matched `preferred` term as a translation preference; `preserve/canonical` and similar hard constraints are prioritized through placeholder protection.
3. Context injection on demand:
   By default, complete paragraphs of plain text do not include preceding or following context to reduce prompt size and avoid mis-translation of adjacent paragraphs into the current block. Context from reading order is only included for scenarios such as column/page continuation, candidate continuation, figure captions, connecting word fragments, and short, incomplete fragments.  The `mode="all"` flag can be used to retain the entire neighboring context for debugging legacy behavior.
4. Quality fallback is non-negotiable:
   An item with `should_translate=true` cannot end with an empty translation. Ordinary translation, retry for short texts, encoding repair, and agent repair should all treat an empty translation as a fixable issue; advanced options can control the context/terminology/quality budget, but should not disable the final empty translation fix guarantee.

### Advanced Options

The backend translation request supports three advanced options that are written to the stage spec and passed to the Python translation execution layer by Rust:

| Field | Default Value | Possible Values | Meaning |
| --- | --- | --- | --- |
| `context_mode` | `needed` | `needed` / `all` / `off` | Controls reading-order context. `needed` provides context only for incomplete fragments, continuations, and figure captions; `all` reverts to the old behavior of including all neighboring context; `off` completely disables context. |
| `glossary_mode` | `matched` | `matched` / `all` / `off` | Controls user glossary injection. `matched` injects only the terms that match the current item/batch; `all` passes the entire glossary to the prompt; `off` disables glossary injection. |
| `memory_mode` | `matched` | `matched` / `broad` / `off` | Controls automatic document memory. `matched` injects only the historically matched terms for the current item/batch; `broad` injects a document-level summary; `off` disables memory injection. |

These options only affect the prompt context budget and the scope of terminology/memory injection, not the final quality fallback. Empty translations, severe English residue, and placeholder errors must still be handled by the subsequent repair chain.

By default, automatic document memory is only read once at the beginning of the job with a `JobMemorySnapshot`, and the worker does not write back to `job-memory.json` during concurrent translations. This prevents large PDFs from repeatedly locking files, refreshing prompt memory, and slowing down subsequent batches. To debug legacy behavior, you can set `RETAIN_TRANSLATION_LIVE_MEMORY_UPDATES=1` to allow the backfilling stage to continue updating the job memory in real-time.

Current stable handover points:

- The upstream OCR stage should converge the provider results into `document.v1.json`.
- The downstream rendering stage should only consume the translation artifacts persisted here and should not attempt to re-understand the OCR provider's private fields.

Current default translation artifact protocol:

- `translation-checkpoint.v1.json`:
  Created at the start of the translation, recording the input fingerprint, attempt, current phase, pending items per page, and persistent progress.
  Atomically updated after each dirty-page flush; it is a recovery protocol and does not indicate that the artifacts are ready for rendering.
- `translation-request-journal.v1.jsonl`:
  A request-level write-ahead journal independent of the checkpoint. Each LLM call persists the `dispatch` before being issued, and persists the `terminal` after receiving a response or explicit failure. It only records the request hash, phase, and result category, and does not save the prompt, response, API key, or provider URL.
- `translation-manifest.json`:
  Submitted only after validation of the untranslated items, recording a stable mapping from page index to the translation payload file, for reading by the rendering stage.
  It also includes lightweight metadata such as glossary summaries, diagnostic summaries, and the `invocation` field.
  The current official path is consistently marked as `stage_spec`.
- Per-page translation payloads:
  Currently persisted as one JSON file per page, and the manifest is responsible for declaring how these files should be discovered by the rendering stage.
- Stage spec:
  The `translate-only` entry point supports `job_root/specs/translate.spec.json` (`translate.stage.v1`).
- Debug artifacts:
  - `artifacts/translation_diagnostics.json`
  - `artifacts/translation_debug_index.json`

## Translation Payload Schema

The per-page translation payload is now divided into two layers:

1. Top-level contract fields
2. `metadata` for debugging/bridging

The top-level contract fields include:

- `block_kind`
- `block_class`
- `layout_role`
- `semantic_role`
- `structure_role`
- `policy_translate`
- `asset_id`
- `reading_order`
- `raw_block_type`
- `normalized_sub_type`

Current convention:

- The translation chain primarily reads only these top-level contract fields for classification, style hints, policies, payload backfilling, and diagnostics; the broad carrier/behavior classification reads `block_class`.
- The `metadata` can be retained, but its purpose is limited to debugging, provider tracing, and bridging `continuation_hint/provider warning`.
- `raw_block_type` and `normalized_sub_type` are written to restore old caches/retries/checkpoints, but are only allowed to be used for compatibility projections and diagnostics and are not authoritative business classifications for new tasks.
- New logic should not use `metadata.layout_role`, `metadata.semantic_role`, or `metadata.structure_role` as formal semantic entry points.
- If block semantics change in the future, prioritize changes to the contract projection in `document.v1 -> TextItem -> payload` only and avoid downstream modules having to re-parse `metadata`.

Recovery and compatibility conventions:

- New tasks first generate `translation-checkpoint.v1.json`; after exporting and verifying, atomically write to the manifest, then submit the checkpoint as `complete/committed`; the rendering entry only accepts both being completed simultaneously.
- Workers use process-level file locks to ensure that only one checkpoint writer is active for the same attempt; the operating system releases the lock if the process crashes.
- New retry attempts only copy the checkpoint and per-page payload from the old attempt; if the input fingerprint does not match, the copy is explicitly abandoned and starts from an empty directory, leaving the old attempt unchanged.
- The input fingerprint includes the prompt hash, translation protocol/strategy version, and routing strategy version; using old attempt page results is prevented when translation semantics change.
- The phase of the checkpoint can only progress along `preparing -> policy_ready -> translating -> repairing -> validating -> committed`, and items that have been completed cannot be reverted to pending.
- Translated items that pass validation are atomically written to the unit cache and fsync; this is a more granular recovery layer between page flushes, but cannot eliminate ambiguity caused by "upstream has processed, response lost during disconnection".
- Retry attempts copy the `translation-request-journal.v1.jsonl`; dispatches that do not have a matching terminal are marked as historical ambiguities, and a new record of `prior_ambiguous=true` is created when the same request hash is sent again. This can audit disconnected windows, but cannot guarantee deduplication or prevent duplicate billing when the provider does not have a formal idempotency protocol.
- The Rust API registers the journal as a `translation_request_journal_jsonl` artifact and returns `translation_request_recovery` in the Job Detail / diagnostics. If there are active ambiguities or the journal is corrupted, ordinary rerun and default translation retries will be paused; only submitting `ambiguous_request_policy=accept_duplicate_risk` will create a recovery task, and this acceptance record will be persisted to the new task's `request_payload.translation.accepted_ambiguous_request_risk`.
- Successfully translated tasks without a checkpoint are still read using the old manifest protocol.
- The translation artifact protocol is fixed as `translation-manifest.json` + per-page payload, and the rendering stage no longer supports the old per-page JSON direct scan mode.
- The default loading path is already a strict contract, and payloads lacking the above top-level fields will directly report an error.
- The `translate-only` worker called by the Rust workflow now requires `--spec`.
- API credentials are no longer required to be written to the stage spec; use `credential_ref` in the spec, which is injected with the real key by the runtime environment.

## Debug Loop

There is a minimal, reproducible chain for locating "why a particular item was not translated / downgraded / retained as the original text":

1. First, examine the debug artifacts:
   - `translation_diagnostics.json` for global statistics.
   - `translation_debug_index.json` for item-level indexing.
2. Then, examine each individual item:
   - `backend/pipeline/devtools/replay_translation_item.py`
3. If batch regression is needed, use promptfoo:
   - `backend/pipeline/devtools/promptfoo/`
   - First, use `scan_drift.py` to find saved vs. replayed drift items, then use `capture_case.py` to create a case artifact.

The Rust API exposes the following:

- `GET /api/v1/jobs/{job_id}/reports/translation`
- `GET /api/v1/jobs/{job_id}/translations`
- `GET /api/v1/jobs/{job_id}/translations/{item_id}`
- `POST /api/v1/jobs/{job_id}/translations/{item_id}/replay`

## Subdirectories and Boundaries

The top-level directories are divided by stable responsibilities. New code should be placed in these directories and not added to the root directory.

The package root directory only contains `__init__.py` and `prompt_loader.py`. New code should not be added to the package root directory; external modules that require translation capabilities should primarily use `public/`.

| Directory | Responsibility | What not to do |
|---|---|---|
| (`retainpdf_pipeline/translate/entrypoints/` in the pipeline) | Worker entry points: `translate-only`, book translation pipeline. Belongs to the pipeline, not in this package. | Do not place business rules; the translation package should not depend on it. |
| `workflow/` | Translation workflow orchestration, stage scheduling, batch/worker assignment, and main process persistence. | Do not directly construct provider HTTP payloads; do not write specific policy rules. |
| `core/` | Stable domain model and data protocol: item contract, `document.v1` reading, translation payload, manifest, orchestration. | Do not call LLMs; do not manage job lifecycles. |
| `services/` | Translation business capabilities: policy, continuation, classification, context, terms, memory, quality, agents, postprocess, results. | Do not create external entry points; do not directly depend on the runtime pipeline. |
| `llm/` | LLM provider, prompt protocol, cache, response parsing, retry, and validation entry points. | Do not read OCR files; do not decide on page-level workflows. |
| `artifacts/` | Structured diagnostics, debug index, review artifacts, runtime statistics output. | Do not make business decisions; do not call providers. |
| `public/` | Stable facade for translation external production code used by runtime, rendering, ocr_provider, etc. | Do not write business logic; do not expose internal temporary helpers. |

### External Public Entry Points

Offline repair uses `retainpdf_translation.public.prepare_relocated_translation_copy`: the caller first obtains the standardized document and block relocation mapping from the OCR layer, and the translation workflow is responsible for reusing the translation in the new copy, remapping manifest/diagnostic references, and updating checkpoint fingerprints and generations. It does not read provider raw data, call OCR/LLMs, or modify the original task. Subsequent publication of the copy is still handled by the existing persistence process. The `CheckpointStore`, checkpoint state progression, and fingerprint helpers remain internal implementations and are not public capabilities that can be called by repair scripts. This script must not bypass the entry point by importing translation internals or expanding the allowlist.

Production code that references this module must only allow:

- `retainpdf_translation.public`: stable contract shared by runtime, rendering, ocr_provider, etc., such as glossary entries, provider runtime defaults, translation manifest reading, item role helpers, formula protection helpers, and diagnostics writers.
- `retainpdf_pipeline.translate.entrypoints.*` (worker shells in the pipeline)
  CLI/worker entry scripts.

The following production directories should not directly import translation internals:

- `runtime/pipeline/**`
- `render/**`
- `ocr/ocr_provider/**`
- `ocr/mineru_provider/**`
- `ocr/document_schema/**`

These directories are prohibited from directly referencing:

- `translate.core`
- `translate.services`
- `translate.llm`
- `translate.workflow`
- `translate.artifacts`

If these external modules truly need new translation capabilities, they should first be designed as stable contracts and added to `public/`, and then called externally.

### Dependency Direction

Target dependency direction:

```text
retainpdf_pipeline.translate (worker shell, in the pipeline)
  -> retainpdf_translation.public / workflow, and the pipeline's foundation, retainpdf_base
retainpdf_translation (packages)
  -> only depends on this package, retainpdf_base, retainpdf_math; do not import the pipeline
     (gatekeeper: check_translation_library_self_contained)
workflow
  -> core / services / llm / artifacts
core
  -> core
services
  -> core / llm / artifacts
llm
  -> core / artifacts
artifacts
  -> core
public
  -> core / workflow / llm provider runtime / artifacts
```

Boundaries that have already been established:

- `core` only contains pure contracts, data reading, payload manipulation, and text rules, and does not import `services`, `workflow`, or `llm`.
- `llm` does not read `services/context`, `services/memory`, `services/quality`, or `services/terms`.
- `artifacts` does not read `services/agents` or LLM control context; the review summary construction is in `services/agents/review_artifact.py`.
- `services` can combine `core`, `llm`, and `artifacts`, but does not depend on `workflow`.

Deleted compatibility shims:

- `translation/from_ocr_pipeline.py` -> `translation/entrypoints/from_ocr_pipeline.py`
- `translation/translate_only_pipeline.py` -> `translation/entrypoints/translate_only_pipeline.py`
- `translation/item_reader.py` -> `translation/core/item_reader.py`
- `translation/session_context.py` -> `translation/services/context/session_context.py`
- `translation/services/context/models.py` -> `translation/core/context/models.py`
- `translation/services/context/unit_context.py` -> `translation/core/context/unit_context.py`
- `translation/services/terms/glossary.py` -> `translation/core/terms/glossary.py`
- `translation/services/terms/abbreviations.py` -> `translation/core/terms/abbreviations.py`
- `translation/services/terms/injection.py` -> `translation/core/terms/injection.py`
- `translation/services/quality/checks.py` -> `translation/llm/validation/quality.py`

These shim files have been removed from the main codebase. The architecture enforces this, and new code should directly reference the correct paths.

### Payload Structure

The `core/payload/` directory now contains only the payload contract and data operations:

- `manifest.py`: Responsible for reading and writing the translation manifest.
- `ops.py`: Responsible for reading and writing common payload fields.
- `translations.py`: Responsible for writing translation results and status fields.
- `formula_protection.py`: Responsible for formula protection markers within the payload.
- `template_contract.py`, `template_records.py`, `template_sync.py`: Responsible for template contracts, records, and synchronization.
- `parts/`: Responsible for processing the pure data after the payload has been split, such as applying transformations, result entries, group splitting, result status, summaries, and translation units.

Policy-related mutations, checks, and defaults have been moved to `services/policy/payload_rules/`.  Unified policy state writing is located in `core/payload/parts/policy_state.py`, and runtime policy decisions are made in `services/policy/verdict.py`:

- `policy_mutations.py` and `legacy_policy_mutations.py`: Responsible for writing policy-related fields.
- `policy_defaults.py`: Responsible for foundational/default translatable determinations during the reset phase.
- `legacy_policy_checks.py`: Responsible for pure checks in the legacy policy for CJK characters, reference entries, and mixed literals.
- `core/payload/parts/policy_state.py`: Responsible for unified writing of `classification_label`, `should_translate`, `skip_reason`, and `final_status`.
- `services/policy/verdict.py`: Responsible for unified decisions on whether to call the model, whether to allow preserving the original text, and whether to block export.
- The `strip_injected_reminders` function in `llm/result_canonicalizer.py`:  Removes `<ip_reminder>…</ip_reminder>` reminders injected by the interface during translation, leaving only the translated text (scheduled for 2026-11-03).
- `services/policy/command_listing.py`:  Handles command-line or code (Tcl, shell commands, and command syntax, which OCR often identifies as plain text) by not sending it to the model and preserving the original text (designated as `command_listing`, scheduled for 2026-11-03).  It only analyzes the original text, removing paired `$…$` formulas and noting that code markers are predominant, with minimal English filler words.

Restrictions:

- `llm/providers/**` should not import `workflow`, `runtime.pipeline`, or `rendering`.
- `policy/**` should not import `llm/providers` or `runtime.pipeline`.
- `payload/**` should not import `llm/providers`, `workflow`, or `rendering`.
- `memory/**` should not import `llm/providers`, `workflow`, or `rendering`.
- The `translation/**` directory as a whole should not import `render`.

These rules are being gradually enforced by `backend/pipeline/devtools/check_pipeline_architecture.py`.  Currently, this focuses on preventing new, out-of-bounds dependencies, while legacy entry points will be migrated in batches.

The current architecture enforcement covers:

- Root directories can only contain `__init__.py` and `prompt_loader.py`; worker shells within the pipeline can only contain `__main__.py`, `entrypoints/`, and `translation_stage.py`.
- This package should not import the pipeline (`retainpdf_pipeline.*`, including worker shells).
- Outside the production directory, the translation contract can only be used through `retainpdf_translation.public`.
- The `public/` directory must remain lazily exported to avoid eager imports that could trigger the workflow or rendering processes.
- The removed shim paths cannot be referenced.
- The `translation` directory should not directly import `runtime.pipeline`.
- The `translation` directory as a whole should not directly import `render`.

## Main Workflow

1. `core/ocr/` reads the unified intermediate layer `document.v1.json` and extracts page blocks.
2. If the input is the provider's raw JSON, it is first converted to `document.v1` by `retainpdf_pipeline/ocr/document_schema/adapters.py` in the pipeline (the OCR normalization stage is already complete in production).
3. `workflow/pages.py` generates translation templates for each page and loads the payload (the page filename convention is defined in `workflow/translation_workflow.py`).
4. `core/orchestration` populates layout information and orchestration metadata.
5. `services/continuation` first consumes upstream `continuation_hint` and then uses rules to merge consecutive paragraphs into a unified translation unit.
6. `services/policy` determines which blocks to skip based on the pattern.
7. The `llm` component calls the model in batches for translation, caching, and retries, and unifies placeholder/segment/fallback control.
8. `core/payload` writes the translation results back to the page payload and saves the final JSON.

Additional conventions:

- The main translation code should not directly understand the raw JSON structure of a specific OCR provider.
- The default output in the main translation code is "per-page translation payload + translation-manifest.json". This layer is responsible for the content and mapping protocol, not the final PDF filename and rendering mode.
- Blocks that already have the `skip_translation` tag in `document.v1` must be filtered out in the `core/ocr/json_extractor.py` extraction stage and should not be included in the translation candidates.
- Text with semantic extensions like `abstract` can still be included in the translation. Blocks like `reference_entry` and `formula_number`, which providers have explicitly marked for skipping, should not be included in the payload.
- The extraction stage prioritizes explicit `content.kind / layout_role / semantic_role / structure_role / policy.translate`; the default main chain no longer infers the main content from `derived.role / sub_type / raw_type / tags`.
- The extraction stage expands the `continuation_hint` on the block into the `ocr_continuation_*` fields in the payload.
- The `continuation` component currently uses a provider-first strategy: it prioritizes consuming same-page `intra_page` provider hints; cross-page `cross_page` hints are only consumed when "adjacent pages + clear order + layout_zone matches page-end/page-start boundaries + sufficient text length" and are otherwise retained but not directly used for concatenation.
- If you only want to check for problems with OCR normalization, prioritize looking at `document.v1.report.json`.
- When reading the report summary on the Python side, use the pipeline's `retainpdf_pipeline/ocr/document_schema/reporting.py`.

The default whitelist for main content is now fixed as:

- `content.kind == "text"`
- AND `policy.translate == true`

This means:

- Whether the main content enters the translation chain should be decided during the normalization/adapter stage.
- The default main chain in translation no longer re-guesses `footer/header/page_number/table/image/code/reference_content`.
- Old local skip/rewrite rules for things like `ref_text`, `mixed_literal`, and `metadata_fragment` have been removed from the default main chain.

## Glossary v1

The glossary linkage is currently divided into two input layers:

- Named glossary resources: Stored in the Rust API and then referenced by `glossary_id`.
- Inline terms within a task: Passed directly with the task in the `glossary_entries` field.

Before entering Python, the Rust side will complete:

- Term entry normalization.
- Deduplication.
- Merging of named glossary resources with inline terms.
- Coverage statistics for the same `source`.

The translation stage currently performs only two actions:

- Injects the merged glossary into the LLM control context as a translation preference hint.
- After translation, statistics on term hits are written to `translation-manifest.json`, diagnostics files, and the pipeline summary.

Runtime injection rules:

- Before calling the LLM, the glossary entries matching the current item or batch's source text are written to the prompt.
- Abbreviations are also injected only after matching the source text to avoid irrelevant abbreviations polluting the current paragraph.
- Hard terms like `preserve` and `canonical` only apply to matched source text fragments and do not perform unconditional replacements throughout the entire document.
- If the source text does not match a specific term or abbreviation, that entry will not be included in the current prompt and will not affect the current cache key.

Things that are explicitly not done:

- No post-translation forced replacements.
- No guarantee that each term will match.
- No direct parsing of Excel files.

## Agent v1

The current agent is not an independent process or a new provider gateway, but rather a role-based capability encapsulation within the translation service layer. It reuses the existing `llm/shared/provider_runtime.py` and does not bypass the existing model, `base_url`, `api_key`, and structured output protocol.

Roles that have been implemented:

- `TerminologyAgent`: Avoids sending the entire glossary to each prompt by only including glossary entries that match the current source text and abbreviations.
- `ConsistencyReviewerAgent`: Performs rule-based quality checks on the translation results, such as detecting English remnants, inconsistent placeholders, and missing terms.
- `RepairAgent`: Constructs LLM repair tasks for fixable issues and only repairs the current item, without expanding the context.
- `TranslationAgentRuntime`: Unifies the execution of LLM agent tasks, by default using the active provider's `request_chat_content`.
- `TranslationAgentCoordinator`: Serves as the orchestration entry point for the service layer, chaining terminology, review, and repair into a stable interface.

First edition boundaries:

- An agent can construct tasks, execute tasks, parse results, write diagnostics, or create review artifacts.
- An agent does not directly read OCR files, decide on page-level workflows, or write the final PDF.
- An agent does not introduce new SDKs; new providers are still connected to `llm/shared/provider_registry.py`.
- Multi-agent orchestration is initially kept within the translation layer, and external APIs only expose stable products and diagnostics.

Current main integration:

- After translation batches and garbled text repair, it enters the `agent_repair` post-processing stage.
- By default, `RETAIN_TRANSLATION_REPAIR_PROFILE=fast`, which means the agent repair only uses a small budget for fallback repairs to avoid a small number of anomalous paragraphs slowing down the entire book.
- `fast` defaults to fixing a maximum of 8 candidate segments; when there are few candidates, the number is reduced based on the number of untranslated items.
- `quality` will increase the agent repair budget and is suitable for offline tasks that prioritize quality.
- It can be completely disabled by `RETAIN_TRANSLATION_AGENT_REPAIR_LIMIT=0`.
- It can be skipped by `RETAIN_TRANSLATION_AGENT_REPAIR=0`.
- Only fixable issues such as English remnants, missing terms, and protocol shell issues are repaired.
- Hard errors such as placeholder quantity/order errors, mathematical separator imbalances, and context injection are only written to the skip diagnostics and are not allowed to be guessed by the repair agent.

Repair profiles:

- `RETAIN_TRANSLATION_REPAIR_PROFILE=fast`: The default mode. Skips heavy garbled text reconstruction and preserves a small agent repair budget and final untranslated recovery.
- `RETAIN_TRANSLATION_REPAIR_PROFILE=quality`: Prioritizes quality. Enables a larger agent repair and final recovery budget, suitable for tasks that are not sensitive to speed.
- Individual overrides:
  `RETAIN_TRANSLATION_GARBLED_RECONSTRUCTION=1`
  `RETAIN_TRANSLATION_AGENT_REPAIR=0|1`
  `RETAIN_TRANSLATION_AGENT_REPAIR_LIMIT=N`
  `RETAIN_TRANSLATION_FINAL_RECOVERY_MAX_ITEMS=N`
- Final untranslated recovery (final untranslated recovery) by default recovers up to 64 segments plus 1% of the total number of segments (as of 2026-11-03; previously fixed at 64) in both the fast and quality modes; segments that cannot be recovered are converted to dead links, preserved in their original form, and do not block export; segments exceeding the quota are still blocked from export.

Future advancement order:

1. First, bring more existing "post-translation checks / repairs / term injections" into the coordinator.
2. Then, connect failure retries, English remnant repairs, and term consistency repairs into a configurable pipeline.
3. Finally, consider cross-paragraph consistency agents or document-level term memory agents to avoid making too many changes to the main process at once.

## Concurrency and Failure Handling

- For the DeepSeek official API, the default number of translation workers is set to 1000 via the Rust API. The `translation.workers` field in the request body can still be used to override this value.
- The Python HTTP connection pool is scaled based on the `configured_workers` parameter, with a default maximum of 1000. This maximum can be temporarily reduced using the `RETAIN_TRANSLATION_HTTP_POOL_MAX` setting.
- The default budget for the main translation channel is still determined by the calling path. Timeouts, 429 errors, 5xx errors, and connection errors will trigger a bounded transport recovery mechanism, with a default of 4 attempts and a maximum wait time of 60 seconds from the first transport failure.
- This behavior can be adjusted using `RETAIN_TRANSLATION_TRANSPORT_RECOVERY_ATTEMPTS=N` and `RETAIN_TRANSLATION_TRANSPORT_RECOVERY_SECONDS=N`. Setting the seconds value to 0 disables this retry mechanism.
- Before sending a request, the transport layer must first fsync the request journal. Concurrent dispatch uses a group commit window of approximately 5ms to merge fsync calls. A failure to persist the journal will prevent the request from leaving the process.
- Retry attempts are executed after the main queue, allowing for 2 HTTP attempts by default and using a longer timeout.
- 400/401/402/403 errors are not retried. 401/403 errors (invalid key or insufficient permissions) and 402 errors (insufficient account balance) will halt the entire translation process. The first instance of a rejected request will be recorded in the `TranslationRunDiagnostics.record_credential_rejection` object for the current run, along with the base URL and key. Subsequent requests using the same credentials will be rejected. This check is performed before, after, and during post-processing of batch translations. Rejections result in the error "Translation API key rejected by upstream" (402 is "Translation API account balance insufficient"), which is categorized as `auth_failed` or `upstream_quota_exhausted` and cannot be retried. Incoming requests are still processed, and translated chunks are still written to disk. This behavior applies only to the default legacy engine (Python directly sending requests). Agent engines and the Rust executor will stop if they encounter 401/402/403 errors.
- 4xx errors are first evaluated based on the business code in the response body (`llm/shared/upstream_error_codes.py`, 2026-11-23). Not all 429 errors are due to rate limiting. Balance, quota, and budget limits can result in 429 errors (OpenAI `insufficient_quota`, `credit_balance_exhausted`, `*_spend_limit_exceeded`, `organization_usage_limit_exceeded`, `billing_hard_limit_reached`; Anthropic `details.error_code=enforced_spend_limit_reached`, official addresses may not include a `retry-after` header for 429 errors, 400 errors such as "credit balance is too low" or "reached your specified ... API usage limits"; Baich 1113, 1308–1321; Qianwen `CommodityNotPurchased`, `PrepaidBillOverdue`, `PostpaidBillOverdue`, `BudgetLimitExceeded`, `Arrearage`, `AllocationQuota.FreeTierOnly`, Coding Plan hour/week/month allocated quota exceeded; OpenCode "Policy budget exceeded"). The `UpstreamQuotaExhausted` error is raised, similar to 402, causing the translation to stop on the first rejection. The credentials are recorded, and the entire translation is halted. This error is categorized as `upstream_quota_exhausted` and the error message is "Translation API account balance or quota insufficient (HTTP 429, OpenAI business code insufficient_quota: quota insufficient)". Baich 1311 and 1315 (the key's plan cannot use this model) raise `UpstreamAccessDenied`, which stops the translation and is categorized as `auth_failed`. The error includes `status_code`, `provider_code`, and `provider`. True rate limiting errors (OpenAI may not have a code / `rate_limit_exceeded` / `slow_down`, Anthropic with `retry-after` and `ramp_limit_exceeded`, Baich 1302, 1305, Baich's `insufficient_quota` which is TPM rate limiting) are still handled by retrying and respecting the `Retry-After` header. The agent engine and Rust executor follow the same rules for both protocols.
- Several other "unhelpful" error codes are listed in the `fix/llm-request-codes` file (2026-11-23):
    - **Model unavailable:** OpenAI `model_not_found`, Anthropic `not_found_error`, Qianwen `ModelNotFound` / `model_not_found` / `model_not_supported` / `WorkSpaceNotFound` / `Endpoint.AccessDenied` (calling a deprecated snapshot) / `invalid_parameter_error` with a message indicating that the model is not enabled or does not exist, Baich 1211, and **any 404 error** (even if the endpoint URL is incorrect). The `UpstreamModelUnavailable` error is raised, similar to 401/403, causing the translation to stop and the entire translation to be halted. This error is categorized as `upstream_model_unavailable` (`failure_category=auth`), and the frontend displays a "go to settings" link. The error is not retried, and `resume_from=translation` is used to resume the translation after the model is configured. Only the "credential + model" combination is recorded (`record_credential_rejection(model=…)`). Other models using the same key (e.g., for proofreading) can still be used. The `raise_if_credential_rejected` function only checks for the model. Previously, each chunk failed independently, making it difficult to determine the root cause.
    - **Region not supported:** OpenAI 403 `unsupported_country_region_territory`, or a 403 message stating that the country, region, or territory is not supported. The `UpstreamRegionUnsupported` error (a subclass of `UpstreamAccessDenied`) is raised, causing the entire translation to stop. The error code is `upstream_region_unsupported` (`failure_category=auth`), and it is not retried. `resume_from=translation` is used; before 2026-11-24, it was categorized as `auth_failed`, and the frontend could only display "credentials rejected, please change your key". The `summary` is "this translation service is not supported in your region", and the `suggestion` is to change your network or service provider, or to change your key (which will not work). The structured failure reads the `failure_summary` and `failure_suggestion` from the exception.
    - **Content rejected:** Baich 1301, Qianwen `DataInspectionFailed` / `data_inspection_failed` / `FaqRuleBlocked`, OpenAI `invalid_prompt` / `bio_policy` / `misalignment_policy_violation` (4xx status). The `UpstreamContentRejected` error is raised, and the translation is not retried, the credentials are not recorded, and the entire translation is not halted. The single-chunk entry point (`translate_single_item_plain_text_with_retries`) catches this error, and the chunk is marked as a dead letter (`final_status=failed`, `degradation_reason=upstream_content_rejected`, `fallback_to=dead_letter_queue`, `error_taxonomy=content_policy`). The original text is preserved, exports are not blocked, and post-processing is not performed. The translation diagnostics record a `upstream_content_rejected` message. When a batch request is blocked, the batch path reverts to the single-chunk path, and only the blocked chunk is marked as a dead letter. The tagged-first and formula segmentation paths are directed to the single-chunk entry point.
    - **Qianwen quota:** Coding Plan's `usage allocated quota exceeded` (recovers in approximately one hour) stops the translation due to quota. `Throttling.AllocationQuota` (for compatibility mode) only stops the translation if the message indicates that the free quota has been used (free tier / free allocated / free trial / quota exhausted / free quota). Otherwise, it is treated as a TPM rate limit and retried. The OpenCode Go plan's `rate-limited` (usage meter) documentation does not specify what is returned when the limit is exceeded, so it is not recognized.
    - Other 4xx errors (409, 415, 422, 405; 413 is handled as "single request too long") are not retried, and the structured failure is categorized as `upstream_bad_request`. The `summary` is "upstream service rejected the request (422): <service provider's original message>". Only the `error.message` (or top-level `message`) from the response body is included, limited to a single line and a maximum of 160 characters. The request body and the entire response body are not included.
    - Agent engine: For Anthropic requests, the same judgment applies. `ModelUnavailable` is raised for unavailable models, and `RegionUnsupported` is raised for unsupported regions (both are `StopRun`, stopping the task with `model_unavailable` / `region_unsupported` and categorizing the task failure as `upstream_model_unavailable` / `upstream_region_unsupported`). If the classifier is not available, a 404 error is treated as a model unavailable error. For content rejection and other non-retryable 4xx errors, `RequestRejected` is raised (including the `status_code` and categorized as `upstream_bad_request`). The agent engine sends requests on a per-page basis. If content is rejected, the entire agent stage fails, and the original text is not preserved for individual chunks.
    - Rust executor: Operations are categorized with `error_code` as `model_unavailable`, `region_unsupported` (both stop the task) and `content_rejected` (does not stop the task, the worker raises `UpstreamContentRejected`, the single-chunk entry point preserves the original text). 409 and 415 are categorized as `provider_rejected_request`, and 413 is categorized as `request_too_long` (previously 409 and 413 were recorded as an unknown result).

- Incomplete answers and single requests that are too long (`llm/shared/output_limits.py`, 2026-11-23):
    - HTTP 200 but the translation is not complete: Chat `finish_reason` is `length` / `content_filter` (Baich has `sensitive`, `network_error`, `model_context_window_exceeded`, DeepSeek has `insufficient_system_resource`), Responses `status=incomplete` (`max_output_tokens`, `content_filter`, other reasons are also considered), Anthropic `stop_reason` is `max_tokens` / `model_context_window_exceeded` / `refusal` - Previously, if any text was present, it was accepted. Now, `ModelOutputIncomplete` is raised (`ValueError` with a partial text). For batch requests, already completed chunks with `<<<END>>>` are preserved, and the remaining chunks are retried as single chunks. For single chunks, it's treated the same as "answer cannot be parsed" and retried once. If it's still incomplete, it's marked as a failure (`degradation_reason=model_output_truncated` / `model_output_content_filter`, `fallback_to=retry_required`), and retried during post-processing. If post-processing fails, the original text is preserved and marked as a dead letter.
    - Single request too long: Anthropic 400 "prompt is too long" / 413 `request_too_large`, OpenAI `context_length_exceeded` (for compatibility interfaces, "maximum context length"), Baich 1261, Qianwen `InternalError.Algo.InvalidParameter` - The `UpstreamRequestTooLong` error is raised (`HTTPError`, the status code is preserved). The thinking fields are not changed, and the JSON object is not retried. Batch requests are split into single chunks, and if a single chunk is still too long, the original text is preserved and marked as a dead letter (`degradation_reason=request_too_long`, not retried, exports are not blocked). Credentials are not recorded, and the entire translation is not halted.
    - The Rust executor ( `model_executor/limits.rs`, the rules are the same) fails in a fail-closed manner and does not split batches in Python: For incomplete answers, the operation is marked as `failed` + `output_incomplete` (previously `ambiguous`), and the response includes `finish_reason`. For requests that are too long, it's marked as `failed` + `request_too_long`, and the `upstream_code` is the recognized code. The worker raises `ExecutorOutputIncomplete` / `ExecutorRequestTooLong`, and the task failure description specifies the reason.
    - Agent engine: For OpenAI protocol, if the answer is incomplete, it's converted to `stop_reason=max_tokens` and passed to the agent (the last chunk is treated as if it was not sent, and retried). For Anthropic, `model_context_window_exceeded` and `max_tokens` are treated the same. If the request is too long, the agent does not split the page and fails with a 400 error.

## Explanation of Modes

- `fast`: Disables the classifier.
- `sci`: Optimized for scientific papers and technical documents, and also performs domain inference.
- `precise`: Enables the LLM classifier and performs additional checks only on suspicious OCR chunks.

## Policy Config Compatibility

The `build_translation_policy_config()` function in `services/policy/config.py` still retains some legacy fields, but they are no longer part of the default main chain semantics:

- `enable_narrow_body_noise_skip`
- `enable_metadata_fragment_skip`
- `metadata_fragment_max_page_idx`
- `enable_reference_zone_skip`
- `enable_reference_tail_skip`

The current convention is:

- The default main chain will not use these fields to rebuild the legacy skip logic.
- They are currently only retained as a deprecated compatibility surface to avoid old tests/old callers immediately failing.
- New code should not be based on these fields.

Note:

- This is part of the internal Python translation policy contract, not the external HTTP API contract.
- The actual "whether to translate" decision still comes from the explicit block policy in `document.v1`.

## Collaboration Guidelines

If the translation module is maintained by a separate team, this section is only responsible for "converting `document.v1.json` into a stable translation product."

- Changes are allowed here to policies, concurrency, terminology, LLM scheduling, payload persistence, and translation diagnostics.
- Direct handling of provider raw OCR structures or re-integrating the original PDF rendering logic is not allowed.
- The current official output protocol is "per-page translation payload + `translation-manifest.json`"; the rendering layer should only consume this protocol.
- If the payload structure, manifest field semantics, or default file discovery methods are modified, the `runtime/pipeline`, `rendering`, README, and tests must be updated accordingly.
- The terminology is currently a translation prompt constraint and not a rendering rule or an OCR rule. The terminology logic should not be spread to other modules.
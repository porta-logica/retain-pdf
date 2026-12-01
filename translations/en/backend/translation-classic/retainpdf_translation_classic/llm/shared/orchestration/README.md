> English translation of [backend/translation-classic/retainpdf_translation_classic/llm/shared/orchestration/README.md](../../../../../../../../backend/translation-classic/retainpdf_translation_classic/llm/shared/orchestration/README.md). The Chinese original is authoritative.

# Translation LLM Orchestration

This layer is responsible for one thing:
Orchestrating "individual block/batch translation requests" into stable, rollback-able, and diagnosable provider call flows.

It does not handle:

- Provider-specific HTTP details
- OCR payload extraction
- Page payload filling and saving
- PDF rendering

## For Newcomers

- To see the main entry point:
  `retrying_translator.py`
- To see the plain-text single-item degradation main flow:
  `single_item_flow.py`
- To see the routing wrapper for single-item orchestration:
  `single_item_routes.py`
- To see the fallback facade:
  `fallbacks.py`
- To see the formula segment routing:
  `segment_routing.py`
- To see the formula segment request/window execution:
  `segment_request.py` / `segment_windows.py` / `segment_executor.py`
- To see the direct-typst special path:
  `direct_typst.py`
- To see the batch/cache/tail retry:
  `batched_plain.py`

## Current Boundaries

- `retrying_translator.py`
  The shared orchestration stable entry point.
  It is only responsible for `translate_batch` / `translate_items_to_text_map`, and does not carry the actual orchestration logic, nor does it expose historical `_xxx` private APIs.

- `fallbacks.py`
  The plain-text single-item orchestration facade.
  It is responsible for:
  - Maintaining the top-level test/call entry points
  - Passing test stubs on the facade to `single_item_flow.py` through explicit dependency injection
  - Forwarding to `single_item_flow.py`
  It no longer maintains old private paths like tagged-placeholder wrappers.

- `single_item_flow.py`
  The plain-text single-item orchestration main flow.
  It is responsible for:
  - Selecting the direct-typst / segmented / plain-text main paths
  - The tagged placeholder first decision
  - The single-item plain-text attempt loop
  - Sentence-level fallback integration

- `single_item_deps.py`
  The explicit dependency injection objects for single-item orchestration.
  It is only responsible for passing provider calls, segment calls, sentence fallback, validation, and other replaceable functions to `single_item_flow.py`.

- `single_item_routes.py`
  The routing wrapper for single-item orchestration.
  It is only responsible for the call shapes of replaceable routes such as direct-typst, heavy-formula, and tagged-placeholder, to avoid `single_item_flow.py` continuing to carry test stubs and historical wrapper entry points.

- `batched_plain.py`
  The batched plain-text orchestration.
  It is responsible for:
  - Cache hit / cache drop
  - Low-risk batch decision
  - Batch partial accept + retry split
  - Transport tail retry pass

- `direct_typst.py`
  The direct-typst main retry loop.
  It is responsible for:
  - The attempt loop for the direct-typst plain/raw paths
  - The final cleanup after validation failure
  - Sentence fallback / transport degradation integration

- `direct_typst_long_text.py`
  The direct-typst long-text pre-chunking.
  It is only responsible for chunking and reassembling, and does not handle provider transport.

- `direct_typst_salvage.py`
  The direct-typst protocol/json shell salvage.
  It is only responsible for extracting acceptable translations from exception text and performing partial accept.

- `heavy_formula.py`
  The heavy-formula block pre-chunking.
  It is only responsible for:
  - Whether a heavy split is needed
  - How to chunk based on placeholder density
  - Reassembling chunks after retrying

- `plain_text_validation.py`
  The plain-text validation failure cleanup logic.
  It is only responsible for:
  - Protocol shell salvage
  - English residue partial salvage
  - Final degradation decision after repeated validation failure

- `sentence_level.py`
  The sentence-level fallback.
  It is only responsible for sentence splitting, requesting sentence by sentence, and partially reassembling.

- `segment_routing.py`
  The formula segment external routing facade.
  It is only responsible for exposing routing / risk / plan entry points and forwarding execution to the executor.

- `segment_request.py`
  The formula segment provider request.
  It is only responsible for tagged/json dual-format requests, response parsing, and format error handling.

- `segment_windows.py`
  The formula segment single-window retry.
  It is only responsible for window context merging, window-level attempt loops, and provider request calls.

- `segment_executor.py`
  The formula segment execution orchestration.
  It is only responsible for the overall process of single/multiple windows, result reassembly, validation, and window failure handling.

- `segment_failures.py`
  The formula segment failure payload construction.
  It is only responsible for writing window failures as a unified `failed` payload.

- `transport.py`
  The transport tail retry / DLQ common logic.

- `terminal_payloads.py`
  The translation final-state payload constructor.
  Agreement:
  - `kept_origin` should only be used for content that is clearly untranslatable/skippable.
  - `failed` should be used for provider, transport, validation, chunk/window failures.
  - `failed` defaults to `fallback_to=retry_required`, allowing the entry point to block unfinished results.

- `keep_origin.py`
  The keep-origin compatibility entry point.
  When a new failure final state is added, prioritize using `terminal_payloads.py` and avoid writing failures as keep-origin.

- `metadata.py`
  Translation diagnostics / formula diagnostics / runtime term restore.

- `common.py`
  Pure judgment tools for text length, continuation, CJK, and placeholder count.

## Call Chain

The most common call chain is:

`retrying_translator.py`
-> `fallbacks.py` / `single_item_flow.py`
-> `direct_typst.py` / `segment_routing.py` / plain-text provider runtime
-> `terminal_payloads.py` / `plain_text_validation.py` / `sentence_level.py`

The batch path is:

`retrying_translator.py`
-> `batched_plain.py`
-> `fallbacks.py`

## Future Conventions

- New degradation strategies should be placed in the corresponding responsibility modules, and should not be piled up in `fallbacks.py` or `retrying_translator.py`.
- Failures should not be `keep_origin`. Except for fast-path metadata, short non-text tags, and clearly Chinese original text, all exception final states should be written as `failed`.
- `fallbacks.py` should maintain its thin facade positioning and should not contain actual processes or old private aliases.
- `retrying_translator.py` should maintain its stable entry point positioning and should not contain historical aliases like `_xxx_impl` or actual processes.
- Provider-specific logic should not be placed here. It should be consistently placed in `shared/provider_runtime.py` and subsequent provider implementations.
- If a module exceeds 400-500 lines, prioritize splitting by responsibility rather than mechanically splitting by code blocks.
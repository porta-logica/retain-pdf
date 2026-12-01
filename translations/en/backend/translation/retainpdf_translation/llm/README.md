> English translation of [backend/translation/retainpdf_translation/llm/README.md](../../../../../../backend/translation/retainpdf_translation/llm/README.md). The Chinese original is authoritative.

# LLM Directory Conventions

The current directory structure is divided into "provider-specific implementations" and "cross-provider common logic."

## For Newcomers

- To see provider API requests and default models:
  `providers/deepseek/client.py`
- To see the unified runtime entry point for the "currently active provider":
  `shared/provider_runtime.py`
- To see the provider registry/capability assembly:
  `shared/provider_registry.py`
- To see provider-side translation implementations:
  `providers/deepseek/translation_client.py`
- To see the entry point for controlling context, terms, and prompt assembly:
  `shared/control_context.py`
- To see prompt/message construction:
  `shared/prompt_building.py`
- To see the main translation orchestration and batch retries:
  `shared/orchestration/retrying_translator.py`
- To see plain-text fallback and placeholder stability strategies:
  `shared/orchestration/single_item_flow.py`
- To see single-item routing wrappers for direct-typst/heavy-formula/tagged-placeholder:
  `shared/orchestration/single_item_routes.py`
- To see the fallback facade:
  `shared/orchestration/fallbacks.py`
- To see the complete responsibility map for the orchestration directory:
  `shared/orchestration/README.md`
- To see formula segmentation and routing:
  `shared/orchestration/segment_routing.py`
- To see placeholder validation and downgrade reasons:
  `result_validator.py` (batch validation entry point), `validation/` (various validations and error types), `result_payload.py` (shape of downgrade results)

## Directory Map

- `providers/`
  Contains only provider-specific API adaptations, request/response handling, and provider defaults.
  It should not contain cross-provider retry orchestration, common structured parsing rules, page-level workflows, policy decisions, memory state, or rendering/persistence.
- `shared/`
  Contains only cross-provider common capabilities, such as control context, caching, structured schemas, and parsers.
- `shared/prompt_building.py`
  Contains the prompt/message construction logic that is common across providers, and should no longer be placed in provider transport files.
- `shared/provider_runtime.py`
  Is the stable access point for the shared layer to the currently active provider.
- `shared/provider_registry.py`
  Contains the provider runtime definition, provider family/default model/base URL, and transport/translation capability assembly.
- `shared/provider_protocol.py`
  Defines the protocol types and capability descriptions for the provider runtime. When adding new capabilities to a provider, first expand this section and then let the registry assemble them.
- `shared/orchestration/`
  Contains cross-provider translation orchestration, fallbacks, and segment routing.
  This section should primarily depend on `shared/provider_runtime.py` and should not directly import `providers/deepseek/*`.
  Detailed module boundaries within this directory are explained in `shared/orchestration/README.md`.
- Top-level `llm/`
  Currently, only stable aggregation entry points and a few top-level common modules are retained.
  New code should preferably directly depend on the actual implementations in `providers/` or `shared/`.

## Directory Structure

- `providers/deepseek/`
  Contains DeepSeek-specific API adaptations, defaults, and request/response handling.
- `shared/`
  Contains cross-provider caching, control context, and structured schemas and parsers.
- `shared/prompt_building.py`
  Contains the prompt and message builder.
- `shared/provider_runtime.py`
  Provides the runtime adaptation layer from the shared layer to the currently active provider.
- `shared/provider_registry.py`
  Contains the active provider registry and capability runtime.
- `shared/orchestration/`
  Contains cross-provider translation orchestration, fallbacks, and formula segmentation routing.
- Top-level `llm/`
  Retains stable aggregation entry points and a few top-level common modules.

## Current Layering

- Provider-specific
  - `providers/deepseek/client.py`
  - `providers/deepseek/translation_client.py`
- Shared Common Layer
  - `shared/control_context.py`
  - `shared/cache.py`
  - `shared/prompt_building.py`
  - `shared/provider_registry.py`
  - `shared/provider_runtime.py`
  - `shared/structured_models.py`
  - `shared/structured_output.py`
  - `shared/structured_parsers.py`
- Shared Orchestration Layer
  - `shared/orchestration/README.md`
  - `shared/orchestration/retrying_translator.py`
  - `shared/orchestration/single_item_flow.py`
  - `shared/orchestration/single_item_deps.py`
  - `shared/orchestration/single_item_routes.py`
  - `shared/orchestration/fallbacks.py`
  - `shared/orchestration/segment_request.py`
  - `shared/orchestration/segment_windows.py`
  - `shared/orchestration/segment_executor.py`
  - `shared/orchestration/segment_failures.py`
  - `shared/orchestration/batched_plain.py`
  - `shared/orchestration/direct_typst.py`
  - `shared/orchestration/direct_typst_long_text.py`
  - `shared/orchestration/direct_typst_salvage.py`
  - `shared/orchestration/heavy_formula.py`
  - `shared/orchestration/plain_text_validation.py`
  - `shared/orchestration/sentence_level.py`
  - `shared/orchestration/transport.py`
  - `shared/orchestration/metadata.py`
  - `shared/orchestration/common.py`
  - `shared/orchestration/segment_routing.py`
- Common Logic
  - `result_validator.py`, `validation/`, `placeholder_transform.py`
  - `domain_context.py`

## Stable and Compatibility Entry Points

- Stable Aggregation Entry Points
  - `llm/__init__.py`
  - `providers/deepseek/__init__.py`
  - `shared/__init__.py`
  - `shared/orchestration/__init__.py`

## Provider Runtime Layering

- `providers/<provider>/`
  Contains only provider-specific transport, defaults, and provider-specific translation details.
- `shared/provider_registry.py`
  Assembles provider-specific capabilities into a `TranslationProviderRuntimeProtocol`.
- `shared/provider_runtime.py`
  Exposes a stable alias for the "currently active provider" to the business layer and orchestration layer.
- Business Layer
  Defaults to depending only on `shared/provider_runtime.py` and does not directly import `providers/deepseek/*`.

## Key Call Chains

- Main Translation Chain:
  `workflow/translation_workflow.py`
  -> `translate.llm.translate_batch`
  -> `shared/orchestration/retrying_translator.py`
  -> `shared/orchestration/single_item_flow.py`
  -> `providers/deepseek/translation_client.py`
  -> `providers/deepseek/client.py`
- Domain Prompt Chain:
  `domain_context.py`
  -> `shared/control_context.py`
  -> `providers/deepseek/client.py`
- Formula Downgrade Chain:
  `shared/orchestration/retrying_translator.py`
  -> `shared/orchestration/segment_routing.py`
  -> `shared/orchestration/single_item_flow.py`
  -> `result_validator.py`

## Debugging Entry Points

- Placeholder exceptions and keep-origin downgrade:
  `result_validator.py`, `validation/errors.py`
- Batch retries and single-item downgrade:
  `shared/orchestration/retrying_translator.py`
  `shared/orcheation/single_item_flow.py`
  `shared/orchestration/fallbacks.py`
  `shared/orchestration/README.md`
- Structured output parsing failure:
  `shared/structured_output.py`
  `shared/structured_parsers.py`
- Debugging and replay:
  `backend/pipeline/devtools/replay_translation_item.py`
  `backend/pipeline/devtools/tests/translation/`

## Future Conventions

- When adding a new provider, first add the implementation in `providers/<provider>/`.
- When adding a new provider, also declare the capability in `shared/provider_protocol.py` and register the runtime in `shared/provider_registry.py`.
- Common capabilities should be placed in `shared/`.
- The top-level `llm/` should only contain stable aggregation entry points and a few top-level common modules, and should not continue to accumulate provider-specific exceptions.
- Business code should by default access the default model, base URL, API key parsing, and generic chat transport through `shared/provider_runtime.py`.
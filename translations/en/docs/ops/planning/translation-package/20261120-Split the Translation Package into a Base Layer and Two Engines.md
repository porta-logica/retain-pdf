> English translation of [docs/ops/planning/translation-package/20261120-翻译包拆成底座和两个引擎.md](../../../../../../docs/ops/planning/translation-package/20261120-翻译包拆成底座和两个引擎.md). The Chinese original is authoritative.

# Splitting the Translation Package into a Base and Two Engines

2026-11-20, Proposal, Not yet implemented. Package name finalized (see "Finalized" at the end).

## Rationale

User: "The translation package should be split into two: a standard translation component and an agent-based translation component."

Currently, the `backend/translation` (`retainpdf-translation`) package mixes both engine types: 304 modules, approximately 48,000 lines of code, and 35 prompt files.
The `translation.engine` setting for tasks chooses either `legacy` (standard translation, batched chunk-based translation) or `agent`. The core of the agent has already been separated into `backend/translation-agent` (`retainpdf-translation-agent`, using only standard libraries), but the integration layer (`workflow/agent_flow.py`, `workflow/agent_openai.py`) remains within the translation package. Additionally, both engines share a common structure:

```
document.v1.json
  ├─ Front part (shared): Reading page templates, continuation segments, page policies
  ├─ Middle part (one of two): legacy (batched chunk-based translation) OR agent (full read -> by section or page -> review)
  └─ Back part (shared): Post-processing, breakpoints, checklist, diagnosis, quality control
```

Simply splitting into "standard translation" and "agent translation" doesn't work because the shared front and back parts would be problematic: placing them in the standard translation package would make the agent dependent on the standard translation; copying them to both packages would lead to inconsistencies in breakpoints and checklists, and require two versions for the layout. Therefore, it should be split into **three parts: a shared base, and two engines.**

## Target Structure

| Package | Directory | Contents | Future |
|---|---|---|---|
| Translation Base `retainpdf-translation` (name unchanged) | `backend/translation` | Document reading, continuation segments, page policies, post-processing, breakpoints, checklist, diagnosis, quality control, request logs, model request layer, usage; Engine dispatch entry point; `public` interface | Stable |
| Standard Translation `retainpdf-translation-classic` (new, import name `retainpdf_translation_classic`) | `backend/translation-classic` | Batched chunk-based translation, code cleanup, fallback fixes, handling of empty translations, pre-processing, domain classification, suspicious chunk classification, refinement, editorial department, table translation, context window, task memory, and their corresponding prompts | Frozen: Only bug fixes, no new features (11-18: Do not delete refinement and editorial modules) |
| Agent Translation `retainpdf-translation-agent` (existing) | `backend/translation-agent` | Core `retainpdf_translation_agent` (still only uses standard libraries) + Connector `retainpdf_translation_agent_engine` (moved from the translation package: `agent_flow`, `agent_openai`, depends on the base) | Main component, prompt organization will be done here |

The engine name in the task request remains `translation.engine = "legacy"` (used by the interface, frontend, and old tasks in the libraries), but the code will be moved to the `classic` package. The `legacy` entry in the engine registry will point to the `classic` package.

Dependency direction (architecture checks will be blocked on both ends):

```
Pipeline: retainpdf_pipeline.translate (worker shell)
  ├─> Translation Base (engine dispatch: lazy load engines by name, no static imports of engines)
  ├─> Standard Translation ──> Base
  └─> Agent Connector ──> Base, Agent Core (standard libraries)
The two engines do not import each other; the base does not import any engine.
```

Keeping the base name unchanged has the advantage that most of the code currently using `retainpdf_translation.public` in the pipeline, rendering, and OCR will not need to be changed.

## Current Dependencies (Static Analysis, including delayed imports in functions)

Based on the ownership shown in the table above: 163 modules in the base, approximately 247,000 lines of code; 138 modules in the standard translation, approximately 222,000 lines of code; 2 modules in the agent connector, 833 lines of code.

| Belonging to Base | Belonging to Standard Translation |
|---|---|
| `core/` (except `core/context`) | `core/context` |
| `artifacts/` | `llm/shared/orchestration` (44 files, 6345 lines, batched request orchestration), `llm/shared`'s `cache`, `prompt_building`, `prompt_protocols`, `tail_retry_queue` |
| `llm/shared`'s request layer: `model_wire`, `provider_*`, `upstream_resilience`, `executor_context`, `rust_executor`, `control_context`, `structured_*`, `response_parsing`, `request_capture`, `usage_ledger` | `llm/domain_context`, `llm/placeholder_*`, `llm/result_canonicalizer`, `llm/result_validator`, `llm/citation_style` |
| `llm/providers` (HTTP transmission), `llm/validation` (quality control rules), `llm/result_payload` | `services/`'s `agents`, `classification`, `context`, `editorial`, `fast_path`, `memory`, `postprocess`, `preparation`, `refine`, `tables` |
| `services/`'s `continuation`, `finalization`, `policy`, `quality`, `results`, `terms` | `workflow/`'s `book_flow`, `streaming_flow`, `batch_runner`, `batching`, `scheduling`, `stages`, `refine`, `editorial`, `phases/batch_translation`, `phases/repair`, `checkpoint/preparation` |
| `workflow/`'s `execution*`, `pages`, `page_policies`, `page_range`, `translation_workflow`, `checkpoint` (except `preparation`), `phases`'s continuation, policies, events, `revision`, `recovery` |  |
| `public/`, `prompt_loader`, prompts `continuation_review_*`, `rule_profile_*` | Other prompts (`mixed_literal_split_*` is no longer used, remove during move) |

The base contains **11 modules and 20 places** where modules belonging to the standard translation are imported. This is the area that needs to be split first:

| Base Module | Standard Translation Module Used | How to Split |
|---|---|---|
| `workflow.execution_runner` | `book_flow`, `streaming_flow`, `services.agents.review_artifact` | Engine registry: name -> module path, lazy loading; review aggregation will be returned by the engine |
| `workflow.execution_plan` | `services.preparation`, `services.context.session_context`, `batching.plan`, `scheduling.allocation`, `checkpoint.preparation` | Split the execution plan into two layers: a generic plan for the base + engine-specific extensions (batch size, concurrency, pre-processing are only needed for the standard translation) |
| `services.policy.planner`, `services.policy.flow` | `services.classification.page_classifier`, `services.context` | The page policy's use of the model for suspicious chunk classification will be changed to an injected hook; the agent will not inject |
| `services.policy.config` | `llm.domain_context` | Domain classification (`sci` mode) as above, changed to a hook |
| `services.policy.payload_rules.policy_mutations` | `services.classification.rule_engine` | The rule engine is pure rules, not using the model: moved to the base |
| `services.results.applier` | `services.memory` | Updating task memory after post-processing will be a hook (only used by the standard translation) |
| `llm.shared.control_context` | `llm.shared.tail_retry_queue` | The type of the tail retry queue will be moved to the base, or removed from the control context |
| `llm/providers.deepseek` (3 modules) | `prompt_building`, `result_canonicalizer`, `result_validator` | Split: Keep HTTP transmission in the base, move `translation_client` (prompt construction, translation validation) to the standard translation |

In addition, the agent connector `agent_flow` only uses one function from the standard translation: `book_flow.prepare_book_payloads` (the front part: reading templates, continuation segments, page policies). It was originally part of the shared front part, but it's written in the standard translation file: move it to the base's `workflow/prepare.py`; add a hook for the standard translation's context window step (`annotate_translation_context_windows`) in that file.

## Three Things to Be Extra Careful About

1. **The breakpoint fingerprint must not change.** The `core.engine_identity` reads the prompts ( `translation_*.txt`) for the standard translation to calculate the prompt hash, which is written into the breakpoint fingerprint. If the fingerprint changes, tasks that are running or waiting to resume will restart from the beginning. Keep the fingerprint algorithm and content unchanged during the move, and add a test to ensure that the same fingerprint is calculated for the same request before and after the split.
2. **The `public` interface exports things from the standard translation.** There are 8 names, including refinement before rendering (`run_refine_for_render`) and table translation (`TableContext`), that are exported. The pipeline's `render_only_pipeline.py` and `translate/tables_stage.py` are using these. The `public` interface in the base cannot export them (otherwise the base will depend on the standard translation): the standard translation package should expose its own `public` interface, and these changes in the pipeline should fetch from there. Refinement and table translation can still be used for agent tasks because the pipeline depends on all three packages.
3. **The frontend and other tests read the backend paths.** On 2026-10-16 and 10-17, the frontend tests and tests in other packages read the Rust source code path. This caused CI failures. Before each move, perform a `git grep` on the entire repository for the paths that need to be moved, including `frontend/` (read-only, no changes; any necessary changes should be documented in the handover).

## Things That Will Not Change

- Product protocol: per-page translations, `translation-manifest.json`, `translation-checkpoint.v1.json`, request logs, field and file names will not change; layout will not be modified.
- The way Rust calls the translation ( `python -m retainpdf_pipeline.translate --spec ...`), stage spec, and the `translation.engine` in the task request.
- The behavior of the two engines, prompt content, and breakpoint fingerprints. This move only involves package relocation and dependency management, not behavior changes. Prompt organization will be done separately.
- The names of the parts in `retainpdf_translation.public`.

## Steps for Implementation

Each step will be a separate branch. After completing each step, run a full suite of checks (two architecture checks, dependency list, requirements synchronization, `.github`, interface scripts, `cargo test --workspace`, translation unit tests in forward and reverse order, translation agent and agent_lab tests), and wait for confirmation from users before merging.

| Step | Branch | Task | Verification |
|---|---|---|---|
| 1 | `refactor/translation-engine-seams` | Split the 20 dependencies listed above: engine registry, split the execution plan into two layers, three hooks in the policy, move `prepare_book_payloads` to the base. **Do not move files.** | Add a new architecture check: modules in the base list must not import modules in the standard translation list (create the list first); translation tests should not change any assertions and still pass. |
| 2 | `refactor/translation-classic-package` | Create a new package `backend/translation-classic`, move the 138 modules and their prompts there, and change the imports; the standard translation package should expose its own `public` interface. | Tests: change the import of 75 test files; change the import in the pipeline's devtools and entry points for 8 files; register the new package: `backend/pyproject.toml`, `uv.lock`, `backend/translation-classic/pyproject.toml`, `.github/workflows/tests.yml`, `ops/deployment/docker/backend/Dockerfile.app`, `ops/development/dev.sh`, `ops/release/build_source_archive.py`, dependency list and requirements synchronization scripts, `stage_specs.py`; run tests for the new package. |
| 3 | `refactor/translation-agent-engine` | Move `agent_flow` and `agent_openai` to the connector module `retainpdf_translation_agent_engine` in `backend/translation-agent`; the tests `test_agent_flow.py` and `test_agent_openai.py` should move with them. | The "only uses standard libraries" test for the agent core should only test the core modules, not the connector. The agent and agent_lab tests should still pass. |
| 4 | `chore/translation-split-docs` | Documentation: README for the three packages, `backend/pipeline/README.md`, checklist in `CLAUDE.md` (path to translation test suite, tests to run for the new package), the package correspondence table in `docs/core/contributing/backend.md`. | Test links in the `.github` documentation. |
| 5 | — | Practical testing: Run a short book using the development stack, once for the standard translation and once for the agent; also, resume a task that was already running to ensure that breakpoints are working. | This will require resources (Haiku, qwen3.8-flash, a few pages each), confirm before running. |

Step 1 is the most difficult and valuable: splitting the dependencies in place. If you need to stop after step 1, don't leave any unfinished work.

## Risks

- **Large test suite:** The translation test suite has 2045 tests, and step 2 requires changing the import in 75 test files. This is a mechanical replacement, but it's a large number, so you need to be careful not to miss any. Run the tests in reverse order to check for mutual pollution between modules.
- **Incorrect hook implementation, causing the standard translation to silently miss a step:** If the domain classification, suspicious chunk classification, or task memory are implemented as hooks, the standard translation will not report an error, but it will simply translate incorrectly. Add a test to the standard translation in step 1 to ensure that these three hooks are injected.
- **Parallel development conflicts:** Changes to the translation package in other branches during the package move will cause widespread conflicts. Confirm that there are no ongoing translation package branches before starting step 2, and complete the move as quickly as possible.

## Finalized (2026-11-20)

- **Package name:** The standard translation package will be called `retainpdf-translation-classic` (directory `backend/translation-classic`, import name `retainpdf_translation_classic`). The user previously suggested `-base`: the repository already has a base package `retainpdf-base`, but the "base" in the proposal refers to the shared part of `retainpdf-translation`, so calling it "base" is the opposite of what's intended; `-legacy` implies that it will be deprecated, so use "classic" instead. The base will remain `retainpdf-translation`, and the agent will remain `retainpdf-translation-agent`, without renaming.
- **Hyphen or underscore:** Follow the repository's naming convention: use hyphens for package names and directories, and underscores for imports (pip and uv treat hyphens and underscores as the same character; `retainpdf-math`, `retainpdf-pipeline`, `retainpdf-base`, and Rust's `retainpdf-*` all follow this convention, and it's documented in `CLAUDE.md`).

## Also Finalized (Later on 2026-11-20)

- **Where to place the agent connector:** Place it in `backend/translation-agent` as a separate connector module `retainpdf_translation_agent_engine` (depends on the base) and alongside the core `retainpdf_translation_agent` that only uses standard libraries; keep the agent translation components in one directory.
- **Which task to do first:** First, organize the agent's prompts (the second and third batches, already merged), and then proceed with the package split.

## Step 1 Completed (2026-11-20, branch `refactor/translation-engine-seams`)

First, ensure accuracy in the categorization before splitting: `tail_retry_queue`, `classification.rule_engine`, `services.context`, `core.context`, `llm.domain_context` (domain classification is used by both engines, so move it to the base first if the behavior remains the same). In reality, the number of dependencies to be split was reduced from 20 to 13. The actual splitting method:

| Dependency | How to Split |
|---|---|
| `deepseek` request layer along with exporting the function for prompt construction | No longer export; the test should fetch from `prompt_building` |
| Using the model for suspicious chunk classification (the switch has never been turned on) | Change `TranslationPolicyConfig.page_classifier` to an injected hook; the `classification` package will no longer forward |
| Updating task memory after post-processing | Use only the protocol `services.memory.updater` (move to the base) |
| The coordinator for review aggregation, which passes through the model for repair | Directly use the `ConsistencyReviewerAgent`; the result is the same |
| Bundling the old engine's batch translation function in `provider_registry` | Only keep the request sending part; the orchestration code should fetch directly from `translation_client` (only DeepSeek is supported, and the behavior is the same) |
| The execution entry point imports the two old engine flows | Engine registry `workflow/engines.py` |
| The batch size and concurrency in the execution plan | Move pre-processing to `workflow/preparation_step.py`; calculate the batch size based on the function registered in the engine registry (the agent engine writes the batch size for diagnosis in the request; the old engine's algorithm was used before, which only affects the diagnosis number) |
| The agent connector borrows `book_flow.prepare_book_payloads` | Move to `workflow/prepare.py` |

A new architecture check `devtools/architecture_checks/translation_engines.py` has been added: list the modules belonging to the standard translation based on the prefix (`CLASSIC_MODULES`), and list the modules in the base that are not in the standard translation list (`BASE_EXCEPTIONS` - rule reviewer, review aggregation, memory updater protocol, concurrency parameters); the base and agent connector must import these (including delayed imports and `from package import submodule`); if not, an error will occur. Based on this list, the base has 180 modules and approximately 247,000 lines of code, and the standard translation has 13 modules.

When moving, be careful: the modules in `BASE_EXCEPTIONS` in the standard translation directory need to be moved to the base's own directory; `services/agents/__init__.py` will import all the standard translation components, so you need to truly disconnect the runtime dependency by moving the review aggregation.

- The four components that remain in the base layer (rule checker, summary validator, memory update protocol, concurrency parameters) stay in place. Each package has a `__init__` file in its directory.
  `services/agents/__init__.py` was moved along with the regular translation process, while the base layer's `__init__.py` file is empty. The summary validator no longer loads the coordinator, and the changes made to the regular translation process are removed.
- The export of post-rendering refinement and table translation has been moved from the base layer's `retainpdf_translation.public` to `retainpdf_translation_classic.public`.
  The pipeline's `render_only_pipeline.py` and `tables_stage.py` now import from this new location. The base layer's interface no longer exports engine-related components.
- New package registration: workspace `backend/pyproject.toml`, `uv.lock`, pipeline dependencies, Dockerfile (workspace members + runtime installation),
  `dev.sh` PYTHONPATH, CI import checks and smoke tests, and source package manifest.
- The architecture check treats the regular translation package as part of the translation package (using `translation_mounts` and `logical_translation_module` in `common.py`):
  When scanning translation packages, the same directory names are scanned, import names are calculated based on logical names, and existing layering, private symbols, and whitelist rules remain in effect, requiring no changes.
  A new line has been added to `translation_engines.py`: modules must be placed within the correct package (`CLASSIC_MODULES` in the regular translation package, others in the base layer).
  The base layer's interface is not allowed to import anything from the regular translation package.
- Smoke tests in `backend/translation-classic/tests`: the engine registry can load the regular translation package, the interface does not depend on the pipeline, and simply importing the base layer's interface and entry points will not bring in the regular translation package.

After merging into `main`, you need to run `uv sync` in your local `backend/.venv` to install the new packages (as `dev.sh` uses PYTHONPATH, it is not affected).

## Step 3 completed (2026-11-20, branch `refactor/translation-agent-engine`)

The agent connections (`agent_flow.py`, `agent_openai.py`) have been moved from the translation package's `workflow/` directory to a new Python package `retainpdf_translation_agent_engine` located in `backend/translation-agent`. The behavior remains the same.

- **Dependency direction reversed:** Previously, the translation package depended on the agent package. Now, the translation package does not depend on the agent package, but the agent connections depend on the translation package.
  The agent package's `pyproject.toml` now includes an extra `engine` (translation package + requests), but the core dependencies remain empty (`dependencies = []`), using only standard libraries. The pipeline dependencies are now `retainpdf-translation-agent[engine]`.
- **Checkpoint identity:** The base layer's `checkpoint/identity.py` previously directly imported the agent package's version number. Now, it retrieves the value from the new `EngineSpec.checkpoint_identity` field in the engine registry (the agent uses `retainpdf_translation_agent_engine.identity:agent_engine_identity`, while the regular translation package does not have this, so the identity remains unchanged).
  The version number is still read each time, and old checkpoints are invalidated when the prompt or check rules change.
- **Tests have not been moved** (different from the original plan): `test_agent_flow.py` and `test_agent_openai.py` remain in `backend/pipeline/devtools/tests/translation`.
  These tests are run as a whole, and `conftest` in that directory redirects the product directory to a temporary directory before importing (the agent's request cache is stored in the product directory). Moving them would require writing them to the `data/` directory in the repository.
- **Architecture check:** The `translation_engines.py` file has removed `AGENT_GLUE_MODULES` and now scans the agent connection package `AGENT_ENGINE_ROOT`: the agent connections are not allowed to import the regular translation package;
  the translation package and the regular translation package are not allowed to import the agent package (this applies to both the core and the connections). The source text reading gateway still scans the agent connections.

With all three steps completed, the base layer `retainpdf-translation` depends on no engines, the regular translation is in `retainpdf-translation-classic`, and the agent is in `retainpdf-translation-agent`.
The documentation (Step 4) has been progressively updated throughout each step. The remaining step (Step 5) is to run a full test with a book, using each engine once, to confirm that the results are the same as before the packaging changes.
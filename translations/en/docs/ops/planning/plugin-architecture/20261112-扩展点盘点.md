> English translation of [docs/ops/planning/plugin-architecture/20261112-扩展点盘点.md](../../../../../../docs/ops/planning/plugin-architecture/20261112-扩展点盘点.md). The Chinese original is authoritative.

# RetainPDF Backend Extension Points Inventory (Preparing for "Pluginization")

Date: 2026-11-12; Based on main `cddaf3838`. Read-only inventory, no repository changes.
All paths are relative to the repository root. "File count" refers to the number of files touched by a new implementation of the same functionality, based on the current approach, considering only the backend, contracts, documentation, and tests; the frontend is listed separately (the frontend will be refactored by the frontend team, but it is still a part of the cost).

---

## 0. General Patterns (Read this first)

1. **"Registries" are only on the Python side:** OCR driver (`register_ocr_provider_driver` in `ocr/ocr_provider/drivers.py`), normalization adapter (`register_ocr_adapter` in `ocr/document_schema/adapters.py`), command-line OCR is automatically discovered from `backend/config/ocr_providers.json`.  On the Rust side, almost everything is hardcoded using `match` or `const &[&str]`.
2. **Cross-language "single source of truth" is maintained through three methods, with varying degrees of reliability:**
    - Rust tests use `include_str!` to compare literal strings from Python source code (`retainpdf-core/src/models/input/translation.rs` reads `control_context.py`, `model_wire.py`, `workflow/execution.py`) – this only covers the preparation mode, interface protocol, and translation engine, three tables.
    - Architectural gatekeepers (`check_failure_catalogue_covers_python_codes`, `stage_contract_duplicates.py`).
    - Absence of synchronization, relying on comments like "consistent with xxx" – these have already shown signs of divergence (see the "pain points" in each section).
3. **Each contract enum exists in at least 4 places:** `contracts/*.schema.json` + `backend/contracts/*.schema.json` (byte-for-byte mirror, `check_parity.py`) + `contracts/src/*.ts` + `contracts/dist/*.d.ts`. The same enum often appears in three schemas: create-job, job-status, and library-documents, so adding a new enum value in the contract layer results in 6-12 files.
4. **New request fields must be manually propagated through 4-6 Python entry points:** `provider_pipeline.py`, `mineru_pipeline.py`, `book_pipeline.py`, `from_ocr_pipeline.py`, `translate_only_pipeline.py`, `translation_stage.py`. Each requires adding +2 lines of `getattr(args, ...)`. This is how new translation engines and default rendering engines are integrated, and missing one results in default value forks (see §6).

---

## 1. OCR Service Providers

### 1.1 Current Implementation

| Key | Type (`kind`) | Caller | Normalization |
|---|---|---|---|
| `mineru` | remote | **Rust**: `retainpdf-data/src/ocr_provider/mineru/` (7 files: client, status, errors...) + runner `ocr_flow/mineru*.rs` (5 files) | Python `provider_adapters/mineru` (+ `mineru_content_list_v2`) |
| `paddle` | remote | Two paths: Self-hosted service / Official CLI submitted as a whole by **Rust** (`ocr_provider/paddle/`, `ocr_flow/paddle*.rs`); Official HTTP + file upload handled by **Python** in parallel (`paddle_chunked.py`, starting 2026-11-01) | Python `provider_adapters/paddle` |
| `glm_ocr` | remote_command | **Python**: `glm_ocr_driver.py` / `glm_ocr_api.py` / `glm_ocr_repair.py` | Python `provider_adapters/glm_ocr` |
| `local` | local_command | Python `local_command_driver.py`, command from configuration | `generic_flat_ocr` etc. (raw_provider) |
| Command-line providers configured separately | remote_command / local_command | Python `drivers.py::discover_configured_ocr_provider_drivers` automatically generates the driver | According to `raw_provider` |

### 1.2 What Determines the Choice

- Request field `ocr.provider` (string).
- Rust: `retainpdf-data/src/ocr_provider/mod.rs::parse_provider_kind` hardcodes `"mineru"|"paddle"|"local"` → `OcrProviderKind` enum; any unknown provider that is configured as a command-line provider (`is_configured_command_provider`) **is treated as `OcrProviderKind::Local`** – GLM-OCR uses this backdoor.
- Paddle internally further divides into Rust/Python paths based on `ocr.options.transport` (official_http/official_cli), whether `paddle_api_url` is empty, and whether `source_url` is present (`retainpdf-core/src/models/job/questions.rs::ocr_streams_pages`).
- Capabilities are hardcoded as strings: `ocr_streams_pages` checks `provider == "glm_ocr"`; translation keys are borrowed in `retainpdf-runner/src/job_runner/worker_process.rs` (`GLM_OCR_PROVIDER`, `ZHIPU_API_HOST = "open.bigmodel.cn"`).

### 1.3 Files Modified to Add a New Implementation (GLM-OCR Example)

Adding a new GLM-OCR implementation involves 4 branches (`2e1f8adf8` adapter, `aae54d49b` calling layer, `a22f0e883` integration into the task, `41d9c0d5c` frontend), totaling **64 files** after de-duplication:

| Layer | Number of Files | Details |
|---|---|---|
| Configuration | 1 | `backend/config/ocr_providers.json` |
| Rust | 5 | `retainpdf-core/src/config/provider_config.rs` (second definition), `retainpdf-data/src/ocr_provider/catalog.rs` (hardcoded rank), `retainpdf-runner/src/job_runner/worker_process.rs` (borrowed key) + their tests, `backend/api/src/api_tests/providers.rs` |
| Python Source Code | 9 | `ocr/ocr_provider_config.py` (`_legacy_provider_definitions` - third definition), `ocr_provider/drivers.py`, `glm_ocr_api.py`, `glm_ocr_driver.py`, `document_schema/adapters.py`, `providers.py`, `__init__.py`, `provider_adapters/glm_ocr/{__init__,adapter}.py` |
| Python Tests + Fixtures | 3 + 5 | `test_glm_ocr_adapter.py`, `test_glm_ocr_driver.py`, `test_synthetic_snapshots.py`; `fixtures/synthetic/glm_ocr_english_paper/*` |
| Contracts | 4 | `contracts/ocr-providers.v1.schema.json` + backend mirror + `src/ocr-providers.ts` + `dist/ocr-providers.d.ts` (only the description was changed) |
| Documentation | 9 | `docs/api/03-OCR/06-GLM-OCR.md`, `01-provider列表.md`, `docs/api/README.md`, `pipeline_dependencies.{json,md}`, two READMEs, planning ×3, devlog |
| Frontend | 25 | `frontend/web/src/platform/config/providers.ts`, `features/credentials/domain/*` (11 files), `ingest/domain/workflow/payload*.ts`, `desktop-config.js`, `retainpdf-home.js` ... |

After the addition of this provider, the following "integration costs" were incurred (not including fixes for its own bugs): `5b3b1c03c` streaming (8 files), `61a4909a2` and translation parallelism (12 files, `questions.rs::ocr_streams_pages` hardcoded glm_ocr), `041ca2032` page limit (13 files, all in frontend `providers.ts::maxPages`), `356335cd9` upload size based on OCR (frontend `maxBytes`).

**For providers like MinerU / Paddle that are services called by Rust**, the cost is much higher: After adding the variant to `OcrProviderKind`, approximately 12 files contain `OcrProviderKind::` in non-test code (`catalog.rs` (27 places), `lifecycle/validation.rs` (6), `ocr_provider/mod.rs` (6), `ocr_flow/transport.rs` (4), `worker_command/stage_specs.rs` (4), `job_events/derivation.rs` (4), `process_runner.rs`, `ocr_flow/{mod,workspace}.rs`, `ocr_credentials.rs`, `files/artifacts/intermediates.rs`, `ocr_provider/<x>/status.rs`), plus approximately 15 new files for `ocr_provider/<x>/` and `ocr_flow/<x>*.rs`, `JobStage` includes MinerUUpload/MineruProcessing, `stdout_parser/stage_rules.rs` ("upload done:" → `MineruProcessing`), and the `OcrProviderKind` enum in the contract `job-status`, and the ambiguous dispatch of `provider` enum in `job-reports` (only paddle/mineru).  The backend likely requires 30+ files.

**Half of the registry already exists**: Command-line providers only require configuration and an internal definition on the Rust side; on the Python side, `register_ocr_provider_driver` and `register_ocr_adapter` are true registries.
What is missing is: Capability declarations (whether it supports streaming, page/size limits, shard counts, which key to borrow, whether there is a key detection API) are not in the list and are scattered everywhere based on the name.

### 1.4 Cross-Language Duplication

- Provider definitions exist in **4 places**: `backend/config/ocr_providers.json`, the Rust `provider_config.rs` built-in copy, the Python `ocr_provider_config.py::_legacy_provider_definitions`, and the command-line `retainpdf-config/src/providers.rs::OCR_PROVIDERS` (only paddle and mineru).  There's also a 5th copy in the frontend `providers.ts` with additional capabilities like `maxPages` and `maxBytes` that the backend doesn't know.
- The frontend **does not call** `GET /api/v1/providers/ocr` (`git grep providers/ocr frontend/web/src` returns nothing); the backend directory endpoint is only for command-line and debugging purposes.
- "Whether it supports streaming" is known by both the Rust `questions.rs::ocr_streams_pages` and the Python `glm_ocr_driver` / `paddle_chunked` code.
- Common utilities reside in the modules of a specific provider: `paddle_chunked.py` imports `chunk_ranges` and `prepare_source_pdf` from `glm_ocr_driver`.

### 1.5 Pain Points (Evidence)

- `a22f0e883` devlog follow-up: "Pure OCR tasks cannot borrow the translation key; **the command-line retainpdf is not integrated**" – currently, `retainpdf-config`'s `OCR_PROVIDERS` and `backend/cli/src/cmd/setup.rs` (`if id == "paddle" { "PaddleOCR" } else { "MinerU" }`, `check_ocr` only supports mineru, and treats the rest as paddle) still lack GLM-OCR.
- `41d9c0d5c` frontend follow-up: "The OCR provider list in the command-line retainpdf does not include GLM"; the frontend has to bring its own translation key for OCR-only tasks (the backend only injects the key during worker injection).
- The contract `job-status.v1.schema.json`'s `OcrProviderKind` is still `mineru/paddle/local/unknown`; GLM tasks are treated as `Local` on the Rust side.
- `fix/ocr-stage-from-child`, `fix/progress-ocr-child`, `fix/progress-stream-after-ocr`: Bugs related to stage display caused by parallelism (only applied to glm_ocr/Paddle shards), rooted in the fact that "capabilities" are determined by name and re-implemented everywhere.
- `/providers/*/validate-token` does not include GLM-OCR (see §3).

---

## 2. Translation Models: Interface Protocol, Service Provider Pre-settings, Transmission Method, Engine

### 2.1 Interface Protocol (The "Implementation" Dimension)

- Implementations: `openai` (/chat/completions), `openai_responses` (/responses), `anthropic` (/messages).
- Selection: Request field `translation.api_protocol` (and `reviewer_api_protocol`).
- Python: `backend/translation/retainpdf_translation/llm/shared/model_wire.py` (URL, request body, thinking fields, usage parsing, a set of functions for each protocol) + `llm/providers/deepseek/client.py:307`'s `if anthropic / elif responses` branch + `workflow/execution_plan.py` (anthropic prompt caching). `llm/shared/provider_registry.py` has a registry shell, but only `DEEPSEEK_RUNTIME` exists; `resolve_active_provider_runtime()` directly returns it – the protocol branches are actually in the deepseek client.
- **This same set of protocols is implemented 3 more times:**
    - Rust probe `retainpdf-providers/src/provider_probe/deepseek.rs` (all 3 are present, with comments "consistent with Python model_wire"), hand-copied URL normalization functions;
    - Rust model executor `retainpdf-providers/src/model_executor/policy.rs` only supports `/chat/completions`; `lifecycle/validation.rs` rejects other protocols;
    - Translation agent `backend/translation-agent/.../agent.py` hardcodes Anthropic Messages; `workflow/agent_flow.py` combines the messages URL again.
- Table of values: Rust `retainpdf-core/src/models/input/translation.rs::TRANSLATION_API_PROTOCOLS` (with `include_str!` guard for `model_wire.PROTOCOLS`), `retainpdf-config/src/providers.rs::API_PROTOCOLS` (no guard), `backend/cli/src/cmd/setup.rs` options (no guard), 3 contract schemas × 4 copies.
- Adding a new protocol: Python 2-3 + Rust probe 1 + value table 3 + validation 1 + approximately 10 contracts + 4-6 documentation/tests ≈ **20 files**; if the Rust executor also needs to support it, add +3.

### 2.2 Service Provider Pre-settings (DeepSeek, Qwen, OpenAI, Anthropic, Zhipu, OpenCode, Custom)

- 2 pre-setting tables: Rust `retainpdf-config/src/providers.rs::MODEL_PROVIDERS` (for command-line use) and frontend `frontend/web/src/platform/config/providers.ts` (comment: "consistent with the frontend").
- Hostname-specific exceptions are scattered in both languages: Python `model_wire.py::_auto_openai_thinking` (thinking fields for qwen3.8-flash@dashscope and glm-5.3-flash@bigmodel), and Rust `model_provider_headers.rs` - each with one copy for opencode.ai headers; `provider_identity.py`, `deepseek/client.py:163` recognize api.deepseek.com; Rust `worker_process.rs` recognizes open.bigmodel.cn (borrowed key); the only other endpoint is for DeepSeek (/providers/deepseek/balance).
- Adding a new pre-setting: 2 tables + 0-4 hostname-specific exceptions; **no consistency checks**.
- Pain point: On 2024-11-01 (`f73785a0d`), the frontend changed all pre-setting protocols to `openai_responses`, but the Rust `MODEL_PROVIDERS` still lists only `"openai"`, and the command-line setup still lists `/chat/completions` – the comment says it's consistent, but it's actually diverged; at the same time, the Rust executor only supports `openai`, so the new frontend pre-settings make the transmission method unusable. The devlog notes a follow-up: "Whether DeepSeek, Zhipu, Qwen, and the relay support /responses has not been verified".

### 2.3 Transmission Method `RETAIN_TRANSLATION_TRANSPORT=legacy/rust`

- 2 implementations: `legacy` (Python sends HTTP directly) and `rust` (Python calls the Rust `model_executor` via `llm/shared/rust_executor.py`).
- Selection: Rust `worker_process.rs:206` is hardcoded to `legacy`, but changes to `rust` if `model_binding` is present (the task has `translation.execution_connection` and the feature flag is enabled); Python `core/execution_policy.py` and `deepseek/client.py` read the environment variable.
- To add a new transmission method: requires modifying the Rust worker process, Python execution policy, client branches, and validation (`validation.rs` constraints on `execution_connection`), and `stage_plan.rs` (refine does not support the Rust executor) ≈ 6-8 files.
- This is an internal implementation choice, not an extension point for users, so it is not recommended to be pluginized; however, it turns the "protocol" support matrix into a 2D matrix (protocol × transmission), with only openai×rust currently supported.

### 2.4 Translation Engine `translation.engine = legacy / agent`
- Selection: Request fields; Python `workflow/execution.py::TRANSLATION_ENGINES` + `execution_runner.py` branch; Rust `TRANSLATION_ENGINES` (include_str guard reads execution.py).
- Engine-specific rules are scattered on both sides: Rust `lifecycle/validation.rs:247` (agent requires anthropic), `worker_command/stage_specs.rs:201` (agent skips automatic refinement); Python `execution.py:97` (only legacy supports OCR streaming), preparation is handled as off.
- Actual cost of adding the agent (`099fc608d`): Approximately **48 files** - contract (3 schema × 2) + ts (4), Rust core (6), jobs (3), data (1), 6 Python entry points (each + 2 lines for passthrough), `engine_identity.py`, `checkpoint/identity.py`, `usage_ledger.py`, `revision.py`, architecture check (2), `submissions.txt` snapshot, `uv.lock`.
- Pain point: `fix/agent-engine-skip-extras` (10-30) - "When `engine=agent`, pre-translation preparation and post-translation automatic refinement run, **wasting money**." This is because the "steps that the engine does not need" are not declared in a centralized location; Rust and Python each miss one.

---

## 3. Service Provider Key Validation Probe

- Existing: `POST /api/v1/providers/mineru/validate-token`, `/paddle/validate-token`, `/deepseek/validate-token` (actually a general endpoint for all translation services, detected by base_url + protocol; the names are legacy), `/deepseek/balance`. Route table: `backend/api/src/app/router/providers.rs`, implementation: `retainpdf-providers/src/provider_probe/{ocr,deepseek}.rs`.
- Selection: **One endpoint per provider**, hardcoded; command line: `setup.rs::check_ocr` matches again (all except mineru are treated as paddle).
- Adding a check for a new OCR provider: `router/providers.rs`, `routes/providers.rs`, `provider_probe/ocr.rs` (or a new file), `retainpdf-providers/src/lib.rs` facade, request DTO, `backend/api/docs/routes.txt` and `docs/api/00-接口目录.md` (UPDATE_ROUTES generated), `docs/api/03-OCR/*`, `setup.rs`, tests ≈ **9 backend files** + frontend.
- Whether to use a registry: No. Cross-language: Rust probe and Python official call each write the protocol details (§2.1).
- Pain point: GLM-OCR still lacks a detection endpoint; `/deepseek/validate-token` is misleading; the frontend `translation-probe.ts` needs to have comments explaining this. After pluginization, it can be `POST /providers/:key/validate-token` + declaration of the detection method in the manifest (legacy addresses are preserved).

---

## 4. Rendering Engine and Rendering Mode

### 4.1 Rendering Engine `render.engine`
- Existing: `rpr_fit` (self-developed Node engine, default), `typst`; `rpr` has been removed and is available as an alias (`LEGACY_RENDER_ENGINE_ALIASES`).
- Selection: Request field → Rust `retainpdf-core/src/models/input/render.rs::{RENDER_ENGINES, DEFAULT_RENDER_ENGINE}` → stage spec → Python `foundation/shared/stage_specs.py::{RENDER_ENGINES, DEFAULT_RENDER_ENGINE}` → `render/workflow/engine_dispatch.py::dispatch_with_render_engine` (**choose one of the two if `requested != RPR_FIT`**, not a registry; `rpr_fit` falls back to `typst` if it fails).
- Adding a new engine (`00142e86c` adds `rpr_fit`): Approximately 18 files on the retain-pdf side (Rust `render.rs`, validation/test, `worker_command` test; Python `stage_specs`, `engine_dispatch`, 4 `output/<engine>/` files, 3 `render_compare` files, 3 test files; contract (2)) + the engine repository itself. Changing the default (`90d878b95`) results in another 22 files.
- Cross-language repetition: Table of values and default values are each present in Rust and Python, **without a guard** (unlike translation engines, which have `include_str`); `stage_retry_overrides.rs` checks again.
- Pain point (forked default value, already exists): `DEFAULT_RENDER_ENGINE = "rpr_fit"`, but functions in `render/render_stage.py:46/104/153`, `render/workflow/context.py:41`, `render/workflow/executor.py:134` still have the default value of `"typst"`, and `engine_dispatch.py:183` diagnoses the default as `typst`. When changing the default (`90d878b95`), only 4 entry points changed: `getattr(args, "render_engine", DEFAULT_RENDER_ENGINE)`, and these function default values were missed (currently, this only causes problems if the calling party always explicitly passes the value).

### 4.2 Rendering Mode `render.mode` (auto/overlay/typst/typst_visual/dual)
- Rust `retainpdf-jobs/src/lifecycle/validation.rs:20::RENDER_MODES` (private constant); Python `render/analysis/route/models.py`, `render_mode.py` (logic for `auto`), `rpr_fit/renderer.py::RPR_FIT_BACKGROUND_MODES`, `source/prewarm_payload.py`, `workflow/modes.py` each determine based on a string.
- No guard; `defaults.rs` has a comment recording a past incident: the default was previously `typst`, "the same book uses two rendering pipelines based on two entry points".
- Adding a new mode results in approximately 6-8 files; the benefit is medium to low (modes are internal rendering strategies and are not often added).

---

## 5. Pipeline Stages

### 5.1 Existing
- Stage processes (`python -m`): `retainpdf_pipeline.ocr {provider-ocr|provider-case|normalize-ocr}`, `retainpdf_pipeline.translate`, `retainpdf_pipeline.render`, `retainpdf_pipeline.render.workflow.prepare_stage` (rendering preparation), `retainpdf_pipeline.translate.entrypoints.domain_prewarm` (domain prewarm).
  Also, there is a console subcommand table `entrypoints/console.py` (book, provider-ocr, translate-only, render-only, side-by-side-pdf, layout-docx, etc. - more than 12).
- Sub-stages (used for progress): OCR (4), translation (9, including `garbled_repair`, `agent_repair`, `final_untranslated_recovery`), rendering (6+ including `refining`).
- Retriable stages: `RetryStageKind::{Ocr, Translation, Render, Refine}`; `ResumeFrom::{Translation, Render}` for resuming from a failure point.

### 5.2 How Rust Recognizes Stages (all hardcoded)
| Purpose | Location |
|---|---|
| Forming commands | `retainpdf-data/src/worker_command/entrypoints.rs` (one function per stage, module name hardcoded), `stage_commands.rs`, `legacy_ocr.rs` |
| Writing stage specs | `worker_command/stage_specs.rs` (6 `*_STAGE_SCHEMA_VERSION`, hand-written fields with `json!`) |
| Inferring stages from the command line | `retainpdf-runner/src/job_runner/process_contract.rs::WorkerContract` (recognizes both `-m module` and console subcommand formats) |
| Coarse/fine stage names | `retainpdf-core/src/models/job/stage.rs`: `JobStage` enum (including `MineruUpload`/`MineruProcessing`) + three match lists: `public_stage_for_substage`, `public_stage_for_raw_stage`, `event_progress_unit` |
| Parsing stdout | `job_runner/stdout_parser/stage_rules.rs` |
| Retry/resume | `retainpdf-jobs/src/views/job_types.rs::RetryStageKind`, `actions/stage_plan.rs`, `actions/stage_retry.rs`, `job_failure_catalogue.rs::ResumeFrom` |
| Classifying failures by stage | `retainpdf-core/src/models/job/failure.rs::infer_failure_category` (falls back on stage string) |

### 5.3 Python Side
- `foundation/shared/stage_specs.py`: One dataclass per spec + `schema_version` check (`domain_prewarm` is in `translate/entrypoints/domain_prewarm.py`).
- `backend/base/retainpdf_base/events.py`: `_OCR_STAGES`, `_TRANSLATE_STAGES`, `_RENDER_STAGES`, `_PAGE_PROGRESS_STAGES`, `_BATCH_PROGRESS_STAGES`.
- Each stage has a `__main__.py` + `run_with_structured_failure(default_stage=...)`.

### 5.4 To add a stage (or sub-stage), the following need to be changed:
- New stage process: Python `__main__`/entry point (1-2), `stage_specs.py` (1), `console.py` (1); Rust `entrypoints.rs`, `stage_specs.rs`, `stage_commands.rs`, `process_contract.rs`, `stage.rs`, runner orchestration (1-2), `stdout_parser` (depending on the situation); if retriable, add `job_types.rs`, `stage_plan.rs`, `stage_retry.rs`, contract `job-actions`/`job-status` (4 each), `docs/core/rust_api/11-阶段事件与失败协议.md` → **approximately 15-20 files**.
- Adding only a sub-stage (e.g., `garbled_repair`, `refining`): Python `events.py` (2-3 sets) + Rust `stage.rs` (3 matches (+ lists in `ocr_flow/support.rs`)) ≈ 3 files, 6 locations, **without a guard**.
- Cross-language repetition: Stage specs are "Rust hand-written with `json!` and Python reads as a dataclass", two copies; the sub-stage table is also two copies and already inconsistent (Rust has `render_prewarm`/`render_pages`/`render_compile`/`refining`, Python's `_RENDER_STAGES` doesn't have them; Rust's `event_progress_unit` treats `agent_repair` and `final_untranslated_recovery` as page-based, Python's `_PAGE_PROGRESS_STAGES` doesn't have them).
- Pain point: `fix/parallel-render` (10-31, after adding a parallel stage, a successful translation writes to the library, but rendering doesn't run), `fix/ocr-stage-from-child` (11-02, the status of a child task stage is incorrectly propagated), `JobStage` has provider-specific stages (`mineru_*`) that make the "OCR stage" not neutral.

---

## 6. Output File Formats

- Existing (`/jobs/:id/files/output/<name>`): `translated.pdf`, `side-by-side.pdf`, `translated.docx`, `ocr.md`, `ocr.zip`, `all.zip`, `ocr/images/*`; also, `/reader/markdown`, and the glossary `export.csv`.
- Selection: File name → `retainpdf-jobs/src/files/downloads/catalog.rs::output_file` match → `files.rs::JobFile` enum → `service.rs` / `retainpdf-files`'s `derived_artifacts` (Word and comparison PDF are generated by the Python console subcommands `layout-docx` and `side-by-side-pdf`).
- Adding a new format (`e822f3ca2` adds Word: 31 files, 18 in Rust, 13 in Python): `catalog`, `JobFile`, `service`, `derived_artifacts/<x>.rs` + tests, cache cleanup list, console subcommand, Python `render/output/<x>/`, `file-responses.txt` snapshot, documentation, frontend link ≈ **12-15 files**.
- Cross-language: Rust determines the name and cache, while Python generates; both sides write the name of the subcommand.
- Pain point: `454f8991a` "The rendered docx was changed, but the user received an old one - the cache key did not contain the rendering engine version"; `fix/derived-artifact-timeouts` adds a timeout for each derived artifact and an input timestamp. A "derived artifact plugin" interface (name, generation command, cache key, timeout) can unify these.

---

## 7. Failure Classification

- Existing: Python `foundation/shared/structured_errors.py::classify_exception` (approximately 20 `error_type`s) + `_failure_category_for` + suggested text; Rust `retainpdf-core/src/job_failure.rs` (sub-strings/status codes for missing structured JSON), `job_failure_catalogue.rs` (classification → where to resume + a hint - **already a registered table**), `models/job/failure.rs::infer_failure_category` (classification → major category, second mapping).
- Selection: Exception type/HTTP status/substring, hardcoded if chain.
- Adding a new failure (`fix/translation-402-fail-fast`, `cddaf3838`): `structured_errors.py`, `job_failure_catalogue.rs`, `upstream_resilience.py`, `deepseek/client.py`, `aggregator.py` + 2 tests, README ≈ **4 code files + 2 tests**; the frontend has already been changed to only render what the backend provides (`fix/auth-failure-advice` requires a branch in the frontend).
- Cross-language repetition: The classification → major category mapping is present in both Python and Rust: Python's `_failure_category_for` has `upstream_quota_exhausted → billing` and `upstream_rate_limited → rate_limit`; Rust's `infer_failure_category` does not have `billing` and writes `rate_limited` (not `upstream_rate_limited`), so a 402 will be categorized as a stage-based category. The gate `check_failure_catalogue_covers_python_codes` only checks that "the recovery catalog covers the Python code" and not the major category mapping.
- Benefit: Medium. The catalog is already a table; moving "major category, whether it can be retried, suggested text" into the same table (Python generated or read the same JSON) is sufficient, and no plugin is needed.

---

## 8. Glossary Source and Pre-translation Preparation

- Source: Glossary resource (`translation.glossary_id`, `retainpdf-glossaries` package, CSV import/export `csv.rs`), inline entries in the request (`glossary_inline_entries`), pre-translation automatic extraction (`preparation`: off / artifacts_only / terms / terms+style / editorial).
- Selection: Request field; Python `control_context.py` set of literals + `services/preparation/runner.py`; Rust `TRANSLATION_PREPARATION_MODES` (include_str guard).
- Adding a new source (e.g., pulling from an external glossary): approximately 2-3 files for the glossaries package, 1 for merging logic in `lifecycle/launcher.rs`, 2 contracts (3 schema × 4), 1-2 for Python reading ≈ 10 files.
- Benefit: Low. Few implementations, slow growth; the existing guard is sufficient.

---

## 9. Other Expandable Points

| Expandable Point | Status | Remarks |
|---|---|---|
| OCR normalization adapter | Python registry `register_ocr_adapter` + detector, `providers.py` constant | Already pluginized; adding one = adapter package + one registration + combined snapshot fixture |
| Paddle transmission/model | options in `ocr_providers.json` (transport choices, model aliases), Rust and Python read the same copy | Already configuration-driven, but Rust and Python have their own internal copies |
| Local OCR command | `local` + command entries in the configuration | Already plugin-based (command + raw_provider), a sample from §1 |
| Python common cache | `_glm_ocr_chunk_cache`, `_agent_request_cache`, `_domain_context_cache`, translation unit cache, each with a TTL environment variable | New caches need to be registered in `retainpdf_base.cache_ttl`, not an external expandable point |
| Console subcommands | `entrypoints/console.py` table + Rust `process_contract.rs` recognizes again | Handle together with §5 |

---

## Summary Table

| Extension Point | Number of Implementations | Number of Files Modified (Backend + Contract + Documentation + Tests; Frontend separately) | Cross-Language Redundancy | Benefits of Pluginization |
|---|---|---|---|---|
| OCR Service Provider (Command-Line, e.g., GLM) | 4 + Configuration Extension | Measured at 39 (+25 frontend, total 64); Additional 20+ for related capabilities | Yes: 4 definitions (JSON, Rust built-in, Python built-in, command-line) + 1 frontend definition; Capabilities hardcoded by name | **High** |
| OCR Service Provider (Rust-Based, e.g., MinerU/Paddle) | 2 | 30+ | Yes: Rust implementation + Python normalization, `OcrProviderKind` with 12 `match` statements | High (can be merged with the approach in the previous row) |
| Translation Interface Protocol | 3 | ≈20 | Yes: 4 implementations (Python `model_wire`, Rust probe, Rust executor (OpenAI only), agent (Anthropic only)) | **High** |
| Translation Service Provider Presets + Host-Specific Configurations | 7 | 2-6 | Yes: Rust configuration and frontend tables have already forked; Host-specific configurations written in both languages | Medium-High (should be done together with the protocol) |
| Translation Transmission (Legacy/Rust) | 2 | 6-8 | Yes (environment variable agreement) | Low (internal implementation) |
| Translation Engine (Legacy/Agent) | 2 | Measured at approximately 48 | Yes: Value tables have guards, but engine rules (skipping preparation/polishing, protocol requirements) are written on both sides | Medium |
| Key Validation Probe | 3 addresses + balance | ≈9 (+frontend) | Yes: Probe rewritten with protocol details | Medium |
| Rendering Engine | 2 (+1 alias) | ≈18 (22 when changing the default) | Yes: Value tables and default values have separate copies without guards; Existing default value forks | Medium |
| Rendering Mode | 5 | 6-8 | Yes: Rust private constants + multiple string literals in Python | Low |
| Pipeline Stage / Sub-Stage | 5 stages, approximately 20 sub-stages, 4 retryable stages | 15-20 for new stages; 3 files, 6 instances for new sub-stages | Yes: Stage spec written/read in 2 copies without schema; Sub-stage tables are already inconsistent; | **High** |
| Export Format (Derived Products) | 6-7 | 12-15 (Word measured at 31) | Partial (name written on both sides) | Medium |
| Failure Classification | ≈20 codes | 4-6 | Yes: Major category mappings have already forked; Recovery directory has access controls | Medium (can be centralized into a table) |
| Terminology Source / Pre-Translation Preparation Mode | 3 sources, 5 modes | ≈10 | Mode table has `include_str` guard | Low |
| OCR Normalization Adapter | 5 | 3-4 + fixture | No (pure Python, already a registry) | Low (already completed) |

## Top 3 Candidates for Pluginization

1. **OCR Service Provider:** Fastest growth (just added GLM in November, the "book by paragraph" approach will be modified further), measured at 64 files; 4-5 definitions exist and are incomplete (command-line, contract enum, probe).
   Already has a command-line service provider + Python driver/adapter registry as a foundation. Only needs to put the "capabilities" (streaming output, chunked page number, page/size limit, credentials and key rules, detection method, display name, documentation link)
   into a `ocr_providers.json` list, and change the Rust built-in copy/Python built-in copy/command-line table to read from it. The frontend needs to change to read from `GET /providers/ocr` (add only, no change).
2. **Translation Interface Protocol (including service provider presets):** The same protocol has been implemented 4 times (Python, Rust probe, Rust executor, agent), preset tables have already forked, and the Rust executor only supports protocols that are no longer used by the frontend.
   Create an interface adapter (Python as the standard) + a preset list JSON (including host-specific configurations: field thinking, extra request headers, balance interface), and change the probe to call the same implementation or read the same rules.
3. **Pipeline Stage Registration:** Stages/sub-stages/stage spec are hand-copied between Rust and Python, sub-stage tables are already inconsistent, and stage spec has no schema. In the past month, rendering preparation, domain preheating,
   polishing, OCR streaming, and parallelization have been added multiple times, and each time there have been stage display or cleanup bugs. Create or validate a `contracts/stages.v1.json` (stage, sub-stage, parent stage, progress unit, process entry point, spec version, retryable) on both sides. The benefit is to eliminate a whole class of drift; it's more like "manifest-driven" than a runtime plugin.
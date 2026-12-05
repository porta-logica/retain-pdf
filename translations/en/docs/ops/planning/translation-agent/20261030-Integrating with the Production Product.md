> English translation of [docs/ops/planning/translation-agent/20261030-接入正式产品.md](../../../../../../docs/ops/planning/translation-agent/20261030-接入正式产品.md). The Chinese original is authoritative.

# Translation Agent Integration with Production (2026-10-30)

User: "Continue, integrate with the production environment." The translation agent performs similarly to the existing DeepSeek process on real documents, with a higher rate of term usage (see [Real Document Testing](20261030-Testing%20on%20Real%20Documents.md)). The next step is to enable real tasks to use it. Both the old and new systems will coexist, and users can choose which one to use, with the old system being the default, which can be switched back to at any time.

## Current Translation Stage (Verified)

- Rust: Writes the `translate.stage.v1` specification (`retainpdf-data/src/worker_command/stage_specs.rs`) and starts the process using `python -m retainpdf_pipeline.translate --spec ...`.
  The API key for translation is retrieved from the credential store by Rust and passed in via the `RETAIN_TRANSLATION_API_KEY` environment variable.
- Python: `translate_only_pipeline.main` → `execute_translation_request` → `execution_runner.run_translation_execution_plan`.
  `book_flow.translate_book_with_global_continuations` is the step that performs "page-by-page" translation. The plans, checkpoints (each page submission sends `pipeline_checkpoint` to stdout, which Rust uses for real-time translation), lists, quality checks, progress events, and product registration are all shared.
- In the production environment, Python directly sends requests to the model (without going through the Rust model execution engine), and the usage logs are also on the Python side (`usage_ledger.record_model_usage`).
- The `api_protocol` supports `anthropic` (the existing process can directly connect to Claude). The unified credential type is `translation_api_key`, and the frontend already has an Anthropic option.

## Implementation

Only the "page-by-page" step is replaced with a branch based on the engine in the `execution_runner`. All other parts are reused, including rendering, the reader, real-time translation, re-translation, and export.

| Section | Content |
|---|---|
| Task Fields | `translation.engine`: `legacy` (default, existing process) / `agent` (new agent). Only add, do not modify: `TranslationInput`, `PublicTranslationInput`, create job contract `contracts/create-job.v1.schema.json`, validation (agent requires `api_protocol=anthropic`), spec parameters, golden fixtures, Python spec reading; jobs domain uses the new `questions.rs` method to read this. |
| Python Adaptation (`retainpdf_translation` contains only standard libraries for the agent package) | Page template records → `PageInput` (category, position, original text `$…$`, continuation group); "page-by-page" translation (reading, terminology, proofreading) is done using `DocumentRun`; translated text is written back using `apply_translated_text_map`; `fallback_source` is set to `keep_origin` with a reason (to avoid release barriers); each page saves with `save_pages` + `checkpoint.update` (real-time translation continues); sends `translation_batches` progress. |
| Model Requests | The agent uses a custom transport: the key is `RETAIN_TRANSLATION_API_KEY` (does not read the server's `ANTHROPIC_API_KEY`), and the address uses the task's `base_url`. The usage log is recorded for each request (Anthropic usage is converted to the format of the log). |
| Terminology | Task `glossary_entries` snapshot → agent terminology (preserve → keep original, canonical → lock, preferred → approved). |
| Math | The agent engine forces `math_mode=direct_typst` (original text contains `$…$`). |
| Resuming | The engine identity (`engine_identity.py`) records the agent's handover format and prompt version, and the engine is not mixed with old checkpoints. |
| Deployment | The agent package is included in the runtime image (`Dockerfile.app`), and the pipeline dependencies are added. |
| Model | Default is `claude-haiku-5-5` (user-defined: all use Haiku). |

## Steps

1. Backend: fields, validation, spec, Python branches and adaptations, usage logs, progress, resume identity, deployment; test with a dummy model + run a real task with a user's real document (use the Rust task, check the reader and real-time translation).
2. Frontend: add a "translation engine" dropdown to the task creation form (frontend session will handle this, and the backend will provide handover instructions).
3. Editorial screen connects to real events (`editorial.v1`).

Not implemented yet: Anthropic support in the model execution engine, agent internal concurrency, editorial preparation/refinement linking (the agent has built-in reading and proofreading).

## What has been done (Step 1, branch feat/agent-translation-engine)

- Field `translation.engine`: `TranslationInput` (default `legacy`), task details echo `PublicTranslationInput`, contracts `create-job.v1` / `job-status.v1` / `library-documents.v1` (copied), validation (value checking, and agent requires `api_protocol=anthropic`), translate / provider spec, golden fixture, Python spec reading, all passed to `TranslationExecutionRequest.engine`. If the multi-user platform model is not Anthropic, it falls back to `legacy`.
- Python: `workflow/agent_flow.py` (same level as `book_flow.py`), `execution_runner` branches based on the engine; the first half of `book_flow` is split into `prepare_book_payloads` for shared use; continuation groups are combined using `apply.py`'s `join_unit_text` (moved from `revision.py` for shared use).
- Agent package: `make_http_transport(key, url=...)` (used in the official process, does not read environment variables), `DocumentRun.run(pages, on_page=...)`, `glossary_from_entries`.
- Usage logs: `agent-translate` / `agent-revise` record "translation", `agent-read` → `agent_reader` (reading), `agent-review` → `agent_review` (proofreading), Rust usage reports have added these two stages in Chinese.
- Deployment: the agent package is included in the runtime image; `uv.lock` is updated.
- Testing: `devtools/tests/translation/test_agent_flow.py` (dummy model runs the entire process, dead letter, insufficient quota, subsequent pages are re-translated, continuation groups are written back, checkpoint fingerprint, address); rust_api creates a task validation test; the submitted snapshot `submissions.txt` only has `"engine":"legacy"`.

## Frontend changes (handover, frontend session will handle)

Add a "translation engine" dropdown to the task creation form:

| File | Current | Changed |
|---|---|---|
| `frontend/web/src/features/ingest/domain/workflow/payload.ts` `WorkflowDeveloperConfig` | No engine field | Add `engine?: TranslationInput["engine"]` |
| Same file `buildTranslationPayload` | Does not submit `engine` | Add `engine: developerConfig.engine \|\| "legacy"` (can omit, the backend defaults to `legacy`) |
| Translation settings interface (advanced options) | — | Dropdown "translation engine": existing process (`legacy`) / translation agent (reads the entire document first, then translates and proofreads page by page). Can only select "agent" if the API protocol is `anthropic`; otherwise, it is grayed out or hidden; if "agent" is selected but the protocol is not anthropic, the backend returns 400. |
| Task details | — | The request parameters now include `translation.engine`, which can display "translation engine". |

The contract type has been regenerated (`contracts/src/create-job.ts`'s `TranslationInput.engine?: "legacy" | "agent"`). Progress events are still `translating` / `translation_batches`, and counted in chunks; in agent mode, there is a reading phase at the beginning (tens of seconds, progress stops at 0), and the payload includes `engine: "agent"`.

## Real-world test run (10-30, User: "Okay, then run a real-world test with a paper")

The geometric optimization paper (20 pages, 138 chunks to translate), official translation worker + rendering, `engine=agent`, Haiku 5.5, quantum chemistry terminology; task directory is in a temporary directory; did not use the local development stack (the rust_api there is an old version from 10-22, it doesn't recognize `engine`, restarting will interrupt the development stack).

| Round | Result |
|---|---|
| Round 1 (code merged into main) | Page 4 crashed: the model wrote the `translations` array as a single JSON string, and that JSON was invalid (bad quotes); the agent package threw an exception when parsing, causing the entire stage to fail. |
| After fixing the parsing, ran it again | The first 3 pages were read back from the checkpoint without re-requesting; page 4 failed again when re-translating, and 7 chunks were in the same request, which failed again; 130 chunks were translated, 8 were dead. |
| Re-ran with strict tools | 135 chunks were translated, 3 were dead (2 were repeated continuation segments, 1 footnote marker was missing); translation took 230 seconds, about $0.04 (250,000 input tokens, 35,000 output tokens); rendering was successful. |

Changes made (branch fix/agent-engine-skip-extras):

- Added `strict: true` to the tool definition (each object has `additionalProperties: false`) to ensure that the parameters conform to the schema; a small request was first sent to confirm that Haiku 5.5 accepted the strict format of the three tools.
  The prompt version was updated to `translation-agent-13` (the request format changed, and checkpoints and caches are not mixed).
- If an array field is written as a string, it is used as is if it can be parsed, otherwise it is treated as if it was not submitted, and it is re-translated, preventing the entire page from crashing.
- Added a new check `foreign_script` (error): Cyrillic, Korean, Japanese kana, Arabic, Hebrew, and Thai characters appear in the translated text that are not in the original text (saw "…optimization должна approximate to…"). Greek letters are not included.
- It was discovered through a question from the frontend that preparation and automatic refinement before translation run in agent mode, which consumes money; now, one is turned off, and the other does not run automatically (manual refinement is the same).

Also noticed: the shared continuation segment check sent `temperature` to Haiku 5.5, which was rejected with a 400 error, but the existing logic automatically removed the `temperature` and re-sent the request, which was successful, only adding one extra request, so no changes were needed.
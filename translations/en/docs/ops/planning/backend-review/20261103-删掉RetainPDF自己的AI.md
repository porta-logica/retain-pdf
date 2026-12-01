> English translation of [docs/ops/planning/backend-review/20261103-删掉RetainPDF自己的AI.md](../../../../../../docs/ops/planning/backend-review/20261103-删掉RetainPDF自己的AI.md). The Chinese original is authoritative.

# Removing RetainPDF's Internal AI

2026-11-03. User request: Remove RetainPDF's internal AI and only keep the AI from the Studio component (`frontend/studio`).
The frontend changes will first remove all calls to the AI (a list of interfaces to be removed will be provided after merging into `main`), and then the backend will delete the corresponding code.  The user has been consulted about deleting the database tables and has chosen to "keep the tables."

## What was removed

- Python AI service (`backend/ai`) (question answering, conversations, Agent, fx runtime, terminal, workspace, canvas).
- Rust package `retainpdf-ai` (AI proxy and gateway, Agent capability tokens, calculations, document operations, runtime sessions); the `runtime/ai_supervisor.rs` file that supervises the AI process in `rust_api`, the `ai_gateway` and `agent_capabilities` fields in `AppState`, the authentication for the `X-RetainPDF-Agent-Capability` header, the configuration files `AiProxyConfig` and `AiServiceConfig` (`RUST_API_AI_*`), and the unused `ReaderLlmConfig` and `RagConfig` files.
- 37 interfaces (from 158 to 121): `/api/v1/ai/*` (question answering, runtime configuration, conversations, document operations, calculations, terminal), `/api/v1/internal/agent/*`, `/api/v1/jobs/:id/ai/board` (canvas - the task interface changes from 9 categories to 8), `POST /api/v1/collections/:id/agent-workspace`, `GET /api/v1/documents/:id/agent-versions`.
- AI conversation service in the library package; the collection workspace only keeps the directory clearing functionality when deleting a collection (workspaces that were previously created remain on the disk).
- The `resolve_ai_dir`, `resolve_ai_board_dir`, and `MergedJobId::ai_dir` functions in the core package, which are used to construct AI workspace paths.
- The `document_operations` in the pipeline, and the `retainpdf-pipeline document-operation`.
- The contracts `ai-ask.v1`, `ai-conversations.v1`, `agent-calculation.v1`, `public-document-operation.v1`, and `runtime-config.v1`.
- `tests/e2e/agent` (end-to-end testing tools for the AI assistant); the `--runtime` and `--ai-port` flags in the development stack, fx preflight checks, the AI services and fx in the Docker image, the `/api/v1/ai/ask` section in nginx, the AI service tests in CI, the generation of `requirements-ai-service.txt`, and the installation of the AI service during desktop packaging.
- The 15 packages in `uv.lock` that are only used by the AI service.
- The code that checks for references to the AI runtime configuration (`secrets/ai-runtime.json`) when deleting credentials in the credentials library.

## What was kept

- The conversation, document operation, and calculation record tables and database layer (`database/retainpdf-db`); synchronization still uses these tables.
- The `ai_service` key in the health check (the old field is not removed): `/health` is fixed to `disabled`, and the `components.ai_service` in `/ready` is fixed to `not required`.
- The large language models, credentials, model executors, and `/api/v1/internal/model/jobs/...` (translation job processes use the model), and the translation agent.
- The read-only interfaces in Studio for using AI to read documents: `/documents/:id/reading`, `/search`, `/jobs/:id/reader/*`.

## Frontend Changes Required

The desktop shell should be updated by the frontend team: `frontend/desktop/src/main/plugins/backend.js` (`startRetainpdfAiService`), `backend-env.js` (`RUST_API_AI_*` / `RETAIN_AI_*`), `scripts/prepare-app.mjs` (the section that packages the `ai_service` - this will cause an error if `backend/ai` is removed), `report-package-size.mjs` (`app/backend/ai_service`), and `requirements-ai-service.txt`. This should be merged with this branch.
Details can be found in `docs/core/frontend/backend-changes-handoff.md`.

## README

The "Document AI Question Answering" section in the three README files (Chinese, English, and Vietnamese) at the root of the repository, which previously promoted question answering and the PDF Agent based on page references, should be rewritten to describe Studio's reading notes and AI (notes in the middle, original book on the side, AI on the right). The screenshot `ai-assistant.png` is outdated and will be updated when the frontend team makes the changes.

## Additional: The `retainpdf-agent` command-line tool was also removed.

On the same day, the user requested that the `retainpdf-agent` ( `backend/api/src/bin/retainpdf-agent.rs`, a command-line tool for the AI terminal that allows agents to call local interfaces) be removed as well.
It mainly relies on Agent capability token authentication, which has already been removed, leaving only the `RETAINPDF_AGENT_API_KEY` option. The translation, translation agent, pipeline, and Studio do not use it.
The Docker image and CI desktop package checks no longer include it; the desktop shell (`prepare-app.mjs`, `run-local.mjs`, `backend-env.js`) is handled by the frontend team and should be updated accordingly.
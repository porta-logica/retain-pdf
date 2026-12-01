> English translation of [docs/ops/planning/frontend-migration/20261103-RetainPDF不要自己的AI.md](../../../../../../docs/ops/planning/frontend-migration/20261103-RetainPDF不要自己的AI.md). The Chinese original is authoritative.

# RetainPDF: Removing Our Own AI

2026-11-03.

## Why

When we asked users, "Do you want to hide the AI panel (on the right side) when you open a document?" the response was, "No, we don't want *your* AI."  Further investigation revealed that the user was referring to **RetainPDF's own AI**.
We are removing RetainPDF's AI and only keeping the AI from the Studio note-taking application (`frontend/studio`). The other AI functionality will be consolidated into a system primarily driven by "pi."  Previously, there were three AI entry points on the reading page; we are removing one.

## What the Frontend is Removing (This Version)

- Reading Page: The "AI" dock (the host panel `terminal` = fx agent terminal) and the agent canvas. The entire host panel mechanism (`reader-host-panels.ts`, `ReaderHostPanelShell`) is being removed because it only exists for this feature. This includes AI answer rendering, citations, and conversation history (`packages/reader/src/shared/ai`, `components/ai`, `ai.ts`, `runtime/ai.ts`, `ai.css`, etc.).  Also removed are `credentialsPort`, terminal and canvas adapter keys.
- Homepage: The "AI Q&A" tab (`features/ask`, approximately 4900 lines of code).  The old deep link `?tab=ask` will now redirect to the library.
- Settings: The "AI Agent" card (which uses the agent's own model, not a translation model).
- API Layer:  The `ai`, `conversations`, `document-operations`, `agent-operation-model`, `agent-runtime-settings`, and `materializeCollectionWorkspace` modules in `@retainpdf/api`.  Also removed are the corresponding domains and mocks in `@retainpdf/domain/ai` and the web implementation.  The `features/fx-terminal` module is also being removed.
- Dependencies: The following dependencies from the reader package are being removed: `@assistant-ui/react`, `ai`, `@ai-sdk/react`, `katex`, `markstream-react`.  From the web package: `@assistant-ui/react`, `@xterm/xterm`, `@xterm/addon-fit`.  The KaTeX font files and the `dist/css/fonts` directory, which are copied during the build process, are also being removed.
- Obsolete "AI Assistant" dialog box and styles (`ai-assistant-dialog`, `ai-assistant.css`) that are no longer used on any pages.

## What is Being Kept

- The "AI" button on the vertical bar of the reading page when used within Studio:  Studio only displays this button when it recognizes the `ask-ai` element. Clicking it opens Studio's AI (`hostAi`).  RetainPDF itself will not have any AI functionality.
- Markdown panel (which uses MathJax for formulas, not KaTeX), translation models and keys, and the translation agent.

## Not Yet Implemented (Waiting for Backend)

- Desktop application startup: Currently, the desktop application starts the Python AI service (`desktop/src/main/plugins/backend.js`'s `startRetainpdfAiService`, `backend-env.js`'s `RUST_API_AI_*` / `RETAIN_AI_*`). The bundled version includes Rust which monitors this process (`RUST_API_AI_SUPERVISE`), and CI will continue to package it.  This will be changed in conjunction with the backend's removal of `backend/ai` and `/ai/*`.  The desktop shell will not be modified in isolation.  Until then, it will remain idle, and the frontend will no longer call it.
- API endpoints that are no longer called by the frontend: `/api/v1/ai/ask`, `/ai/runtime-config`, `/ai/conversations…`, `/ai/operations…`, `/ai/terminal`, `/jobs/:job_id/ai/board…`, `/collections/:id/agent-workspace`.  A list of these endpoints will be sent to the backend team for removal.
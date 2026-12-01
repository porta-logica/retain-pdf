> English translation of [docs/ops/planning/frontend-migration/20261101-Agent只留OpenAI兼容.md](../../../../../../docs/ops/planning/frontend-migration/20261101-Agent只留OpenAI兼容.md). The Chinese original is authoritative.

# AI Agent: Only "OpenAI Compatible" Option Available

2026-11-01. User: "For the AI agent in the frontend, using the 'OpenAI Compatible' option is sufficient. I don't find the other options useful."

## Changes Made

- The AI Agent card in the "Settings" section no longer offers the option to select a runtime mode (the Markdown search and answer, OpenAI compatible, and FX Gateway options have been removed). Only the model API URL, model, model API key, and confirmation button remain. The fields for FX Gateway address, model, and key have also been removed.
- When saving, the value for `agent_runtime` is always set to "openai". The `fx_*` fields are no longer sent (these fields were already optional in the API, and the backend retains the original values).
- When the backend is configured with a mode other than "OpenAI Compatible" (as selected previously), the card displays a message stating: "Currently using '[...]', will switch to OpenAI Compatible Agent after saving."
- The small label in the top right corner of the card still indicates the actual runtime mode being used.

## No Changes Made

- The three modes and API fields on the backend have not been changed (the frontend does not modify the backend).
- The accessibility check on the "AI Q&A" page (`agent-runtime-gate.ts`) continues to determine availability based on the actual mode configured on the backend:
  Before saving, the backend retains the original mode, and the Q&A page should function as usual.
- Whether to remove the other two modes from the backend will be determined by the backend team and the users.
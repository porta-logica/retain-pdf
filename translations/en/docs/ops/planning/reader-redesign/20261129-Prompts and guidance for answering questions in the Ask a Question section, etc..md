> English translation of [docs/ops/planning/reader-redesign/20261129-提问窗等回答时的提示.md](../../../../../../docs/ops/planning/reader-redesign/20261129-提问窗等回答时的提示.md). The Chinese original is authoritative.

# Question Window: Prompts During Waiting for Answers

2026-11-29, Based on user feedback, the "Supplement 4" suggestion was implemented.

## Before

- Previously, the initial message was a static "Thinking..." for only one sentence. It would only change to "Still waiting for the agent to respond..." after 10 seconds.
- When using deep thinking features, and the agent needed to access additional tools, the first few seconds appeared to be frozen.
- The input box was functional during the response generation process (allowing users to type), but this was not obvious.

## Now

- **Two-step process:**
- The adapter layer (`acp/adapter.ts`) now includes a `phase`: When no session is open, it initially shows "connecting" (starting the agent, establishing a connection, opening a session). Once the session is open and the question is sent, it displays "asking."
- `Waiting` uses `useSyncExternalStore` to read the status, displaying messages like "Connecting to Claude Code..." or "Thinking..." and subtly animating the text.
- If a session is already prepared (`prepare`), it directly displays "Thinking."
- **Deep Thinking:** A small, color-coded brain icon (pulsating with a breathing effect) is displayed, along with the selected intensity level.
- **Timer:** The timer starts counting down after 2 seconds (the count is not read aloud for screen readers).
- **Long Waiting:** After 10 seconds, a message is added: "Thinking deeply takes time" (if deep thinking is enabled), otherwise, "Still waiting for a response."
- **Prompt for the next sentence:** When a response is being generated, the input box displays the prompt "Type the next sentence; send it after the answer is complete" (copied from `thread.aui.tsx`, with a note indicating modifications).
- **Screenshot failures:** The visibility of screenshot failures has been addressed and implemented in the initial batch.

## Verification

Unit Tests:
- Adapter layer: Transitions from "connecting" to "asking"; directly shows "asking" when a session is already open.
- `Waiting`: Transitions from "Connecting to Claude Code..." to "Thinking..."; displays the intensity level with the thinking icon when deep thinking is enabled, and without it when disabled.
- All frontend tests passed.

> English translation of [docs/ops/planning/reader-redesign/20261129-提问窗等回答时的提示.md](../../../../../../docs/ops/planning/reader-redesign/20261129-提问窗等回答时的提示.md). The Chinese original is authoritative.

# Question Window: Prompts during waiting for a response

2026-11-29, The suggestion from the user's perspective, "Improvement 4," was implemented.

## Before

- Previously, the first character displayed only a static "Thinking..." message. It would only change to "Still waiting for the agent's response..." after 10 seconds.
- When "Deep Thinking" was selected, and the agent needed to access additional tools, the first few seconds appeared to be frozen.
- The input box was functional during the response generation process (users could type), but this was not obvious.

## Now

- **Two-step process:**
- The adapter layer (`acp/adapter.ts`) now includes a `phase` indicator. When no session is active, it initially displays "connecting" (starting the local agent, establishing a connection, and initiating a session). Once the session is established and the question is sent, it displays "asking."
- The `Waiting` component uses `useSyncExternalStore` to read the status and display messages like "Connecting to Claude Code..." or "Thinking...", with a slight upward animation when the text changes.
- If the session is pre-established (`prepare`), it directly displays "Thinking."
- **Deep Thinking:** A small, color-coded brain icon (pulsating with a breathing animation) is displayed, along with the "Deep Thinking" label.
- **Timer:** The timer starts counting down 2 seconds after the initial display. (The timer is not announced to screen readers.)
- **Long wait:** After 10 seconds, a message is displayed: "Thinking deeply takes time" if "Deep Thinking" is enabled, otherwise, "Still waiting for a response."
- **Input prompt:** While the agent is generating a response, the input box displays the prompt: "Type your next sentence. Send it after the response is complete." (This is a direct copy from `thread.aui.tsx`, with a note indicating modifications.)
- **Screenshot failures:** The issue of visible screenshot failures was addressed in the first batch of improvements.

## Verification

Unit tests:
- Adapter layer: Transitions from "connecting" to "asking"; directly displays "asking" when a session is already active.
- `Waiting`: Transitions from "Connecting to Claude Code..." to "Thinking...", displaying the "Deep Thinking" label with the appropriate level indicator when enabled, and without it when disabled.
- All frontend components passed the tests.

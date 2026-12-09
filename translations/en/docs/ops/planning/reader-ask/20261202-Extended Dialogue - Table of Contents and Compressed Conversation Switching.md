> English translation of [docs/ops/planning/reader-ask/20261202-长对话：问题目录和压缩后换会话.md](../../../../../../docs/ops/planning/reader-ask/20261202-长对话：问题目录和压缩后换会话.md). The Chinese original is authoritative.

# Long Conversations: Index and Session Refresh After Compression

2026-12-02, User: "What if our conversations become extremely long? How to simplify this is a challenge."

## Existing Features

- Backend Compression: After each round, if the conversation exceeds 40,000 characters since the last summary, the backend triggers `compaction_due`. The frontend then calls `conversations.compact`, using the model specified in the settings to generate the summary. The context endpoint (`contextText`) provides "memory + summary + the last 6 rounds." A visual indicator shows which parts of the conversation have been compressed into a summary.
- Agent Context: Each agent retrieves the context itself when asking a question, using the compressed version.

## Issues

1. **Agent Conversation Length:** Agents like Claude Code and Codex only receive the "previous conversation history" during the first question of a new session. Afterward, they remain within the same session, accumulating all interactions in their context. The backend compression is not reflected in their context.
2. **Difficulty Finding Information:** After dozens of questions, it's difficult to return to a specific question, requiring constant scrolling.

## Changes Made (Frontend)

- **Session Refresh After Compression:** On the reading page, after the main conversation is successfully compressed, a flag (`compacted`) is set. When the question window receives this flag (`AskWindow`'s `renewSession`), the adapter layer `renew()` is called. If a session has been compressed, the next question will open a new session, including the `conversationPreamble` (the context endpoint that combines "memory + summary + the last few rounds"). The current round being answered is not interrupted; a new session is only created if one hasn't been started yet. The agent that retrieves the previous context (the built-in agent) does not include this flag and operates as before.
- **Conversation Index:** A list button next to the ellipsis "..." in the title bar. When opened, it reads the messages in the window and lists each question (question number, first line, and the page number where it was asked). Clicking on a question scrolls to that message, with a brief visual cue (the same as clicking the "?" on a page). A "See Earlier" option is available to view older messages.

## Future Considerations

- **Compression Requires a Model:** Backend compression requires a model to be configured. Without a configured model, the agent's conversation history continues to grow. We can add a feature to "refresh the session based on the number of rounds, only including the most recent rounds" when a model is not configured, or allow the backend to truncate the conversation without a model, allowing the user to define the truncation point.
- **Collapse Previous Interactions:** Collapsing previous interactions into a single line (e.g., "First 20 Questions Compressed · Expand"). This will be addressed after the index is implemented.
- **Separator Line Issue:** The separator line after compression is only displayed when the window is re-opened.

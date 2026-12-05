> English translation of [docs/ops/planning/reader-ask/20261125-阅读页提问.md](../../../../../../docs/ops/planning/reader-ask/20261125-阅读页提问.md). The Chinese original is authoritative.

# Question Answering Feature

2026-11-25 User: "I think we could implement an AI question answering feature... We should be able to ask questions from any position within a PDF, and also from selected text (this won't work without OCR)."
The entry point and how to display the answers were chosen by the user: **right-click menu + press '?' after selection**; **floating window first** (the whiteboard functionality will be added later).

Relationship to previous decisions:
- "On selection, display a floating bar/ask the AI" - This was removed on 10-05 and 10-25, and is **not being implemented** this time: When text is selected, nothing appears; to ask a question, use the right-click menu or press '?'.
- Following the decision made on 11-25 to use a "right-click → 'Ask here'" option ([using PDF as the main focus](../learning-system/20261125-PDF-Centered-Questioning-Whiteboard-Notes.md)), this will be implemented.
- The answers will initially appear in a floating window, not on the whiteboard.
- The backend's own AI was removed (temporarily) on 11-03. This is the first part being added back, and it does not conflict with the [AI data access using the MCP](../ai-data-access/README.md) method.
- The MCP method allows external agents to read and write to the book, while this approach allows direct querying from the reading page.

## Frontend

- **Right-click** (on the page; Shift + right-click still opens the browser menu): Add a new row above the existing row of icons (e.g., the pencil).
  - If no text is selected: "Ask here" - This will ask about the text under the mouse cursor (the highlighted block recognized by the hover box). If no block is recognized (e.g., in blank areas or scanned pages without paragraph data), it will ask about that specific location on the page.
  - If text is selected: "Ask this section" - This will ask about the selected text (which requires a text layer; scanned PDFs typically do not have a text layer, so selection will be limited, and in this case, "Ask here" will be the only option).
- **Press '?' after selection**: Same as "Ask this section". The '?' key originally provided help; it will now be used for asking questions only when text is selected on the page, otherwise, it will open the help menu.
- **Answer window**: A floating window appears on top of the book, with a draggable title bar and a resizable corner. Close the window by clicking 'Esc' or '✕'. The title bar displays the source of the answer (e.g., page number, section, the original text excerpt or selected text).
  Below the title bar is the question and answer (using Markdown + formulas, displaying text progressively), and there is an input box for follow-up questions. When the window opens, the cursor is placed in the input box, allowing the user to type their question before sending it.
- **'?' on the page**: A small question mark icon appears on the left side of the page for each question asked. Clicking the icon opens the corresponding question and answer. In the initial version, the records will only be stored in the current session (the backend can store them later and read them from the backend).
- The reader only exposes one port, `ReaderAskPort` (from the `contracts`), which is passed in by the host (web application). If this port is not provided, the question answering feature will not be available. This port uses ACP (see below); a dummy ACP agent will be provided for demonstration purposes.

## Using an open-source question answering window with the ACP protocol (defined later on the same day)

User: "We should look for existing open-source question answering windows that we can use directly." "It's important to evaluate their features, including reasoning, caching, token speed, and multi-agent capabilities."
"It also needs to be able to integrate with ACP, so we can connect to local ChatGPT, Claude Code, etc." → "Yes, let's proceed in that direction."

- **Interface**: Combine `assistant-ui` (MIT license, provides structure but no styling, so we can apply our own themes) with a question answering window. Use `streamdown` + `@streamdown/math` (Apache-2.0 license) for displaying the answers (streaming Markdown with `$$` for inline math, which is rendered correctly even when the text is being displayed incrementally). Use `react-rnd` (MIT license) for dragging and resizing the floating window. The question answering window will be a separate component, loaded only when needed.
- **Protocol**: The question answering window will only use **ACP** ([Agent Client Protocol](https://agentclientprotocol.com/protocol/v1/schema)). It includes the following:
  - Thinking (`agent_thought_chunk`)
  - Tool calls (`tool_call` / `tool_call_update`)
  - Plans (`plan`)
  - Permission requests (`session/request_permission`)
  - Usage information (`usage_update`, still in RFC).
  The interface should reflect these elements: A collapsible "thinking" section, tool call cards, a plan list, "allow/reject" buttons, and a row at the bottom showing usage, cache hits, tokens per second, and processing time (the frontend will calculate the speed). Sub-agents and more protocols will be added later for multi-agent support.
- **Native bridge**: Since the browser cannot create child processes, the ACP client will be located on the host machine (backend or desktop shell, as defined by the backend). The browser will communicate with it via WebSocket.  A bridge will be created for Claude Code (`@agentclientprotocol/claude-agent-acp`), Codex / ChatGPT (`@agentclientprotocol/codex-acp`), and Gemini CLI (`gemini --acp`).
  The **RetainPDF's own models will also be packaged as an ACP agent** (using the key configured in the settings), so that the question answering window uses a single protocol. The web version (running on the server) can only use the built-in model.
- **Book data**: When a new session is started (`session/new`), the `retainpdf mcp` ([step 3, part c](../ai-data-access/20261125-retainpdf-mcp.md)) will be passed to the agent.
  The agent will then read the page, analyze the page image, and request permission to translate the text. When asking a question, only the location, selected text, and the original text or translation of that section (the prompt content block for ACP) will be sent, not the entire book.

## Backend additions (to be implemented after ACP is finalized; interface names and fields will be defined by the backend)

1. **Native ACP bridge**: The browser will connect via WebSocket to communicate using ACP (JSON-RPC). The bridge will start a child process (stdio) for the selected agent and forward the communication. It will also list the available agents (those that are installed).
   During `session/new`, the `retainpdf mcp` will be passed to the agent.  Permission requests (`session/request_permission`) will be forwarded to the browser as is, and the user will be prompted to respond.
2. **Built-in models packaged as ACP agents**: Use the models configured in the settings to answer questions, sending the thinking process, the text, and usage information (input/output/cache hits). If the model supports it, display a hint about cache usage.
   For testing, only `haiku-5-5` and `qwen3.8-flash` will be used (paid models will require user confirmation before being used).
3. **Store question and answer records** (can be implemented later): Store the conversation and anchors for each book, allowing the frontend to display the '?' icon and reopen the conversation. Use the `session/load` method if available.

The frontend should first implement the question answering window using a **dummy ACP agent** (which simply sends a `session/update` with the thinking process, text, tool calls, plan, permission request, and usage information). Once the backend bridge is ready, the web host can simply connect the WebSocket, and no changes are needed to the reader itself.
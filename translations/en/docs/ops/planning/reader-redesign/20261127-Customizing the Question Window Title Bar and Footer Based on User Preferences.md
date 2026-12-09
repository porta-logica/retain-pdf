> English translation of [docs/ops/planning/reader-redesign/20261127-按使用者收拾提问窗标题栏和底栏.md](../../../../../../docs/ops/planning/reader-redesign/20261127-按使用者收拾提问窗标题栏和底栏.md). The Chinese original is authoritative.

# Designing the Question Window Based on User Needs

2026-11-27. This is the third step in redesigning the reading page interface. A user provided a layer analysis and suggested, "Consider this from the user's perspective, and let the backend handle the complex thinking."

After reviewing the proposed solution, the user responded, "Okay, proceed as suggested." The thinking functionality will be handled by the backend (retain-pdf-21, `feat/ask-thinking-levels`).

## Understanding User Actions on the reading page

| Frequency | Action |
|---|---|
| Constant | Reading, page turning, zooming |
| Frequent | Asking questions, follow-up questions, returning to the source |
| Occasional | Table of contents, search, bookmarks (left sidebar in the previous step) |
| Rare | Switching the answering agent (agent, model, thinking), starting a new conversation, reviewing previous conversations |
| Very Rare | Checking what the AI remembers, installing a local agent |

The more frequently an action is performed, the more accessible it should be; less frequent actions should be tucked away. The reading page should remain uncluttered during reading.

## Question Window: Organized by "Conversation"

Previously, the title bar contained ten items in a single row: logo, main conversation, agent selection, installed agents, memory, history, archiving, pinning, zoom, and close.

Now:

```
[Main Conversation ▾] [···] [Pin] [Zoom] [×]
```

- **"Main Conversation ▾"** (reading page`ReaderAskConversationMenu`): This button displays the current section being viewed (main conversation / sub-conversation · title / previous conversation · date).
Clicking it: In the main conversation view, it offers "Start a New Conversation" (the current section is moved to "Previous Conversations," and a confirmation prompt is displayed – as requested by the user on 11-27). Below are listed previous conversations (read-only). When viewing previous or sub-conversations, the top option is "Return to Main Conversation." Users should not need to know the term "archiving."
- **"Who Answers"** is located in only one place: below the input field, this button displays "Model · Thinking" (other agents are listed as "Claude Code · Opus"). Clicking it reveals a list of agents from top to bottom:
(`agent-row.tsx`; if an agent is not installed, it displays "Install First," and clicking it provides the installation command – replacing the plugin in the title bar), a list of models, and thinking options. This button is also present when an agent is not configured, displaying the agent's name.
- **"···"** : This represents less frequently used features (on the reading page: memory). This is a new property `headerMenu` in `@retainpdf/ask`'s `AskWindow`; the title bar dropdown uses the generic `AskHeadMenu` (exported from `@retainpdf/ask/window`), and the conversation menu also uses it. Pressing Esc closes the dropdown but not the window.

## Bottom Bar: A Single Row, No More Pills and Black Circles

Previously, the bottom of the screen had a white pill (page number, zoom) in the center and a black circle (question, drawing, Markdown, comparison) in the lower right corner. The most prominent elements were the least frequently used.

Now, these are combined into a single row (`ReaderHudTools` placed in the bottom bar's `toolsSlot`):

```
[1 / 11] [Bookmarks] [Dark Mode] [− 50% +] [Keyboard] │ [Question] [Drawing] [Markdown] [Comparison]
```

- The first item after the vertical line in the question section (`FIRST = ["ask"]`) should be listed first, followed by the others in the order specified in the extended registration.
- When scrolling down with the bottom bar, it should collapse; the pop-up list (for the comparison version) should appear above the bottom bar, and the bottom bar should remain visible when the pop-up is open (`aria-expanded`).
- If the content area is narrower than 640px (e.g., on a mobile device, or with the sidebar open), each row should be collapsed to "...", and clicking on it will expand to the previous row. When a panel is open, the "..." should have a dot indicator.
- The user-defined feature "Markdown and comparison version in the floating ball in the lower right corner" (originally proposed for users 11-20) has been rejected, but this time the users have approved it.
- When a panel fills the entire screen on a narrow display, the bottom bar should remain hidden (previously, the floating ball was displayed on top of the panel), and the panel can be closed using the "x" in the panel header.
- The `ReaderToolBall` has been removed, and the skin variable `--reader-float-press-shadow` (used only by the floating ball) has been removed.

## Measurements (Demo Mode)

- Width: 1400px: Bottom bar: 461-939. The tools are: Ask / Paintbrush / Markdown (the demo only has one translation, no comparison); there is no floating ball in the lower right corner.
- Title bar: "Main Conversation ▾", "...", align to the edge, zoom in/out, close. Conversation menu: start a new conversation, previous conversations; Esc collapses the dropdown, but the window remains open.
- "Who will answer": Requires installation of the default model / Claude Code / Codex. Clicking on Codex will display an installation command. After switching to Claude Code, the button will display "Claude Code · Claude Haiku 5.5 中".

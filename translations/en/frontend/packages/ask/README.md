> English translation of [frontend/packages/ask/README.md](../../../../../frontend/packages/ask/README.md). The Chinese original is authoritative.

# @retainpdf/ask: Question Window

This module opens a dialogue window when the "Ask a Question / Ask about this Passage" button is clicked on a page. It uses the **ACP (Agent Client Protocol)** ([https://agentclientprotocol.com](https://agentclientprotocol.com)). It can connect to agents provided by RetainPDF (`retainpdf`, `retainpdf-pi`) or to local models like Claude Code, Codex, and pi.

This package can be **completely handed over to another person or another AI for modification**. It doesn't "understand" concepts like "book," "reading page," or "RetainPDF's interface." The host (reading page) only interacts with it through a few specific elements.

The boundaries of this module are enforced by `frontend/web/tests/architecture/ask-package-boundary.test.mjs`, and any violations will result in test failures.

## What the Host Provides, What it Receives

```tsx
import AskWindow from "@retainpdf/ask/window";          // Lazy loading: lazy(() => import("@retainpdf/ask/window"))
import { openAcpWebSocketSession } from "@retainpdf/ask/acp";
import type { AskPort, AskContext, AskMessage } from "@retainpdf/ask";

<AskWindow
  port={port}                       // AskPort: listAgents() lists available agents; openSession({ agentId }, handlers) opens an ACP session
  context={context}                 // AskContext: specifies where the question is being asked (page number, location of the cursor, reference (original text / translation / selection), and the source to be sent to the agent)
  onClose={close}
  onShowContext={backToWhereAsked}  // Clicks the page number in the title bar
  initialMessages={saved}           // Displays previously saved questions and answers
  onTurnDone={(messages, agentId) => save(messages)}  // After each answer, the entire segment is passed on to be saved
  onDelete={remove}                 // If a delete button is not provided, it will not be displayed
  onJumpToPage={(page) => goTo(page)}  // Clicks on page numbers in the answer
  pageCount={481}                   // Any number outside this range is treated as an invalid page number
  katexStylesheetUrl={url}          // KaTeX stylesheet (hosted by the host)
/>
```

- **`AskPort.openSession`**: This typically involves constructing the WebSocket URL and passing it to `openAcpWebSocketSession(url, handlers)`. The session requires certain information (RetainPDF job ID, model configuration, credentials reference) that are provided by the host, either embedded in the URL or in a closure. The window doesn't handle these directly.
- **`AskContext.preamble`**: This is a snippet of text that is sent to the agent at the beginning of a new session. It is also sent when switching agents, re-answering a question, or reconnecting after a disconnection. It is followed by the previous few rounds of conversation. RetainPDF constructs this in `packages/reader/src/ask/ask-context.ts`. **The backend's built-in agents parse the job ID and block number based on the last line of this file, so do not modify the format.**
- **`AskMessage`**: This defines the format for storing messages (`role`, `text`, `thought`, `usage`). The backend stores this in `ask-threads.v1`, and only adds fields; it does not modify existing ones.

## What's Inside

| Directory | Description |
|---|---|
| `src/contract.ts` | Contains the type definitions (the main export `@retainpdf/ask` only exports types). |
| `src/acp/socket.ts` | `openAcpWebSocketSession`: Handles WebSocket connections, `session/new`, `session/prompt`, and `session/cancel` (exported as `@retainpdf/ask/acp`). |
| `src/acp/parts.ts` | `session/update`: Represents the different parts of a single answer (main text, thoughts, tool calls, plans, sub-agents, usage). Also includes information about speed and usage. |
| `src/acp/adapter.ts` | Adapts to the `LocalRuntime` from assistant-ui: Includes context (previous interactions, cursor position), streaming, permissions, and re-opening sessions for re-answers. |
| `src/acp/messages.ts` | Handles the conversion between assistant-ui's dialogue and stored questions and answers. |
| `src/window/` | The main window (`AskWindow.tsx`), title bar, the snippet of text at the top, tool calls / plans / usage ( `blocks.tsx`), and the clickable page numbers. |
| `src/openui/` | Interactive blocks within the answers:  Uses OpenUI's renderer to create interactive interfaces (sliders, charts, flashcards, formulas, diagrams, etc.) from code blocks marked with `` ```openui-lang ```` ( `OpenUIBlock.tsx`, loaded lazily). The component library removes `Image` and YouTube ( `library.ts`). |
| `scripts/openui-spec.mjs` | Generates layered descriptions for the backend from the same component library ( `contracts/openui/` ) (run `npm run generate:openui`).  The component library or OpenUI must be regenerated after an upgrade. |
| `src/ui/` | **Replicates** official components from assistant-ui (MIT, [https://r.assistant-ui.com](https://r.assistant-ui.com)).  The "effort" slider (`elements/effort-slider.tsx`) is adapted from [zanwei/claude-model-selector](https://github.com/zanwei/claude-model-selector) (MIT).  Each file starts with a comment describing the changes made, and no other modifications are allowed to facilitate updates from the upstream. |
| `styles/ask.css` | Styles for the window. Colors, font sizes, and border radii use host-provided theme variables (`--paper`, `--ink`, `--ui-text-*`, `--ui-radius-*`). |
| `styles/tailwind.css` | Replicates the Tailwind components used (animations, shimmer effects, typing cursor, etc.).  This also includes scanning the source code of this package. |

Dependencies: `@assistant-ui/react` (dialogue), `@assistant-ui/react-markdown` + remark-math / rehype-katex (Markdown and formulas), `react-rnd` (window dragging), ACP SDK, `@retainpdf/ui` (buttons, dropdowns).

## Model Selection and Thinking Intensity

The row with the input field ("+" sign) contains the agent settings, which are all from assistant-ui's `ModelSelector` (`src/ui/elements/model-selector.tsx`):

A button labeled "Model · Thinking Intensity" (with a vendor icon) opens a list of models with search and grouping. Below is a capsule slider for adjusting the thinking intensity (`src/ui/elements/effort-slider.tsx`, inspired by Claude's desktop version: dragging near the ticks causes it to "snap" to the nearest position; the Home and End keys can also be used to change the intensity). Other settings (mode, quick, etc.) are located in the "More" section (`src/window/AskModelPicker.tsx`).

- **More Icons, Less Text**:  The title bar only shows icons for agent selection (the default model shows a book, `retainpdf-pi` shows π, other agents show the vendor's icon based on the name, `src/window/BrandIcon.tsx`). The usage information below the answer is only an icon; clicking it reveals the model, tokens, cache, speed, and initial text.
- **Thinking Intensity**: The levels and names correspond to the values reported by the agent (ACP `thought_level`). The frontend does not invent or translate these. The color depends on the position of the level in the list (gray for the first level, then green -> orange -> red, `effortColor`).  When dragging the slider, the track changes from gray to this color. If there is only one level, the slider is not displayed. When thinking is enabled (not the first level), the border, halo, send button, and the window's border are all tinted with this color (`AskWindow` uses `--ask-effort-color` and `data-effort`).
- **Model Watermark**: The current vendor's logo is displayed in the center of the dialogue area (faint, behind the text, and not clickable). If no model is selected, the agent's logo is used.
- When a popover is open, Esc only closes the popover, not the window. Data follows the ACP **session config options**:

- When an agent starts a session, it provides `configOptions` ( `category` is `model` / `thought_level` / `mode`...). The window uses `session/set_config_option` to modify these, and the agent updates them with `config_option_update`.
- Claude Code and pi are provided by default (as of 2026-11-26, when the local handshake was performed: Claude Code has five options: model, thinking intensity, quick, ultracode, and mode).
- When an agent is selected, a session is started in advance ( `prepare`), so you can see the available models without having to ask a preliminary question.
- User-selected values are stored locally in the browser (`window/config-memory.ts`) and set again when a new session is started (`acp/config.ts`'s `pendingConfig`). These values are also passed to the host (`AskPort.openSession`'s `config`).
- Some settings must be defined during the handshake (`AskSession.reopenOnConfigChange`, which can be determined by the setting item. For RetainPDF's built-in agents, "Model" is the connection string stored in the settings, and a new key and address are required if it changes): If changed, the session is closed, and a new session is opened with the new settings for the next question, while the previous rounds are still included; other settings (thinking intensity) are updated normally using `session/set_config_option`.
- If the agent does not provide any settings, nothing is displayed.

## Interactive Blocks in Answers (OpenUI)

If an agent writes code blocks marked with `` ```openui-lang ````, the window uses OpenUI's renderer to create interactive interfaces (sliders, charts, flashcards, formulas, diagrams, etc.).

This is streamed and rendered incrementally. The `@ToAssistant` button sends the user's next question, and the `@OpenUrl` button opens only HTTP(S) URLs. If there are errors, the original text and a "Let it fix" button are displayed (which sends the parsing error back to the agent). The foreground and background colors are determined by the window's theme.  Training the agent on how to write these is the responsibility of the **backend** (layered prompts, `openui_spec` / `openui_check` tools). This package only generates the specification file and renders the content. See `docs/ops/planning/reader-ask/20261126-互动块分层提示词.md` for details.

- The formula component in the component library imports the KaTeX CSS. The host must include `katex/dist/katex.min.css` as an empty file during the build process (RetainPDF does this in web's `build-js-bundle.mjs`), and the KaTeX stylesheet is provided by `katexStylesheetUrl`.
- OpenUI's `lang-core` has optional telemetry in Node (disabled by default); the generation script and tests explicitly set `OPENUI_TELEMETRY_DISABLED=1`. No data is sent from the browser.

## How to Integrate the Styles

In the host's Tailwind entry point:

```css
@import "../../ask/styles/tailwind.css";              /* Do not include layer */
@import "../../ask/styles/ask.css" layer(pages);
```

The theme variables from shadcn ( `--color-muted`, `--color-foreground`, etc.) are provided by the host (RetainPDF uses these in the reader's `styles/shadcn-theme.css`).

## Rules to Follow When Modifying

- **No Host Dependencies**: Do not `import` from the reader, web, or `@retainpdf/api`. Use relative paths outside of `src/`. If you need something from the host, add it to `AskWindowProps` or `AskPort`.
- **Only Import from Three Exports**: Only `import` from `@retainpdf/ask`, `@retainpdf/ask/window`, and `@retainpdf/ask/acp`.
- **File Size Limit**: Each file (except those in `src/ui/`) must be no larger than 380 lines.
- **Use `@retainpdf/ui`**: Use `@retainpdf/ui` for buttons and dropdowns; do not use native HTML elements.  Avoid hardcoded font sizes and border radii in CSS (except for the components replicated in `src/ui/`).
- **Simplified Chinese**: Use simplified Chinese for all interface text. Use icons as the primary visual element, with tooltips for text. The font size for the entire window should be 13px.
- **Interface Changes**:  Whenever you change an interface (`contract.ts`, `AskWindowProps`), you must also update `packages/reader/src/ask/ReaderAskPanel.tsx` (how the reader connects) and this README file.

## How to Run and Test

- **Testing**: Run `npm test -- tests/ask/*.test.mjs` in `frontend/web` (unit tests, mock ACP port, uses jsdom to render the window in a browser environment, verifies that interactive blocks have the latest specifications, and uses a debugger to check for errors).
- **Architecture Boundary Testing**: Run `npm test -- tests/architecture/ask-package-boundary.test.mjs`.
- **Building**: Run `npm run build --workspace @retainpdf/ask` (this compiles TypeScript to `dist/`, which must be committed). The web build will build this package first.
- **Testing**: Use the web's demo mode (`reader.html?mock=done&job_id=mock-job-20260415`) which has a mock ACP agent ( `frontend/web/src/platform/mock/ask-agent.ts`): This agent provides thinking, planning, tool calls, sub-agents, requires permissions, provides answers with formulas and page numbers, and includes an interactive slider.
- **More Information**: See `docs/core/frontend/reader-ask.md` for more background information (local debugging, troubleshooting).
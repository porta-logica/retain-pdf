> English translation of [frontend/packages/ask/README.md](../../../../../frontend/packages/ask/README.md). The Chinese original is authoritative.

# @retainpdf/ask: Question Window

The dialogue window opened by "在这里提问 / 问这段" ("Ask here / Ask about this passage") on the reading page. It speaks only **ACP** ([Agent Client Protocol](https://agentclientprotocol.com)),
and can connect to the agents bundled with RetainPDF (`retainpdf`, `retainpdf-pi`) as well as local Claude Code, Codex, pi and others.

This package can be **handed over as a whole to another person or another AI to modify**: it doesn't know about "books", "the reading page" or "RetainPDF's API"; the host (the reading page) deals with it only through the few things below.
The boundary is guarded by `frontend/web/tests/architecture/ask-package-boundary.test.mjs`; crossing it turns the tests red.

## What the Host Provides, What it Receives

```tsx
import AskWindow from "@retainpdf/ask/window";          // Lazy loading: lazy(() => import("@retainpdf/ask/window"))
import { openAcpWebSocketSession } from "@retainpdf/ask/acp";
import type { AskPort, AskContext, AskMessage, AskTurnRecord } from "@retainpdf/ask";

<AskWindow
  port={port}                       // AskPort: listAgents() lists agents; openSession({ agentId }, handlers) opens an ACP session; conversationPreamble() the preamble for a new session
  context={pending}                 // AskContext | null: the source the next question carries (small tag above the input, the passage, _meta); read at the moment of asking
  onContextUsed={() => setPending(null)}  // Sent: the host clears it, otherwise the next question carries it too
  onContextClear={() => setPending(null)} // The × on the small tag
  onClose={close}
  title={<Breadcrumb />}            // Left side of the title bar (main conversation / side conversation)
  headerActions={<ArchiveButton />} // Extra buttons on the right side of the title bar
  footer={<SideBar />}              // An extra strip below the conversation
  onShowContext={(context) => goTo(context)}  // Clicking the small tag above a question
  initialMessages={saved}           // Previously saved Q&A, shown to continue (id, the question's context, marks for conclusion cards / compaction points)
  earlier={{ loading, load }}       // "看更早的" ("See earlier"); null when there is nothing earlier
  onTurn={(turn: AskTurnRecord) => append(turn)}  // After each completed turn: question, answer, source, session, memories recorded in this turn
  onFork={(message) => openSide(message)}         // "深挖" ("Dig deeper") below an answer; absent if not provided
  onOpenSide={(sideId) => showSide(sideId)}       // "看副对话" ("View side conversation") on a conclusion card
  onForgetMemory={(id) => forget(id)}             // Undo for "已记住" ("Remembered")
  readOnly={false}                  // View only (no input box)
  onDelete={remove}                 // If not provided, there is no delete button
  onJumpToPage={(page) => goTo(page)}  // A page number in the answer was clicked
  pageCount={481}                   // Out-of-range numbers are not treated as page numbers
  katexStylesheetUrl={url}          // KaTeX stylesheet (fonts hosted by the host)
  onLayout={({ mode, width }) => …}  // Layout changed (floating / docked right / maximized): the host makes room on the right of the page accordingly
  dockTaken={…}                      // The host has docked something else on the right: the moment it becomes true, a right-docked window goes back to floating (the remembered layout is unchanged)
  dockInsets={{ top, bottom }}       // When docked right, leave room above and below for the host's bars (reading page: top bar 54, bottom bar 36); default top 60, bottom 0
  answerAction={action}             // AskAnswerAction: one action the host adds below an answer (reading page: "改这段译文" ("Edit this translation"))
  attachTools={[tool]}              // AskAttachTool[]: "带上……" ("Attach …") in the input row (reading page: the "带上这一页" ("Attach this page") screenshot)
  attachRequest={{ id, files }}     // Attachments pushed in by the host from outside (region screenshot); added when id changes
  contextOffer={offer}              // AskContextOffer | null: the host picked another place while a source is already attached; asks "换成 / 再加 / 不要" ("Replace / Add / Discard")
/>
```

- **`AskPort.openSession`** usually just builds the WebSocket URL and passes it to `openAcpWebSocketSession(url, handlers)`; what the session needs
  (RetainPDF job ID, model configuration, credentials reference) is bound into the URL or a closure by the host; the window doesn't deal with it.
- **`AskContext`** is a question's source: `preamble` is written before the question (not written if the agent reports `capabilities.selection`; it reads `meta` instead), and `meta` goes into
  the `_meta` of `session/prompt`. Re-answering reuses that question's source. RetainPDF's reading page builds it in `packages/reader/src/ask/ask-context.ts`;
  **the backend's built-in agents parse the job ID and block number from the last line of the preamble, so do not change the format**.
- **Preamble of a new session**: not included if the agent reports `capabilities.conversation` (it fetches it itself); if the host provides `AskPort.conversationPreamble`, that is used; otherwise the previous few turns visible in the window are assembled.
- **`AskSession.capabilities`** is `agentCapabilities._meta.retainpdf` from `initialize` (`selection`, `conversation`, `memory`), read by `socket.ts`.
- **`AskMessage`** is the stored format (`role`, `text`, `thought`, `usage`; `id`, `context`, `marks` added 2026-11-26). Fields are only added, never changed.
- **Quote reply**: selecting text in an answer shows "引用回答" ("Quote answer") above the input box; when asking, it is written as "> …" before the question, and a leading quote in the question bubble is drawn as a quote box (`src/window/answer-quote.tsx`).
  The replicated Thread got two slots for it, `prepareSend` and `UserText`.
- **Added 2026-11-27** ([plan](../../../docs/ops/planning/reader-ask/20261127-Improvements%20to%20the%20-Question%20Window-%20System%20(Version%207).md).md).md)):
  - The window's layout, floating position and size, right-docked width and the last used agent are remembered locally (`window-memory.ts`, `use-window-layout.ts`); maximized is not remembered.
  - With a source attached and the input box empty, a row of common questions appears below the source (`PendingStarters`); a blank conversation with a source attached no longer repeats them below.
  - `AskContext.extra`: additional sources (a passage each), also carried for agents that understand structured sources (`_meta` holds only the first).
  - Display formulas and tables in answers that are too wide: shrunk to fit if within 1.5× (`style.zoom`); wider ones scroll horizontally and the conversation area shows "放大看" ("View enlarged") (`wide-blocks.ts`).
- **"已记住" ("Remembered")**: when a tool card completes with a value in `_meta.retainpdf.memory`, "已记住：……（撤销）" ("Remembered: … (undo)") is drawn below the answer text (`src/window/conversation.tsx`).

## What's Inside

| Directory | Description |
|---|---|
| `src/contract.ts` | The types above (the main export `@retainpdf/ask` only exports types) |
| `src/acp/socket.ts` | `openAcpWebSocketSession`: handshake, `session/new`, `session/prompt`, `session/cancel` (exported as `@retainpdf/ask/acp`) |
| `src/acp/parts.ts` | `session/update` → the parts of one answer (main text, thoughts, tool calls, plans, sub-agents, usage); the speed and usage line |
| `src/acp/adapter.ts` | Connects to assistant-ui's `LocalRuntime`: source and previous turns, streaming, permissions, reopening the session when re-answering |
| `src/acp/messages.ts` | assistant-ui's dialogue ↔ stored Q&A |
| `src/window/` | The window (`AskWindow.tsx`), title bar, the quoted passage at the top, the tool call / plan / usage blocks (`blocks.tsx`), clickable page numbers |
| `src/openui/` | Interactive blocks in answers: ```` ```openui-lang ```` code blocks are drawn as hands-on interfaces with OpenUI's renderer (`OpenUIBlock.tsx`, lazily loaded as a separate chunk); the component library drops `Image` and YouTube (`library.ts`) |
| `scripts/openui-spec.mjs` | Generates the layered descriptions for the backend, `contracts/openui/`, from the same component library (`npm run generate:openui`); regenerate when the component library or OpenUI is upgraded |
| `src/ui/` | **Replicated** official assistant-ui components (MIT, https://r.assistant-ui.com); the thinking-intensity slider `elements/effort-slider.tsx` is adapted from [zanwei/claude-model-selector](https://github.com/zanwei/claude-model-selector) (MIT). Each file starts by stating what was changed; nothing else is touched, to make updating against upstream easy |
| `styles/ask.css` | The window's style entry point: it only `@import`s, in fixed order, the per-component parts under `styles/ask/` (window, menus, conversation, tools, openui, composer, usage). Colors, font sizes and border radii use only the host's theme variables (`--paper`, `--ink`, `--ui-text-*`, `--ui-radius-*`) |
| `styles/tailwind.css` | The Tailwind parts the replicated components need (animations, shimmer, typing cursor, and scanning this package's source) |

Dependencies: `@assistant-ui/react` (dialogue), `@assistant-ui/react-markdown` + remark-math / rehype-katex (Markdown and formulas),
react-rnd (window dragging), ACP SDK, `@retainpdf/ui` (buttons, dropdowns).

## Model Selection and Thinking Intensity

The input row (after "+" and image) has three buttons (split from a single ModelSelector dropdown on 2026-11-29, `src/window/AskModelPicker.tsx`):

- **ACP**: only the agent's icon; clicking opens a dialog growing straight up from the button (`src/window/answerer-dialog.tsx`, Radix Popover, no overlay; its height follows the content and resizes when switching pages):
  one available agent per row, clicking switches to it (a line floats above the input box: "换成 X，前面聊的会带过去" ("Switched to X, the conversation so far carries over"), `src/window/switch-note.tsx`); agents not installed are collected under "更多 agent" ("More agents"),
  which slides the dialog left to a second page; clicking one gives its install command. "返回" ("Back") or Esc slides back.
- **Model**: vendor icon plus model name; clicking opens a dialog with the model list (with search when there are 8 or more), which closes on selection.
- **Thinking**: a brain icon plus a row of signal bars (one bar per level, lit up to the current level, colored by level), no text; level name and description are in the tooltip (`src/window/thinking-dial.tsx`).
  With several levels, clicking pops a vertical capsule slider above the button; dragging upward thinks harder (`orientation="vertical"` of `src/ui/elements/effort-slider.tsx`, modeled on Claude's desktop app:
  dragging near a tick snaps to it, and on release it springs to the nearest level; arrow keys, Home and End also change it); with only on / off, a single click toggles it.

Other settings (mode, fast, …) are under "更多" ("More"). This row always stays on one line: when the window is narrow, the model name is truncated first (the left group `min-w-0 flex-1` in `thread.aui.tsx`).

When the host's "带上……" ("Attach …") button (`attachTools`) fails, the error is shown at the top of the window (`fail` in `attach-tools.tsx`), not only in the tooltip.
Common questions change with what is attached (`startersFor` in `blocks.tsx`): with an image in the input box, first "图里是什么" ("What's in the image") (clicking sends the image along); with a passage, explain it or derive the formula, and only with both original and translation ask whether the translation is accurate;
with only a page number (the "第 N 页" ("Page N") the host gives when no text is selected, without `quote`), the row doesn't appear above the input box, and the welcome area of an empty conversation offers "讲讲这页" ("Explain this page") and "这页的图表" ("Figures on this page").

- **More Icons, Less Text**: the agent picker in the title bar is icons only (the built-in model is a book, retainpdf-pi is π, others are recognized by vendor from the name, `src/window/BrandIcon.tsx`);
  the usage below an answer is just an icon; clicking it shows model, tokens, cache, speed, first token and duration. Vendor icons come from [lobe-icons](https://github.com/lobehub/lobe-icons) (MIT,
  `@lobehub/icons-static-svg`, a dev dependency); `npm run generate:icons` picks the ones used and generates `src/window/brand-icons.generated.ts`.
- **Thinking Intensity**: levels and names are exactly as the agent reports them (ACP `thought_level`); the frontend doesn't invent or translate them. The color depends only on the level's position in the list (gray for the first, then green → orange → red, `effortColor`), and the part of the track the slider has covered fades from gray to that color; with only one level no slider is drawn;
  when thinking is on (not the first level), the input box border, glow, send button and the whole window's border are tinted with that color (`AskWindow` writes `--ask-effort-color`, `data-effort`).
- **Model Watermark**: the current model vendor's logo sits in the center of the conversation background (very faint, behind the text, not clickable; if there is no model option, the agent's is used).
- When a popover or dialog is open, Esc closes only it, not the window. The data follows ACP's **session config options**:

- When an agent opens a session it provides `configOptions` (`category` is `model` / `thought_level` / `mode`…); the window changes them with `session/set_config_option`, and follows along when the agent pushes `config_option_update`.
  Local Claude Code and pi both provide them (checked via a local handshake on 2026-11-26: Claude Code has five options: model, thinking intensity, fast, ultracode, mode).
- Selecting an agent opens a session in advance (`prepare`), so the available models are visible without asking a question first.
- Values the user chose are remembered per agent in the local browser (`window/config-memory.ts`) and set again when a new session opens (`pendingConfig` in `acp/config.ts`);
  they are also passed to the host when opening a session (`config` of `AskPort.openSession`).
- Some settings must be fixed at handshake time (`AskSession.reopenOnConfigChange`, decidable per setting. For RetainPDF's built-in agent, "模型" ("Model") is a connection stored in the settings, and changing it means changing key and address): on change the session is closed and immediately reopened with the new settings (to get the new model's thinking levels, which differ per model), and the previous turns are carried along with the next question; other settings (thinking intensity) go through `session/set_config_option` as usual.
- If the agent provides no settings at all, nothing is drawn.

## Interactive Blocks in Answers (OpenUI)

When an agent writes ```` ```openui-lang ```` code blocks in an answer, the window draws them as interfaces with [OpenUI](https://github.com/thesysdev/openui)'s renderer (sliders, charts, flashcards, formulas, diagrams…):
while streaming they are drawn as they arrive; a button's `@ToAssistant` is sent as the user's next question, `@OpenUrl` only opens http(s); on errors the source and "让它修" ("Let it fix") are shown (sending the parse error back to the agent).
Light/dark is decided by the window's background. Teaching the agent how to write them is the **backend**'s job (layered prompts, `openui_spec` / `openui_check` tools); this package only generates the description files and draws.
The plan is in `docs/ops/planning/reader-ask/20261126-互动块分层提示词.md`.

- The component library's formula component imports KaTeX's CSS: the host must treat `katex/dist/katex.min.css` as empty when bundling (RetainPDF does this in web's `build-js-bundle.mjs`); the KaTeX stylesheet is provided via `katexStylesheetUrl`.
- OpenUI's lang-core has sampled telemetry in Node (off by default); the generation script and tests both explicitly set `OPENUI_TELEMETRY_DISABLED=1`. Nothing is sent from the browser.

## How to Integrate the Styles

In the host's Tailwind entry point:

```css
@import "../../ask/styles/tailwind.css";              /* No layer */
@import "../../ask/styles/ask.css" layer(pages);
```

The shadcn theme variables (`--color-muted`, `--color-foreground`, etc.) are provided by the host (RetainPDF in the reader's `styles/shadcn-theme.css`).

Stacking order (z-index) is set by the host (the question window doesn't know the host's layers); when unset, only the order among the question window's own parts is guaranteed:

```css
:root {
  --ask-z-float: …;    /* Floating and maximized window */
  --ask-z-dock: …;     /* Docked right (a column of the page, usually below the host's top bar) */
  --ask-z-popover: …;  /* Popovers and dialogs: ACP, model, thinking, more settings, usage (mounted on body, must be above the window) */
}
```

RetainPDF's reading page sets them in `packages/reader/styles/ask-host.css`.

For the host's own dropdowns to look like the title-bar dropdowns, use `AskHeadMenu` and `AskHeadMenuItem` from `@retainpdf/ask/window`; for spinners use `AskSpinner`.
Don't write this package's class names (`.ask-*`) in the host; changes here would break the host.

## Rules to Follow When Modifying

- No host imports: do not `import` the reader, web or `@retainpdf/api`; relative paths don't leave `src/`. If you need something from the host, add it to `AskWindowProps` or `AskPort`.
- The host imports only from three exports: `@retainpdf/ask`, `@retainpdf/ask/window`, `@retainpdf/ask/acp`.
- Each self-written file (outside `src/ui/`) is at most 380 lines.
- Use `@retainpdf/ui` for buttons and dropdowns, no native controls; CSS doesn't hardcode font sizes or border radii (except the replicated components in `src/ui/`).
- Styles are split by component under `styles/ask/`: a class is the main subject only in its own component's file, and no file has the same selector twice at top level.
- Don't modify the replicated components (`src/ui/`) from outside: no `.aui-*`, `[data-slot]`, `[cmdk-*]`, Radix popover wrappers, Tailwind utility classes or `!important`;
  to change something, change the replicated component's own `className` (noted in the file header). The replicated input box shell and send button read color variables on the window
  (`--ask-composer-edge / -bg / -glow`, `--ask-send-bg / -fg / -hover`; thinking intensity tints through them; defined in `styles/ask/window.css`).
- Stacking order is written only as `var(--ask-z-*, default)`; the host's layer variables are not referenced.
- The rules above are guarded by `web/tests/architecture/ask-package-boundary.test.mjs`.
- Interface text is in Simplified Chinese, icons first with text in tooltips, 13px for the whole window.
- When you change the interface (`contract.ts`, `AskWindowProps`), also change `packages/reader/src/ask/ReaderAskPanel.tsx` (how the reading page connects) and this README.

## How to Run and Test

- Tests: in `frontend/web` run `npm test -- tests/ask/*.test.mjs` (pure functions, fake ACP port, actually rendering the window in jsdom and clicking through it, interactive-block descriptions being up to date, the checker on right and wrong programs).
  Architecture boundary: `npm test -- tests/architecture/ask-package-boundary.test.mjs`.
- Build: `npm run build --workspace @retainpdf/ask` (tsc outputs `dist/`; `dist/` must be committed). web's `npm run build` builds it first, in order.
- Seeing it in action: web's demo mode (`reader.html?mock=done&job_id=mock-job-20260415`) has a fake ACP agent
  (`frontend/web/src/platform/mock/ask-agent.ts`): thinking, plans, tool calls, sub-agents, permission requests, answers with formulas and page numbers, an interactive block with a draggable slider, usage.
- More background (testing with real devices/agents, pitfalls hit): `docs/core/frontend/reader-ask.md`.

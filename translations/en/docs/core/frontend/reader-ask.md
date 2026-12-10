> English translation of [docs/core/frontend/reader-ask.md](../../../../../docs/core/frontend/reader-ask.md). The Chinese original is authoritative.

# Asking questions on the reader page (ACP)

Added 2026-11-25. For the plan and the user's decisions see [Asking questions on the reader page](../../ops/planning/reader-ask/20261125-Ask-Questions-in-Reader.md); the backend half (ACP bridge, built-in agent) is in the backend document in the same directory.

## Entry points

Since 2026-11-26 the ask window is attached to one main conversation (endpoint [Main conversation and memory](../../api/16-AI/02-Main%20Conversation%20and%20Memory.md), plan
[Main conversation, side conversations and memory](../../ops/planning/reader-ask/20261126-Main%20Dialogue,%20Sub-dialogue,%20and%20Memory.md)): it is no longer "one window per spot in the book"; you can switch agents and keep talking,
and each question carries its own source. Since 2026-11-27 there is **one main conversation per book** ([Main conversation per book](../../ops/planning/reader-ask/20261127-Main%20Dialogue%20Organized%20by%20Book%20Chapters.md)):
opening fetches this book's one (`conversations.main(documentId)`, the request body carries `document_id`; with no book it is the global one); switching books within the same reader page clears the window and fetches the new book's;
user-level memory is still shared by all books.

- Right-click on a book page: one extra row above the row of pens. With no text selected it is 「在这里提问」 ("Ask here") (asks about the block under the mouse; if no block is recognized, asks about this position on this page); with text on the book page selected it is 「问这段」 ("Ask about this passage").
- Press `?` with text on the book page selected: same as 「问这段」 ("Ask about this passage"). With no text selected, `?` is still the keyboard-shortcut help (ask gets it first in the capture phase and only intercepts it when text is selected).
- Selecting and hovering **pop up nothing** ([the selection floating bar was removed twice before](../../ops/planning/reader-ask/20261125-Ask-Questions-in-Reader.md)). While the window is open, selecting text on the book page
  only updates the source strip above the input box (「第 56 页 · 选中 37 字」 ("Page 56 · 37 characters selected"), × removes it, clicking opens the quoted passage); it is cleared once sent, so the same passage is never attached twice.
- If the host does not provide a `ReaderAskPort`, none of these entry points exist. The web host (`frontend/web/src/features/reader/domain/ask-port.ts`): demo mode provides a fake agent
  (`platform/mock/ask-agent.ts`); pages opened via LAN sharing get none (the desktop gateway blocks `/api/v1/ai`); everything else gets the real one:
  - Listing agents: `listAiAgents` (`@retainpdf/api/ai`, contract `ai-agents.v1`).
  - Connecting to an agent: the ACP SDK's `client()` + `experimental/ws-client`, WebSocket `/api/v1/ai/agents/{id}/acp?api_key=…`; `initialize` →
    `session/new` (`cwd` and `mcpServers` left empty; the bridge fills in the book folder and `retainpdf mcp`) → `session/prompt`; stopping is `session/cancel`.
  - The built-in agent (`retainpdf`) carries the settings' default translation model's `model`, `base_url`, `api_protocol`, `thinking`, the reader page's `job_id` (so it can read the book itself),
    and a reference `credential_ref` to the translation key in the credential store (the plaintext key is not passed). Translation jobs have always been submitted with the plaintext key, so most people have no reference in their browser: before connecting, the translation key from the settings
    is saved into the credential store (if there is a reference, it is updated to the current key), and the reference is recorded back into the browser settings. Only when no translation model is configured is it marked 「用不了」 ("unavailable"). The backend endpoint is in `docs/api/16-AI/01-阅读页提问.md`.

## Code

Since 2026-11-26 the ask window is split out into its own package **`frontend/packages/ask` (`@retainpdf/ask`)**, which can be handed over whole to someone else (or another AI) to change:
it knows nothing about books or the reader page; its interface, directories and rules are in [its README](../../../frontend/packages/ask/README.md), and the boundary is guarded by
`frontend/web/tests/architecture/ask-package-boundary.test.mjs`. The reader keeps only "where in the book" and the Q&A records:

| File | What it does |
|---|---|
| `packages/reader/src/contracts/ask.ts` | The reader page's port: `listAgents`, `openSession({ agentId, jobId, conversationId })`, `conversations` (main and side conversations; the types are those of the contract `ask-conversations.v1`), `threads` (Q&A previously stored per book, read-only); `ReaderAskAnchor` (where in the book the question is about) |
| `packages/reader/src/ask/anchor.ts` | Assembles the source at the moment of the right-click / `?`: column, page, position within the page, block recognized by hover, selected text, chapter (bookmarks first, otherwise the nearest preceding heading) |
| `packages/reader/src/ask/ask-context.ts` | Position in the book → the ask window's `AskContext` (page number, position, quote, the text sent to the agent `anchorPreamble`, `_meta.retainpdf.selection`); when the port opens a session it binds the job ID and conversation ID; the preceding context for local agents is the `text` from the context endpoint |
| `packages/reader/src/ask/conversation-messages.ts` | Pure functions: position in the book → structured source; messages in the database → ask window (small tag on the question, side-conversation conclusion card, compaction point); a finished round → append request (question and answer together, idempotency key, `memory_ids`); identifies the answer for 「深挖」 ("Dig deeper") |
| `packages/reader/src/ask/use-ask-conversation.ts` | Main conversation: on open fetches the main conversation and reads the latest 50 messages, 「看更早的」 ("See earlier") fetches further back; appends after each finished round (on `compaction_due` lets the backend compact); 「深挖」 ("Dig deeper") opens a side conversation, 「结束」 ("Finish") lets the backend write the conclusion; archives the main conversation |
| `packages/reader/src/ask/use-ask-marks.ts`, `ReaderAskMarks.tsx`, `styles/ask-marks.css` | The "?" in the left margin of the book page: questions about this book in the main conversation (`GET /documents/{id}/ask-messages`, drawn at the top edge of the block asked about; clicking opens the main conversation), and those previously stored per book (clicking shows that one session read-only) |
| `packages/reader/src/ask/ReaderAskExtension.tsx` | Ask as a built-in extension of the reader page (since 2026-11-27, [reader page contribution table](../../ops/planning/reader-redesign/20261127-Contribution%20List%20for%20the%20reader%20page.md)): registers the context-menu items, the per-page "?" and the shortcut descriptions in the contribution table; the ask window is drawn by itself; the reader page's main component no longer wires up ask directly |
| `packages/reader/src/ask/use-reader-ask.tsx` | Ask wiring: context-menu items (the moment of the right-click counts), the `?` key, updating the source from the book page selection while the window is open, what a "?" click opens, the lazily loaded `ReaderAskPanel` |
| `packages/reader/src/ask/ReaderAskPanel.tsx` | Connects all of the above to `AskWindow` from `@retainpdf/ask/window` (the title bar breadcrumb 「主对话 › 副对话」 ("Main conversation › Side conversation"), the side conversation's 「结束，带回结论」 ("Finish and bring back the conclusion")); **a separate chunk, loaded only on the first question** |
| `web/src/features/reader/domain/ask-port.ts`, `ask-conversations-port.ts` | Host port: lists agents (`GET /api/v1/ai/agents`), builds the WebSocket address (api_key; built-in-type agents additionally carry the model configuration, credential reference, job_id, `conversation_id`) and passes it to `openAcpWebSocketSession` from `@retainpdf/ask/acp`; main conversation endpoints (compaction and side-conversation conclusions carry the model connection from the settings) |

Files in the ask window package (`packages/ask/src/`): `acp/parts.ts` (`session/update` → the parts of the answer), `acp/adapter.ts` (connects to assistant-ui),
`acp/messages.ts` (stored Q&A), `acp/socket.ts` (connects to ACP), `window/` (window, title bar, quote, the tool-call pieces, clickable page numbers), `ui/` (assistant-ui copied as-is).
Tests are in `frontend/web/tests/ask/`.

The open-source libraries (assistant-ui, react-rnd, KaTeX, ACP SDK) are all dependencies of `@retainpdf/ask`; the reader's `vite.config.ts` treats `@retainpdf/ask` as external,
and web's esbuild bundles and splits it: the ask window chunk is about 940KB and is not loaded for people who don't ask questions. KaTeX's styles and woff2 fonts are copied by `prepare-runtime-deps.mjs`
to `web/vendor/katex/`; when the ask window opens, a `<link>` is inserted using the address the host provides (`resolveKatexStylesheetUrl`), so it also works offline in the desktop app.

## How answers are drawn

Since 2026-11-26 the whole conversation area is copied from assistant-ui's official Thread (now in `packages/ask/src/ui/`, 28 files following the upstream directories: `elements/`, `utils/`, `hooks/`, `shadcn/`;
only the import paths changed, texts switched to Chinese, `markdown-text` adds remark-math / rehype-katex per its LaTeX docs, `thread.aui` explicit generics and the `MessageFooter` slot; each file starts with a note of what was changed).
Copy, regenerate, edit question, version switching, export Markdown, scroll to bottom, tool grouping, thinking seconds and pasting images all come from it. What we put in: tool calls (ACP permission → approval),
plan / sub-agent (makeAssistantDataUI), 「在想…」 ("Thinking…") (Indicator), the usage row (MessageFooter), the welcome text (Welcome). The copied directory does not count towards the hand-written-controls ratchet.
When regenerating, editing a question or switching versions, the conversation and what is in the ACP session no longer match: the adapter layer closes the old session and opens a new one, carrying the source and the conversation up to this point.
Pasting images: png / jpeg / webp / gif, up to 4MB (backend: Anthropic about 5MB per image, 32MB per message), sent as ACP image blocks.


Since 2026-11-26 some parts of answers use official assistant-ui components (MIT, copied from `https://r.assistant-ui.com` into `packages/ask/src/ui/` (at the time in the reader package),
only the import paths changed and texts switched to Chinese, to make updating against upstream easy): thinking `reasoning.tsx`, tool calls `tool-fallback.tsx`, plan `todo-list.tsx`, sub-agent `agent-status.tsx`
(plus the `collapsible-root`, `surfaces`, `range` they need). Buttons and input boxes are routed through `ui/controls.tsx` to `@retainpdf/ui`, styles hang off `reader-ask-action` (only inside the ask window).
Animation relies on `tw-animate-css` and `tw-shimmer` (`packages/ask/styles/tailwind.css`, imported by the reader's `styles/entry.css`). Vercel AI Elements was not chosen: it needs motion and four streamdown plugins, and its tool components are tied to the AI SDK's message types.

- Thinking (`agent_thought_chunk`): a Reasoning collapsible bar; while thinking the title shimmers and the preview area scrolls along; when done it collapses into 「思考（N 秒）」 ("Thinking (N seconds)").
- Tool calls (`tool_call` / `tool_call_update`): ToolFallback, one per line (status icon, time taken), expand to see the arguments and result; when the agent asks for permission (`session/request_permission`)
  it switches to its `approval` (allow_once → allow-once……), expanding shows 「允许 / 总是允许 / 不允许」 ("Allow / Always allow / Don't allow"), and the choice is sent back to the agent. Permission requests not answered when the window is closed or stopped are answered as cancelled.
- Plan (`plan`): TodoList (pending / in_progress / completed → 待办 / 进行中 / 完成 (to do / in progress / done), progress 「1/3」). Sub-agent (`subagent_update`): AgentStatus pill.
- The row at the bottom: agent name, input / output tokens, cache hits, context share, cost, speed (token/s if there are output tokens, otherwise estimated in characters/s), first token, time taken.
  Token breakdown is not part of the ACP standard; it is read from `_meta.retainpdf.usage` (built-in agent) or `_meta.usage`.
- Models often write `\( \)`, `\[ \]`; these are turned into `$`, `$$` before going to remark-math (left alone inside code blocks).
- From sending until the first chunk it shows 「在想…」 ("Thinking…"), after more than 10 seconds it changes to 「还在等 agent 回应……」 ("Still waiting for the agent to respond……"). If it can't connect (not running, wrong settings, handshake rejected), the reason is written where the answer would be; if the connection drops, the next question reopens the session.

2026-11-26 second round of details (user: 「太粗糙了」 ("too rough"), 「多用 icon，少写文字，字体变小」 ("more icons, less text, smaller font")):

- **Page numbers are clickable**: in the answer text (a remark plugin turns page numbers into links, and `markdown-text`'s `a` recognizes them and draws them as page-number tags), and in tool call titles and results.
  Only 1…total pages are recognized; the built-in agent's system prompt already requires citations written as 「（第 12 页）」 ("(page 12)"), so the backend did not need changing. Block-level targeting (with block IDs) comes later.
- **The quoted passage at the top**: formulas rendered, two-line truncation no longer cuts through the middle, expandable, original / translation toggle.
- **Tool calls**: no longer 「用了 1 个工具」 ("used 1 tool"): with just one it is a single line (kind icon, title, result summary, status, time taken; click to see the full text and arguments);
  with several in a row the group title is the icons of the kinds used and 「×N」, and the one running shows its title. Those waiting for permission still use ToolFallback's permission UI.
- **Thinking time**: written as 「思考 · 0.8s」 ("Thinking · 0.8s"), shown even under 1 second (upstream rounds to 0 and hides it); the time is stored in the Q&A record (`usage.thoughtMs`), so it is still there when reopened.
- **Window**: three modes: floating, docked right (fills the right side, drag the left border to change the width), maximized; double-click the title bar to maximize / restore. Long display formulas scroll horizontally instead of stretching the window.
- **Font size**: the whole window uses `--ui-text-md` (13px); the Tailwind rem font sizes copied from Thread are reduced one step in `ask.css` (headings, input box, code, thinking bar).
- **Usage**: a row of icons + short numbers (3.8k, 2%, 6.6s), hover shows the full text (`turnFooterItems`).
- **When empty**: three common questions (讲讲这段、式子怎么来的、译文准不准 (explain this passage, how was this formula derived, is the translation accurate)), clicking asks directly. 「回到最下面」 ("Scroll to bottom") moved to the right and made smaller so it doesn't cover the text.

Since 2026-11-26 answers can contain **interactive blocks** (OpenUI): ```` ```openui-lang ```` code blocks are drawn as hands-on UI, always on, with `Image` and YouTube removed (HtmlView kept);
prompts are layered (the frontend generates `contracts/openui/`, the backend's `openui_spec` / `openui_check` teach the agent), see
[the plan](../../ops/planning/reader-ask/20261126-Interactive-Block-Layered-Prompts.md) and [the ask window package's README](../../../frontend/packages/ask/README.md).

Since 2026-11-26 the ask window can **choose the model and thinking effort** (in the input box row, assistant-ui's ModelSelector): following ACP's `configOptions`, which local Claude Code and pi provide themselves;
for RetainPDF's built-in-type agents the web port synthesizes a "model" option (the connections stored in the settings; after a switch, the next question reopens the session with the new connection, `builtinModelOption` in `ask-port.ts`);
thinking effort is not made up in the frontend (each model supports different levels); the backend's built-in agent reports `thought_level` for the current model (backend `feat/ask-thought-level`), and it is shown only if reported. Details in [the ask window package's README](../../../frontend/packages/ask/README.md).

## Sources and conversations

- Each question carries its own source: the built-in agent understands `_meta.retainpdf.selection` (`initialize` reports `agentCapabilities._meta.retainpdf.selection`), so the passage is not written in front of the question;
  local agents only understand text, so it is still written. The block ID of the source is the block recognized by hover at the moment of the right-click / text selection.
- Preceding context for a new session: if the built-in agent reports the `conversation` capability it fetches it itself (the handshake carries `conversation_id`); other agents get the `text` assembled by the context endpoint (memory + summary + the last few rounds) in front of their first question.
- RetainPDF + pi (backend #231): with `conversation_id` in the handshake it fetches the preceding context itself, but pi-acp's `initialize` does not report `_meta.retainpdf`, so the web port marks the ID `retainpdf-pi`
  with `conversation` (`withPiConversation`), and the window no longer assembles the previous rounds; it doesn't receive `_meta`, so the source passage is still written out. Its 「已记住」 ("Remembered") is not in the tool cards: after a round is answered the reader
  queries `GET /ai/memories?source_conversation_id=…&created_after=<2 seconds before this round started>` for what the agent newly remembered, draws it under that answer, and puts the IDs into the appended answer's `memory_ids`
  (local agents going through `retainpdf mcp` will also use this path later).
- 「已记住」 ("Remembered"): when the built-in agent's `remember` completes, `_meta.retainpdf.memory` in `tool_call_update`; drawn under the answer text (visible even with the tool card collapsed); undo calls `DELETE /ai/memories/{id}`;
  IDs newly remembered in this round go into `memory_ids` when appending. When the window is reopened only the answers are drawn, not 「已记住」 ("Remembered") (tool calls are not stored).
- 「深挖」 ("Dig deeper"): the fork icon under an answer opens a side conversation from it (title cut from the answer's first sentence); the side conversation's 「结束，带回结论」 ("Finish and bring back the conclusion") has the backend write a conclusion with the model from the settings (waits up to 180 seconds);
  back at the end of the main conversation there is a conclusion card, with 「看副对话」 ("See side conversation") under it. Asking further in a finished side conversation reopens it first.
- Editing an already sent question, regenerating (backend #232, user decided 「后面的作废，从这里重问」 ("everything after is void, re-ask from here")): the adapter layer recognizes that the question sits at an existing position (`initialIds` + the path already answered),
  and first hands it to the host's `onRewrite`: the reader replaces the window's IDs with the database ones (just-appended ones are recorded in `storedIds`), `POST …/messages/{id}/supersede` (already superseded is not an error),
  then opens a new session (with no superseded messages in the preceding context), and the question keeps its original source; when appending after the answer, the question carries `edited_from`. When read back, superseded messages are not drawn, the edited question shows 「改过」 ("Edited") above it,
  and clicking shows the original question and the start of its answer. A round that was never stored (one that errored) only forks within the window when edited.
- Selecting text in an answer to quote it in a reply (2026-11-27, requested by the user): select a passage in an answer in the window and 「引用回答 · N 字」 ("Quoting answer · N characters") appears above the input box (no menu pops up, × removes it, clicking shows the passage);
  when sending, the passage is written as a Markdown quote (each line `> `, then a blank line) in front of the question; the agent sees it, it is stored in the conversation, and editing the question and regenerating keep it; a quote at the start of a question bubble is drawn as a quote box.
  Formulas are taken back as the TeX inside KaTeX (`$…$`), truncated beyond 600 characters. Only selections with both ends inside an answer count (your own questions and text selected on the book page don't; the book page still goes through the source).
  The code is in `packages/ask/src/window/answer-quote.tsx`; the copied Thread gained `prepareSend` (changes the input box text before Enter or the send button sends it) and `UserText` for it.
- Archiving the main conversation: the archive icon in the title bar, after which a new main conversation is opened (only archive is exposed, not delete, decided by the user 11-26).
- Memory panel: the memory icon in the title bar opens a drawer on the right (`packages/reader/src/ask/ReaderMemoryPanel.tsx`, port `port.memories`). Two layers 「关于你 / 这本书」 ("About you / This book"), with search, add, edit and delete;
  at the top 「让 AI 使用记忆」 ("Let AI use memory") reads and writes `/ai/ask-settings` (stored in the backend database, not in the browser settings); when off it says 「AI 现在用不到这些记忆，也不会记新的」 ("AI can't use these memories now and won't remember new ones").
  For it the reader page imports the component library's `button.css`, `choice.css`, `sheet.css` (`packages/reader/styles/entry.css`).

- When the hover box hasn't recognized a block yet at the right-click (the mouse just moved there, or the click is between two paragraphs): the nearest block on the same page is found from the click position (not beyond 15% of the page height), and its original text and translation are included;
  otherwise the question contains not a single character and the model can only say "I can't see it" (hit during the 11-25 real-device integration testing).
- Q&A previously stored per book (backend `ask-threads.v1`) is read-only since 2026-11-26: book pages still draw the "?", clicking shows it read-only in the window (no input box), and it can be deleted; all new questions go into the main conversation.
- Local agent not installed: the backend no longer downloads on the spot with npx (a half-finished download leaves a broken cache, see the 11-25 integration testing); the list shows `available: false` with `install`; the plug icon in the title bar
  opens the install command, which can be copied (before 11-26 it was a separate line in the window 「还能接本机的……（要先装）」 ("You can also connect a local …… (install first)")).

## Real-device integration testing (2026-11-25)

Built-in agent (`claude-haiku-5-5`): the thinking summary (English, generated by Anthropic) arrives first, first token in 2.5–3.3 seconds; Chinese text and KaTeX correct; follow-up questions connect;
saving Q&A records, reading them back after refresh, reopening and following up, and deleting all passed. Problems hit: when the SDK is given no `protocols`, Chrome sends the subprotocol `"undefined"`, the bridge doesn't reply and the handshake breaks (the frontend passes `[]`);
when hover hadn't recognized a block, the question carried no text (nearest block added).

Local Claude Code (after `npm install -g @agentclientprotocol/claude-agent-acp`): uses local Claude Code's own settings (this time `claude-opus-5-5`, on the user's subscription).
Answers arrive in whole chunks, few of them (so fewer than 5 chunks does not count for speed); the token breakdown is in `usage` of the `session/prompt` result, the model name in `_meta["_claude/model"]`;
it calls `view_page` of `retainpdf mcp` by itself to look at this page; this time it asked for no permission (a shell command ran directly and failed).

## 2026-11-27 round of improvements

The user pasted in seven points (entry too hidden, window not remembered, common questions only when empty, no way back to the translation after asking, having to take screenshots yourself to show images, selecting text overriding the source, archiving by accident); each was done,
plan and trade-offs in [Seven improvements to the ask window](../../ops/planning/reader-ask/20261127-Improvements%20to%20the%20-Question%20Window-%20System%20(Version%207).md).md).md).

- **Entry**: the small ball in the bottom right gains 「提问」 ("Ask") (the ask extension's `toolbarItems`), which opens / closes this book's main conversation without a source; the user guide `frontend/web/guide/reader.md` gains 「问 AI」 ("Ask AI").
- **Window remembered**: layout, floating position and size, docked-right width and the last agent used are remembered locally; **when docked right the book page makes room**: the contribution table's `reserveRight` hook,
  the reader page root node carries `--reader-right-inset`, and the book page, bottom bar and ball move left (on narrow screens, if the book page would end up under 480px, it doesn't make room).
  The same day this was changed so the book page area (`.reader-stage`) gives up `--reader-stage-right`; only one thing docks on the right: when the ask window docks right the Markdown panel closes, and when Markdown opens afterwards
  the ask window goes back to floating (`dockTaken`), see [Book page area and one dock slot on the right](../../ops/planning/reader-redesign/20261127-Book%20page%20area%20and%20a%20docking%20station%20on%20the%20right.md).
- **Common questions follow the source**: with a source attached and the input box empty, a row 「讲讲这段 / 式子怎么来的 / 译文准不准」 ("Explain this passage / How was this formula derived / Is the translation accurate") appears under the source; clicking asks directly about that spot.
- **Edit this passage's translation**: when the question recognized a block, this book can be edited and this block can be edited, there is a button under the answer: it jumps to that block, opens the edit box and pre-fills the text selected in the answer
  (otherwise the last ```` ```译文 ```` (translation) code block); saving is still up to you. The reader page interface gains `editBlock(itemId, draft?)`.
  Fixed along the way: for a question just asked in this session, clicking the tag didn't jump (`contextSelection` now accepts both forms).
- **Adding terms to the glossary**: in the memory panel, term-type memories (or ones in this book written as 「X 译为 Y」 ("X is translated as Y")) get 「加进术语表」 ("Add to glossary"), with the source term and translation already split out; pick a glossary or create
  「阅读时定的术语」 ("Terms decided while reading"); for the same source term a new translation replaces the old one, and the whole glossary is saved with `expected_updated_at`. Port `glossaries`.
- **Screenshots**: right-click 「截一块问」 ("Crop a region to ask") to drag out a region (overlay `ReaderAskCrop.tsx`, which holds the pointer while cropping), and in the input box row 「带上这一页」 ("Attach this page"); with a pdf.js document it re-renders at 1600 pixels wide,
  otherwise it crops from the on-screen canvas (`pdf/region-image.ts`), going through the same attachment adapter as "+", sent as an ACP image block.
- **Selection doesn't override**: when a source is already attached, newly selected text on the book page no longer silently replaces it; above the input box it asks 「换成这段 / 再加一段 / ×」 ("Replace with this passage / Add another passage / ×"); at most three spots per question, the extra ones go into `AskContext.extra`.
- **Archiving**: first confirm in the title bar; 「以前的对话」 ("Earlier conversations") lists this book's archived main conversations, clicking shows one read-only. Port `conversations.archived`.
- **Formulas and tables that are too wide**: within 1.5× they are shrunk to fit; wider ones scroll horizontally, with 「放大看」 ("View enlarged") in the conversation area.

Handed to the backend (not done yet): when the built-in agent's prompt gives a suggested translation edit, it should write the whole suggested translated passage into a ```` ```译文 ```` (translation) code block, so that 「改这段译文」 ("Edit this passage's translation") can fill it in directly;
for now the user has to select that passage in the answer themselves.

## Not done yet

- Real-device trials of local Codex and Gemini (need their ACP adapters installed first).
- When a scanned page has no text, send the image of that block (when the agent `acceptsImages`).
- Continuing the previous session on the agent side (ACP `session/load`, to be wired up once the backend enables it).
- Follow-up suggestions (ACP `prompt_suggestions_update`), switching model / thinking effort (`config_option_update`, `session/set_model`), a list of questions for this book.
- Whiteboard: answers go into a whiteboard afterwards ([with the PDF at the center](../../ops/planning/learning-system/20261125-PDF-Centered-Questioning-Whiteboard-Notes.md)).

## 2026-11-27 title bar and 「谁来答」 ("Who answers")

Tidied up from the user's point of view ([plan](../../ops/planning/reader-redesign/20261127-Customizing%20the%20Question%20Window%20Title%20Bar%20and%20Footer%20Based%20on%20User%20Preferences.md)):

- The title bar keeps only 「主对话 ▾」 ("Main conversation ▾") (`ReaderAskConversationMenu`: 开个新对话、以前的对话、回主对话 (start a new conversation, earlier conversations, back to main conversation)), 「···」 (memory), dock, maximize, close.
  The former breadcrumb, the 「以前的对话」 ("Earlier conversations") icon, the 「归档」 ("Archive") icon, the agent picker and the plug were all folded away.
- 「谁来答」 ("Who answers") lives only in the button in the input box: the popover has a row of agents at the top (clicking one that isn't installed gives the install command), and model and thinking below. Thinking with only two levels is drawn as a switch.
- Entry: 「提问」 ("Ask") among the tools on the right of the bottom bar (first in line); the ball in the bottom right is gone.

Since 2026-11-28 the reader page is a three-row shell ([plan](../../ops/planning/reader-redesign/20261128-Three-Layer%20Shell.md)): 「提问」 ("Ask") is in the right section of the top bar, 「截图」 ("Screenshot") in the right section of the bottom bar;
when the ask window docks right it leaves the top bar and bottom bar free above and below (`AskWindow`'s `dockInsets`), and the middle workspace row reserves an empty column of the same width for it.

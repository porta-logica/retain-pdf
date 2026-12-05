> English translation of [docs/ops/planning/learning-system/20261125-以PDF为主体的提问白板笔记.md](../../../../../../docs/ops/planning/learning-system/20261125-以PDF为主体的提问白板笔记.md). The Chinese original is authoritative.

# PDF-Centric Approach: Asking Questions on the Text, Answering on a Whiteboard, and Taking Notes Continuously

2026-11-25, Design Draft, Not Started. **Replaces** the [Learning Tabs Integration into Reader](20261125-Integrate-Learning-Tab-into-Reader.md) and
[Learning Area Interface](20261125-Learning-Area-UI.md) (those two will remain unchanged according to the established process, this document will be the reference).

## User Feedback (2026-11-25)

The user reviewed the prototype for the "Learning" tab and stated, "This format doesn't work well; it's strange."  The design is being changed to:

1. **Eliminate the separate "Learning" tab.**  Questioning should be possible at any time, regardless of the mode (original, side-by-side, translation), with **questions attached to a specific location within the PDF**.
2. **A whiteboard (infinite canvas) and a notes section, both as floating windows:**  These can be dragged and resized. AI answers will be displayed on the whiteboard, and notes can be taken at any time. The **PDF remains the central element**.
3. The entry point for asking questions: **right-click on the text → "Ask about this"** (user approved this on 11-25).
4. The "Learning" tab and the second column ( `sidePane` ) of the reader will be **removed completely** (user confirmed this on 11-25).

How does this align with the previous rules for the reading page?  In October, "pop-up AI questions on selection" and floating windows were removed (see `docs/core/frontend/reader-hover-tools.md`).
This is a new request from the user; to prevent distractions, the **entry point will only be in the right-click menu**, and no pop-ups will appear when selecting text or hovering.

## Mockup

```
┌ Original Text | Side-by-Side | Translation ────────────────────────────────────────────────┐
│  Text (as usual, any mode)                                               │
│   3.1.2 The Fock Operator   ⓘ ← A small question mark next to the text where a question has been asked.              │
│   Right-click → "Ask about this"          ┌ Whiteboard ─────────────────── _ □ ✕ ┐   │
│                              │ Infinite canvas: draggable, zoom with scroll wheel             │   │
│                              │ ┌ Question: Why is it 2J − K?   p.129 ↗ ┐  │   │
│                              │ │ AI: Each orbital holds two electrons……       │  │   │
│                              │ │ (To be derived, write step-by-step in a card)    │  │   │
│                              │ │ [Ask more…]          [Add to Notes]      │  │   │
│                              │ └────────────────────────────────┘  │   │
│                              │   Your own text and formulas                   │   │
│  ┌ Notes ──────────── _ □ ✕ ┐  │                                   │   │
│  │ Chapter 3                    │  └───────────────────────────────────┘   │
│  │ · Fock Operator = h + Σ(2J−K)  │                                         │
│  │   Source p.129 ↗             │                                         │
│  └───────────────────────────┘                                         │
└──────────────────────────────────────────────────────────────────────┘
```

### Asking Questions

- **Right-click → "Ask about this"**, which is in the same menu as the drawing tools (Shift + right-click still opens the browser's default menu).
  - When text is selected, the question refers to that selected text (the menu will say "Ask about the selected text"). When no text is selected, it refers to the area clicked on.
  - After clicking, **no input field pops up on the text itself**: the whiteboard floating window opens (or creates it if it's closed), a new card is added, and the card displays the source and the original quote, with the cursor in the card's input field.
- A small question mark appears on the left margin of the page where a question has been asked (drawn in all three modes: anchored to the original text, with corresponding blocks in the translation column). Clicking the question mark opens the whiteboard, moves it to that card, and highlights it.
- It's also possible to ask a question directly at the bottom of the whiteboard (a question not attached to the text), and the card will still be placed on the whiteboard.

### Whiteboard (Infinite Canvas)

- One whiteboard per book (we'll consider breaking this down by chapter later). Drag to move, use the scroll wheel / trackpad to zoom, and a "View All" button to see the entire canvas.
- Contains three types of elements:
  1. **Question Cards:** Question, AI answer, source (clicking the source jumps to that section and highlights it), and a record of follow-up questions. Answers are in text and formulas; derivations are written step-by-step in a card using the current whiteboard functionality (`@retainpdf/whiteboard` script). Cards can be dragged and folded.
  2. **Your Own Content:** Text boxes and formula boxes (LaTeX). Second version of the handwriting tool (`perfect-freehand`, MIT).
  3. Later: Connections between cards.
- New cards are placed in the current viewport without covering other cards.

### Notes

- One notes section per book, written in paragraphs, and supports formulas (`$…$`).
- "Add to Notes" on a card: adds the key points of the question and the source to the end of the notes section (the source is a link that jumps to that section when clicked).
- It's also possible to add the source of "this page" to the notes (a button that retrieves the current page from the left column).

### Floating Windows

- One floating window for the whiteboard and one for the notes: drag the title bar to move, drag the edges and corners to resize, "_" to minimize into a small strip, "□" to maximize and cover the text (click again to revert), and "✕" to close.
- Position, size, and whether they are open or closed are **saved persistently**. Windows cannot go outside the screen (dragging calculates the boundary based on the actual window size - previous floating windows failed because of incorrect height estimation); the window that was last opened is on top.
- Shortcuts: **W** to toggle the whiteboard, **M** to toggle the notes (existing 1/2/3, J/K, D, P, N, E remain unchanged).
- On a narrow screen (phone): the floating windows become a full-width panel that slides up from the bottom, one at a time.

## Code Decoupling

The reader does not need to understand the whiteboard, notes, or AI.  Instead, it will provide a few **general-purpose capabilities** (replacing the `sidePane`):

| Reader Provides | Description |
|---|---|
| Right-click menu items | Host provides `{ id, label, onSelect(ctx) }`; `ctx` contains: page number, block number, original text of the block, selected text, which column. |
| Page annotations | Host provides a set of `{ key, anchor, kind, label }`; the reader draws these on the margins of the three columns (question marks, etc.); clicking triggers a callback. |
| Jump to anchor | Existing `navigateToAnchor` (block number → original text on the page → only flips pages). |
| Floating layers | Host's content (floating windows) is drawn on top of the reader's page; it receives the above capabilities and the "current page number." |

Packages:

| Package | Responsibility |
|---|---|
| `@retainpdf/ui` | Generic floating windows (`FloatingWindow`): drag, resize, minimize, maximize, remember position, stay within the screen. |
| `@retainpdf/whiteboard` | Infinite canvas (`Board`): panning, zooming, cards, text boxes, formula boxes; existing explanation script player remains; cards use this. |
| `@retainpdf/learning` | Question data (questions, cards, follow-up questions, question mark markers), notes, content for the two floating windows; does not understand the reader. |
| `frontend/web` | One file that connects the reader's capabilities to `@retainpdf/learning` (replaces `learning-side-pane.tsx`). |

## Data

- Everything is anchored to the **original text** (page number + block number + first few words), in line with the decision made on 2026-11-21 (ensuring that changes to the translation version do not affect the data).
- The first version will be stored locally (IndexedDB, per book) with a version number.  Later, it can be synchronized with a "record" in the book database (a Zotero-style record table defined when rebuilding the database: notes and annotations are part of the record).

```text
Question   { id, anchor, quote?, selectedText?, createdAt, thread: [{ role: "user" | "ai", text, scriptId? }], cardId }
BoardItem  { id, kind: "question" | "text" | "math", x, y, w, h, collapsed? , questionId? , text? }
Note       { bookKey, blocks: [{ id, text, sources: [anchor] }] }
```

## AI Answers

**This step does not involve any AI models:**  The demonstration data (Szabo Chapter 3) includes a few hardcoded answers (self-consistent iteration, integration by parts, total energy). All other responses will say "Not connected to the model yet."
To connect to a real AI model, a backend (or desktop AI channel) is needed to provide an interface for "asking a question with context": the context includes the original text, translation, and surrounding paragraphs of the anchor point, and will eventually include learning records.
This part will be defined in conjunction with the backend team and is not part of this document.

## What to do with components already merged into main

- "Learning" tab, the reader's `sidePane`, and `learning-side-pane.tsx`: **delete**.
- The interface for the learning area prototype (chapter map, knowledge points cards, quizzes, question screen) and the rules in `state/session.ts`: **delete** (can be recovered from `4b9a95bad` if needed).
- Keep: the whiteboard explanation player, the data for Szabo Chapter 3 (knowledge points, anchor points, explanation scripts, hardcoded answers), the method for drawing small circles on the margin of the page (to be converted into a general-purpose page annotation), and the parts of the right-hand sidebar style that are still useful.

## Implementation Order

1. Reader: Delete the `sidePane` and the "Learning" tab; add the right-click menu items, page annotations, and floating layer capabilities.
2. `FloatingWindow` (`@retainpdf/ui`).
3. Whiteboard floating window: infinite canvas + question cards + text/formula boxes.
4. Right-click to ask a question → card → question mark, test the basic functionality with the hardcoded answers.
5. Notes floating window: paragraphs + formulas + "Add to Notes" + source link.
6. Local storage (IndexedDB).

Later: handwriting tool for the whiteboard, card connections, AI integration, and synchronization.

## To Be Determined

- Should the whiteboard be one per book, or should it be broken down by chapter? (Start with one per book).
- Should the notes be plain Markdown text, or should they be in separate blocks (each block draggable and displaying its source)? (Start with separate blocks, for easier source linking).
- Can the floating windows be docked together and placed next to the text (like a split screen)? (Not implemented initially; only floating).

## Prioritize the Whiteboard (2026-11-25, user: "Prioritize the whiteboard, especially the input of mathematical formulas. It needs to be easy to use, ideally using Markdown directly.")

The first version of the whiteboard (`feat/board`) will be created separately and integrated into the reader (as a floating window and through the right-click menu) later.  The documentation is in `frontend/packages/whiteboard/README.md`:

- Use Markdown directly in the cards, with `$…$` and `$$…$$` for formulas; the formula will be displayed in real-time as you type, with the last correct version displayed if you make a mistake, and an error message will only appear after a brief pause.
- `\fr` will be automatically replaced with `\frac{|}{}` (with preview), `$` and `{` will automatically close, and pressing Tab will advance by one space.  This completion and parenthesis logic is borrowed from the user's notes-studio (`packages/editor-kit/math/latex-assist.ts`, a pure function); Milkdown (which is too heavy to use and would require a fork and custom build) will be replaced with a plain text box and the above rules.
- Infinite canvas: drag to move, zoom with the mouse wheel, "View All" to see the entire canvas, and undo.  Initially, this will only be stored locally.
- Handwriting tool, question cards, and floating windows are not yet implemented.
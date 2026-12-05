> English translation of [docs/ops/planning/learning-system/20261125-学习页签接进阅读器.md](../../../../../../docs/ops/planning/learning-system/20261125-学习页签接进阅读器.md). The Chinese original is authoritative.

# Learning Tab: Integrating a Learning System into a PDF Reader

2026-11-25, Design draft, not started.  Connects to [Whiteboard Explanation Panel](20261125-Whiteboard-Explainer.md).

## Decisions Made (User 2026-11-25)

1. **The "Learning" tab will be the fourth tab in the reading bar** (Original | Comparison | Translation | Learning), with the book on the left and the learning area on the right; it will not be a narrow panel on the right.
2. **The page-side dots will be implemented in the first version:** In the learning tab, indicators will mark the knowledge points associated with each page next to the book pages. Clicking on a dot will jump to the corresponding dot on the right.
3. **The demo will use Szabo & Ostlund's "Modern Quantum Chemistry"**, task `20261101161029-662f61` from the library (translated), Chapter 3, Hartree-Fock.

## Unchangeable Rules

Features that have been added and removed from the reader in the past: "Ask AI" on word selection, floating toolbar, annotations, and bookmarks (see git history and explanations in memory). Therefore:

- **The "Original / Comparison / Translation" tabs will remain unchanged:** No buttons, no markers, no pop-ups. Anything related to learning will only appear in the "Learning" tab.
- No pop-ups for word selection will be implemented in the learning tab; the space between the book and the learning area will be navigated using the "Return to the Book" button and the page-side dots.

## Layout

```
┌ Original │ Comparison │ Translation │【Learning】 ─────────────────────────────────────────┐
│ Left: Book (original/translation can be switched)            │ Right: Learning Area (provided by the host)              │
│                                      │ ┌ Chapter 3 · Knowledge Points ─────────────┐ │
│ ●  3.1.2 The Fock Operator           │ │ ● Variational Principle            Understood    │ │
│ ┃  ... (location of the current knowledge point, thin colored bar on the left)│ │ ● Slater Determinant       Stuck ◀ │ │
│ ○  ...                               │ │ ○ Fock Operator           Not Tested    │ │
│ ↑ Page-side dot: Indicates the knowledge point associated with this section       │ └───────────────────────────────┘ │
│                                      │ ┌ Quiz / Whiteboard Explanation / New Problem ─────────┐ │
│                                      │ │                  [Return to the Book ↖]  │ │
│                                      │ └───────────────────────────────┘ │
└──────────────────────────────────────┴───────────────────────────────────┘
```

- The layout will have equal space on the left and right, with a draggable separator (reusing the layout of the comparison mode, but the right column is not a PDF, so row alignment will not be enforced).
- A small toggle switch at the top of the left column will switch between the original and translated text, defaulting to the last used version.
- The right column will have two states: **Knowledge Point List** (all points in the chapter and their status: Understood / Stuck / Not Tested / Possibly Misunderstood) and **One Section of Learning** (Quiz → Whiteboard Explanation → New Problem → Result). When learning, the list will collapse into a single row to make space for the whiteboard.
- On small screens (mobile): the layout will switch to vertical, or the learning area will overlay the book with a "Return to the Book" button.

## How to Switch Between the Book and the Learning Area

- **Learning Area → Book:** The "Return to the Book" button will be available on the quiz, explanation, and result sections. Clicking it will scroll the left column to the relevant location and briefly highlight it (using the same thin colored bar effect as when switching the translated text).
- **Book → Learning Area:** The page-side dots. The color indicates the status (green for understood, red for stuck, gray hollow for not tested, orange for possibly misunderstood). Hovering over a dot will display the name of the knowledge point, and clicking it will jump to that point in the right column.
- **Follow Along** (optional): When a page is selected in the left column, the knowledge points for that page in the list on the right will be highlighted.

## Anchors: Where are Knowledge Points Located in the Book?

Each knowledge point will have one or more anchors:

```json
{ "page": 129, "item_id": "p129-b000", "quote": "3.1.2 The Fock Operator" }
```

- `page` is the PDF page number, `item_id` is the OCR block number, and `quote` is a short excerpt from the original text at the beginning of that block (only a few words are stored; the book is copyrighted, so large excerpts of text are not stored in the repository).
- The order of location is: first, find the block using `item_id`; if not found (due to re-OCR), search for `quote` on that page; if neither is found, just jump to that page.
- The anchor will be on the **original text**, not the translated text: Changing the translation version or modifying the translation will not affect the anchor. This is consistent with the decision made on 2026-11-21 to "anchor annotations to the original text," and future notes and annotations will use the same system.

## Code Structure

| Package | What it Manages | Does it Understand the Reader? |
|---|---|---|
| `@retainpdf/whiteboard` | Renders only the explanation script | No |
| `@retainpdf/learning` (New) | Orchestrator (pure function, determines the next step based on events), quiz events, quiz/learning area interface (uses the whiteboard internally) | No |
| `@retainpdf/reader` | Adds only generic interfaces (the three below) | Does not understand the learning system |
| `frontend/web` | Integrates the learning area into the reader | Understands both sides |

The three generic interfaces added by the reader will also be used by the plugin system for "adding panels to the reader" in the future:

1. **The content of the second column is provided by the host:** If the host provides it, the "Learning" tab will appear in the top bar; otherwise (e.g., for a pure local PDF or a book without a knowledge graph), it will not appear.
2. **Jump to the anchor and briefly highlight it:** `navigateToAnchor({ page, item_id?, quote? })`, returns whether it was found or not.
3. **Page-side markers:** The host provides a set of `{ anchor, tone, label, onClick }`, and the reader only draws these markers on the page in this tab.

In addition, the reader reports the "current page number" to be used by the "Follow Along" feature.

## Demo Data

- The knowledge graph, anchors, questions, misunderstanding table, and explanation scripts are stored in JSON format, organized by book (using the book's `document_id`; in the demo phase, use the task number).
- Quiz events are initially stored in the browser (IndexedDB) and do not interact with the backend; the learner's status is recalculated from the events by the code.
- A separate set of small dummy books and knowledge graphs are provided for the demo mode for screenshot testing and for users who do not have Szabo's book.

## Draft of Szabo's Chapter 3 Knowledge Points (Anchors have already been found in the book)

| Knowledge Point | Location |
|---|---|
| Eigenvalue Problem (Hermitian Matrix) | 1.1.6, p30 `p030-b000` |
| Variational Principle / Linear Variation | 1.3.1–1.3.2, p46 `p046-b018`, p48 `p048-b015` |
| Antisymmetry (Pauli Principle) | 2.1.3, p60 `p060-b007` |
| Hartree Product and Slater Determinant | 2.2.2–2.2.3, p62 `p062-b012`, p64 `p064-b002` |
| Energy of a Single Determinant (Matrix Element Rules) | 2.3.3, p83 `p083-b013` |
| Coulomb Integral and Exchange Integral | 2.3.6–2.3.7, p100 `p100-b008`, p102 `p102-b010` |
| Coulomb Operator and Exchange Operator | 3.1.1, p127 `p127-b007` |
| Fock Operator | 3.1.2, p129 `p129-b000` |
| Derivation: Minimization of the Energy of a Single Determinant → Regular HF Equation | 3.2.2–3.2.3, p132 `p132-b009`, p135 `p135-b000` |
| Orbital Energy and Koopmans' Theorem | 3.3.1, p138 `p138-b002` |
| Closed-Shell RHF | 3.4.1, p147 `p147-b001` |
| Roothaan Equation (Generalized Eigenvalue Problem) | 3.4.2, p151 `p151-b003` |
| Charge Density / Density Matrix | 3.4.3, p153 `p153-b009` |
| Expression for the Fock Matrix | 3.4.4, p155 `p155-b001` |
| Basis Set Orthogonalization (S⁻¹/²) | 3.4.5, p157 `p157-b009` |
| SCF Procedure | 3.4.6, p160 `p160-b014` |
| Goal: Run one SCF cycle for H₂ with STO-3G | 3.5.2, p174 `p174-b003` |

The first 6 points are prerequisites from Chapters 1–2, used only to probe potential problem areas; the demo primarily covers the 10 points in Chapter 3.

## Order of Implementation

1. Whiteboard Explanation Panel (`@retainpdf/whiteboard`, branch #204).
2. The three generic interfaces of the reader and the "Learning" tab; the right column will initially contain placeholder content; the page-side dots will be implemented in this step.
3. `@retainpdf/learning`: Orchestrator, quiz events, learning area interface.
4. Content for Szabo's Chapter 3: knowledge points, questions, misunderstanding table, explanation scripts. I will draft them, and the user will review them.
5. Integrate into the web frontend and test with Szabo's book.

## Actual Appearance of Step 2 (2026-11-25, `feat/reader-side-pane`)

The reader's interfaces are complete, which are located in [the second column of the reader](../../../core/frontend/reader-side-pane.md). Here are some differences from the design:

- **The open/close state reuses the "which panel is open" setting:** The second column is in the `side` state of this design, and is mutually exclusive with Markdown panels; it is toggled by clicking and holding, and a separate setting is not created.
- **There is no separate switch for switching between the original and translated text in the left column:** When the second column is open, the book follows the current mode (`translated` for translation, and original for everything else), and keys 1/2/3 still switch the text as before.
- **The tab icon is a generic "right column" icon, not a learning-specific icon:** The word "Learning" does not appear in the reader; the `label` is provided by the host.
- **The "Follow Along" feature (highlighting knowledge points on the right column based on the page selected in the left column) only receives the `currentPage` value:** The host is responsible for highlighting the knowledge points.
- Currently, the host only has a placeholder panel (three dots: by block number, by original text, and only by page number) in the demo mode, which will be replaced by the learning system's panel in step 3.
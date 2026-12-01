> English translation of [docs/ops/planning/learning-system/20261125-白板讲解板.md](../../../../../../docs/ops/planning/learning-system/20261125-白板讲解板.md). The Chinese original is authoritative.

# Whiteboard Explanation Board (Version 1)

2026-11-25: Version 1 has been written (in `frontend/packages/whiteboard`), with a demo page at `frontend/web/whiteboard.html`. See "What Version 1 Actually Looks Like" at the end of this document. The overall design of the system can be found in the user's document from 2026-11-23, "Agent System Design: A Learning System That Identifies Key Points, Explains Concepts, and Keeps Users Engaged" (v1).
This document focuses only on the "Code Explains Concepts" component.

## Decisions Made

- **Placed in the RetainPDF repository:** A new package, `frontend/packages/whiteboard` (`@retainpdf/whiteboard`), is independent, just like `@retainpdf/reader`.
  It does not depend on `frontend/web`, the reader, or backend interfaces. Any component that wants to use it can integrate it. In the future, pages and formulas from textbooks can be used as content. (Selected by the user on 2026-11-25).
- **Version 1 will only be an explanation board:** The Teaching Agent will provide a JSON explanation script, which the board will play step by step. Features for student handwriting/drafting will be added in Version 2. (Selected by the user on 2026-11-25).

## Why "Script + Player"

Overall design principle #8: Numbers, formulas, and steps are rendered by code, allowing frame-by-frame control. Therefore:

- **The model only writes scripts, it doesn't draw:** The LLM outputs JSON (specifying which formula to write, which arrow to draw, which item to circle, and what to say at each step), and the board renders based on the script.
  Formulas and numbers are taken directly from the script, without any modification, calculation, or supplementation by the frontend.
- **The same frame always looks the same:** `render(script, step number, milliseconds elapsed in this step)` is a pure function and does not depend on the clock or random numbers.
  This allows for snapshot tests. In the future, the "code rendering" section of the Drama Agent can export the same script frame by frame without creating a separate set of tools.
- **The script is data, not instructions:** All text is displayed as text, not HTML. TeX is rendered by MathJax. The script has an upper size limit.
  If an unrecognized instruction is encountered, it will be skipped and marked on the board to prevent the entire board from breaking.

## Script Format v1 (Draft)

```json
{
  "version": 1,
  "title": "Factoring to Solve Quadratic Equations",
  "steps": [
    {
      "id": "s1",
      "say": "First, write out the equation.",
      "ops": [
        { "op": "write", "id": "eq", "math": "x^2 - 5x + 6 = 0" }
      ]
    },
    {
      "id": "s2",
      "say": "Find two numbers: their product is 6, their sum is -5.",
      "ops": [
        { "op": "write", "id": "hint", "text": "? × ? = 6，? + ? = -5", "below": "eq" },
        { "op": "mark", "target": "eq", "tone": "focus" }
      ]
    },
    {
      "id": "s3",
      "say": "The numbers are -2 and -3, so we can factor the equation into two parentheses.",
      "ops": [
        { "op": "write", "id": "fact", "math": "(x - 2)(x - 3) = 0", "below": "hint" },
        { "op": "arrow", "from": "eq", "to": "fact", "label": "Factored" }
      ]
    }
  ]
}
```

In each step, `say` is the subtitle (which will be linked to voiceovers later), and `ops` represents the events that occur on the board in that step, animated in sequence. The instructions for Version 1 are:

| Instruction | Action |
|---|---|
| `write` | Write a line: either `text` (plain text) or `math` (TeX), displayed from left to right like handwriting. |
| `mark` | Circle, underline, or highlight an existing element: `style` can be `box`, `underline`, or `highlight`; `tone` can be `focus`, `correct`, or `wrong`. |
| `arrow` | Draw an arrow from one element to another, with an optional short label. |
| `note` | Add a comment (small text with a leading line) next to an element. |
| `erase` | Erase an element. |
| `focus` | Move the focus to a specific element (used when the board is large). |
| `levels` | Energy level diagram: provides names, energies, and the number of electrons (0-2) for each energy level. The energy is converted to height by code, and electrons are drawn as ↑↓ (will be added after switching to Hartree-Fock). |

**The model is not allowed to specify coordinates.** The pixel coordinates provided by the model often overlap or go out of bounds. Therefore, the default is automatic layout: `write` is placed in a column from top to bottom; `below` and `right_of` are used to reference existing `id` values; absolute coordinates `at` are only provided as a last resort. The board calculates its own size and scaling based on its content.

The structure of the script is defined in the contract `contracts/whiteboard-script.v1.schema.json`. The backend generates the script and first validates it before passing it to the frontend. The frontend uses the generated TS type and validates it again before playing (ensuring that `id` values are not duplicated, referenced `id` values exist, and the size limit is not exceeded).

## Player

- Controls: Previous step, next step, autoplay, replay this step; keyboard controls: ← → Spacebar. Subtitles are displayed at the bottom of the board.
- Animation: Text is displayed with an outline, and markings are drawn. The system's "reduce dynamic effects" feature is respected, so each step's final state is displayed directly.
- Theme: Uses existing theme variables (dark and terracotta); formulas are rendered as SVGs using MathJax (the reader already uses `mathjax-full`, so no new dependencies are added).
- Only exposes a single component and a few callbacks: `<Whiteboard script step onStepChange />`. This component is used by the learning system's pages and for exporting short videos.

## What Version 1 Will Achieve

1. A basic framework + renderer + the 6 instructions mentioned above + automatic layout + playback control.
2. A contract schema (defining the format, but not the interface yet).
3. Add a demo page in the web application that runs with a few hardcoded scripts (solving quadratic equations, a physics force diagram, and a counterexample). Add screenshots to `visual:check`.
4. Unit tests: validation, layout, and snapshot tests for the `render` pure function.

The following will not be included in Version 1: student handwriting features, integration with the Orchestrator/Teaching Agent, backend interfaces, and video export.

## To Be Determined

- Graphics (coordinate systems, function graphs, force diagrams): Should graphics be included in Version 1? If so, the `plot` and `shape` instructions will be added, which will increase the workload.
- Voiceover: For the `say` instruction, should TTS be added later, and should the playback rhythm follow the voiceover or the animation?

## What Version 1 Actually Looks Like (2026-11-25)

- **Instructions:** The 7 instructions mentioned above (6 instructions plus `levels`). The `mark` instruction is only displayed in the step where it is used (a quick highlight or circle). Arrows and notes remain visible. The `erase` instruction fades out the target element along with any arrows or notes pointing to it. Graphics such as coordinate systems and function graphs are not implemented yet.
- **Contract:** The script format is not placed in the `contracts/` directory (because each schema in that directory needs to be mirrored in the `backend/contracts/` image). The format and validation for Version 1 are included in the package (`src/script/types.ts` and `validate.ts`). When the backend starts generating scripts, they will be moved to `whiteboard-script.v1.schema.json`.
- **Layout:** By default, elements are placed in a column from top to bottom. `below` and `right_of` can be used to reference existing `id` values. Elements with arrows pointing to them are separated by 64 pixels. Elements connected vertically have overlapping margins when they are close to each other, and the arrow is drawn vertically. Text width is estimated based on characters (not touching the DOM), and the size of formulas is determined by MathJax.
- **Size:** The board scales based on its content, with a maximum zoom of 1.25x and a minimum zoom of 0.7x (if it's too narrow, it scrolls horizontally within the board, not the page).
- **Security:** Text is always treated as text. MathJax does not use the `html` extension, and any links, event attributes, and external references are removed from the rendered SVG.
- **Demo Page:** `whiteboard.html?script=energy|roothaan|koopmans&step=N&still=1`. This page demonstrates three draft scripts from Szabo Chapter 3 (total energy ≠ sum of orbital energies, S in the Roothaan equation, and energy levels of H₂ using STO-3G). The physics content will be reviewed by the user. Two states (`whiteboard` and `whiteboard-levels`) have been added to `visual:check`, but they are not included in the baseline commit yet.
- **Voiceover:** Not implemented. The `say` instruction only displays subtitles.
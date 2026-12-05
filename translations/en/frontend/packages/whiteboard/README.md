> English translation of [frontend/packages/whiteboard/README.md](../../../../../frontend/packages/whiteboard/README.md). The Chinese original is authoritative.

# @retainpdf/whiteboard

This package provides two components: a **freeform whiteboard** (`Board`, for users to write, add cards, and use Markdown for formulas: `$…$`) and a **scripted explanation player** (`Whiteboard`, where AI generates step-by-step explanations).

The whiteboard component for learning systems: The Teaching Agent generates a JSON explanation script, and the whiteboard renders it step-by-step. See the design documentation at
[Whiteboard Explanation Player](../../../docs/ops/planning/learning-system/20261125-Whiteboard-Explainer.md).

```tsx
import { Whiteboard } from "@retainpdf/whiteboard";
import "@retainpdf/whiteboard/styles.css";

<Whiteboard script={scriptFromModel} />
```

- `src/script/`: Script format (`types.ts`) and validation (`validate.ts`, incorrect commands are treated as "skipped" instead of causing errors).
- `src/layout/`: Automatic layout, with positions calculated once for the entire script; text width is estimated based on characters, and formula sizes are determined by MathJax.
- `src/render/frame.ts`: The `frameAt(script, layout, stepNumber, milliseconds)` function is a pure function that determines what to draw in a given frame.
- `src/math/engine.ts`: Converts TeX to SVG (using mathjax-full, loaded on demand; links and event attributes are removed).
- `src/react/`: `BoardSvg` renders a single frame, and `Whiteboard` manages playback (previous step, next step, auto-play, re-play; left/right arrows, spacebar, R).

Colors are defined using CSS variables (`--ink`, `--paper`, `--accent`, `--ok`, `--danger`, etc.), as defined in `styles/whiteboard.css`.

## Freeform Whiteboard (`src/board/`)

```tsx
import { Board, useBoardStorage } from "@retainpdf/whiteboard";

const [doc, setDoc] = useBoardStorage("retainpdf:board:<book>:v1");
<Board doc={doc} onChange={setDoc} />
```

- Drag to move. Use ⌘/Ctrl + scroll wheel (pinch-to-zoom on touchpads) to zoom, with the mouse as the center. Use the scroll wheel or two-finger swipe to pan. Double-click an empty area to add a card. Double-click a card to edit its content.
- Select items to delete (Delete key), edit (Enter key), or undo (⌘/Ctrl+Z).
- You can directly write **Markdown** in cards. Formulas are represented as `$…$` (inline), `$$…$$` (block-level), and also support `\(…\)` and `\[…\]` (handled by `src/markdown/math-markdown.ts`).
- When rendering, original HTML in Markdown is escaped to text. Only HTTP(S) and mailto links are recognized; external images are not loaded.
- Easy formula input (`MathMarkdownEditor`, `board/math-typing.ts`):
  - `$` automatically adds a closing `$` to an opening `$`. Type `|$` within an empty `$` to create a block-level formula. Type `$` while selecting text to wrap the selection in `$…$`.
  - When the cursor is inside a formula, the formula is rendered in real-time above the cursor. If there's a mistake, the last correctly rendered version is displayed, and an error message appears after a second.
  - Typing `\fr` brings up a completion menu (with a preview of the rendered result). Press Enter or Tab to fill in the `\frac{|}{}`. Typing `{` automatically adds `}`. Empty `{}` are deleted together when Backspace is pressed.
  - Tab moves to the next `{}`. If there are no more, it exits the current `{}` level, and pressing Tab again exits the entire formula.
  - Completion and bracket handling are borrowed from the user's notes-studio (`src/math/latex-assist.ts`).
- Formulas are rendered using MathJax (which is already loaded and synchronized, as in `math/engine.ts`'s `mathHtmlNow`). The state is saved in `board-state.ts` as a `BoardDoc` (version 1; corrupted data is treated as a blank whiteboard).
- The demo page is `frontend/web/whiteboard.html` (which defaults to the freeform whiteboard; `?mode=script` loads the explanation script).
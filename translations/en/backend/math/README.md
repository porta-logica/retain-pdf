> English translation of [backend/math/README.md](../../../../../backend/math/README.md). The Chinese original is authoritative.

# retainpdf-math

This package handles formulas within RetainPDF. The translation pipeline uses this module to identify formulas. There's only one set of rules (previously used by the AI service, but removed on 2026-11-03).

| Module | Function |
|---|---|
| `registry` | LaTeX command registry (`latex_commands.json`): Lists which commands are supported by the renderer, which notations are equivalent, which commands might be rewritten by the model, and suggestions for alternatives if rendering fails. |
| `spans` | Finds formulas within the text: `$...$` for inline formulas, `$$...$$` for display formulas. |
| `checks` | Checks that can be performed without the renderer: mismatched curly braces, loss of LaTeX commands during translation. |
| `direct_typst` | Formats the output from the `direct_typst` translation: spacing between formulas and Chinese text, handling adjacent formulas, double backslashes, ensuring paired dollar signs, and a lookup table for replacing unsupported commands with alternatives. |
| `render_check` | Uses the same MathJax rendering engine to test rendering. If it succeeds ("ok"), it means the formula can be included in the PDF. |
| `render_prep`, `source_repair` | Modifies formulas before they are passed to the renderer. `source_repair` only corrects errors introduced by OCR in the original text (e.g., incorrect rendering of `\\mu`, or consecutive subscripts/superscripts like `F_1_*` which are corrected to `F_1{}_*`). The same modification rules are used for formula rendering checks during the translation phase. |

## How `render_check` Finds the Engine

- Engine directory: `RETAIN_RPR_ENGINE_DIR`. If not set, it defaults to `backend/rendering-engine` within the repository (the same variable used by the pipeline's rendering engine).
- The check service is located at `engine/bin/rpr-math-check.js` and requires `node_modules/mathjax-full` (`npm ci --omit=dev`).
- Node: `RETAINPDF_NODE_BIN` (on the desktop, it points to the Electron core and automatically sets `ELECTRON_RUN_AS_NODE=1`) which resolves to the `node` executable in the PATH.
- If the engine cannot be found, the subprocess crashes, or a timeout occurs, a warning is logged, and this check is disabled. The calling component receives `None`, indicating that the check was not performed, to prevent the translation from failing.
- `RETAIN_MATH_RENDER_CHECK=0` disables this feature.

## Testing

```sh
cd backend && uv run --package retainpdf-math pytest math/tests -q
```
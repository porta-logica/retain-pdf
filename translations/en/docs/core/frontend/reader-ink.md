> English translation of [docs/core/frontend/reader-ink.md](../../../../../docs/core/frontend/reader-ink.md). The Chinese original is authoritative.

# Reading Page: Drawing Tools

2026-11-20 Added: Users can now circle, underline, and highlight text on the page. The backend functionality is not yet implemented; the markings are currently stored within the browser of the computer being used.

## How to Use

- There are three ways to enter drawing mode:
  - Right-click on the page. A small menu will appear (drawing tool, highlighter, eraser, four colors, undo, clear the page).
  - Press the "P" key.
  - Click the drawing tool icon in the floating ball in the lower right corner.
- Holding down the Shift key while right-clicking, or right-clicking within an input field, will bring up the browser's default menu. Right-clicking outside the page area will not trigger any action.
- In drawing mode:
  - Click and drag to draw. The mouse cursor will change to a crosshair. Hovering over a text box or dragging to select text will pause the drawing.
  - A toolbar is always visible in the lower left corner: change tool, change color, undo, exit.
  - Press the Esc key, the "P" key, or click the current drawing tool again to exit drawing mode. ⌘Z / Ctrl+Z will undo the last action, allowing you to undo drawing, erasing, or clearing the page, up to a maximum of 50 steps.
- The highlighter is a semi-transparent, thick line (it's placed on top of the text, allowing the text to be visible underneath). The eraser will erase the entire stroke.

## Where it's Stored

- In `localStorage` under the key `retainpdf.reader.ink.v1:<book>`, where `<book>` is the same key used for bookmarks and reading position (`viewStateKey`).
- If reading/writing fails (e.g., in an incognito window or after clearing site data), the markings will only be saved during the current session.
- The data includes: page, column, tool, color, line width, and position (coordinates). The line width and position are relative to the page width and height (0-1), ensuring that they remain consistent when zooming or switching modes.
- Markings are saved per column: markings made on the original text column will only be saved in that column, and markings made on the translated text column will only be saved in that column. During "comparison mode," the markings on the left column will apply to a different translated version (`compare`).
- If the same word appears in different columns, a circle drawn on one side will be mapped to a different word on the other side.
- In the future, this will be connected to the backend, requiring changes to the `load` and `save` functions within `use-reader-ink.ts`.

## Code

- `packages/reader/src/hooks/use-reader-ink.ts`: Handles tools, colors, markings, undo/redo functionality, and saving/loading. Also includes the logic for eraser hit detection.
- `packages/reader/src/pdf/InkLayer.tsx`: Renders an SVG layer for each page, drawing the markings for that specific page and column. Also handles drag events in drawing mode.
- `packages/reader/src/components/react-pdf/ReaderInkPalette.tsx`: Contains the right-click menu, the toolbar in the lower left corner, the "P" / Esc / ⌘Z keyboard shortcuts, and the logic for whether or not to handle right-click events.
- Styles: `packages/reader/styles/ink.css`.
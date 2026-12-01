> English translation of [docs/core/frontend/reader-zoom-dark.md](../../../../../docs/core/frontend/reader-zoom-dark.md). The Chinese original is authoritative.

# Reading Page: Ctrl + Scroll Zoom, Dark Mode

2026-11-24

## Ctrl + Scroll Zoom

Hold down Ctrl and scroll the wheel on the page area, or pinch to zoom on a Mac trackpad (the browser reports pinch gestures as Ctrl + scroll wheel events). This will zoom in and out, with the mouse cursor as the center point.

The zoom range is the same as the `+` and `-` buttons: 25%–100%. At 100%, the page width equals the entire reading area, so the canvas will not be larger than the current view. Scrolling with Ctrl + scroll wheel outside the reading area will trigger the browser's full-page zoom.

Code: `frontend/packages/reader/src/pdf/reader-wheel-zoom.ts` (calculation, anchor points), `src/hooks/use-reader-wheel-zoom.ts` (gestures).

### Performance with Large PDFs

Each scroll increment generates multiple events, and a single pinch gesture on a trackpad generates dozens. If each event triggers a zoom change, it requires recalculating the height of all pages and redrawing several pages.

Redrawing will also cancel any incomplete drawings from the previous iteration. Therefore:

1. **During gestures, only preview the zoom:** Add CSS `transform: scale(…)` to the entire page area, with the mouse cursor as the origin. This is handled by the GPU and does not trigger a reflow or redrawing.
2. **After 160ms, commit the change once:** At this point, the zoom is actually applied, a reflow is triggered, and several pages are redrawn.
3. When redrawing, each page is temporarily overlaid with the previous canvas at the new size (`keepLastPaint` in `PdfPageSlot`), preventing blank pages from appearing.
   Only pages near the viewport are rendered with a full canvas (`PdfDocumentPane` windowing); pages further away are placeholders.

Testing: With a 300-page document (two columns, 600 pages total), 30 consecutive scroll wheel events:

- The page width changed only once, with no long-running tasks.
- The number of active canvases ranged from 4 to 14.
- Zooming from 50% to 100% and then to 25% kept the mouse cursor at the same position on page 151.

### How to Ensure the Cursor Remains in the Same Position

- When a gesture starts, record the page and position under the mouse cursor, using the page's internal coordinates. This cannot be based on the scroll distance multiplied by a factor because the distance between pages does not change with zoom, and the offset increases as you scroll further.
- After the new zoom level takes effect, and before drawing, move the cursor back to its original position.
- In two-column view, the row height needs to be recalculated before it can change (`usePageRowSync` performs measurements at 100ms and 700ms). Therefore, after the gesture is committed, the page area dimensions are re-synchronized once per second.
- If the user scrolls, clicks, or presses a key, the synchronization process is stopped.

### Horizontal Scrolling in Two-Column View

In two-column view, each column is only half the screen width. When zoomed beyond 50%, the page exceeds the column width, and each column scrolls horizontally independently (`.reader-react-pdf-pane`).

The horizontal scrollbar for each column is located at the bottom of the column, which is below the last page of the entire book, and is hidden in the styling. Therefore, users with a mouse cannot move horizontally.

Trackpad swipes and Shift + scroll wheel can scroll horizontally, but there is no visual indication (2026-11-24 user feedback).

Now, a visible scrollbar is added at the bottom of the viewport for each column (`components/react-pdf/ReaderPaneScrollbars.tsx`), which is synchronized bidirectionally with the `scrollLeft` property of each column. You can drag the scrollbar or click on the empty space of the track to scroll half a column at a time. The scrollbar only appears when the content does not fit within the column.

The browser's native scrollbar is not used because it is often hidden on macOS and only appears during scrolling.

The color of the scrollbar can be customized using CSS variables: `--reader-pane-scrollbar-track` and `--reader-pane-scrollbar-thumb`; if these are not set, the default `--scrollbar-thumb` is used.

Horizontal scrolling is synchronized between the two columns (`hooks/use-pane-horizontal-sync.ts`): Scrolling either column will move the other column to the same position based on the "percentage of the scrollable distance." This avoids pixel-perfect synchronization because the page width may differ slightly between the original text and the translation. Setting a new value for the scroll position of one column triggers its `scroll` event, so the value is immediately read back to prevent continuous back-and-forth movement. When zooming with Ctrl + scroll wheel, only the column under the mouse cursor is moved, while the synchronization is handled for the other column.

Each column uses `align-items: safe center` to align pages: They are centered when they fit within the column, and aligned to the left edge when the page is wider than the column. Previously, `center` was used, which caused the page to overflow by half its width on either side. Because `scrollLeft` cannot be negative, the left half of the page could never be scrolled to, limiting the scrollable distance to only half the width (visible issue at 70% zoom, where 163px of the left edge of the page was hidden; users reported "scrolling to the end doesn't reach the PDF edge" on 2026-11-24).

## Dark Mode

The reading page has a black background and white text. There is a semi-transparent black button in the footer, with the shortcut `D`. This is a global preference that applies to all documents and is stored locally ( `retainpdf:reader:doc-theme:v1`).

When enabled, the `data-reader-doc="dark"` attribute is added to the `<html>` element, and the styles are applied in `frontend/packages/reader/styles/doc-theme.css`.

- Only a filter is applied to the PDF canvas: `invert(0.9) hue-rotate(180deg)`. This inverts the colors and then rotates the hue by 180 degrees, preserving the red and blue tones. The value 0.9 is used instead of 1 to avoid excessive brightness from the white text on a black background.
  No redrawing is required when switching, and it applies immediately to large documents.
- Overlaid elements that draw their own backgrounds (e.g., live translations, translations that have been modified but not yet integrated into the PDF) do not have the filter applied; instead, they use a dark paper color (`--reader-doc-dark-paper`) and a light text color (`--reader-doc-dark-ink`).
- The drawing, search highlights, hover boxes, and quote boxes retain their original colors.
- Limitations: Photos and illustrations within the document will also be inverted. The built-in "page colorization" feature in pdf.js applies a filter to the entire canvas after rendering, which also inverts images and requires redrawing. Therefore, it is not used.
  If preserving the original colors of images is desired in the future, it would require overlaying the original image on top of the image at its original position, which is a complex and costly operation and will not be implemented in the near future.
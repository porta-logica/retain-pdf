> English translation of [docs/core/frontend/reader-region-zoom.md](../../../../../docs/core/frontend/reader-region-zoom.md). The Chinese original is authoritative.

# Reading Page: Zoom in on a Section (Image, Table, Formula, Paragraph)

2026-11-25 Added. User: "The zoom function for images is also very important, as is the zoom function for text areas."

## How to Open

- An additional "Zoom" icon has been added to the toolbar (placed with "Edit" and "Copy"). This is available for paragraphs, inline formulas, tables, and images.
- Images can also be **double-clicked**. Double-clicking text blocks still uses the browser's selection functionality (double-clicking previously copied the entire block, which interfered with text selection, see `reader-hover-copy.test.mjs` – the guard ensures that only one double-click action is allowed on the page, and it only applies to images, not text, to prevent copying).
- Previously, images did not display a hover box (because there was no text to copy). Now, they do, and the box outlines the entire image (without including any annotations within the image). The toolbar only displays the "Zoom" option; the "Copy" option appears only if text is recognized within the image.

## Zoom Box

`components/react-pdf/ReaderZoomViewer.tsx`, placed on top of the book (using `--z-dialog`).

- This section is **re-rendered** at a high resolution (`pdf/RegionCanvas.tsx`): pdf.js only renders this specific section according to the requested zoom level, and the longest side of the canvas does not exceed 6000px. This means it's not simply enlarging the image on the screen, so the clarity remains high regardless of the zoom level. The PDF data used is the already loaded version (`PdfDocumentPane`'s `onDocument`), so no additional downloads are required.
- In comparison mode, the original text and the translation are displayed side-by-side. If only the original text or the translation is selected, only that column is displayed.
- 100%: The section initially fills the width of the column. For very tall images or full-page tables, the height is scaled down to fit within the box, so no scrolling is required initially. The height of the box adjusts to the content; a paragraph of text is displayed in a short box.
- Use "+ / -" or ⌘/Ctrl + scroll wheel to zoom (50%–400%). 0 resets to 100%. After zooming, you can drag the box to view different parts.
- Use the left and right arrows to navigate between similar blocks within the book: images and tables are considered one type, formulas are another, and paragraphs are a third. Press Esc or click outside the box to close it. Switching books or modes will also close the zoom box.
- In dark mode, the canvas displays the same colors as the book page (`doc-theme.css` variables).

## Hover Preview of References

See [References in the Reading Page](./reader-xrefs.md): When you hover over references like "Figure 2.1" or "Equation (3.21)", a preview box appears, which is a smaller version of the same component (`zoomUnionIn` + `RegionCanvas`).
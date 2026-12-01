> English translation of [docs/core/frontend/reader-xrefs.md](../../../../../docs/core/frontend/reader-xrefs.md). The Chinese original is authoritative.

# References within the reading page: "Figure 2.1", "Equation (3.21)"

2026-11-25 Added. User: First, process items 1, 2, and 4. Item 4 is a "Figure 3" and "Equation (3.21)" hover preview. After hovering, use Alt+← to return to the previous location.

## How references are identified ( `packages/reader/src/shared/content/reader-xrefs.ts` )

- **Figures and Tables:** This refers to the text associated with a figure or table (e.g., "Figure 2.1...", "Fig. 3", "Table 2", "图 2.1", "表 3"). The data is marked with `figure_caption` or `table_caption`, or it may not be marked but is relatively short.  The reference identifies the entire block of figure/table/equation associated with the caption on the same page. It stops when it encounters regular text or a title. It searches downwards for tables and upwards for figures, and if it doesn't find anything on one side, it searches the other. Tables are often recognized as a sequence of formulas by OCR (e.g., Table 2.2 on page 83 of Szabo's book), so formulas are also included. The preview displays the combined set of figures/tables and captions; clicking on it jumps to the first figure/table block within that set.
- **Equations:** Equations are identified by the LaTeX code containing `\tag{3.21}`.
- Only the first occurrence with a given number is recognized (subsequent references like "Figure 2.1 (continued)" are ignored). **References that cannot be identified are not marked, and no guesses are made.**

In practical testing (Szabo "Modern Quantum Chemistry", scanned version): 62 figure captions and 71 table captions were correctly identified. Out of 1953 equations, only 18 had a `\tag` (the numbers printed on the right side were often lost by OCR), so most of the "Eq. (x.y)" occurrences in the book were not marked. To mark them, the OCR needs to preserve the equation numbers, which is a backend issue.

## Where the references themselves are located

Within the text layer of the book page (react-pdf's `customTextRenderer`, `PdfPageSlot.tsx`): The following phrases are recognized within a block of text: "Figure 2.1", "Fig. 2.1", "Table 2.1", "Eq. (3.11)", "图 2.1", "表 2.1", "式 (3.11)", "方程（3.11）". Only those that exist in the index are wrapped in a `<mark class="reader-xref">` tag.
`<mark>` is used instead of `<span>`: spans in the text layer are absolutely positioned, so wrapping them in another layer would cause misalignment (search highlighting also uses `<mark>`, so they can be stacked).
When the original text is a scanned image, there is no text layer; only the translated text column (which we generate in the PDF) has a text layer. If a reference is split across two blocks of text (e.g., at a line break), it may not be recognized.

## Interactions ( `hooks/use-reader-xrefs.ts`, `components/react-pdf/ReaderXrefPreview.tsx` )

- A dotted line appears below each reference. Hovering for 250ms displays a preview: the figure or equation is redrawn at high resolution (from the same PDF page), displaying "Page N · Click to jump to it".
- The preview is visible on hover but disappears when the mouse is moved or the page is scrolled.
- Clicking on a reference: the current position (page number + position on the page) is recorded, and the user is jumped to that location, with a brief highlighting effect ( `jumpToAnchor` ). Clicking is not registered if the user releases the mouse button without completing the click.
- "← Return to Page N" appears in the lower-left corner. **Alt+←** returns to the previous position, and **Alt+→** jumps back to the position before that (up to a maximum of 50 steps). If there is no previous position to return to, the user is not prevented from doing so; the browser's default Alt+← functionality still works.
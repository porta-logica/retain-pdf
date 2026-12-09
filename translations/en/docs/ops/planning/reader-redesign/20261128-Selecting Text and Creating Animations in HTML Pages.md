> English translation of [docs/ops/planning/reader-redesign/20261128-HTML页选字和动效.md](../../../../../../docs/ops/planning/reader-redesign/20261128-HTML页选字和动效.md). The Chinese original is authoritative.

# HTML Page: Character Selection and Initial Animations

2026-11-28. Following the [prototype drawn based on the layout](20261128-HTML%20Page%20Layout%20Design%20-%20Prototype.md). User: "Continue working on the next two features, and let the backend team handle the backend tasks."

"The next two features": One is integrating character selection with the HTML page, and the other is testing real animations on the layout layer. The backend tasks (saving the layout, two endpoints, updating old job, base map, woff2 font, character subsetting) are being handled by the backend team. Items 1 and 2 are already in the draft PR #241.

## Integrating Character Selection with the HTML Page

- The three layers that allow character selection are unified in `pdf/page-selection.ts`: the text layer from pdf.js, the SVG drawn based on the layout (`.reader-layout-page`), and the layer that places characters based on OCR bounding boxes (`.reader-html-page`).
- The layer used for character selection (cleaning, highlighting, and floating toolbar) and the context menu all use the same text (`selectionCleanText`).
- **How to combine characters on the layout layer:** Each character cluster is represented by a `<text>` element. The browser's built-in text selection will often combine Latin words and not wrap lines correctly. Therefore, the layout is used to combine characters:
- In document order; line breaks are inserted when the baseline changes, and a blank line is inserted between blocks. (This is then passed to `cleanPdfSelectionText` to add spaces or connect directly).
- If two character clusters are separated by more than 0.2 font sizes, and are surrounded by Latin characters or numbers, a space is added.
- Only Latin characters are recognized: Chinese characters are also treated as `\p{L}`. If the character width cannot be determined (during testing), spaces are added between Chinese characters.
- Formulas are nested `<svg>` elements (without characters). If a selection includes a formula, the entire formula is included. This is represented as `$LaTeX$`.
- The highlighting also covers the entire formula.
- In the page drawn based on the layout, the underlying text layer from pdf.js is covered by the original text: selection is disabled, and mouse interaction is blocked. Otherwise, dragging in the line breaks could select invisible English text.
- The lock bar also affects these two layers when comparing.

Testing (c8bcf5, page 5): Dragging from the line "The lifetime of free radicals in the cage is 1.5 ± 0.3 ps" to the next line.

- Two highlights, a formula within the highlight, and the floating toolbar with "Copy · Save · Question".
- Copying results in: "The lifetime of free radicals in the cage is $1.5 \pm 0.3$ ps, corresponding to a cage free radical collapse rate of".
- When crossing paragraph boundaries, the formulas are included.

## Two Animations (Only available when using the layout-based rendering)

- **Word-by-word appearance:** Switches in the HTML page menu. As a block scrolls in, the words appear one by one (each word appears 14ms later, a block takes up to 1.6 seconds, moves up 3px, and fades in). Blocks that have already appeared will not reappear.
- Use `IntersectionObserver` to observe each `<g>` element. Mark the block with `data-risen` when it scrolls in.
- **Cannot use classes:** When the formula is drawn and the hover state changes, this page is redrawn. React rewrites the entire `className`, causing the blocks that have already appeared to disappear again. In testing, clicking on a formula would cause the entire block of text to disappear, which is why this is the case.
- Testing results: When a block scrolls in after 0.9 seconds, the 0th and 20th words have already appeared. The 60th word is partially visible (opacity 0.63), and the 120th word has not yet appeared. It takes 2.5 seconds for all words to appear.
- **Step-by-step expansion of formulas:**
- Each element in the SVG drawn by MathJax has the attribute `data-mml-node`. Starting from the `math` element, if there is only one child ( `mrow` ), continue down. When there are multiple elements (e.g., `1.5 ± 0.3`, which consists of `mn`, `mo`, and `mn`), continue down to that level.
- Each element appears from the top, fades in (each element appears up to 220ms later, moves up 0.6em), and the entire formula flashes a pale blue color.
- The flash color is hardcoded and does not use `--accent`: In a black and white paper-like theme, it would appear as ink, and the flash would be unnoticeable.
- When selecting text, do not release the click on the formula (to avoid conflicts with text selection). Even with the "reduce dynamic effects" setting enabled, the click should not be released.
- Taking screenshots in the browser takes several hundred milliseconds. To capture the intermediate frames of the animation, you need to pause the animation and move it to a specific point before taking the screenshot, otherwise, you will only see the final state.

## Next Steps

- After PR #241 is merged, replace the development-only `?render_layout=` with `/reader/layout` for the layout list and `/reader/layout/pages/:idx` for individual pages.
- The `generate` option in the list should be passed as is to perform re-layout. When `available: false`, display a "Generate HTML layout" button.
- The backend is asking users whether they want to store multiple copies of each book. Font rendering (woff2) and sub-setting by book are tasks to be completed in the backend engine update.
- The next steps for animations include: for image blocks, use a 3D scene; for table blocks, create a sortable table; and for quote blocks, display the original text on hover. These are all associated with the `data-html-block` attribute.

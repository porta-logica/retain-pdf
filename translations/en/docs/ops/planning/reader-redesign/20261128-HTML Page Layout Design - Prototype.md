> English translation of [docs/ops/planning/reader-redesign/20261128-HTML页照版面画-原型.md](../../../../../../docs/ops/planning/reader-redesign/20261128-HTML页照版面画-原型.md). The Chinese original is authoritative.

# HTML Page Layout Rendering: Prototype

2026-11-28. Following up on [backend requirements](20261128-HTML%20page%20layout%20rendering%20-%20backend%20requirements.md). User: "Start working on it." Before the backend endpoint is available, use the locally available book with the `layout.json` file (specifically, `20261119144813-c8bcf5`, the JACS article, 10-page layout) as the renderer, and compare it pixel-by-pixel with its translation PDF.

## What was done

- `shared/data/render-layout.ts`: Defines the type for `rpr_layout_v1`, normalizes the data (page numbers start from 1 for reading pages, unknown items are discarded), and handles colors (engine provides values from 0–1).
- Checklist for development: `?render_layout=<checklist address>`. The checklist has the format `{ layout, fonts: [{ family, weight, url }] }`.
- `hooks/use-render-layout.ts`: Reads the checklist and layout, and uses `FontFace` to load fonts.
- For the main font (the first font family in the checklist), all font weights are loaded before the layout is used; if a weight cannot be loaded, it retries once.
- It's okay if the fallback fonts cannot be loaded.
- `pdf/LayoutPageLayer.tsx`: Each page is rendered as a single SVG, with the `viewBox` representing the layout in points (pt), and scaling is handled by the browser.
- First, draw `covers` (using `<rect>` elements with an estimated background color).
- Clusters of characters are placed at their x-coordinates and baseline. SVG text is inherently aligned to the baseline, so the font's ascender height doesn't need to be calculated. The `<text>` element has `mode: "dflt"` and `lang="en"` for standard text, and `zh-Hans` for other text.
- Formulas: MathJax (3.2.2, engine 3.2.1) for reading pages is rendered as an SVG (using the new `renderTexToSvg` function), and the `viewBox` is extracted and placed within a box representing the layout: width `w`, height `h + d` (in em units), with the baseline `d` units below the bottom edge.
- Each block is wrapped in a `<g data-html-block>` element, which fades in when the page is loaded.
- `html-page` extension: When "render translation" is enabled, the layout is used to render the text; if a page doesn't have a layout, the original page is displayed; if there's no layout at all, text is inserted based on OCR bounding boxes.
- The font stack follows the engine's `FontChain`: Source Han Serif SC (Regular, Bold) → Libertinus Serif → NewCM10 → NewCMMath → DejaVu Sans Mono, and the browser attempts to find the appropriate font for each character.

## Metrics

In comparison mode, the left side shows the original text with the layout layers, and the right side shows the translation PDF, at a resolution of 1600x1000 and a pixel ratio of 2. Floating buttons are hidden. The positions are compared, allowing for a half-CSS pixel difference, finding the best match within ±3 device pixels.

| Page | Character Clusters | Formulas | Covers | Average Difference | Pixels with Difference > 64 | Pixels with Difference > 128 |
|---|---|---|---|---|---|---|
| 1 | 1084 | 13 | 7 | 4.27 | 2.47% | 0.68% |
| 3 | 2079 | 33 | 11 | 6.51 | 3.72% | 1.02% |
| 5 | 1868 | 15 | 10 | 5.91 | 3.45% | 0.82% |

- Graphics (journal logos, images, lines) are perfectly merged. The only difference is a one-pixel-wide antialiasing effect on the edges of characters (the browser's rendering of characters and pdf.js's rendering of PDF glyphs differ, and the baseline falls on a sub-pixel). It's not visible to the naked eye.
- Formulas (e.g., `1.5 ± 0.3 ps`, `10¹²s⁻¹`, superscripts `1,2`) are identical to the PDF.
- No errors are reported on the page.

## Issues found (requiring backend processing)

1. **The base layer is not the original page:**
- The base of the PDF translation is processed by a pipeline using `rendered/typst/background-book`, which removes some of the original characters, such as the English subheadings "INTRODUCTION" and "COMPUTATIONAL METHODS." These are not included in the `layout.json` covers.
- The prototype uses the original page as the base, and these English titles are still present, which represents a significant difference.
- The backend needs to provide this base PDF so that the HTML page can use it as its foundation.
2. **Font files:**
- `NewCM10-Regular.otf` consistently fails to load in Chrome (resulting in a `FontFace.load` NetworkError and font checking failure). A fallback font is being used. The backend needs to provide a WOFF2 version (repackaging often resolves this).
- A regular version of the Source Han Serif font is 24 MB in size, and it caused a reading error once locally. The browser then used a bold version, making the entire page appear in bold. This issue is being addressed with font subsetting to avoid such problems from the outset.

## Not yet implemented

- Selecting text needs to be integrated into the layout layer (`<text>` allows selection, but the cleaning, color bands, and formula selection implemented today are based on the pdf.js text layer).
- After the endpoint is available, replace `?render_layout=` with `/reader/layout`; pixel-by-pixel comparisons will be integrated into the frontend testing. Currently, the testing only checks the structure, and the pixel comparison script is located in a temporary directory on the local machine.

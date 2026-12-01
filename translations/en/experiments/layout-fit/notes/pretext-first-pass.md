> English translation of [experiments/layout-fit/notes/pretext-first-pass.md](../../../../../experiments/layout-fit/notes/pretext-first-pass.md). The Chinese original is authoritative.

# Pretext: Initial Evaluation

Evaluation Subject:

- <https://github.com/chenglou/pretext>
- <https://github.com/chenglou/pretext/blob/main/STATUS.md>

Evaluation Conclusion:

`pretext` is worth including in the list of candidate solutions for `layout-fit`, but in the first phase, it should not be directly designated as the sole measurement kernel. A more prudent approach is to run it in parallel with the native HTML/DOM measurement tools, serving as a small-scale benchmark for a more controllable, cacheable, and low-reflow block-level text layout measurement solution.

## Alignment with `layout-fit`

The most important challenge for `layout-fit` is block-level fitting: given text, font, target width and height, and candidate layout parameters, it needs to stably calculate the number of lines, height, and width overflow, and then select the set of parameters that best fit the target box.

`pretext`'s core focus aligns well with this problem:

- It breaks down text layout into programmable preparation and layout steps, rather than relying entirely on DOM reflow.
- It exposes basic entry points like `prepare()` and `layout()`, which are suitable for "repeatedly measuring the same text with different sets of parameters" scanning.
- It supports more granular interfaces like `layoutWithLines()`, `prepareWithSegments()`, and `measureLineStats()`, allowing access to line-by-line results and line statistics.
- It emphasizes low-allocation, low-latency text layout paths, making it suitable for subsequent batch sample scanning or real-time parameter tuning.

## Capabilities for Direct Use

The primary reusable capabilities are measurement and layout, not a complete PDF recovery:

- Calculate how text should wrap given a width constraint.
- Obtain layout metrics such as the number of lines, line width, and overall height.
- Support repeated layout runs with different parameters for font size, line height, and paragraph width scanning.
- Support more granular text fragment input, providing space for subsequent mixed Chinese and English typesetting, emphasis styling, and placeholder handling.

## Problems Not Directly Solvable

These capabilities still require upper-layer encapsulation within `layout-fit`:

- Extracting block-level samples from `document.v1.json` and `translated/page-XXX-deepseek.json`.
- Defining the sample format for `fixtures` and the experiment output format.
- Mapping measurement results to Typst's font size, line height, and paragraph parameters.
- Performing multi-block replay, collision detection, and image-text mixing recovery at the page level.
- Verifying actual errors in CJK, mixed Chinese and English typesetting, inline formulas, and OCR box coordinates.
- Comparing the number of lines and height differences between DOM, `pretext`, and Typst on the same set of samples.

## Current Risks

The main risk is not whether `pretext` is valuable, but whether it is sufficiently close to our ultimate typesetting goals:

- Its typesetting model is not the same as Typst's, so the output cannot be directly treated as a Typst ground truth.
- Font measurement consistency may still be affected by browser, Canvas font loading, and platform font variations.
- If we need strong control over `letter-spacing`, inter-paragraph spacing, Chinese punctuation compression, or formula placeholder width, additional adapters may be required.
- If the samples primarily come from OCR boxes, the goal is to match the original PDF block size, and ordinary text layout metrics may not be sufficient; a separate OCR/Typst scoring system may be needed.

## Recommended Approach

Instead of just creating a single-track HTML/DOM measurement tool, we should create a dual-track system:

- Track A: HTML/DOM baseline measurement tool.
- Track B: `pretext` candidate measurement tool.

Both tracks should use the same set of `fixtures` and output the same set of metrics:

- `lineCount`
- `height`
- `maxLineWidth`
- `overflowX`
- `overflowY`
- `score`

The first Proof of Concept (PoC) only needs to answer one question: On 5 to 10 real-world text block samples, is `pretext`'s line count, height, and overflow determination more stable and easier to use for parameter scanning than the DOM baseline?

If the PoC results are stable, consider packaging `pretext` as a formal measurement adapter in the `scripts/` or `html/` directory; if the results differ significantly from DOM/Typst, keep it only as a reference solution.

## Current Implementation Status

The browser-side PoC entry point has been added to `layout-fit`:

- `html/pretext.html`
- `package.json`

Dependencies can be installed normally using a domestic mirror:

- `npm install --registry=https://registry.npmmirror.com`

In addition, an important fact has been confirmed:

- `@chenglou/pretext` can be imported in the current Node environment.
- However, to actually execute `prepare()` / `prepareWithSegments()`, an `OffscreenCanvas` or DOM canvas context is required.
- Therefore, the most reasonable PoC location is currently the browser side, not a pure Node CLI script.
> English translation of [experiments/layout-fit/notes/pretext-poc-results.md](../../../../../experiments/layout-fit/notes/pretext-poc-results.md). The Chinese original is authoritative.

# Pretext PoC Results

Date:

- 2026-04-07

Environment:

- Local static server: `python3 -m http.server 4173`
- Browser: `chromium --headless --disable-gpu --no-sandbox`
- Dependencies installation: `npm install --registry=https://registry.npmmirror.com`

## Verified Pages

- `html/index.html`
- `html/pretext.html`

Both pages support automatic execution via URL parameters:

- `?autoload=1`
- `&sample=<sample_id>`
- `&autorun=1`

Examples:

- `http://127.0.0.1:4173/html/index.html?autoload=1&sample=20260407033349-ffe2e4:p002-b0002&autorun=1`
- `http://127.0.0.1:4173/html/pretext.html?autoload=1&sample=20260407033349-ffe2e4:p002-b0002&autorun=1`

## Initial Browser-Side Comparison Results

Sample:

- `20260407033349-ffe2e4:p002-b0002`

Input Parameters:

- Width: `447.45pt`
- Font Size: `11.06pt`
- Line Height: Approximately `6.64pt`
  This uses the approximate method of "multiplying the font size by Typst's `max_leading_em`" from the current page, and is only used as a baseline for the initial PoC comparison.

Results:

- DOM height: `53.16pt`
- Pretext height: `53.12pt`
- Height difference: `0.04pt`
- DOM line count: `8`
- Pretext line count: `8`
- DOM maximum line width: `597pt`
- Pretext maximum line width: `442.03pt`

## Current Conclusions

We can initially confirm three things:

1. `@chenglou/pretext` can be installed locally within this experimental directory and imported into the browser page.
2. For the same set of `fixtures`, the block-level height and number of lines for both DOM and `pretext` can be automatically compared.
3. At least for sample `p002-b0002`, the height and number of lines for `pretext` are very close to the DOM.

However, a significant issue has also been identified:

- The current DOM page reads `maxLineWidth` as `scrollWidth`, which reflects the scroll width of the entire block box and may not be the actual width of the "widest line of text."
- `pretext` calculates `maxLineWidth` based on the width of each line of text, so the two are currently not on the same scale.

This means that the next step should prioritize aligning the "widest line" metric before expanding to more samples.

## Next Steps

- Change the width metric for the DOM baseline page from `scrollWidth` to a line-by-line metric to align with `pretext`.
- Run a full comparison of DOM vs. `pretext` for the current 5 samples, recording the height difference, line count difference, and maximum line width difference.
- Then, introduce Typst comparison to determine whether the DOM or `pretext` is closer to the Typst result.
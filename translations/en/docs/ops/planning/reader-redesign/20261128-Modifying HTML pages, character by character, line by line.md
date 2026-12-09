> English translation of [docs/ops/planning/reader-redesign/20261128-HTML页逐字改逐行.md](../../../../../../docs/ops/planning/reader-redesign/20261128-HTML页逐字改逐行.md). The Chinese original is authoritative.

# HTML Page: Changed from Character-by-Character to Line-by-Line Display

2026-11-28. User: "The layout speed for HTML is very slow, what's going on?"

## Measured Results

Using rendering job `20261128081515-34869a` (drawing based on the layout) and VP ≠ VNP (drawing based on OCR boxes) in a headless Chromium environment, with a resolution of 1440x900. The main thread's long job are recorded using PerformanceObserver.

| Condition | Time to Scroll 15 Times | Total Long job | Longest Single Task |
|---|---|---|---|
| Drawing based on the layout, without animation | 6.0 seconds | 0.29 seconds | 0.06 seconds |
| Drawing based on the layout, with zoom | 6.1 seconds | 0.19 seconds | 0.07 seconds |
| **Drawing based on the layout, with character-by-character display** | **19.7 seconds** | **12.8 seconds** | **0.8 seconds** |
| Drawing based on OCR boxes | 5.7–6.1 seconds | 0.38–0.64 seconds | 0.09 seconds |

- Opening an HTML page: Both drawing methods take 0.65–0.73 seconds to display the first page, and stabilize at 2.7–2.8 seconds, with a total of 0.1–0.35 seconds for long job.
- When drawing based on the layout, 96 requests are made: a list, two font files, one per page, and one SVG per formula.
- The slow part is the **character-by-character display**:
- There are 1641 animations on the screen simultaneously (one character at a time). SVG characters cannot be merged into layers, so the entire page with two thousand characters is redrawn every frame.
- The animations that have been displayed are kept (using `fill: both`), and every time the style changes, they need to be recalculated.

## What was changed

- **Line-by-line display**: Each line is wrapped in a `<g class="reader-layout-line">` element, with one animation per line (each line is delayed by 70ms, with a maximum delay of 1.4 seconds before starting, and takes 520ms to display), with dozens of lines per page.
- **Animations are removed after display**: When a line is scrolled into view, the `data-risen` attribute is set to "run", and after the display time is calculated, it is changed to "done". "done" has no animation.
- The `--i` attribute is no longer used on characters (which also saves on inline styles). The switch in the menu is now labeled "Line-by-line display".

After the changes, scrolling 15 times still results in a total of 0.1 seconds for long job, with a maximum of 0.06 seconds, and only 2 animations remaining on the screen.

Results: When scrolling, the 0th line appears after 0.5 seconds (opacity 0.97), the 3rd line is half-displayed (0.66), and the 8th line has not yet appeared; they all appear at 0.9 seconds; and they are all marked as `done` at 3.2 seconds.

## Further Optimizations (Not Implemented This Time)

- The SVG for formulas can be fetched one by one (with 15 to 30 requests per page). The backend could provide a merged SVG per page, or the frontend could fetch them in batches per page.
- The background image is drawn again for each page, and redrawn when zoomed. This is not currently slow, but it should be tested on larger documents and slower machines.

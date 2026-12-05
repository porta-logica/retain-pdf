> English translation of [docs/ops/planning/frontend-migration/20261031-进度页HUD收紧.md](../../../../../../docs/ops/planning/frontend-migration/20261031-进度页HUD收紧.md). The Chinese original is authoritative.

# "Progress" Page HUD: Streamlined Design, Information Moved to the Workflow

2026-10-31. After viewing the [Progress Page HUD](20261031-Progress%20Page%20HUD.md), the user commented: "The cards are too large. Also, there's not enough information on the workflow, and it's all gone."

## Changes Made

- **Streamlined HUD:** The HUD is now a single horizontal bar. It includes: a small progress ring (status indicator) + page number / progress, a timer + total time, the service provider's logo + model name, and gold + total tokens, all arranged in a single row.
  The four large cards, the time breakdown bar, and the input/output ratio bar have been removed (details moved to individual stages of the workflow, with input/output information in the "Usage" section of the details).
- **Information at Each Workflow Stage (but not in full sentences):**
  - The logo for each stage displays its own icon (e.g., file, scan, translation, layout, flag), with the status indicated by color: completed (dark outline), in progress (solid fill with a rotating dashed line), and failed (solid red with a faint red glow). Inactive stages have a faded icon.
  - The top right corner of the logo displays a "↻" (rewind) icon when the stage can be redone.
  - Below the logo, a row of small labels displays: a clock + "1:28" (time spent per stage, with the total time displayed for completed stages), the percentage completed for stages in progress, the number of pages processed by the OCR stage, the service provider's logo for the translation stage + the number of tokens used for that stage (translation + pre-processing), and the number of tokens used for layout refinement. A reminder icon appears on the translation stage if not all pages have been translated.
  - Full sentences (e.g., "OCR Recognition · Completed · Time: 1 minute 28 seconds · Total 134 pages") are displayed on hover and for screen readers.
- A blank space is left above the screen on mobile devices to prevent the labels from overlapping the HUD bar.

## How Usage is Tied to Each Stage

The usage interface is grouped by stage: translation and pre-processing are associated with the translation stage; refinement and editing are included in the rendering stage and associated with the layout stage; the assistant feature ("Ask about this book") is not associated with any specific stage and is only included in the total.
The token count continues to increase while the process is running and is not displayed. The numbers represent the cumulative usage for the entire book, not just for the current task.
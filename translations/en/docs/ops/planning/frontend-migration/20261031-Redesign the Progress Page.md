> English translation of [docs/ops/planning/frontend-migration/20261031-进度页改版.md](../../../../../../docs/ops/planning/frontend-migration/20261031-进度页改版.md). The Chinese original is authoritative.

# Redesign of the "Progress" Section for Book Details Pages

2026-10-31. User: "Redesign the 'Progress' tab to integrate error messages, retry options, details, and task cancellation. Prioritize icons over text."
After reviewing the mockups, it was decided to retain the 2.5D visual style ("I suggest using our 2.5d") and to continue linking the "redo" actions to their respective stations.

## Before

From top to bottom: Summary, Pipeline, Recent Activity, a large "View Real-time Translation" card, a status card with "Cancel Task / Details," and a brief description. In case of failure, an additional card appears with four buttons: "Resume from breakpoint," "Copy diagnostic information," "View logs," and "Expand full error." For cancellation, a cancellation card is displayed. When the task hasn't started, a checkbox and a button appear at the bottom.
The text was written three times (summary, activity, status card), and the buttons were scattered in three places.

## Now: Single Card, Four Layers

1. **Status Bar:** Status icon, a title ("Translating," "Translation failed," "Paused," "Completed"), and a line of text with icons (translation time, batch number, station where it's paused, pages translated). On the right side are the actions available at that moment. Only "Next" has text; the rest are icons (with tooltips and screen reader descriptions):

| Status | Text | Icon |
|---|---|---|
| Translating | Real-time translation | Details, Cancel (red) |
| OCR running |  | Cancel OCR |
| Failed / Paused | Resume from breakpoint (according to the schedule) | Logs, Details |
| OCR failed | Retry OCR |  |
| Not started | Translate entire book | Only do OCR, Specify page |
| Completed |  | (Redo is available on the ↻ icon at each station) |

The progress bar is only displayed when the task is running. Tasks that are paused do not display a progress bar; the progress in the task history often shows the last stage (e.g., 100% rendering), which can be misleading.
A toggle switch allows users to specify a page range for translation or OCR (previously, this was two checkboxes and two input fields).
2. **Pipeline:** The 2.5D visual style remains unchanged. Station labels use icons to indicate status. Terms like "In progress" are reserved for screen readers. Failure and cancellation are indicated with small labels.
The entry points for "redo" actions at each station are changed from the "Retry OCR ▾" text capsule to the ↻ icon; on mobile widths, they are located to the right of the station name.
3. **Details Section:** Errors, Editing, Activity. Only the relevant pages with content are displayed, arranged in a row with icons for easy switching. When an error occurs, the section defaults to the "Errors" tab.
In the "Failed" section: A title line (with "Copy diagnostics" on the right), icon labels indicating the source of the problem and whether a retry is likely to be helpful, the root cause on the backend, the main button indicating whether it's free or paid, and "Full error" is only revealed when clicked. Only when a retry doesn't work is the next step (e.g., changing the API key or file) displayed.
4. **Action Bar (Download / Side-by-side reading):** Unchanged.

## What Remains the Same

- IDs and data attributes: `book-detail-translate-btn`, `book-detail-start-ocr-btn`, `book-detail-cancel-ocr-btn`,
`book-detail-retry-failed-btn`, `book-detail-resume-cancelled-btn`, `book-detail-status-section`,
`book-detail-job-status-card`, `book-detail-translate-progress`, `data-job-failure`, `data-processing-region`, etc.
- The component responsible is still `BookTranslateProgressPanel` (tasks in progress or failed are linked to the global status card store).
- The `StatusCard` only has the "Details" and "Cancel" icons. The stage navigation, text, and stage retry elements are still rendered in a hidden container (the store writes to these IDs, and the `StatusCard` component is tested based on them). Previously, they were hidden using CSS; now, it's explicitly stated.

## Things to Consider for the Future

- The nodes in the hidden container within the `StatusCard` and the inline variant of `TranslationStageActions` are currently unused. Once it's confirmed that they are no longer needed, they can be removed.
- In the completed state, the status bar does not have a "Details" option: The task details popup links to the tasks in the global status card store, so completed tasks are not displayed. A "Details" option should be added, but only after the popup can be opened by task ID. The details for each task are currently in the "History" tab.
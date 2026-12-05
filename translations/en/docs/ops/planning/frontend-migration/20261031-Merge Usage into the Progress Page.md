> English translation of [docs/ops/planning/frontend-migration/20261031-用量并进进度页.md](../../../../../../docs/ops/planning/frontend-migration/20261031-用量并进进度页.md). The Chinese original is authoritative.

# Reduce Text and Enhance "Progress" Page

2026-10-31. User: "I think the progress page could have less text and more icons. Also, the content from the "Usage" tab should be moved to the "Progress" section."
Following this, [Redesign the Progress Page](20261031-Redesign%20the%20Progress%20Page.md).

## Usage

- Remove the "Usage" tab in the right column.  Move the usage information to the "Progress" page:
  - Add one more item to the status bar: a coin icon + total ("87.5 million"). Hovering over it will display the exact value and the number of requests.  The running time will continue to increase while the task is running, so it will not be displayed.
  - Add a "Usage" section with more details: a row of icons + numbers (Input ↓, Output ↑, Cache Hit ⚡, Thinking, Total Σ). The names and exact values will be displayed when hovering.
  - Below the icons, display a bar graph for each stage.  A line of small text will provide a description (e.g., early tasks are calculated based on reports).  The "Thinking" section will not be displayed if it is 0. If there is no data, the entire section will not be displayed.
- The "Usage" data will only be loaded when the "Progress" page is visible (previously, the tabs were lazy-loaded). The data will be reloaded after the task is completed or when a new task is selected.  Loading the usage data requires an API call.  Components under `tabs/` should not directly make API calls, so `ProcessingTabWithUsage` will handle the data fetching and pass it to the tab.
- The "Total Usage" setting will remain unchanged (still using `UsageSummary`).

## Even Less Text

- Reduce the text in the status bar to just icons and numbers: "Running for 12 minutes" becomes a clock icon "12 minutes"; "Stuck in rendering" becomes a pause icon "Rendering"; "Translated 4 / 6 pages" becomes a document icon "4 / 6 pages"; "Last updated 10/31 11:52" becomes a clock icon "10/31 11:52". The full sentence will be displayed when hovering or using a screen reader.
- The time displayed at each stage in the pipeline will also be simplified: a clock icon + number.  The text "Time taken / Running time / Total" will be displayed when hovering.
- The list that opens when clicking the ↻ button at each stage: replace the descriptive sentence for each row with a small "cost" label (No cost / Cost incurred, with a light yellow background). The full sentence will be displayed when hovering.
- If a step cannot be performed, the reason for the failure will still be displayed.
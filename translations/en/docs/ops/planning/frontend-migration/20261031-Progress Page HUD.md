> English translation of [docs/ops/planning/frontend-migration/20261031-进度页HUD.md](../../../../../../docs/ops/planning/frontend-migration/20261031-进度页HUD.md). The Chinese original is authoritative.

# "Progress" Page HUD Panel: Keep Only Logos in the Pipeline

2026-10-31. User (via backend session): "For the card section, the multi-purpose icon can combine page number, time spent, model, and the number of tokens used into a single graphic, similar to the visuals in games.
Also, the text needs to be removed from the pipeline section, and graphics should be used as much as possible." Two mockups were presented (A: light-colored data bars, B: dark-colored game panel), and the user chose A.
Next, [integrate usage data into the progress page](20261031-Merge%20Usage%20into%20the%20Progress%20Page.md).

## HUD Below the Status Bar (Four white-background cards, arranged in a row, with line breaks if necessary)

| Card | On-Screen Representation | Hover/Screen Reader | Data Source |
|---|---|---|---|
| Progress Ring | Middle status icon (check mark / spinning circle / X / pause), ring, with a number below | "134 pages translated / 134 pages total", "120 batches / 900 batches progress", "Paused in rendering" | Running: Task progress; Completed: Number of pages processed by the interface; Paused: Current stage in the pipeline; Not started: Page number |
| Time Spent | Timer icon + "2:51", a segmented bar below, divided by stages (OCR / translation / layout, with varying shades), with a legend showing "1:28" for each stage | "Total time: 2 minutes 51 seconds", "OCR processing time: 1 minute 28 seconds" | Segmented timing from the task details (job timeline) |
| Model | Service provider logo + model name (the translation agent has a small agent icon) | "Model: claude-haiku-5-5" | The model used for this task (from the interface). If not specified, use the model used in the most recent completed task. |
| Tokens | Coin icon + "1.28 million", a bar showing input/output ratio below | Exact value, number of requests | Token usage for this book (including the assistant). Not displayed when the task is running. |

Cards that cannot be calculated will not be displayed, and no numbers will be shown. Previously, these were large icons next to the title, with a line of small text, and a separate progress bar. Now, the progress is only indicated once on the ring.

## Pipeline: Keep Only Logos

- A logo above each machine: A filled check mark for completed tasks, a spinning circle with a percentage for running tasks, a solid red circle with a light pink outline for failed tasks, and a dashed circle for tasks that haven't been started.
- A ↻ icon next to stations that can be retried. A reminder icon next to translation stations if not all pages have been translated.
- Station names, statuses, time spent, and real-time explanations are not displayed: They are available in the hover text (title) and screen reader text (sr-only) for each station. The time spent for each station is displayed on the "Time Spent" bar in the HUD.
- The same applies to mobile devices (previously, the stations were displayed as a list of text below the screen on mobile).

## Future Considerations

- The backend is working on "parallel OCR and translation": Two stations may be active simultaneously, and the translation stage may have an additional substage called `ocr_stream`. The "Time Spent" section in the HUD will calculate the time for each station individually, and the pipeline logos will be drawn for each station. These will be combined later based on the events.
- Currently, token usage is for the entire book. To display the usage for "this specific task," the backend needs to provide the usage data per task.
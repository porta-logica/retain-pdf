> English translation of [docs/ops/planning/frontend-migration/20261101-进度页并行OCR.md](../../../../../../docs/ops/planning/frontend-migration/20261101-进度页并行OCR.md). The Chinese original is authoritative.

# "Progress" Page: OCR and Translation Running in Parallel

2026-11-01. The backend commit 289e23748 implemented "parallel OCR and translation" (GLM-OCR releases results after processing each page, with translation following in rounds). The user requested: "Merge these features and then create a branch to handle the necessary adaptations."
Event format details are provided in the backend documentation (compiled from actual tasks 20261031153420-a032a5 and 20261031164419-deb524).

## Data Flow When Running in Parallel

- Translation Task `{id}`: `ocr_submitting` -> (OCR sub-task starts and immediately triggers) `translating` -> `rendering` -> `finished`. The translation phase does not include `ocr_processing`.
  During the `translating` phase, the substages rotate as follows: `continuation_review` -> `page_policies` -> `ocr_stream` -> `translation_batches`.
  The progress of `ocr_stream` is displayed as "OCR results submitted, translatable pages / total pages". `translation_batches` starts counting from 0 for each round, and does not reflect the overall progress of the entire book.
- OCR Sub-task `{id}-ocr`: `ocr_upload` -> `ocr_processing` (substage `glm_ocr`, progress is displayed as "pages recognized / total pages") -> `normalizing` -> `finished`.

## Frontend Implementation

- **OCR Station and OCR Task:** When the OCR task is running, the OCR station indicator (assemblyStations) is lit up, regardless of the progress of the translation task. Previously, only the translation task was displayed; now, the OCR station will show as completed.
  The percentage is based on the progress of the OCR task. The elapsed time is measured by the individual substages of the OCR sub-task (multiple calls to `GET /jobs/{id}-ocr` are required). The timers for the two stations can overlap.
- **Translation Station and `ocr_stream`:** The percentage is based on the number of pages in the most recent `ocr_stream` (`use-stream-progress.ts` remembers the previous stream; snapshots are updated when switching to different substages, preventing the count from resetting to the beginning of each round).
- Real-time descriptions for each station are displayed on hover.
- The title is "Recognizing and Translating." The progress ring in the HUD indicates how far the translation has progressed ("10 / 34 pages"), and initially displays the OCR progress if no `ocr_stream` has been received yet.
- There is no separate "Cancel OCR" button when running in parallel. Cancelling the translation task is sufficient (the original rule: when translation is running, the OCR process should not be cancelled separately).

Existing sequential service providers (Paddle, MinerU) are not affected. When the OCR sub-task is running, the translation task remains paused at the OCR stage, ensuring consistency between the two systems.
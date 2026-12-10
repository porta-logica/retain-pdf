> English translation of [docs/ops/planning/translation-agent/20261130-翻译过程直播.md](../../../../../../docs/ops/planning/translation-agent/20261130-翻译过程直播.md). The Chinese original is authoritative.

# Live Translation Process: What Happens to Each Segment and Page During Real-Time Translation (Proposed Solution, Not Yet Implemented)

2026-11-30. Users of open-source projects have seen AI processes visualized directly on the software. They want:

> To open a PDF and see a "live translation" feature that visualizes the operations performed on each segment or page.

The goal is to create a visually appealing and informative experience. Therefore, the design focuses on "visual appeal" and "demonstration capabilities":

- The main focus is on the book page itself: operations are visualized on the corresponding segment or page, without a separate log panel;
- The entire text of the original thought process is not streamed (which would cause screen clutter and might not be provided by the provider);
- The process can be replayed, allowing for demonstrations without requiring on-site assistance.

## Current Capabilities

- The "reader page" features "real-time translation" (feat/live-translation-ui): after a page is flipped, the backend sends `translation_units_committed`, and the frontend overlays the translation on that page. There's a progress indicator and a "jump to latest" button on the tab. This shows one page at a time, and the intermediate process is not visible.
- Each segment in the backend actually goes through several steps, which are currently not communicated to the frontend:
- Before being sent to the model, it's determined whether it needs to be translated (only footnotes, pure numerical formulas, or URLs are excluded);
- Which segments it's sent to the model with (either page-by-page or by section using an agent);
- If a segment is missed, it's resubmitted; if it's incorrect, it's returned to individual blocks; and finally, it's returned to the original text;
- The agent also handles: adding new terms to the glossary, flagging "uncertain" translations, and generating correction requests for review;
- If a segment is too long, it's sent back for abbreviation;
- Each page also goes through several steps: reading the layout (OCR) → translation → review → layout.

## Visualization (Frontend)

### Each Segment

During real-time translation, each segment in the original text column has a thin border, with the color and animation indicating its current status:

| Segment Status | Visualization |
|---|---|
| Queued | Light gray dashed border |
| Not to be translated (footnote, formula, number) | Gray border with a small tag "Formula · Not to be translated", which disappears after a brief flash |
| Sent to the model | A glowing line on the border; segments sent together light up simultaneously, showing that they are being translated together |
| Translating | The corresponding position in the translation column displays the translated text character by character |
| Resubmitted / Returned to individual blocks | The border flickers, with a tag "Missed, resubmitting" |
| New term learned | A small tag "AGVA → Agricultural Value Added" appears on the term and flies into the glossary counter on the side |
| Edited during review | Edited characters in the translation are struck out, and new characters appear with a tooltip explaining the reason |
| Uncertain | A small amber dot next to it; hovering reveals the reason |
| Returned to original | Red border with a tag explaining the reason |
| Completed | A brief flash of light green, the border disappears, and the formatted translation appears |

Clicking on any segment displays a small card "The process for this segment": a vertical timeline showing the steps, for example:

> Sent to the model together with segments 41-43 of page 6 (section 4) · Took 4.2 seconds → Learned 2 terms → Edited 1 place (originally → changed, reason) → Completed

### Each Page

- A small ring in the corner of the page rotates through the steps: reading the layout → translation → review → layout → completed; the step currently being performed glows;
- The same small ring appears on the tab and thumbnail, allowing you to see at a glance which pages of the entire book are being translated and which are completed;
- A thin progress bar at the top of the page shows the current process, for example: "Section 4 / 12 · Reviewing · 7 changes made".

### Other Features

- **Thinking Notes** (Optional): When the provider provides the thought process, a line of faint text slowly scrolls below the progress bar, showing only the latest sentence; if no thought process is provided, this section does not appear.
- **Replay:** In the "More" menu, there's a "Replay Translation Process" option with 1x / 4x / 16x speeds. You can pause, drag the progress bar, and the animations are played again. The demo mode includes a pre-recorded sample that can be played even without connecting to the backend.
- When the system is set to "reduce dynamic effects", characters appear in entire segments, and animations like flying in and shaking are replaced with fading in.
- The old engine (not the agent) does not have features like terminology, review, or section-based translation. It only visualizes the steps it does have: queued, not to be translated, sent to the model, translating, resubmitted, returned to original, and completed, as well as the ring on the page.

## What the Backend Needs to Do

**New Events:** These events are added to the existing job event stream (with a `seq` number, similar to `translation_units_committed`) and only add features to the frontend without making any changes to the backend. The names and fields are defined by the backend; the key is that **each event includes the page number and block number (`item_id`)**, which allows the frontend to display the correct content.

| Event | When it occurs | Fields required by the frontend | Stored in the database (for playback) |
| --- | --- | --- | --- |
| Page steps | Reading the layout, translation, proofreading, layout start / end | Page number, step, start or end | Yes |
| Segment rejected by the model | Rejected before being sent to the model | Page number, block number, reason (annotation / not part of the main text, etc.) | Yes |
| Batch sent to the model | When a batch of segments is sent | Block numbers, page number scope, section number, role (translator / proofreader / fallback) | Yes |
| Translation output | When the model outputs text in streaming mode, in segments (approximately 150ms) | Page number, block number, current translation (placeholders for formulas are replaced with the original text, or the location of the formula is indicated) | Not stored; the frontend retrieves the final translation and types it out during playback |
| Batch returned | After a request is completed | Block number, processing time, success/failure, missing segments | Yes |
| Re-submission / Rejection of individual segments / Rejection of original text / Return of abbreviation | When it occurs | Block number, type of action, reason | Yes |
| Term learned | After verification, added to the glossary, candidate for review | Original text, translation, type (term / name / abbreviation), page number, block number, candidate or reviewed | Yes |
| Proofreading changes | A segment is proofread and changed | Page number, block number, original text, changed text, reason, type | Yes |
| Uncertainty | "Unsure" or a program-defined flag for uncertainty | Page number, block number, reason | Yes |
| Thinking text (optional) | When the provider provides content for review, segmented and truncated | A short piece of text, which batch it belongs to | Not stored |

The backend team should also consider:

1. **Streaming output:** Does the agent and the old engine now use streaming for model output? Will switching to streaming affect the segment numbering for re-submission, re-rejection, and fallback? If not, segments should be sent individually (send one segment at a time when it's ready), and the frontend should still provide the word-by-word typing effect.
2. **Event volume:** A book contains tens of thousands of segments. Only real-time push is used for the output events; the rest are stored in the database. The entire book can be read from the beginning (for playback, "the experience of this segment" relies on it). For large volumes, a dedicated endpoint that retrieves data by page can be created for "the experience of this segment."
3. **Both engines should send events:** The old engine should only send the types of events it already supports.
4. **Create a demonstration sample:** Translate a short text of a few pages using the agent engine and export the events as a file to be included in the frontend demonstration data. If it involves costs, ask the user before running the process; the model should be used according to the established rules (Haiku).
5. Once the fields are defined, they should be included in the contract, and the frontend should generate the types accordingly.

## Steps

1. **Frontend creates the visual effect:** Use mock events to create the appearance of each segment and each page in demonstration mode and show it to the user first. Don't wait for the backend.
2. **Backend sends events:** Add events according to the table above and create a sample.
3. **Connect to real data:** The frontend switches to the real event stream; test with a small portion of text translated in real time on a real device, and then play it back.

## User requirements

- Which text should be used for the demonstration sample (suggest a few pages of humanities or social science text, with sections, terminology, and proofreading)?
- The playback entry should be placed only in the completed books, or should there also be a "see how it was translated" option on the library card?

## Backend feasibility (2026-11-30)

The backend team has only read the code and not made any changes. Conclusion: It is feasible, and can be done in two phases.

- **Phase 1:** Each segment is sent once (the regular engine sends results within the loop, while the agent sends data after parsing each section and page). Existing `translation_units_committed` includes `changed_item_ids`.
- **Phase 2:** True streaming output. Currently, neither engine uses streaming; this will be implemented as a preview feature. The final translation will still be parsed from the entire response, and the section numbering will not be affected by re-submissions, retries, or fallback mechanisms.
The preview may be retracted (retries start from the beginning, duplicate submissions with the same ID are discarded, and validation failures result in retries). The frontend will use "a batch has been received" and page submissions as the primary indicators; cached data will not be streamed, but entire segments will be sent.
- **Storage and Playback:**
- Segment-level events: Approximately 5k-10k entries per 300 pages can be stored. Incremental output cannot be stored; a new, database-independent real-time channel needs to be created (the worker writes draft files, and SSE periodically checks them).
- Events are automatically cleared after 30 days. Playback requires saving a separate trace file in the job directory.
- "The experience of this section" can be retrieved by page using `GET /jobs/:job_id/progress/trace?page=&after_seq=&limit=`.
- New events will use the same sequence as `translation_units_committed`, and `progress/stream` will include an additional `event: translation_trace`.
- **What can be sent:**
- Both engines can send: page steps (the "start translating" step in the regular engine is similar to the first batch output), no translation, batch submission/return, re-submissions, partial returns, and full original returns.
- Only the agent can send: learned terminology, review changes, and uncertainty (uncertainty is only available in section mode).
- "Submission summary" is not available in either engine, so this feature will be removed.
- **Field Draft:** `translation_trace.v1`: Common fields: `seq`, `ts`, `engine`, `attempt`, `page_idx`, `item_ids`; types: `page_step`, `items_skipped`, `batch_sent`, `batch_done`, `item_route`, `term_learned`, `review_change`, `item_doubt`, `batch_reset`, `item_draft`, `thinking`.

## Frontend Implementation (2026-11-30, branch feat/translation-trace-view)

The frontend implementation is based on the field draft and demonstrates the functionality. To view the demo, open `reader.html?job_id=mock-job-20260415&mock=translate`, which will complete a cycle in approximately 30 seconds.

- Port `ReaderTranslationTracePort` (located in `packages/reader/src/contracts/translation-trace.ts`), which is linked to `ReaderSessionDataPort.translationTrace`. Differences from the draft:
- For batches spanning multiple pages, **one message is sent for each page** (using the same `batch_id`, with `item_ids` containing only the items from that page), and `batch_size` indicates the total number of segments in the batch.
- The `item_route` field is called `route`. Event types are differentiated by the `type` field in the payload (SSE uses `event: translation_trace`). These two points have been agreed upon by the backend team (11-30).
- The state is a pure function in `trace/trace-state.ts`, with data stored separately for each page; a single event only affects that specific page. The book page layer subscribes on a per-page basis, with a maximum of one notification per frame.
- Extension `trace/TranslationTraceExtension.tsx`:
- For each page, a `TracePageLayer` is stacked on top of the `original` text area, displaying: state boxes for each segment, character display (using `typewriter.ts`, displaying characters one by one for the entire segment), editing and correction, term highlighting, uncertain annotations, "experiences" related to that segment, and small rings in the corners of the page.
- The `TraceHud` process bar at the top of the book page area displays: current activity, progress, counters, and small notes. After completion, it can be replayed (1x / 4x, only replaying the data received during the current session).
- The "Process" section at the bottom can be collapsed or expanded.
- Only when the book is actively being translated (with real-time translation) will data be pushed; otherwise, nothing is displayed.
- The colors for the two processes are defined separately: blue `--trace-live` (for sending data to the model and displaying characters), and purple `--trace-review` (for editing). The classic skin uses `--accent` in dark gray, which doesn't clearly indicate that something is "in progress."
- Demonstration script `web/src/platform/mock/translation-trace.ts`: The agent translates 4 pages of a sample book, including terms, uncertain annotations, resubmitting a missing segment, and correcting two instances. The demonstration script includes the layout and timing for each page of the real-time translation. The sample book is located in `live-sample.ts` and is shared between both sides.
- On real devices: The backend has not yet been released, and the port provided in the web interface is null in non-demonstration mode. Once the first phase of the backend is complete, it will connect to the `translation_trace` stream under `progress/stream`.

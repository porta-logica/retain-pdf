> English translation of [docs/ops/planning/translation-agent/20261130-翻译过程直播.md](../../../../../../docs/ops/planning/translation-agent/20261130-翻译过程直播.md). The Chinese original is authoritative.

# Live Translation Process: What Each Segment and Page Goes Through in Real-Time Translation (Proposed Solution, Not Yet Implemented)

2026-11-30. Users want to see how AI translation processes are visualized in real-time within software:

> They want to open a PDF and see a "live translation" feature that visualizes the operations performed on each segment or page.

The goal is to create a visually appealing and informative experience. Therefore, the design focuses on being "visually appealing" and "demonstrable":

- The main focus is the page itself: operations are displayed directly on that segment or page, rather than in a separate log panel;
- The entire original text (which could be overwhelming) is not displayed; only the translated portions are shown.
- Users can replay the translation process after completion, eliminating the need for on-site demonstrations.

## Current Functionality

- The reading page has "side-by-side translation" (feat/live-translation-ui): after turning a page, the backend sends `translation_units_committed`, and the frontend overlays the translation on that page. There's a progress indicator and a "jump to latest" button. This only shows the translation after the entire page is processed; the intermediate steps are not visible.
- Each segment actually goes through several steps on the backend, but the frontend is not currently aware of these steps:
- The system determines whether a segment needs to be translated before sending it to the model (only footnotes, pure numerical formulas, and website URLs are excluded).
- The system determines which segments are sent to the model together (either page by page or in sections based on the agent).
- If a segment is missed, it's resent. If it's still incorrect, it's returned to the previous stage, and finally, it's returned to the original text.
- The agent also handles: adding new terms to the glossary, marking translators as "unsure," and creating edit requests for proofreading.
- Segments that are too long are sent back to be shortened.
- Each page also goes through several steps: reading the layout (OCR) → translation → proofreading → layout.

## Visual Representation (Frontend)

### Each Segment

During real-time translation, each segment in the original text area has a thin border, with the color and animation indicating its current stage:

| Segment Status | Visual Representation |
| --- | --- |
| Queued | Light gray dashed border |
| Not Translated (footnote, formula, URL) | Gray border with a small tag in the corner: "Formula · Not Translated," which disappears after a brief flash |
| Sent to Model | A line of light sweeps across the border; segments sent together light up simultaneously, showing that they are being translated together |
| Translating | The corresponding position in the translation area displays characters one by one |
| Resent / Returned to Previous Stage | The border shakes, and a tag appears: "Missed, Resending" |
| New Term Learned | A small tag appears on the term: "AGVA → Agricultural Value Added," which flies into the glossary counter on the side |
| Proofread and Edited | Characters edited in the translation area are crossed out, and new characters appear with a tooltip explaining the reason for the change |
| Translator Unsure | A small amber dot appears next to the segment; hovering over it reveals the reason |
| Returned to Original | Red border with a tag explaining the reason |
| Completed | A brief flash of light green, the border disappears, and the formatted translation appears |

Clicking on any segment displays a small card titled "Segment History": a vertical timeline showing the sequence of events, for example:

> Sent to the model together with segments 41-43 of page 6 (section 4) · Took 4.2 seconds → Learned 2 terms → Proofread and edited 1 place (originally → changed, reason) → Completed

### Each Page

- A small ring in the corner of the page indicates the progress through the steps: reading the layout → translation → proofreading → layout → completed; the step currently being performed is highlighted.
- The thumbnail and page tabs also have the same small ring, providing a quick overview of which pages in the book are being translated and which are completed.
- A thin progress bar at the top of the page displays the current stage, such as "Section 4 / 12 · Proofreading · 7 changes made."

### Other Features

- **Thinking Notes** (Optional): When the provider provides text for thought, a line of faint text slowly scrolls beneath the progress bar, showing only the latest sentence; this is hidden if no text is provided.
- **Replay:** After translation, the "More" menu includes a "Replay Translation Process" option, with speeds of 1x / 4x / 16x. This allows users to pause, rewind, and fast-forward the process, and the animations are replayed. A demo mode includes a pre-recorded sample that can be played without a backend connection.
- When the system is set to "reduce animation effects," the translated text appears as a whole segment, and animations like fly-ins and shakes are replaced with fades.
- The older engine (not the agent) does not have features like the glossary, proofreading, or section-based translation. It only displays the steps it supports: queued, not translated, sent to model, translating, resent, returned to original, and completed, as well as the ring for each page.

## What the Backend Needs to Do

**New Events:** These events are appended to the existing job event stream (with a `seq` number, similar to `translation_units_committed`) and only add functionality on the frontend, without making any changes to the backend. The names and fields are defined by the backend; the key is that **each event includes a page number and block number** (`item_id`), which the frontend uses to render the corresponding text.

| Event | When Triggered | Fields Required by Frontend | Stored in Database (for replay) |
| --- | --- | --- | --- |
| Page Step | When a page's layout, translation, proofreading, or layout begins/ends | Page number, step, start or end | Yes |
| Segment Rejected | When a segment is rejected before being sent to the model | Page number, block number, reason (e.g., annotation, not part of the main text) | Yes |
| Batch Sent to Model | When a batch of segments is sent to the model | Block numbers, page number scope, section number, role (translator/proofreader/backup) | Yes |
| Translation Output | When the model generates text in streaming mode, outputting by paragraph (approximately 150ms) | Page number, block number, the translation so far (formula placeholders are replaced with the original text, or the location of the formula is indicated) | Not stored; the frontend retrieves the final translation and types it during replay |
| Batch Received | When a request is completed | Block number, processing time, success/failure, missing segments | Yes |
| Re-submission / Segment Rejection / original text rejection / Submission of Abbreviation | When these actions occur | Block number, type of action, reason | Yes |
| Term Learned | After verification, added to the glossary database for potential review and approval | Original text, translation, type (term/name/abbreviation), page number, block number, candidate or approved | Yes |
| Proofreading Change | When a proofreader modifies a segment | Page number, block number, original text, modified text, reason, type | Yes |
| Uncertainty | When the translator is unsure ("@@ Not Sure"), or when there's a suspicious marker in the code | Page number, block number, reason | Yes |
| Thinking Text (Optional) | When the provider provides content for review, throttled and truncated | A short excerpt, belonging to which batch | Not stored |

The backend team should also consider the following:

1. **Streaming Output:** Is the agent and the old engine currently using streaming for model interaction? Changing to streaming might affect the segment numbering for re-submission, rejection, and backup processes. If a change to streaming isn't possible, segments should be sent in chunks (one request per segment) so that the frontend can still simulate the character-by-character typing experience.
2. **Event Volume:** A book can contain tens of thousands of segments. The translation output event only uses real-time push for the active translation; the rest is stored in the database, allowing the user to replay the translation from the beginning. For large books, a separate endpoint for retrieving "the experience of this segment" by page could be created.
3. **Two Engines:** The old engine should only send the types of events it currently supports.
4. **Demo Sample:** Create a demo sample by translating a short article of a few pages using the agent engine, export the events as a file, and include them in the frontend demo data. If this requires payment, ask the user before proceeding. Use the Haiku model as usual.
5. **Contract:** Once the fields are defined, they should be included in the contract, and the frontend should generate them accordingly.

## Implementation Steps

1. **Frontend First: Create the Visual Effect:** Use mock events in the demo mode to create the visual representation of each segment and page. Show this to the user first, before the backend is ready.
2. **Backend: Send Events and Record Samples:** Add the events according to the table above, and record sample data.
3. **Connect to Real Data:** The frontend should switch to using the real event stream. Test with a small, real-world translation and replay it.

## User Requirements

- **Demo Sample:** Determine which article to use for the demo (suggest a few-page humanities or social sciences article, with sections, terminology, and proofreading).
- **Replay Access:** Provide a replay link either within the translated book or on the library card for each book, allowing users to see "how it was translated."

## Backend Feasibility (2026-11-30)

The backend team has reviewed the code and can confirm that this is feasible, but it should be implemented in two phases.

- **Phase 1:** Each segment is sent once (the standard engine sends in the result loop, while the agent sends after parsing each section and page). Existing `translation_units_committed` already includes `changed_item_ids`.
- **Phase 2:** True streaming output. Currently, both engines use a non-streaming model. Changing to streaming will only be for preview purposes. The final translation will still be parsed from the entire response, and segment numbering, rejections, and fallback mechanisms will not be affected.
The preview may be retracted (retries start from the beginning, duplicate submissions with the same ID are discarded, and validation failures result in rejections). The frontend should base its operations on "a job has been received" and page submissions. If the cache hit doesn't result in streaming, the entire segment will be sent.
- **Storage and Replay:**
- Segment-level events: approximately 5k-10k entries per 300 pages, which can be stored. Incremental output cannot be stored; a new, non-database-dependent real-time channel needs to be created (a worker writes draft files, and SSE periodically checks them).
- Events are automatically purged after 30 days. Replays require a separate copy of the trace files in a job directory.
- To retrieve "the experience of this job," use `GET /jobs/:job_id/progress/trace?page=&after_seq=&limit=`.
- New events and `translation_units_committed` use the same sequence (`seq`). The `progress/stream` endpoint will now include an additional `event: translation_trace`.
- **What can be sent:**
- Both engines can send: page-level steps (the "start translation" step for the standard engine is approximated by the first batch output), no translation, a job submitted/received, rejections, individual rejections, rejection of the original;
- Only the agent can send: learned terms, review changes, and uncertainties (uncertainties are only available in section mode);
- There is no "abbreviated submission" for either engine; this feature will be removed.
- **Field Draft:** `translation_trace.v1`: Common fields: `seq`, `ts`, `engine`, `attempt`, `page_idx`, `item_ids`. Types include: `page_step`, `items_skipped`, `batch_sent`, `batch_done`, `item_route`, `term_learned`, `review_change`, `item_doubt`, `batch_reset`, `item_draft`, `thinking`.

## Frontend Implementation Status (2026-11-30, branch feat/translation-trace-view)

The frontend has implemented the fields based on the draft. The demo mode is functional: open `reader.html?job_id=mock-job-20260415&mock=translate` to see a complete run in approximately 30 seconds.

- Port `ReaderTranslationTracePort` (located in `packages/reader/src/contracts/translation-trace.ts`), which is attached to `ReaderSessionDataPort.translationTrace`. Differences from the draft:
- For a batch of content spanning multiple pages, **a separate message is sent for each page** (same `batch_id`, `item_ids` only contain items from that page), along with `batch_size` indicating the total number of segments in the batch.
- The destination field for `item_route` is called `route`; the event type is distinguished by the `type` field in the payload (SSE is `event: translation_trace`). These two points were agreed upon with the backend team (11-30).
- The state is a pure function located in `trace/trace-state.ts`, storing data separately for each page; a single event only affects that specific page. The book page layer subscribes on a per-page basis, and at most one notification is sent per frame.
- Extension `trace/TranslationTraceExtension.tsx`:
- The `Original` section has a `TracePageLayer` stacked on each page: including state boxes for each segment, character output (from `typewriter.ts`, displaying characters one by one for the entire segment), editing and corrections, term highlighting, uncertain annotations, "experience of this segment," and a small indicator in the page corner.
- The `TraceHud` process bar at the top of the book page area: shows what's being done, progress, counters, and thought notes; after completion, it can be replayed (1x / 4x, only replays the data received during the current session).
- The "Process" section at the bottom can be collapsed or expanded.
- Only push data when the book is actively being translated (with real-time translation); otherwise, nothing is displayed.
- The colors for the two processes are defined separately: blue `--trace-live` (for sending to the model and displaying characters), and purple `--trace-review` (for editing). The classic skin uses `--accent` as dark black, which doesn't clearly indicate "in progress".
- Demo script `web/src/platform/mock/translation-trace.ts`: The agent translates 4 pages of a sample book, including terms, uncertain annotations, resubmitting a missing segment, and editing two sections. The demo script includes the layout and timing information for each page of the real-time translation. The sample book is extracted to `live-sample.ts` and shared between both sides.
- On a real device: The backend hasn't been released yet, and the port provided in the web interface is null in non-demo mode. After the first phase of the backend is complete, it will connect to `progress/stream` for `translation_trace`.

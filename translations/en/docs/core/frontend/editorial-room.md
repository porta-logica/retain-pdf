> English translation of [docs/core/frontend/editorial-room.md](../../../../../docs/core/frontend/editorial-room.md). The Chinese original is authoritative.

# Translation Editor's Room (Visual Component)

This section visualizes how different roles within the translation workflow collaborate and how a single manuscript page flows between them.  Within the "Progress" panel of the book details, the translation agent's tasks are linked to real-world events (see "Real Progress" below). The demo page uses simulated data for playback.

- **Code:** `frontend/web/src/features/editorial-room/`
- **Demo Page:** `frontend/web/editorial.html` (This is the default view for the user); `?debug=1` enables the debug view, and `?scenario=quota` triggers the "Quota Reached" scenario.
- **Tests:** `frontend/web/tests/editorial-room/`

## Two Views

Users see the `EditorialStage`: a clear overview of "how many editors are working on this book, and which page they are on," without needing to read the text.

- At the top: the book title, a progress bar, and "Page 3 / 6". Below that, a line indicating the current action ("Currently...").  When a glossary entry is updated, a message appears ("Glossary updated"). When a page is returned for review, the message "Needs review in N places" appears.
- The center shows a 2.5D panoramic view of the editorial office (`ui/office/`), a slanted 45-degree view of a room:
  - **Back Row:** The scheduling robot (with a board showing unassigned pages) → The proofreader → The translator.  In the corner is the quality gate, with lights indicating green, yellow, or red.
  - **Front Row:** The reviewer ← The revision robot ← The archive, with finalized pages stacked, and returned pages marked in red.
  - A conveyor belt connects everything, carrying manuscript pages along with page numbers from one workstation to the next (around the corner, not diagonally across the floor). Pages that need to be re-translated return to the translator via the quality gate.
  - A whiteboard on the wall displays the most recently updated glossary entries (the original text is lightly displayed below the translation), along with version numbers and a list of ambiguities.
  - A basket labeled "Needs Review" sits on the floor. The front row of empty desks represents workstations in preparation.
- Above each role, a word indicates their current activity ("Reading," "Translating Page 3," "Reviewing Page 2," "Revising"). Details are available in a tooltip. There are no numeric cards, model names, event lists, or buttons.
- Brief animations (`ui/office/OfficeMoments.tsx`, 2026-11-20): Each event plays only once, and the animations depict real-world events.
  - `tool_call`: A bubble appears above the translator's head: "Searching the entire book for 'attention' - 4 occurrences."
  - `check_result`: A beam of light sweeps across the quality gate, changing color (green, yellow, red) based on the result, and a circle spreads around the light.
  - `retry`: "Return for re-translation" appears on the quality gate.
  - `fallback`: A red paper is thrown from the quality gate into the "Needs Review" basket.
  - `review_done`: A problem report flies from the reviewer's desk to the revisionist's desk. Issues that have been corrected turn green and are checked, issues that have been rejected turn gray and disappear, and issues that have been partially corrected fade out. A message appears between the two desks: "2 corrected, 1 rejected, 1 partially corrected." If no issues are found, the message "This page is fine" appears.
  - `ticket_opened`: Next to the whiteboard: "Ambiguity: 'attention' (attention) → 'focus'?"
  - `glossary_changed`: The top line on the whiteboard appears as if written by hand.
  - `page_done`: A "Finalized" stamp is applied, the manuscript page is sent to the end of the conveyor belt, and then placed on the pile in the archive.
- Animation Rules:
  - The most recent 12 events are displayed in the state (`RoomState.moments`, with indices). The panorama only plays events that occur after it starts, so opening the "Progress" page doesn't trigger a cascade of events from the past. When replaying from the beginning, the event count resets to zero.
  - Bubbles, scans, and review reports can overlap and become unclear, so only the most recent one is displayed.
  - Animations pause at an invisible position after completion. When the entire site has "reduced dynamic effects" enabled, animations are truncated, and these animations do not appear. The whiteboard glossary, the paper pile, and the basket are still displayed.
  - Styling is defined in `office/OfficeMoments.css` and `office/OfficeFiling.css` (for finalizing and whiteboard writing).
- The people and robots are drawn as line art SVGs. Depth is achieved using different shades of the same skin color (`color-mix`). All five skin tones change accordingly.
- Roles and Scenarios (refined on 2026-11-20):
  - The three people are seated, with their desks obscuring their lower bodies. The proofreader has their hair in a bun, is wearing an open shirt, and is holding a book and turning pages. The translator has messy hair, is wearing headphones and a hooded sweatshirt, and is typing on a keyboard. The reviewer has side-parted hair, is wearing glasses and a vest and tie, is using a magnifying glass, and is holding a red pen.
  - The two robots have screen faces. The scheduler is tall, has three lights on its chest, and is holding a clipboard. The revisionist is holding a red pen.
  - Each robot's clothing uses a semantic color from the corresponding skin tone set: the proofreader wears gold, the translator wears a warning color, and the reviewer wears green. The classic skin tone's accent color is dark, and it should not be used for assigning roles.
  - Roles have three states: idle (clothing is faded, eyes are closed, no movement), active but paused (colored, eyes open, frozen), and active (blinking and hand movements).
  - Each desk has different items: the proofreader has a stack of books and a teacup, the translator has manuscript pages and a notebook, the reviewer has a manuscript with red lines and a desk lamp, and the revisionist has manuscript pages and a display. When a workstation is active, the notebook light, the display light, the desk lamp, and the steam from the teacup illuminate.
  - The scene includes a window on the left wall, a clock on the right wall, two rugs, two potted plants, and shadows on the floor.
- Code Structure (`ui/office/`): Roles and furniture are not part of the editorial room state.
  - `station-model.ts`: A pure function that calculates the appearance of each workstation (busy/idle, moving/still, signs, hover state, the page being worked on) and the state of the quality gate light based on the state.
  - `stations.tsx`: A table of workstations, defining who sits where, whether they are sitting or standing, the type of desk, and what is placed on the desk. Adding a workstation involves adding a row to the table, and the `stationItems` component assembles the elements to be drawn based on the table and the appearance.
  - `cast/`: `Person` and `Robot`, only recognize roles and appearances (idle / busy / moving). Styling is in `cast.css` and `cast-motion.css`.
  - `props/`: `Furniture` (chair back, shadows, desk items) and `Decor` (window, clock, rugs, plants), only recognize positions. Styling is in `props.css`.
  - `fixtures.tsx`: The quality gate, archive, basket, the empty desk being prepared, and the manuscript pages on the conveyor belt.
  - `EditorialOffice.tsx` assembles the components layer by layer, from back to front.
  - The debug view's `EditorialFigure` and `EditorialRobot` are reserved for the debug view and are not used in the panorama.

The debug view is `EditorialRoom` and provides complete information:

| Area | Content |
|---|---|
| Top | Book title, model, state (Translating / Reviewing / Stopped - Reason / All Finalized) |
| Cumulative Metrics | Number of finalized pages, Passed, Warnings, Failed, Returned for Review, Reworked, Reviewed and Modified, Rejected, Glossary Version, Ambiguity List |
| Workshop | Seven workstations in a production line: Scheduling → Proofreading → Translating → Quality Control → Reviewing → Revising → Archiving. Small people represent the work done by humans, and machines represent the work done by programs. Each workstation displays whether it is busy, which page it is working on, and what it is currently doing. |
| Sidebar | Glossary whiteboard (version number, 5 most recent changes, ambiguity list), "Needs Review" basket |
| Page Progress | Each page is represented by a small square, with the color indicating the stage. Pages that have been returned for review have a red dot. |
| Broadcast | The 6 most recent events, phrased in a way that is easy to understand. |
| In Preparation | Directory agent, reordering agent, table agent, original text checker, consistency checker (gray placeholders). |

The people are drawn as line art SVGs and do not use external assets. The colors are based on semantic variables from the skin tones, and all five skin tones change accordingly. People and robots only move when they are active; they stop or become still when they are idle or have completed their task.

## Events and States

The backend event format (`editorial.v1`) and the complete set of values for each field are defined in the backend documentation (`docs/ops/planning/translation-agent/` under "Editorial Room Visualization and Event Format"). The frontend types are in `domain/events.ts`, and the Chinese text is in `domain/narration.ts`. The frontend processes events as follows:

- `parseEditorialEvent`: If the version is not `editorial.v1` or the `type` is not recognized, the event is skipped. Missing fields are filled with 0 or an empty string; extra fields are ignored. The backend is designed to only add new fields, not modify existing ones. When a new event type is added by the backend, the frontend may not yet support it, in which case the event will not be displayed.
- `reduceEditorialEvent`: An event is added to the state. This is a pure function. Each page has a stage (pending assignment, assigned, translating, quality control, returned for re-translation, reviewing, revising, finalized). The page being worked on is not stored separately but is derived from the stage. If multiple pages are at the same workstation, only the most recently accessed page is displayed.
- The quality control count is based on the most recent occurrence for each page. Pages that have been returned for re-translation are not counted multiple times. After finalizing, the count is based on the final state of the `page_done` event.
- `run_stopped` only changes the state and the reason, and each page remains where it was.
- Resuming: The second `run_started` event in a sequence does not clear the state. The glossary, ambiguity list, "Needs Review" basket, proofreading results, and finalized pages are preserved. Pages that were in the middle of a process in the previous run are returned to the "Pending" state. The `page` field refers to the page number in the entire book, and the resuming process continues from the same page number.
- `translate_call` is recorded by role at the workstation: Default and `translator` are assigned to the translator, `reviewer` is considered to be in the reviewing stage, `reviser` is considered to be in the revising stage, and `reader` does not advance the page.
- `tool_call` (2026-11-19, only available when the translator has a read-only tool) does not advance the page and is included in the broadcast. In the panorama, a bubble appears above the translator's head: `search_book` is spoken as "Translator searching the entire book: word (3 occurrences)," `lookup_term` is spoken as "Looking up term: word (2 entries)." If not found, it is spoken as "Not found." If an error occurs, it is spoken as "Failed: reason" (in a warning color). Unrecognized tool names are displayed as is.
- Quality control codes are categorized into three levels: error, warning, and info. Only errors and warnings are spoken in the broadcast; info messages (`hedge_lost`, `person_lost`, `review_*`) are only used for metrics and are not spoken. Unrecognized codes are displayed as is.

## Real Progress

The API endpoint is `GET /api/v1/jobs/:job_id/progress/editorial?after=<n>` (documentation is in `docs/api/02-进度事件/03-编辑部事件.md`). The request function is `@retainpdf/api/jobs-events`'s `fetchEditorialEvents`.

- Tasks include those where `jobs[].engine === "agent"` or `has_editorial_events` (from `book-detail/domain/translation-coverage.ts`'s `hasEditorialRoom`). Legacy tasks are not read.
- How it's read (`domain/live-feed.ts`): The `after` parameter includes the `next_after` from the previous request. If `has_more` is true, the process continues to fetch more data. If `next_after` is less than the provided `after`, it indicates that the event file has been reopened, and the process restarts from 0, discarding the previous state.
- `ui/useEditorialLive.ts`: When a task is running, new data is fetched every 3 seconds. When a `run_done` event is received, the process stops. If the task is not running, it is only read once.
- `ui/EditorialLivePanel.tsx`: If there are no events, nothing is displayed. When the task is running, the user view is updated. After the task is completed or paused, the view remains in the final state, and the user can click "Replay this translation."
- Styling: The main page entry point (`src/styles/entries/home.css`) only imports the stylesheets used by the user view (`EditorialMotion`, `EditorialStage`, `office/EditorialOffice`, `office/OfficeMoments`, `office/OfficeFiling`, `office/props/props`, `office/cast/cast`, `office/cast/cast-motion`, `EditorialLivePanel`), not the debug view. The common animations are in `EditorialMotion.css` and are imported by both entry points.

For replay, use `<EditorialRoomReplay events={events} />`: By default, this is the user view, played in a loop, and has no buttons. Adding `debug` changes it to the debug view and adds a replay button. Events are played at the intervals specified in their `ts` values, with a pause of 0.52-1.8 seconds between each pair of events, and can be sped up (0.5x-4x). You can pause, step through, drag the progress bar, and start from the beginning.
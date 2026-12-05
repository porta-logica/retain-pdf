> English translation of [docs/ops/planning/studio-workbench/20261101-书和笔记接在一起.md](../../../../../../docs/ops/planning/studio-workbench/20261101-书和笔记接在一起.md). The Chinese original is authoritative.

# Connecting Books and Notes (2026-11-01)

Following up on [the idea from 2026-10-27](20261027-Integrated-Translation-for-Notes-and-Knowledge-Base-Concept.md). We discussed several things and made some decisions, took the first step, and outlined the approach for the second step.

## Decisions Made:

- **The product will be called RetainPDF.** The notes are part of RetainPDF, not the other way around; books, translations, and reading are the core functionality, and it won't be designed as a pluggable component.
  Chemistry and calculations will remain optional plugins.
- **Focus on functionality first, then address migration.** The notes code (notes-studio, referred to as Studio below) will initially remain in its own repository, with both sides running concurrently.
  The decision on how to merge the repositories, organize the directory structure, whether to include notes in the web and Docker versions, and how to handle the original notes-studio repository will be made after a period of testing.
- **First step (completed): "Translate" in the Studio's left sidebar.** This displays a RetainPDF webpage (in an iframe) by default at `http://127.0.0.1:40001/` (the default port for RetainPDF's desktop application and development environment), which can be changed in Studio's settings. RetainPDF must be running separately.
  The backend provides an endpoint `GET /api/v1/jobs/{job_id}/reader/regions/{item_id}` that returns a specific section.

**Observations after implementation:** The integration is in place, but it doesn't feel seamless yet; the two parts don't feel like they're working together.

## Second Step: Excerpt -> Note -> Return to Original

To make them feel like a cohesive unit, it's crucial to enable interaction between the book and the notes: actions within the book should be reflected in the notes, and clicking in the notes should bring you back to the corresponding section in the book. Here's the plan:

1. In the reading page's hover tooltip, add "Add to Note" next to "Copy" (this should only display the menu when text is selected, which was rejected in previous discussions on 2026-10-05 and 2026-10-25).
2. In the opened note, insert a citation block that stores the book, paragraph number, page number, the original text, and the translation (this information should be stored even if RetainPDF is not running).
3. Clicking the citation block should switch to the "Translation" section, and the reading page should jump to that specific page and highlight the relevant passage.

**Additional tasks:** RetainPDF should hide its top bar and branding within Studio and adopt Studio's color scheme; we'll also add a feature for "Notes for this book" (one note per book per page).

### Communication between the two:

RetainPDF's webpage is embedded in Studio's iframe, and communication is only done using `window.postMessage`. The message format is defined by the contract `contracts/studio-bridge.v1.schema.json` (this contract will be removed when Studio no longer embeds RetainPDF). Key points:

- Each message must include `protocol: "retainpdf-studio-bridge"`, `v: 1`, and `type`. Unknown messages will be ignored. We will only add new types and avoid modifying existing ones; if changes are necessary, we will introduce a v2.
- When Studio loads RetainPDF, the URL should include `?embed=studio`.
- Handshake: After the iframe loads, Studio sends `hello` (including the light and dark theme information); RetainPDF responds with `ready` (indicating which messages it will handle). Other messages are only sent after the handshake.
- Messages: Studio to RetainPDF: `theme` (for theme changes), `navigate` (for tasks, pages, and blocks). RetainPDF to Studio: `quote` (including the task, book, book title, block, page, original text, and translation).

| Direction | Type | When |
|---|---|---|
| Studio -> RetainPDF | `hello` | Each time the iframe loads |
| RetainPDF -> Studio | `ready` | In response to `hello` |
| Studio -> RetainPDF | `theme` | When Studio changes themes |
| Studio -> RetainPDF | `navigate` | When a citation block is clicked in the note |
| RetainPDF -> Studio | `quote` | When "Add to Note" is clicked |

### Security:

- RetainPDF will only respond to `hello` messages when: `embed=studio` is present, there is a parent window, the message originates from `window.parent`, and the parent window's origin is a local loopback address (`http://localhost`, `http://127.0.0.1`, `http://[::1]`) on any port. The origin will be recorded, and subsequent messages will specify this origin as the `targetOrigin` instead of using `'*'`. This prevents other webpages from embedding RetainPDF and accessing the content of the book.
- Studio will only process messages that originate from the iframe and have an origin matching the RetainPDF address configured in Studio's settings.

### Task Assignments:

| Who | Task |
|---|---|
| Backend (this repository) | Message contract, contract testing, this document, and handover to the frontend team. |
| Frontend (frontend/) | Hide the top bar and branding when `embed=studio` is present; handle the handshake; process `theme` and `navigate` messages; add "Add to Note" to the hover tooltip and send a `quote` message. |
| Studio (notes-studio repository) | Load with `embed=studio`, handle the handshake, send the `theme` message, receive `quote` messages and insert citation blocks, display citation blocks, and send a `navigate` message when a citation block is clicked. |

## Open Questions:

- Should the repositories be merged, and if so, how should the directory structure be organized (a single top-level directory or a hierarchical structure)?
- Should the web and Docker versions include notes? Studio's server needs to be able to execute commands and only recognize local addresses, so authentication and restrictions are necessary before deploying to a server.
- Should the original notes-studio repository be included, and if so, should its history be preserved? Should the blog, chemistry plugin, and other components be integrated into RetainPDF?
- When opening Studio from another device ("Access from other devices"), the `127.0.0.1` address refers to that device, making it impossible to access the RetainPDF instance running on this Mac.
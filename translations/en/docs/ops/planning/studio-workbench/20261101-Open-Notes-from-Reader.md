> English translation of [docs/ops/planning/studio-workbench/20261101-阅读页唤出笔记.md](../../../../../../docs/ops/planning/studio-workbench/20261101-阅读页唤出笔记.md). The Chinese original is authoritative.

# Notes from the Reading Page (2026-11-01)

Following up on [combining books and notes](20261101-Connect-Books-and-Notes.md). The user wants to be able to directly access notes from the reading page, allowing them to read and take notes simultaneously.  The current workflow of "extract -> notes -> return to the original text" is inefficient.

## Decisions Made

- **Side-by-side, no separate editor.**  In Studio's "Translation" view, the left side shows the RetainPDF reading page, and the right side shows the notes for the book.  Studio uses its own editor for the notes.
  We will not create a separate note editor within RetainPDF (this would create two editors and two sets of notes, defeating the purpose).
- **"Open" functionality:** A "Notes" button will be added to the reading page. Clicking this button will display the notes for the current book, and clicking it again will hide the notes. A draggable divider will separate the reading page and the notes.
- **One book, one page of notes:**  The notes for each book will be placed under a "Reading Notes" section (the user selected option A: each book will have a sub-page under a regular page; this will be upgraded later to a column-based structure like a library, and eventually a database).
  When the notes are opened for the first time, a new page will be created. The title will be the book title, and the page's attributes will store the book ID and task ID.  The page can be retrieved later using the book ID (if the book ID is not available, the task ID will be used).
- **Excerpts are immediately visible:** When the notes page is open, any excerpts "extracted" will be displayed on the right-hand side of the notes page.

## Messages (studio-bridge.v1, adding only, no changes)

| Direction | Type | When |
|---|---|---|
| Studio → RetainPDF | `hello` (with an optional `features` property) | When Studio is handling the functionality: `quote`, `open-notes`. Older versions of Studio will not send this message, and RetainPDF will not display the "Notes" button. |
| RetainPDF → Studio | `open-notes` (task, book, book title) | When the "Notes" button is clicked, and the notes are currently hidden. |
| RetainPDF → Studio | `close-notes` | When the "Notes" button is clicked again, and the notes are currently open. |
| Studio → RetainPDF | `notes` (open/closed, page number) | Once after the handshake, and then every time it changes;  `notes` will only be sent from Studio if the `ready` status in RetainPDF includes `notes`. |

## Responsibilities

| Who | What |
|---|---|
| Backend (this repository) | Contracts, contract testing, this design document, frontend handover |
| Frontend | Reading page "Notes" button: Display the "Notes" button only if the `features` property in the `hello` message includes `open-notes`. Implement the "Notes" display toggle. Send `open-notes` or `close-notes` messages when the button is clicked. |
| Studio | `hello` message with `features`; side-by-side layout and divider in the "Translation" view; create or find the notes page for a book (under "Reading Notes"); receive `open-notes` and `close-notes` messages, send `notes` messages. |
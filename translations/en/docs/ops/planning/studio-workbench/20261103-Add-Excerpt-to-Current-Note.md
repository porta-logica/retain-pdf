> English translation of [docs/ops/planning/studio-workbench/20261103-摘录进正在写的笔记.md](../../../../../../docs/ops/planning/studio-workbench/20261103-摘录进正在写的笔记.md). The Chinese original is authoritative.

# Excerpts for Notes I'm Working On

2026-11-03.

## User Feedback

> Also, is the focus still primarily on notes? And we currently default to recording notes within a specific note page, which doesn't align with how users actually use it. In reality, a single note might contain text from multiple PDFs.

(This was said in a Studio session and forwarded to the frontend team.)

## Previous Approach

[Rooted in Notes](20261102-Notes-as-the-Foundation.md)  In the previous iteration, only the "open book next to the note" option was modified: The book opens next to the note with a tag, and excerpts are added to this note.

The approach of reading an entire page from the "library" was not changed, and remains the default: On the reading page, clicking "Notes" or "Extract to Notes" creates or finds a page for that book under "Reading Notes" (page property `retainpdf: {document, job}`), opens it next to the reading page, and the excerpt is placed on that page.  One book, one note page – which is exactly what the user described as "defaulting to recording within a specific note page."

## Current Approach

- **Note = The Note You're Currently Working On:**  The page open in Studio (always a page open in the background of the library).  Clicking "Notes" on the reading page opens it next to the reading page; "Extract to Notes" places the excerpt in that note (it positions the cursor at the location if one exists, otherwise it places it at the end). If no note is open, a new one is created.
- **Multiple Books in One Note:**  Excerpts include links to the books. When returning to this note, clicking "Book" displays each excerpted book as a tag next to the note.
- **Switching to a Different Note:**  If you open another page outside of the library and then return to the library, the previously opened note will be next to the reading page, and the excerpt will be placed in that note.
- **No More "Reading Notes/Book Title" Pages:**  Existing pages of this type remain as regular pages. The properties and the API endpoint for retrieving them by book ( `POST /api/studio/retainpdf/notes`) are still available, but the interface no longer directs users to create them.
- **Leaving the Reading Page (Returning to the RetainPDF Library):**  The system no longer tells the AI which book is associated with the note, because a note is not tied to a specific book.

## Things That Haven't Changed

- Clicking a book in the library still opens the entire page. The Studio session mentioned "clicking a book = opening it next to the current note," but this refers to how books are selected, and that needs to be confirmed with the user.

## Tested

- `tests/e2e/translate-view.spec.ts` was modified for four cases:
  - Extracting to an open page doesn't create a new page; when returning to the note, the book appears as a tag next to the note.
  - Clicking "Notes" opens the note you are currently working on; if you switch to a different note, it opens next to the reading page, and the excerpt is placed in that note.
  - The AI is told which note is being used.
  - When leaving the reading page, the system no longer mentions the associated book.
- All 12 test cases in this file passed; all Studio unit tests passed. See the merge description for the full browser test suite.

## Right Sidebar Initially Remains Open

In the Studio session, the user answered the question left by the [Interface Organization](20261102-UI-Organization.md) document: "Leave it open initially." When opening a book next to a note, the right sidebar (AI) remains open; it does not automatically collapse. When reading an entire page from the library and a note is open next to it, the sidebar collapses, which is a feature that existed previously, and the user did not mention it. The Studio session mentioned "automatically collapsing the left page tree when space is limited," but the user did not comment on this, so no changes were made.
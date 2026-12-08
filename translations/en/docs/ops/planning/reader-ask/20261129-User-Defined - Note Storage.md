> English translation of [docs/ops/planning/reader-ask/20261129-用户定：笔记存库.md](../../../../../../docs/ops/planning/reader-ask/20261129-用户定：笔记存库.md). The Chinese original is authoritative.

# User Story: Save Answers as Notes (Store in Library, with "Make a Note Here")

2026-11-29. Following up on [Saving Answers as Notes and Flashcards (Proposal)](20261129-Solution%20for%20Saving%20Responses%20as%20Notes%20and%20Study%20Cards.md), here are the user's answers to four questions:

| Question | User Story |
|---|---|
| Should it be stored in the library or locally first? | **Library** (available on any computer, desktop version included). |
| Should we use the "Make a Note Here" feature right away? | **Yes**. |
| Flashcards | To be discussed later. |
| Should bookmarks be included in the notes? | To be discussed later. |

## What to do in this step

- Saving as a note: When saving an answer as a note, save the selected portion; otherwise, save the entire answer. A card appears for editing before saving.
- Pin the note to the question: A small sticky note appears on the right side, displaying the first few lines. Clicking opens a floating card (Markdown and formulas are displayed as is). You can edit, delete, and "return to the conversation".
- Right-click "Make a Note Here": Opens a blank card, pinned to the right-click location.
- In the bottom left corner, there is a "Bookmarks" section. Add a "Notes" section, arranged by page. Clicking on a bookmark will take you to that page. The bookmarks themselves remain unchanged.

## Backend requirements

- Storage: Stored in the library entry model (notes: 5c, annotations: 5d). The backend will determine the specific entry type and table structure.
- Fields required by the frontend:
- Associated book ( `document_id` );
- Location: Page, column (original text / translation, version included for translations), block number (optional), position within the page (percentage of the entire page, optional), selected text (optional);
- Markdown for the main text;
- Source (conversation ID, message ID, optional: for notes created by the user);
- Creation and modification timestamps.
- API: Create, read, update (main text, location), and delete operations, organized by book. Contracts are located in `contracts/`.
- The frontend will create a mock API and simulate local data to display the interface. Once the real API is available, it will be used.

## Frontend implementation (as of 2026-11-29)

- API endpoint `ReaderNotesPort` (`packages/reader/src/contracts/ask.ts`, linked to `ReaderAskPort.notes` ); State `ask/notes/use-reader-notes.ts` (list arranged by page, vertical arrangement within the page; indicates which card is open; a draft card appears when right-clicked).
- Sticky notes and floating cards on the right side of the page (`ask/notes/ReaderNotePins.tsx`):
- Displays the main text using the same rendering as the Markdown panel (marked for Markdown, formulas are included, inline formulas do not take up a separate line).
- Can be edited (Ctrl / ⌘ + Enter to save), deleted (with a confirmation), and "return to the conversation" (opens the main conversation and scrolls to the question).
- The card only appears in the "Notes" section when right-clicked.
- Right-click "Make a Note Here"; saving an answer as a note (the answer action in the question window is modified to allow multiple entries, with icons, `questionId` is passed to the host to find the corresponding ID in the library). When saved, a message "Saved as Note · Page N · View" appears below.
- The list is not integrated into the "Bookmarks" section; instead, there is a separate "Notes" button in the bottom toolbar (an extension of the bottom toolbar, the reader page itself does not recognize notes). Integration of bookmarks into notes will be discussed later.
- In demo mode (`?mock=succeeded`), mock data from memory is used (`platform/mock/reader-notes.ts`). Verified on a real device:
- Right-click to create a note, and a sticky note appears when saved.
- When saving an answer as a note, a prompt appears, and clicking "View" opens the card.
- The list appears in the bottom toolbar.
- After merging the backend API (#261, `/documents/{id}/notes`, contract `reader-notes.v1`):
- Generate the client, and connect the real API endpoint on the web page to the mapping in `features/reader/domain/reader-notes-record.ts`.
- Until then, no notes will be displayed on the real device (the endpoint will not be available).

## Connecting to the real API (2026-11-30)

After merging into the local main branch:

- The `@retainpdf/api/reader` module exports the generated `listReaderNotes`, `createReaderNote`, `updateReaderNote`, and `deleteReaderNote` functions.
The web interface's port is located in `features/reader/domain/reader-notes-port.ts` and is integrated into `createRealAskPort` under the `notes` section.
- When modifying or deleting items, the book's ID must be included (the endpoint address is `/documents/{id}/notes/{note_id}`). The first parameter of `ReaderNotesPort.update` and `remove` has been changed to `documentId`.
- When only correcting the text, the PATCH request should only include the `body` and should not include any positional fields (sending a PATCH request with `null` will clear the content, while including positional fields will clear the block ID and position).
- Error messages are displayed in Chinese: "Exceeded the limit of 2000 items" (409 `note_limit`), "The translation is not for this book" (400 `translation_version_not_in_document`), "Note not found" (404). Other errors use responses from the backend.

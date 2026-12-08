> English translation of [docs/ops/planning/reader-ask/20261129-回答存成笔记和学习卡-方案.md](../../../../../../docs/ops/planning/reader-ask/20261129-回答存成笔记和学习卡-方案.md). The Chinese original is authoritative.

# Saving Answers as Notes and Flashcards (Proposed Solution, Not Yet Implemented)

2026-11-29. A user suggested the following:

> It's frustrating to finally get the AI to explain a difficult concept, only to have it disappear into a stream of chat logs. It should be possible to directly save these explanations as personal learning resources.

The user indicated they want to implement this feature, starting with a plan. Following the [PDF-based approach: asking questions on the page, writing answers on a whiteboard, and taking notes](../learning-system/20261125-PDF-Centered-Questioning-Whiteboard-Notes.md) (11-25), which already includes "saving to notes," this will be implemented in the current question window.

## Current Functionality

- **Bookmarks** (bottom left): Saves a selected passage of text and the page number from a book page. Currently stored only in the local browser (localStorage) and organized by book.
- **Drawing Tool:** Allows users to draw on book pages, with drawings saved per page.
- **Main Dialogue:** Each book has a dedicated dialogue thread stored in the database. Each question includes its source (page number, section, selected text), and a "?" appears on the page margins, which, when clicked, scrolls to that question (11-29).
- **AI Memory:** The AI's own record of information about you and the book, which is separate from user-created notes.
- **Answer Section:** Options to copy, re-answer, export as Markdown, delve deeper, or modify the translation. There is no option to "save" the answer.

## Proposed Functionality

### Step 1: Saving as Notes (Pinned to Book Page)

- **Add "Save as Note" to the answer section.**
- When saving a note, only the selected text is saved, or the entire answer can be saved (consider shortening the answer first).
- The saved note includes the source: the page, section, and the question from which it originated.
- **Notes are visible on the book page:**
- A small sticky note icon (different from the "?") appears on the margin of the page where the question was asked. Hovering over the icon shows a preview of the first few lines, and clicking opens a floating card containing the note. The note can be formatted with Markdown and equations, and can be edited or deleted.
- The card has a "Return to Dialogue" button that opens the main dialogue and scrolls to the corresponding question (using the positioning from 11-29).
- **Notes are listed in a dedicated area:** The "Bookmarks" section in the bottom left corner becomes "Bookmarks · Notes," with notes organized by page. Clicking a note scrolls to the corresponding page.
- **Users can create their own notes:** A right-click menu option "Add Note Here" creates a blank note card pinned to that location.
- When exporting to Markdown, notes are inserted at the corresponding page locations (optional).

### Step 2: Flashcards

- Notes can be converted into "flashcards": the question (which defaults to the original question but can be edited) is on the front, and the note is on the back.
- For review: A "Today's Review" section in the library or reading page allows users to review these flashcards at specified intervals (starting with simple intervals like 1, 3, 7, 14, and 30 days), and track whether they answer correctly or incorrectly.
- The location of the review section should be decided first (either within the reading page or as a separate section in the library), so this is being put in the second step.

### Future: Whiteboard

The 11-25 proposal included an infinite whiteboard where answers and flashcards could be dragged and arranged. Notes would be flashcards on the whiteboard, representing the same content, but organized differently. This will not be implemented in this iteration.

## Backend Requirements

- **Store directly in the database, not locally first.**
- Notes are the user's own content and should be available on desktop, web, and after switching computers.
- Bookmarks are currently stored only locally, which is a limitation that needs to be addressed. Adding another local-only feature would not solve this problem.
- This aligns with the database redesign plan (11-21): notes, annotations, and highlights are all "entries" in the database, similar to Zotero. The backend should:
- Create a "note" entry: linked to the book, with source information (page, section, block, selected text), the note content (Markdown), and the source dialogue (dialogue ID, message ID, which can be optional). This will also include a field for the flashcard review status in the future.
- Create endpoints for: listing notes by book, creating, updating, and deleting notes. Only create, update, and delete operations should be implemented; the frontend will use a new endpoint to handle these actions.
- The decision of whether to move bookmarks to the database and represent them as the same type of entry as notes will be made concurrently.

## User Choices

1. **Store in the database or locally first?** Recommendation: Store directly in the database, requiring the backend to create the database schema and endpoints. The frontend can proceed based on the endpoint definition, and the backend can implement it later.
2. **Implement "Add Note Here" (right-click menu) in the first step?** Recommendation: Implement this together with saving as a note, using the same card format.
3. **Flashcards:** Should the flashcard functionality be implemented in the first step, or should the review entry point be designed at the same time?
4. **Should bookmarks be integrated with notes?** (Bookmarks = notes without content).

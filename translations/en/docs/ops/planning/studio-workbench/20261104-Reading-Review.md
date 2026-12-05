> English translation of [docs/ops/planning/studio-workbench/20261104-读书走查.md](../../../../../../docs/ops/planning/studio-workbench/20261104-读书走查.md). The Chinese original is authoritative.

# Reading and Testing: Notes as the Primary Workspace (2026-11-04)

## Testing Conditions

The author states, "The note-taking software and PDF reading sections still feel clunky. There are several places where the logic is confusing. You need to look at it from the user's perspective." An agent followed the author's usage pattern: opening a book, reading, highlighting, writing notes, asking the AI, using two books, switching note-taking interfaces, using full-page and side-by-side views, returning to the original text, reopening, uploading, searching, and using dark mode.

The version being tested is the main branch, along with studio/notes-first and studio/book-beside, which are about to be merged.

- A dedicated test Studio environment was used, connected to the main library (40001).
- Library 40001 runs the main branch build, without the "open-book" feature. The test browser used Playwright's route, which was replaced with the branch's build.
- Screenshots were not saved to the repository (they were in a temporary folder on the author's machine). The filenames in the following sections simply indicate which screen was captured.

The author specified that the system should be modified according to the principle: "Notes are the primary workspace; the library is only for selecting books, not for reading."

## Usage Model (as defined by the author)

**Notes are the primary workspace.** The book is simply a reference open next to the notes. The library is only used for selecting books, managing books, uploading translations, and viewing tasks; it is never used for reading. The AI always has access to "this note + the book open next to it and the current page."

- **Opening a Book:** You can open a book using the "Book" button in the note's toolbar, the "+ " panel for searching, or ⌘K. Opening any book from the library will open it next to the current note as a preview tab.
- **Reading:** There is only one reading mode and one layout. The width has three options: side-by-side, focused reading (hiding the page tree and sidebar, and minimizing the note to a narrow strip), and minimized. Switching does not lose your place.
- **Highlighting:** Highlighted text is placed in the insertion point in the note, and focus returns to the note after highlighting.
- **Asking AI:** The AI is in the sidebar and has access to the current note, the current page, and all open books.
- **Returning to Original Text:** Clicking the footnote or the source in the AI's answer will take you to that section of the book, highlighting it.

## Issues (ranked by impact)

1. **Two "Book + Note" Layouts.**
   - The books panel (booksSplit) is next to the notes.
   - The library has a full-page reader plus notesSplit: the default is side-by-side, with 50% zoom and the sidebar hidden. The "Open this book's notes" button on the book page changes to "Library on the left, notes on the right" when clicked (screenshots h03-notes.png, h05-closed.png).
   - "View Original" and the sources in the AI's answers also use the full-page view (g02-original.png).
   - Suggestion: The library should not be used for reading; all of these entry points should be changed to "Return to the current note, with the book open next to it." Code is located in main.ts 822–908, 1078–1089, and 1124–1131.
2. **Too Cramped.**
   - At 1440 width, the book takes up approximately 465px, and the note takes up approximately 375px; at 1280 width, the book takes up 386px, and the note takes up 305px (c15-1280.png).
   - When using the "Full Page" view, the page tree and sidebar are still visible.
   - Suggestion: Automatically hide the page tree when opening a book; when using the "Full Page" view, hide the page tree and sidebar and minimize the note to a narrow strip. Code is in setBooksWide and setBooksOpen (main.ts 1027–1049).
3. **Tab Bar Overflow.** When three books are open, the "+" and "Full Page" buttons are pushed out of the tab bar (i01-wk-three-tabs.png).
   - Suggestion: These buttons should be fixed outside the scrollable area, and book titles should be shortened with ellipses. Code is in book-tabs.ts draw().
4. **Layout Switching Causes Page Jumps:** For example, switching from 8 to 5 to 9 to 8.
   - Suggestion: Record the current page and position before changing the width, and use navigate to return to that position after the change, or allow the reader to anchor to the page.
5. **Difficult to Write Notes After Highlighting.** The cursor remains in the book frame, and the insertion point rules are not visible (c02-quoted.png, c08-second-quoted.png).
   - This will be addressed in the notes-studio session: return the cursor to the note after highlighting, place the cursor after the highlighted text, and show the insertion line.
6. **Difficulty Distinguishing Highlights from Different Books.** The footnotes are the same, and the book title is only visible on hover.
   - This will be addressed in the notes-studio session: add the book title and page number next to the footnote.
7. **⌘K and ⌘S Do Not Respond in the Book Frame** (d10-cmdk-in-book.png).
   - Suggestion: Add key forwarding in the contract, and pass ⌘K, ⌘S, ⌘J, and ⌘\ from the reading page to the Studio.
8. **Book Opening is Global.** When creating a new note, a book frame is already open on one side (c13-new-note.png). Books that are casually opened will get attached to the note.
   - Suggestion: Track whether a book is open or closed per note; books opened from the library or search should first be opened as preview tabs and only become fixed after a section has been highlighted. Code is in main.ts 953–1049 in retainpdf-books-open.
9. **Search is Disconnected.**
   - Full-text search is only available in the library, and the search results are not highlighted; ⌘K cannot search for words in the book.
   - In-book search is covered by the narrow sidebar (g10-finder-open.png).
   - The "+ " panel for selecting books does not have a search box.
   - Searching for words in a book using ⌘K will be addressed in the notes-studio session.
10. **Old Terminology Remains.**
    - AiPanel.tsx:54 says "note for this book," and agent-sessions.mjs:1183 includes that phrase in the prompt given to the AI: change this in the notes-studio session.
    - ReaderCloseHome.tsx:131 says "note for this book."
    - ReaderTextHoverLayer.tsx:250 says "original text and translation together," but only the translation is shown.
    - The hover box shows the block number p001-b0002 (c01-hover.png).
    - In docs/studio.md, 419–455 still mentions "one book, one note per page."
    - Library card: clicking the cover opens it next to the note, clicking the title opens a details panel; the tooltip for the eye icon says "compare reading" (f02-card-hover.png).
11. **AI Only Knows the Currently Displayed Book** (tellReading only takes bookTabs.reading()): this will be addressed in the notes-studio session to allow the AI to see all open books.
12. **PDFs in the Library Cannot Be Sent for Translation.** There are currently three separate PDF pipelines (f07-add-pdf.png).
13. **Dark Mode Has Large White Backgrounds on Book Pages, with Green as the Accent Color, Which Doesn't Match the Visual Language of Studio** (g13-dark-beside.png).

## Things That Are Good and Should Not Be Changed

- Highlighted text is a regular paragraph with a footnote.
- Switching book tabs does not cause a reload.
- Each note remembers which books are open, and when reloaded, the books, tabs, and page numbers are restored.
- Clicking a footnote opens the book next to the note and navigates to the original text without moving the note.
- When clicking a book or a search result in the library, the corresponding page of the book opens next to the note.
- The "AI" on the reading page is the same AI as in Studio, and the empty state indicates which book and page are being read.
- The library's full-text search can find both English and Chinese words.

## Things That Have Been Implemented (studio/notes-ux)

- The footnote next to the highlighted text shows the book title and page number (issue 6).
- ⌘K can search for words in a book and open the book and the relevant section next to the current note (part of issue 9).
- The AI no longer says "note for this book" (part of issue 10).
- An interface for adding highlighted text to notes is provided: when the text is added, the keyboard is given to the note, and the position of the next highlight is indicated (issue 5, editor side). This will be integrated with studio/notes-first and studio/book-beside.
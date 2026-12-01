> English translation of [docs/ops/planning/studio-workbench/20261105-书库恢复和摘录栏.md](../../../../../../docs/ops/planning/studio-workbench/20261105-书库恢复和摘录栏.md). The Chinese original is authoritative.

# Library Restoration and Note Changes (2026-11-05)

## Author's Comments

> I think the UI design for the library section is not good. The library should look like it used to. Please don't design the UI like this.
> 1. Restore the original library UI.
> 2. Remove the "Journal" feature.
> 3. Remove the "Reading Notes" feature.
> If the application is opened from the library, please reconsider how to design the notes section.

The author chose:

- To remove the pages and functions: The "Journal" and "Reading Notes" pages, including their subpages, will be moved to the recycle bin. The code for "Today's Journal" in the left sidebar and for creating reading notes based on books will be removed.
- For notes taken while reading in the library: **A "Quotations" section on the right.**

## Completed Tasks (studio/library-restore)

- **Library Restored:** Reverted the changes made in studio/library-view (`git revert -m 1 9cc9ed498`). The "Library" section in the left sidebar remains, and RetainPDF's own pages (`#open-translate`, `?translate`) are displayed in the middle.
- **"Today's Journal" Removed:**
  - Removed the button in the left sidebar, the ⌘K shortcut, `pages.todayJournal`, and the `JOURNAL` section in `templates.mjs`.
  - Removed the `templates/journal.md` file in the notes repository.
  - Other templates remain unchanged.
- **Book-Based Reading Notes Removed:**
  - Removed `server/retainpdf-notes.mjs` and the `POST /api/studio/retainpdf/notes` endpoint (which was no longer used).
  - Removed the `book` property in shell-state (which was the book selected from the `retainpdf:` page property) and the step to open the book in `noteBooks`.
  - The `schemas.mjs` file remains the same (old pages can still be opened), but the `retainpdf:` property is no longer listed or used.
- **Author's Pages:** The "Journal" (4 date pages) and "Reading Notes" (pages for 7 books), along with their subpages, have been moved to the Studio recycle bin and can be restored from there.

## Quotations Section (Proposed Solution, for Author Review)

When reading in the library (with the RetainPDF reading page taking up the center of the screen), the right side will no longer display an entire note, but rather a "Quotations" section:

```
┌──────────────── Reading Page ────────────────┐┌──── Quotations ─────────────┐
│                                        ││ Quoted from: 《Variational Calculus Notes》 ▾   │
│   ……Page 41……                         ││ ───────────────────── │
│   [Quote to Note]                            ││ This note · 6 paragraphs     │
│                                        ││  Page 38  Variational Principle…   │
│                                        ││    + Write a Sentence            │
│                                        ││  Page 41  Trial Function…   │ ← This page's addition
│                                        ││ Other Notes · 9 paragraphs  ▸   │
│                                        ││ ───────────────────── │
│                                        ││ [Open Note]             │
│                                        ││ ───────────────────── │
└────────────────────────────────────────┘└───────────────────────┘
```

- **Quoted From:** The name of the note is displayed at the top. By default, it's the note you were writing in when you left. Clicking it allows you to change the note: to recently written notes, a search function, or to create a new note.
- **Quote a Section:** The "Quote to Note" button on the reading page adds the selected section to that note, after the last quoted section from this book. If there is no previous quote, it is added to the end. A new entry appears in the panel and briefly highlights. The cursor remains in the book, and the keyboard input stays within the book.
- **In This Note:** This section displays the sections quoted from this book within that specific note, in the order they appear in the note. Each entry shows the page number and the first two lines, with the current page's additions highlighted.
  - Clicking an entry navigates to the corresponding section in the reading page.
  - The "+ Write a Sentence" button adds a sentence of your own after the quoted section, and it is written into the note.
- **In Other Notes:** This section displays sections quoted from this book in other notes, grouped by note. They are initially collapsed. Clicking the note name opens that note.
- **Open Note:** This button takes you back to the note, with the book still open on the side, on the same page. Use this when you want to write a longer note.
- **AI:** The AI assistant on the right side remains active. It knows which book and page you are on, and which note the section has been quoted to.
- **No New Pages, No Saved Data:** The quotations are just regular paragraphs in the note (with the `retainpdf:` reference), and the panel displays them read from the note itself.

### Decisions

1. The author has decided that the "Quotations" panel should be placed on the right side, as a tab, alongside the AI assistant and the file explorer.
2. When a user is not currently writing a note, the first time they quote a section, a prompt will appear asking them which note to quote it to (using the recommended options, unless the author specifies otherwise).

### Implementation (studio/quote-panel)

- **Studio:**
  - The "Quotations" tab in the right sidebar (`quotes/QuotePanel.tsx`). The reading page's "open-notes" / "close-notes" toggle controls the visibility of this panel. It appears when a section is quoted and disappears when you leave the library.  The entire note is no longer displayed next to the book (the `notesSplit` is only used when opening the book next to the notes).
  - The quoted section is added to the note being written, after the last quoted section from that book (`bookPassages`: a section is considered added until the next quoted section or the next heading). The cursor position and focus are not affected.
  - The "+ Write a Sentence" button adds a sentence after the quoted section. The "In Other Notes" section is populated by the server, which retrieves the quotes for each book from the notes (`ArticleRepository.bookQuotes`, GET /api/studio/retainpdf/quotes).
  - The quoted section is sent to the reading page using the `quoted` contract (`job_id`, `document_id`, `item_ids`, a complete replacement). The reading page will only display the quoted section after acknowledging the `quoted` event (in the `ready` state).
- **Reading Page (Frontend Conversation, studio/reader-quoted):** The "Notes" button is renamed to "Quotations" and reacts to the `quoted` event. A gray line is drawn to the left of the quoted section.

### Task Breakdown (After Author Approval)

- **Studio:** The quotations panel will retrieve the quotations for each book from the various notes (using the `bookQuotes` code that was previously written in studio/library-view) and insert the quotation and the "Write a Sentence" button into the note being written.
- **Frontend Conversation (Reading Page):** The reading page's "Notes" button will be changed to a toggle for the quotations panel, and clicking an entry in the panel will navigate to that section and highlight it (the navigation bridge already exists).  The quotation is displayed without navigating away from the book.
- The `read-beside-only` feature (which removes the entire page of the book) and this feature conflict. This will be addressed later.
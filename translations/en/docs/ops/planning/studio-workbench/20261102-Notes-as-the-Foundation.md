> English translation of [docs/ops/planning/studio-workbench/20261102-以笔记为根.md](../../../../../../docs/ops/planning/studio-workbench/20261102-以笔记为根.md). The Chinese original is authoritative.

# Rooted in Notes: Opening Books Beside Notes

2026-11-02. Following up on [Moving to RetainPDF](20261102-Move-into-RetainPDF.md).

## Why

Even after the move, users still feel disconnected between reading and note-taking: books are in "Translation," notes are in the page tree, and users have to rely on buttons, jumps, and messages to switch between them.
I initially proposed "One Book, One Page" (combining a book and its notes into a single page tree), but the user rejected it:

> If a book is one page, our notes won't be able to be organized together. Often, we need to look at multiple PDFs to research something. So, we should prioritize notes.

## Proposed Approach

Notes are the primary content, and books are opened alongside them as reference material.

```
┌ Page ────────┬ Transition Research (Note) ────────────┬ Material ─────────────────────────┐
│ ▸ Transition Research ◀│ # What is a Transition State            │ [Quantum Chemistry 41] [Statistical Mechanics 12] [+] │
│ ▸ Reading Notes   │ Two books have different explanations:       │ ┌───────────────────────────┐ │
│ ▸ Log            │ "…highest energy point…" [↱Quantum Chemistry]  │ │ …Conformation of Ethane…     │ │
│              │ "…saddle point…"       [↱Statistical Mechanics]  │ │ ▌← This note has a quote from here │ │
│              │ My understanding:…                             │ └───────────────────────────┘ │
└──────────────┴───────────────────────────────┴───────────────────────────────┘
```

*   Any note can have multiple books open beside it, each with a tab. Switching between books doesn't require reloading.
*   Clicking a citation within a note will open the corresponding book and navigate to the relevant section, without displacing the note.
*   Quotes from the book can be copied into the current note.
*   The note will remember which books are open and the page number for each, so they reopen in the same state.
*   The book's margins will indicate which sections have been quoted in the current note, and clicking those will bring you back to that section in the note.
*   The AI will have access to the current note and all open books.
*   The "Reading Notes" feature (a note associated with a single book) will still be available.

## Implementation Order (Defined by the User)

The plan to convert the reader into a component involves 11 steps (adapting to each reader, getting book and position from parameters instead of the address bar, limiting keyboard shortcuts to the visible reader, and managing styles within each component). Changes will only be visible after all steps are completed. The user chose to start by building the interface: each book will initially be a RetainPDF reading page within an iframe. This will allow the "notes-first" approach to be implemented.  Subsequently, the reader will be gradually converted into a component, replacing each iframe with the new component, while maintaining the same interface and functionality.

## What's Been Implemented (Studio)

*   Each note now has a "Book" button in the header (replacing the "Read Original Book" button that was previously only available for notes). This displays the book next to the note, with a vertical bar that can be dragged or collapsed (using the same system as the notes in "Translation").
*   The source of the book is determined by the citations within the note (the source is displayed in the editor when creating a quote). If the "Book" button is associated with a book's notes, it will open that book. Otherwise, a "+" button allows the user to select a book from a library (Studio queries RetainPDF's `/api/v1/documents` endpoint, and a new route `GET /api/studio/retainpdf/books` will be used). A "×" button closes the book. The open books are stored in the browser's local storage (`retainpdf-note-books`).
*   Each book is displayed within an iframe (`wiring/book-tabs.ts`). Iframes are loaded only when the tab is clicked and are hidden but not unloaded, with a maximum of 6 open at a time. The same book can be shared across multiple notes. Opening a book directly opens its reading page (instead of first opening the book library). The reading page does not expose its own "note-taking" capabilities (`hello.features` only includes quote and ask-ai).
*   Clicking a citation or an AI-generated reference opens the book and navigates to the relevant section next to the note, without displacing the note (this also works in "Translation").
*   Quotes from the book can be copied into the current note. The AI is informed of which note is being used and which books are open.
*   Existing contracts and the RetainPDF codebase have not been modified.

**Testing:** With the development stack, two books can be opened in separate tabs next to a single note. The book titles are replaced with the titles from the book library. Switching back to the first book doesn't require a reload and keeps the user at the same page (41/89).

## Next Steps

*   The book's margins will display the sections quoted in the current note, and clicking those will bring the user back to that section in the note (requires RetainPDF's ability to add annotations to reading pages and a new message to the backend session).
*   The "×" button on the book's reading page (which normally returns to the book library) is hidden when the book is embedded next to a note, as it's redundant in that context.
*   Convert the reader into a component (`@retainpdf/reader`). Currently, books are loaded from the address bar and page numbers are written to the address bar. The adaptation is a global one, themes are applied to the `<html>` tag, keyboard shortcuts are linked to the window object, and styles are not scoped. This will be changed to a component that accepts book and position parameters, allows specifying the number of books that can be open at once, and uses RetainPDF's reading page component. The behavior will remain the same. The conversion will be done incrementally, with frontend testing at each step. Once complete, each iframe will be replaced with the new component.
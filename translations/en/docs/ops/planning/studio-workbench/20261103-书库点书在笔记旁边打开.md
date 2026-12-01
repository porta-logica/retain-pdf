> English translation of [docs/ops/planning/studio-workbench/20261103-书库点书在笔记旁边打开.md](../../../../../../docs/ops/planning/studio-workbench/20261103-书库点书在笔记旁边打开.md). The Chinese original is authoritative.

# Linking Books to Notes: Opening Books Next to Notes

2026-11-03.

## User Choice

I presented the user with two options:

- **Full-Page View:** The book is the main focus. It's wide and comfortable to read, but notes need to be opened separately, and there are two different ways to read the book.
- **Open Next to Current Note:** The note is the main focus. The book acts as a tag for the current note, but the book only takes up half the screen width. When you quickly browse a book, it will be linked to the current note.

My suggestion was to combine both: open the book next to the note, with an additional "Full-Page View" option on the book tag. The user chose the "combined" option.

## Implementation Details

- **Backend (feat/studio-bridge-open-book):**
  - A new message `open-book` is introduced, passing from RetainPDF to Studio, including `job_id`, `document_id`, `title`, and optionally `page_idx`.
  - The `StudioFeature` now includes `open-book`. Studio wrote this in `hello.features`, and RetainPDF sends it.
  - The description of `open-notes` in the same branch was changed to "Opens the note you are currently writing."
- **RetainPDF:**
  - All "Read this book" actions in the library now use `ReaderNavigation`, including the "Read Along" option on cards and the read button in the details panel.
  - It calculates which task to open. If it's meant to be opened in Studio, and Studio recognizes `open-book`, it passes the book to Studio instead of opening a dedicated reader page (`handOffBook`, which is picked up by `studioEmbed.openBook` in `HomeApp`).
  - Books that are only being viewed (no tasks associated) are still opened in the regular reader.
  - Clicking the card itself still opens the details panel: translation, deletion, and other management functions remain within the panel.
- **Studio:**
  - The `hello.features` section on the library page includes `open-book`, while the book tag next to the note does not. This ensures that the book tag does not initiate opening the book.
  - When it receives the `open-book` message, it returns to the note being edited (creates a new note if none are open). It then opens the book as a tag next to the note, opening to the specified page if available, otherwise opening to the last read page.
- **"Full-Page View" Button:**
  - The button on the far right of the book tagbar: This maximizes the book in the center of the screen and hides the note.  Excerpts taken from the book still go into the note, with a prompt indicating which note they were added to.
  - Clicking the button again (⤡) returns to the side-by-side view. Hiding the book also returns to the side-by-side view.

## Testing

- **RetainPDF Testing:**
  - `ReaderNavigation` passing to Studio: It passes the merged task, including pages. If Studio doesn't recognize it or it's only being viewed, it opens in the regular reader.
  - `open-book` matches the contract. It only passes if a handshake is established and Studio recognizes it.
  - The checklist contains four items.
  - All 1946 items passed.
- **Studio Browser Testing:** Library, open a book -> return to note, book is next to note, opens to the correct page; the book tag doesn't initiate opening the book; "Full-Page View" works as expected.
- **Real-World RetainPDF Test:** Opened "Read Along" from the library, the book opened next to the "Studio Test Folder" note; used the "Full-Page View" button.
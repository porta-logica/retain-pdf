> English translation of [docs/core/frontend/reader-block-edit.md](../../../../../docs/core/frontend/reader-block-edit.md). The Chinese original is authoritative.

# Translation Editing on the Reading Page

2026-11-19.  This feature allows direct editing of the translated text within the text boxes on the reading page, eliminating the need to navigate to the "Quality" section of the book details.  The next step involves integrating AI assistance (e.g., rewriting suggestions, providing multiple options). Currently, this version only supports manual editing and revision history.

## How to Use

2026-11-19.  The "right sidebar" has been replaced with direct editing within the boxes.  When reading, the original text is displayed on the left.  Hovering over a section highlights both the original and translated text.  The original text in the sidebar is redundant and reduces the available screen space.

- **Entering Edit Mode:** Hover over the translated text in a text box and click "Edit," or press the `E` key. This transforms the text into an editable field.  When only the original text is visible, clicking will switch to the corresponding translated text.
- **Large Blocks:**  If the editable text box covers a large portion of the page (at least 300px wide, 72px high), it will expand downwards, potentially overlapping subsequent sections.  Once saved, the box will collapse.
- **Small Blocks (Titles, Single Lines, Inline Formulas):** A zoomed-in box will appear below the text, with a minimum width of 360px.  If the box extends beyond the bottom of the page, it will appear at the top.  A border will outline the original text, indicating which section is being edited.
- **Original Text:** When viewing the original text, it is not displayed (it's only visible on the left).  When viewing only the translated text, a line of the original text is displayed at the top of the box, defaulting to three lines, which can be expanded to show the full line.
- **Formulas:** The editable box displays the original formula syntax (e.g., `$…$`).  A real-time preview of the rendered formula appears below.  The rendering process pauses for 250ms when the mouse is stationary.
- **Toolbar:** The toolbar includes buttons for navigating to the previous and next sections (`Alt+↑/↓`), adding a reason for the edit (optional), viewing the revision history (N), discarding changes (`Esc`), and saving (`⌘/Ctrl+Enter`, or pressing Enter in the reason box).
- **Drafts:** Edits are saved as drafts within the reader. Changes are preserved even when navigating to different sections or pages. Drafts are discarded when changes are canceled or saved.
- **Saving:** Only the translated text is saved. No formatting is preserved.  Saving the editable box collapses it.  The translated text is then overlaid on the corresponding section in the PDF, marked with "Pending Formatting" in the upper-left corner.  This new translation uses the same typesetting and formula rendering as the live translation.  If the changes do not pass the quality check, the box will not be collapsed, and the reason for the rejection will be displayed inline.
- **Re-Formatting:** A button in the bottom-right corner displays "N changes made, not yet formatted in PDF · Re-format." (On narrow screens, it appears above the bottom bar). Clicking this button will trigger a full re-formatting of the entire book, which may take several minutes.
  - During re-formatting: The reading page continues to display the old PDF, and no further edits are allowed.
  - Upon completion (task reaches "succeeded" state): The translated PDF is automatically reloaded.
  - If re-formatting fails: A message will appear in the bottom-right corner, indicating the failure, and all changes will remain.
- **Revision History:** Click "History" to expand the revision history.  New revisions are listed first, with the oldest revision labeled "Initial Translation." Each revision includes the timestamp, source (manual edit, AI assistant, or quality review), and reason. Clicking "Use this version" will re-apply the text from that revision, and a new revision entry will be created.

## Situations Where Editing is Not Possible

- **Tables (2026-11-22):**  The block edit feature only modifies the translated text within the table *descriptions* (the text that appears next to the table). It does not directly edit the HTML (`<table>`) that renders the table itself.  When hovering over a table, the "Edit" button does not appear, pressing `E` will not open the editor, and the "Previous/Next" buttons will skip the table.  Copying and pasting functionality remains available.  Direct editing of table translations will be implemented in a future update.
- **Merged Books (e.g., `merged-…`, created by combining multiple translations page by page):** The backend is read-only for these types of books. An explanation will be provided within the editor, and editing will be enabled once the backend can provide page-level task associations.
- **Books Currently Being Processed (queued, running, including those being re-formatted):** The backend returns a `job_running` status, preventing editing.
- **Directly Opening the Original Text (no associated task):**  The "Edit" option is not available.

## Implementation Details

- **Contract Interfaces:** `ReaderSessionDataPort.translationEdit` (located in `frontend/packages/reader/src/contracts/session.ts`).
  - `resolveOwnerJobId`: When re-formatting, the resulting task does not have its own translation. This function finds the task that *owns* the translation by following the `source_artifact_job_id`.  Read, edit, revision, and re-formatting requests are sent to this owning task; re-formatting requests are sent to the task currently being read.
  - `loadItem`, `revise`, `fetchRevisions`, `rerender`.
- **Host Implementation:** `frontend/web/src/features/reader/domain/translation-edit-port.ts`.
  - `GET/PATCH /jobs/:id/translations/:item_id` (source=user).
  - `data/revisions`:  Filters revisions based on the reading page block number. The backend accepts both three-digit and four-digit block numbers.
  - `retry-stage` render, `create_new_job=false`.
- **Block Numbers:** The reading page uses four-digit block numbers (e.g., `p012-b0005`), while the translation entries may store three-digit numbers or numbers without leading zeros.  Starting on 2026-11-19, the backend accepts any valid format (prioritizing exact matches) when reading, editing, revising, or re-translating entries and returns the exact format stored in the entry.  The frontend directly uses the reading page block number to retrieve the entry and uses the returned `item_id` when saving changes.
- **Pending Edits:** Calculated based on the revision history.  Revisions are only written after the PDF has been successfully formatted (task `timestamps.finished_at`). Each section displays the most recent revision (`pendingEditsFromRevisions`).  Closing and reopening the reading page preserves the pending edits.  Clearing the pending edits requires re-formatting the PDF.
- **Reloading PDF After Re-formatting:**  The `job-status.ts` module's "final state" refresh fence triggers this.  The fence is reset when the task returns to the queued or running state.  Therefore, if a full re-format (re-formatting or quality review) is performed and the task reaches the "succeeded" state, the PDF will be reloaded again.
- **Key Code Components:**
  - `hooks/use-reader-block-edit.ts`: Session state and formatting progress.
  - `pdf/ReaderInlineBlockEditor.tsx`:  The editable text box, rendered within the `PdfPageSlot` and positioned according to `inlineEditLayout`.
  - `components/react-pdf/use-block-editor.ts`:  Loading entries, drafts, saving, and history.
  - `components/react-pdf/ReaderPendingEditsPill.tsx`: The button in the bottom-right corner.
  - `pdf/EditedTranslationOverlay.tsx`: The "Pending Formatting" overlay.
  - `shared/data/block-edit.ts`: Pure functions.
- **Testing:** `frontend/web/tests/reader/reader-block-edit.test.mjs`.
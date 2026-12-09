> English translation of [docs/ops/planning/reader-redesign/20261128-书页选字.md](../../../../../../docs/ops/planning/reader-redesign/20261128-书页选字.md). The Chinese original is authoritative.

# Text Selection Features: Cleaning, Column Locking, Full Formula Selection, Copying, Saving, and Questioning

2026-11-28. The user provided the following feedback:

> Clean up the text selection process for copying and question generation, ensuring proper line breaks and hyphenation in PDF documents;
> When dragging to select text in "compare mode," lock the current column to prevent selection from spanning across columns; change the selection highlight color from yellow (--warn) to a lighter, cooler color;
> Disable the automatic inclusion of the source when AI is enabled during text selection, and add a "Copy + Save + Question" shortcut to the right-click menu and floating toolbar;
> Ensure that inline formulas are displayed correctly during selection.
> (Screenshot: "VNP ⊈ VP" should appear as a solid color block) This would allow for proper selection of formulas.

This contradicts the previous approach implemented on 11-20, which only allowed the browser's default copy functionality for text selection and suppressed any pop-up windows (including the "Ask AI" option).
It also contradicts the approach implemented on 11-27, which automatically carried the selected text to the next question.

## Initial Observations

Examining the paper referenced in the user's screenshot (available locally: VP ≠ VNP Over Every Field) on the actual reading page:

- The text layer provided by pdf.js renders the following characters for formulas:
- `PERM` and `𝑚` (mathematical letter U+1D45A);
- `VNP`, `̸` (U+0338), a space, `⊆`, a space, and `VP`. The negation symbol is placed before the symbol, with a space in between.
- When copied, it results in `VNP̸ ⊆ VP`.
- The backend only provides blocks up to the paragraph level for the reading page, without specific positions for inline formulas (the inline formula boxes from OCR are not being sent to the frontend, and the backend is not within our control to modify).
- Therefore, selecting entire formulas can only be achieved by recognizing them within the text layer.
- **The previous yellow selection area was not functioning as intended:**
- The reading page still loads `pdf_viewer.css`, which is not included in any `@layer`. Its `.textLayer ::selection` (system emphasis color at 25%) overrides all layered styles, resulting in the user consistently seeing a light blue highlight.
- The text boxes overlap, creating darker areas where they overlap, which is particularly noticeable in formulas (e.g., the overlapping of `̸`, a space, and `⊆`).

## Actions Taken

**Cleaning the Selected Text:** The `cleanPdfSelectionText` function in `shared/content/selection-text.ts` has been modified.

- Line breaks are handled by adding hyphens to letters and capitalizing the beginning of the next line, removing the hyphen. Hyphens are retained for capital letters and numbers.
- Other line breaks are replaced with a single space, without adding spaces around Chinese and Japanese characters. Empty lines indicate paragraph breaks and retain a single line break.
- Soft hyphens are removed.
- Characters in the mathematical letter set and ligatures (ﬁ) are converted to NFKC. Other characters remain unchanged, and full-width characters and Chinese punctuation are not affected.
- Negation symbols: First, NFC is applied (e.g., `≠` becomes `≠`). Remaining negation symbols placed before other symbols are moved to the end and merged with the preceding symbol, with a space inserted between them (e.g., `VNP̸ ⊆` becomes `VNP ⊈`).
- This cleaning process is used in three places:
- Copying: Replaces the text in the clipboard during the `copy` event. Both ⌘C and the floating toolbar use this function.
- Question generation: Used in `ask/anchor.ts` to retrieve the selected text.
- Saving.

**The Text Selection Layer:** The `ReaderSelectionLayer` draws the selection area within the page area.

- **Selection Bar:** When pressed, the root node writes `data-select-pane`, and the text layer uses `user-select: none` (in `selection.css`). When released, this effect is removed.
- **Selecting Entire Formulas:** `formulaRunAt`.
- This refers to a sequence of text segments within a line. At least one segment must contain mathematical symbols (mathematical letters, Greek letters, operators, arrows, superscripts and subscripts, grouping symbols). Short segments between these mathematical segments are also considered part of the selection: these can be blank spaces, or words consisting of no more than 6 characters and containing no more than three lowercase letters.
- If the selection starts or ends within such a sequence, the entire sequence is selected.
- Segments that consist only of plain text and contain no mathematical symbols (like "VP" in the main text) are not considered.
- **Custom Selection Area:**
- The browser's layer within the text layer is set to transparent using `!important` to override the layered `pdf_viewer.css`.
- Each character frame within the selection area is cropped to the visible portion within its column and then merged into a colored bar (`mergeSelectionRects`).
- Overlapping areas exceeding half of their height are considered part of the same line. The line height is determined by the tallest frame in that line (≥ 75% of the maximum height). Small frames for superscripts and subscripts do not increase the line height.
- Lines are drawn separately if they are separated by more than two line heights (in a two-column layout). Only segments containing spaces are not drawn.
- The color is a light, cool color: `rgba(64, 140, 230, 0.24)`; it's slightly brighter in dark-themed documents.
- **Floating Bar:** This bar appears when a user presses and releases the mouse button while selecting text on a page. It appears above the selected text; if the space above is insufficient (56px), it appears below the last line of the selection.
- Buttons: Copy, Favorite, Ask a Question.
- "Ask a Question" is an item in the expanded right-click menu, marked with `inSelectionBar` (indicating it's displayed on the floating bar). The "Ask about this" option in the question extension is labeled "Ask a Question".
- It scrolls along with the selection; pressing `Esc` hides it, but the selection remains.
- **Right-Click Menu:** When selecting text on a page, the top of the right-click menu contains "Copy" and "Favorite this section," followed by extensions like "Ask about this section" and "Crop and ask."

**Favorites:** Defined in `shared/state/reader-favorites.ts` and used by `use-reader-favorites`.

- These are stored in the local `localStorage` of the user's device, within the same scope as bookmarks.
- New favorites are added to the top of the list. Duplicates within the same page and section are not added. The maximum number of favorites is 500, with a maximum of 2000 characters per favorite.
- The star icon in the lower-left corner (previously displaying "Still working on this" until the morning of 11-28) is now a list: truncated lines, a gray page number. Clicking a line navigates to that page; hovering over a line displays an "x" for deletion.
- The star icon is filled in when favorites are added.

**Ask a Question:** The code that listens for `selectionchange` in `use-reader-ask` has been removed, along with the "Replace this section / Add another section" option (`contextOffer`) from 11-27.

- The `AskContextOffer` on the question window side is a general capability provided by the `@retainpdf/ask` package and should be retained. The reader page no longer passes this data.

## Measurements (the document, VP ≠ VNP, 1440x900)

- Drag "VNP" to the middle of "⊆", release the mouse button to expand to the entire string `VNP ⊆ VP`.
- Draw a colored bar of size 62x18, covering the entire area, including the horizontal line above VP.
- The browser's selection area is transparent (`getComputedStyle(span, "::selection")` returns `rgba(0,0,0,0)`).
- Copy:
- The "Copy" function of the floating bar copies `VNP ⊈ VP` to the clipboard.
- Copying a multi-line text "metic cir-\ncuits; Valiant" using ⌘C results in `metic circuits; Valiant` in the clipboard.
- Bookmark: Saves to the local machine, listing "VNP ⊈ VP · p.2" in the star icon at the bottom left.
- Right-click: Copy (⌘C), bookmark this section, ask about this section?, select a section and ask about it.
- The "Ask" function in the floating bar opens a question window, indicating the source as "Page 2 · 1.1. Results · Selected 8 characters".
- When comparing, drag from the original column to the translation column: The selected text remains within the original column, and the lock disappears when the mouse button is released.
- No errors on the page.

## Not implemented

- In pdf.js, some text frames are larger than the characters they contain: It expands the entire line based on the width specified in the PDF, for example, the frame for "cir-" in the line where words are hyphenated is 37px wider than the character itself, and the colored bar extends accordingly.
- The browser's own selection area also exhibits this behavior; it is not possible to obtain the borders of each character within the text layer.
- Formulas are recognized based on character shapes. Characters like `\`, which use the same font as the main text, are only considered part of a formula if they are within mathematical symbols.
- To achieve accuracy, the backend needs to send the inline formula boxes from the OCR process to the reading page.

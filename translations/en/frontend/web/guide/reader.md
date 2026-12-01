> English translation of [frontend/web/guide/reader.md](../../../../../frontend/web/guide/reader.md). The Chinese original is authoritative.

# Reading and Editing Translations

Click on the book details to open the reading view. ![Compare Reading](../../../../../frontend/web/guide/icons/read-compare.svg) **Open in Compare Mode.**

| What You Want To Do | How To Do It |
| --- | --- |
| View only the original text, the translation, or both | Use the three switches at the top, or press `1`, `2`, or `3`. |
| Search for a word in the book | Click the ![Search](../../../../../frontend/web/guide/icons/search.svg) icon at the bottom, or press `⌘F` / `Ctrl+F`. |
| Bookmark a page | Click the ![Bookmark](../../../../../frontend/web/guide/icons/bookmark.svg) icon at the bottom. |
| Copy a section | Hover over the section and click the ![Copy](../../../../../frontend/web/guide/icons/copy.svg) icon. |
| Edit a section of the translation | Hover over the translated section and click the ![Edit](../../../../../frontend/web/guide/icons/edit.svg) icon (or press `E`). After editing, click "Save", then click "Reflow" in the bottom right corner. |
| View the text version (Markdown) | Click the ![Tools](../../../../../frontend/web/guide/icons/grid.svg) icon in the bottom right corner and select "Markdown". |
| Add annotations | Click the ![Tools](../../../../../frontend/web/guide/icons/grid.svg) icon in the bottom right corner and select "Pen" (or press `P`). |
| Download the PDF | Click the ![Download](../../../../../frontend/web/guide/icons/download.svg) icon in the top right corner. |
| View all keyboard shortcuts | Press `H`. |

<details>
<summary>Detailed Instructions</summary>

## Opening the Reading Page

In the library, click on a book to open its details page ([Book Details](book-detail.md)). There are two buttons on the left:

* **Compare Mode:** View the original text and the translation side-by-side. If a book only has the original text (OCR) and no translation, this button will say "View OCR". Books that haven't been processed yet will say "View Original Text".
* **View Original:** View the original PDF only.

While a book is being translated, the "Progress" page has a "Live Translation" button. This allows you to see the translated sections page by page on top of the original text, even before the entire translation is complete. See the last section of this chapter for more details.

## Original, Compare, and Translation Modes

At the top of the reading page, there are three switches:

| Mode | What it Displays | Shortcut |
| --- | --- | --- |
| Original | Displays the original PDF only | `1` |
| Compare | Displays the original text on the left and the translation on the right, with synchronized page turning. | `2` |
| Translation | Displays the translated PDF only | `3` |

If a book doesn't have a translation, the "Compare" and "Translation" options will be grayed out. On mobile devices with smaller screens, it defaults to opening in "Translation" mode.

Each book remembers your page, zoom level, and mode, so you can pick up where you left off next time.

## Bottom Toolbar

From left to right:

* **Page Number:** Displays the "current page / total pages". Click to enter a page number and jump to that page.
* **Search** (magnifying glass, `⌘F` / `Ctrl+F`): Searches both the original text and the translation. Matches are highlighted on the page, and pressing Enter jumps to the next match.
* **Bookmark:** Adds or removes a bookmark from the current page. Clicking on a bookmark will jump to that page.
* **Pending Review** (triangle warning icon with a number): Lists the sections that need your review in this translation, grouped by "Not Translated / Content Issue / Layout Issue". Clicking on a section will jump to it. Press `N` to go to the next section, and `Shift+N` to go to the previous section. This button is not displayed for books that don't require review.
* **Zoom:** Use the "−" and "+" buttons to zoom in and out. Click the percentage to restore the default zoom level.
* **Keyboard Shortcuts** (keyboard icon, `H` or `?`): Displays a list of all keyboard shortcuts.

The toolbar automatically hides when you scroll down and reappears when you scroll back up or move the mouse to the bottom of the window.

## Top Buttons

* **Table of Contents** (top left): Lists the recognized headings in the book. Clicking on a heading will jump to that section, and it will also indicate which section you are currently reading.
* **Download** (top right): Downloads the "Original PDF", "Compare PDF", and "Translation PDF". Grayed-out items are not yet available for download, with a reason listed below.
* **Close** (top right): Returns to the library.

## Right-Side Tools Menu

Click the grid icon in the bottom right corner to expand the tools menu:

* **Markdown:** Opens the text version of the book on the right side, preserving formulas and images.
    * You can switch between "Translation / Original / Bilingual".
    * Clicking on a section in the panel will jump to the corresponding section in the PDF. Hovering over a section in the PDF will highlight the corresponding section in the panel.
    * The panel has a search bar and a table of contents.
    * Click "Markdown" again or press `Esc` to close the panel.
* **Pen:** Allows you to draw lines and add annotations to the pages.
    * You can choose from a pen, highlighter, and eraser, with colors available in red, black, green, and yellow.
    * You can also select a pen and color by right-clicking on the page. This also allows you to clear all annotations on the page.
    * Use `⌘Z` / `Ctrl+Z` to undo, and `Esc` to exit the pen tool.
    * Annotations are only saved on the computer you are using. Annotations made on the original text section only appear in the original text section, and annotations made on the translation section only appear in the translation section.
* **Compare Versions:** This option is available only for books that have been translated twice or more and allows you to compare the different translations (see "Comparing Two Translations" below).

## Copying and Editing Translations

When you hover over a section, both the original text and the translation will be highlighted. You'll see the following options:

* **Copy:** Copies the original text or the translation; formulas will be copied as LaTeX.
* **Edit this Translation** (pen icon, only appears in the translation section, shortcut `E`): Converts the section into an editable text box.

In the editable text box:

* If there are formulas, a preview will be displayed below.
* "Previous Section" and "Next Section" (`Alt+↑` / `Alt+↓`) allow you to continue editing the adjacent sections.
* The "Reason" field is optional but helps keep track of your changes in the revision history.
* Click "Save" (`⌘Enter` / `Ctrl+Enter`) to save, or `Esc` to cancel.

You can edit the main text and formulas, but not tables. You also cannot edit the text if the book is still being translated or formatted. You will need to wait until the process is complete.

### Reflowing After Editing

After saving, the edited section will be marked as "Pending Reflow". A message will appear in the bottom right corner indicating how many sections have been edited but not yet reflowed into the PDF. Click the "Reflow" button next to the message. This will update the translation PDF automatically, which may take a few minutes for larger books.

### What if I Made a Mistake?

The editable text box has a revision history button (clock icon with a number). Clicking on this opens a list of all versions of the section, showing the timestamp, source (initial translation / manual edit / proofread), and reason for each change. To revert to a previous version, click "Use this version" next to the version you want.

## Comparing Two Translations

If a book has been translated twice or more using different models or settings, you can compare the translations:

1. Click the "Compare Versions" option in the tools menu (grid icon in the bottom right corner).
2. Select one version to display on the left. The version you are currently reading will be displayed on the right.
3. Compare the sections side-by-side.
4. If you prefer the version on the left, click "Use this version" and the book will default to displaying that version.
5. Click "Exit Comparison" to return to the original text, with the left side displaying the original text.

## Viewing Live Translations While a Book is Being Translated

When opening the reading page for a book that is still being translated, the translated sections will be displayed on top of the original text:

* The right side of the tab will show "Translated N / Total Pages". Click this to switch between the translation and the original text.
* "Jump to Latest" will take you to the page that has just been translated. The pages may not be in order, so this is not necessarily the last page.
* If you scroll to a page that hasn't been translated yet, a message will appear at the top of the page indicating that "This page has not been translated yet". The translation will appear automatically when it is ready. If an entire page is not yet translated, a message will appear that says "OCR is in progress. The translation will appear page by page".
* Once the translation is complete, the overlay will disappear, and a message will appear at the top that says "Translation Complete · View Comparison". Click this to view the final translation side-by-side with the original text.

## Keyboard Shortcuts

| Action | Key |
| --- | --- |
| Next page / Previous page | `J` `↓` `PgDn` / `K` `↑` `PgUp` |
| First page / Last page | `Home` / `End` |
| Zoom in / Zoom out / Reset zoom | `+` / `−` / `0` |
| Original / Compare / Translation | `1` / `2` / `3` |
| Search in the book | `⌘F` / `Ctrl+F` |
| Next match / Previous match | `Enter` / `Shift+Enter` |
| Next pending section / Previous pending section | `N` / `Shift+N` |
| Edit the section you are hovering over | `E` |
| Previous section / Next section | `Alt+↑` / `Alt+↓` |
| Save changes | `⌘Enter` / `Ctrl+Enter` |
| Pen tool | `P`, `Esc` to exit |
| Show keyboard shortcuts | `H` or `?` |

These shortcuts will not work when the cursor is in an input field.
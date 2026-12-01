> English translation of [frontend/web/guide/library.md](../../../../../frontend/web/guide/library.md). The Chinese original is authoritative.

# Library

![Library](../../../../../frontend/web/guide/images/library/library.jpg)

When you open the software, you'll see the library. Tap on a book to open its [details](book-detail.md).

| What you want to do | Tap here |
|---|---|
| Process multiple books at once | Top right ![Batch](../../../../../frontend/web/guide/icons/batch.svg) **Batch** operation. Check the boxes and then choose "Add to Collection" or "Delete". |
| View only books that have been translated / failed | ![Filter](../../../../../frontend/web/guide/icons/filter.svg) **Filter** |
| Change the sorting order | **Sort by** dropdown menu |
| Switch between grid view and list view | Top right ![Grid](../../../../../frontend/web/guide/icons/grid.svg) |
| Search for a book or a phrase within a book | Bottom ![Search](../../../../../frontend/web/guide/icons/search.svg) Search bar |
| Group books | Top ![Collections](../../../../../frontend/web/guide/icons/collections.svg) [Collections](collections.md) |

Books with "Archived" written in the top right corner of the cover are books that have been added but not yet translated.

<details>
<summary>Detailed Explanation</summary>

When you open the software, you'll see the library, where all the books you've added are stored.

## Book Cards

Tap on a book card to open the book's [details](book-detail.md).

The icons in the top right corner of the card indicate the following:

| Icon | Meaning |
|---|---|
| Archived | The book has been added to the library but has not been recognized or translated. |
| OCR Complete | The book has been recognized but not translated. |
| Failed | The last processing attempt failed. |
| Translation Failed | The translation attempt failed, but the previous translation is still available. |
| Cancelled | The processing was cancelled by you. |

Books that have been successfully translated do not have any of these icons. Books that are currently being processed will have a spinning indicator in the center of the cover.

## Toolbar

The toolbar at the top right of the bookshelf, from left to right:

- **Batch:** Enters multi-selection mode. Tapping a card will select it. You can "Select All Loaded" to select all loaded books, then choose to "Add to Collection" or "Delete" the selected books. Tap "Cancel" to exit.
- **Filter:** Filters the books based on their processing status: All / Only Archived / Only OCR'd / Translated / Processing / Failed. "Only Archived" shows only the books marked as "Archived".
- **Sort by:** Allows you to sort the books by "Recently Updated", "Recently Uploaded", "Recently Read", or "Title".
- **Grid / List:** Switches between a grid view of the book covers and a list view.

## Search

The search bar in the middle of the bottom bar allows you to search for book titles, filenames, tasks, and dates. After entering a search term:

- Only books that match the search term will be displayed.
- A search panel will appear at the top, divided into two sections:
  - "Full Text Matches": Shows where the search term appears in the book's text, indicating the page number. Tapping a result will open it directly in the reading view.
  - "Documents": Shows books where the title or filename matches the search term. Tapping a result will open it in the reading view. The reading status (unread, currently reading, completed) can be toggled by tapping it.
- You can further filter the results within the panel based on reading status.

## Collections

By tapping "Collections" at the top of the bookshelf, you can group books together (see [Collections](collections.md)).

</details>
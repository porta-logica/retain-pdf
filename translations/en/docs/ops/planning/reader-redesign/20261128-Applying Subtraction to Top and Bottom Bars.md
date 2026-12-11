> English translation of [docs/ops/planning/reader-redesign/20261128-顶栏底栏做减法.md](../../../../../../docs/ops/planning/reader-redesign/20261128-顶栏底栏做减法.md). The Chinese original is authoritative.

# Subtraction for Top and Bottom Bars

2026-11-28. User: "The layout is mostly correct. Now, we need to remove unnecessary icons, ensure symmetry, and perform some subtractions." (4 points)

## 1. Original Text / Comparison / Translation - Only Text

Remove the icons in front of the three tabs in `ReaderWorkspaceTabs` (FileText, Columns2, Languages) by 14px on both sides.
Previously, on narrow screens, these icons would be hidden. Now that's not possible, so we're reducing the padding to 9px on both sides.

## 2. Consolidate the Right Side of the Top Bar, Remove the Comparison Version, and Add the Book Title

- Move "Comparison Version" to a capsule next to "Comparison" (▾, the new location for the contribution table, `place: "compare"`) in `ReaderWorkspaceTabs`'s `compareExtra`. This opens a version list when clicked; it's only visible when there's more than one translation. Selecting a version will switch to the comparison view. The user chose to keep it there (rather than putting it in a secondary menu) because comparison is essentially a different view of the original text, and it's best located near "Comparison."
- Only "Ask / Markdown" remains on the right, grouped in a light gray capsule (same border, background, rounded corners, and capsule style as the top tabs, with a slightly darker shadow).
- The download icon is on the far right (the ▾ next to it has been removed; clicking it still opens the PDF options).
- **Reason for not displaying the book title:** The backend job details (`GET /jobs/:id`) don't include the book title at the top level. The book title is in `book_summary.title` (the name displayed in the library).
- The frontend `pickDisplayTitle` only reads `title`, `display_name`, `source_file_name`, and `book_summary.source_file_name`.
- `source_file_name` is only available for jobs with upload records. Jobs that are re-rendered or re-run don't have a book title in the top bar. Now, we'll read `book_summary.title` (the backend fills this in with the job number if there's no title, but it's filtered out by `isJobIdLikeTitle`). In demo mode, the book title is always displayed, so it wasn't visible before.

## 3. Equal Density on the Left and Right of the Bottom Bar

- The right side is changed to "● Brush ▾", "Screenshot", "?": A small circle representing the current brush color is placed in front of the brush icon (a new field in the contribution table, `mark`), positioned within the icon.
- "Screenshot" is a light 14px icon, and both icons have gray text (matching the "Bookmarks" and "Favorites" icons on the left: height 26, icon 14, text 12, weight 500).
- The keyboard shortcut explanation has been changed from a keyboard icon to a light "?" character, and the vertical line has been removed.
- On narrow screens (≤ 900), the text is hidden, and only the circles and icons remain.

## 4. The Table of Contents No Longer Jumps to the Left Edge of the Book Page

Remove the hard-coded jump (`left: 48px`) in `toc-minimap.css` that moves the table of contents scroll container when the table of contents is present. The horizontal line now floats directly on the left edge of the entire reading area background.
In comparison mode, when the book page is aligned to the edge, the horizontal line will be on the blank space to the left of the page, as the user prefers.

## Measurements (Demo Mode 1440x900)

- The tabs "Original," "Comparison," and Translation have no icons.
- The right-side capsule is 1212-1386 wide and 36 high, containing "Ask" and "Markdown."
- The download icon is 1396-1428 wide.
- On the right of the bottom bar: "Brush Screenshot ?", the small circle is the color of the red brush (rgb(255, 59, 48)).
- The book page scroll container starts at 0 and fills the entire width.
- In demo mode, there is only one translation, so the ▾ next to "Comparison" does not appear (this was measured in component testing and only appears when there are two versions).

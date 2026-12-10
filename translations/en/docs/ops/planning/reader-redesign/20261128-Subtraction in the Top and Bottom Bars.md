> English translation of [docs/ops/planning/reader-redesign/20261128-顶栏底栏做减法.md](../../../../../../docs/ops/planning/reader-redesign/20261128-顶栏底栏做减法.md). The Chinese original is authoritative.

# Subtraction for Top and Bottom Bars

2026-11-28. User: "The layout is almost right. Now, just need to do some subtraction, remove unnecessary icons, and improve the symmetry." (4 points)

## 1. Original Text / Comparison / Translation: Only Text

Remove the icons in front of the three tabs (FileText, Columns2, Languages) in `ReaderWorkspaceTabs` (14px on each side).
Previously, on narrow screens, these icons would disappear, but now they can't be hidden. Instead, reduce the spacing on both sides to 9px.

## 2. Consolidate the Right Side of the Top Bar, Remove the Comparison Version, and Add the Book Title

- Move "Comparison Version" to a capsule next to "Comparison" (▾, the new location for the contribution list, `place: "compare"`, `ReaderWorkspaceTabs`'s `compareExtra`). Clicking it will display a version list; this only appears when there is more than one translation. Selecting a version will switch to the comparison view. The user chose to keep the comparison version in this location instead of merging it into a secondary menu because comparison is a form of comparison, and it's best to keep it close to the "Comparison" button.
- Only "Ask / Markdown" remains on the right, grouped in a light gray capsule (same border, background color, rounded corners, and capsule style as the middle tabs, with a slightly shaded background for the active state).
- The download icon (without the ▾, which displays the three PDF options when clicked) is located at the far right.
- **Reason for not displaying the book title:** The backend job details (`GET /jobs/:id`) do not include the book title in the top level. The book title is located in `book_summary.title` (the name displayed in the library).
- The frontend `pickDisplayTitle` only reads `title`, `display_name`, `source_file_name`, and `book_summary.source_file_name`.
- `source_file_name` is only available for jobs that have upload records. Therefore, jobs that are re-rendered or re-run will not have a book title in the top bar. Currently, the code should read `book_summary.title`. (If the backend doesn't provide a title, it defaults to the job number, which is filtered out by `isJobIdLikeTitle`). The demo mode always displays the book title, so it was not visible in the demo previously.

## 3. Equal Density on the Left and Right of the Bottom Bar

- Change the right side to "● Pen ▾", "Screenshot", "?": A small circle representing the current pen color is placed in front of the "Pen" icon (a new field in the contribution list, `mark`), positioned where the icon would be.
- "Screenshot" is a light icon (14px), and both icons are in gray text (same style as "Bookmarks" and "Favorites" on the left: height 26, icon 14, text 12, 500).
- The shortcut key explanation is changed from a keyboard icon to a light "?" icon, and the vertical line is removed.
- On narrow screens (≤ 900), the text is hidden, and only the circle and icon remain.

## 4. Table of Contents No Longer Cuts into the Book Page on the Left

Remove the hard-coded left margin (48px) for the table of contents scrolling container (`toc-minimap.css`) when the table of contents is present (added in the previous step). The horizontal line now floats directly on the left edge of the entire reading area.
In comparison mode, the horizontal line should appear on the left margin of the book page, which is what the user wants.

## Measurements (Demo Mode 1440x900)

- The tabs "Original Text", "Comparison", and Translation have no icons.
- The right capsule is 1212-1386 wide and 36 high, containing "Ask" and "Markdown".
- The download icon is 1396-1428.
- On the right of the bottom bar: "Pen Screenshot ?", the small circle is red (rgb(255, 59, 48)).
- The book page scrolling container starts at 0 and spans the full width.
- In demo mode, there is only one translation, so the ▾ after "Comparison" does not appear (this was tested in the component tests and only appears when there are two versions).

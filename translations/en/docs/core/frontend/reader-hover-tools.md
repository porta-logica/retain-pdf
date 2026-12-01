> English translation of [docs/core/frontend/reader-hover-tools.md](../../../../../docs/core/frontend/reader-hover-tools.md). The Chinese original is authoritative.

# Reading Page: Where to Place the "Edit" and "Copy" Hover Options

2026-11-20.  User comment: "Design an algorithm to place the 'Edit' and 'Copy' options outside the reading area so they don't obstruct the text."
Previously, if the left and right margins were less than 64px (for double-column papers or narrow margins), the options were placed in the top-right corner of the box, directly over the first line of text.

## Approach: Candidate Positions + Collision Detection

The code is located in `packages/reader/src/pdf/hover-tools-placement.ts` (a pure function: `placeHoverTools`).

The algorithm lists possible locations for the toolbar in sequence. For each location, it calculates the actual area occupied by the toolbar. The "Edit" and "Copy" options are displayed only as icons (2026-11-20 User: "It would be better to use icons for everything").
One possible size: 28x52 pixels for vertical arrangement, 52x24 pixels for horizontal arrangement.

1. To the right and left of the box (vertical arrangement).
2. Above the box (single row).
3. Below the box (single row).
4. Extending a few pixels beyond the margin (leaving an 8px margin outside the page to avoid horizontal scrolling).
5. At the end of a paragraph: The toolbar is placed in the empty space to the right of the last line of text within the box, provided that the entire toolbar and the text within the box do not overlap.

Then, the algorithm compares these locations to the content on the page:

- First round: Outside the box, not overlapping any text, and not entering the area of any other block. The first suitable location is used.
- Second round: Outside the box, but as long as it doesn't overlap any text (it can be within the blank space of another block).
- Third round: At the end of a paragraph.
- If none of the above are suitable: The location that overlaps the fewest characters is selected (calculated by area).

"Text" refers to the text layer (`.textLayer span`), not just the area of a block. Headers, footers, and page numbers are not within any block. Translations often overflow the original text block.
Vertical page numbers (tall and narrow, such as "Downloaded from...") are not considered text. When viewing at a reduced size, a single line of text may be shorter than the toolbar, so the algorithm must check the entire toolbar against the end of the line, not just whether the rightmost space is empty.

## Other Considerations

- The names of the buttons are used in the hover tooltip and screen reader. "Edited several times" is written in the tooltip for the "Edit" option (originally a separate small label). The "Copy" success icon changes to a checkmark, and the failure icon changes to an "X".
- When the toolbar is located above or below the box, the mouse cursor remains within the same frame (`inHoverToolsZone`) when hovering over the toolbar area, and the cursor will not initially intersect with other blocks when moving diagonally.
- Testing: The development team used a stack to hover over every block on a page and record where it was placed and whether it overlapped any text in that block. For a standard size (1440px width) paper, there are 33 blocks, and for a book, there are 8 blocks.
  All were placed outside the box, and none overlapped any text. For a narrower width (820px, reduced to 50%), there are 95 blocks, and none overlapped any text. When the space between the columns is reduced to just a few pixels, the third round (choosing the location with the least overlap) is used.
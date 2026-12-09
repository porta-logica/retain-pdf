> English translation of [docs/ops/planning/reader-redesign/20261128-两条栏只用图标.md](../../../../../../docs/ops/planning/reader-redesign/20261128-两条栏只用图标.md). The Chinese original is authoritative.

# Two bars with only icons

2026-11-28. After "subtraction between top and bottom bars," the user said: "I think we should add those three icons back to the top, and remove the text. The biggest problem right now is that the icons on the left and right sides aren't merge."
When asked what kind of "not merge" they meant, they selected all four options: inconsistent use of text vs. no text, different sizes and thicknesses, inappropriate icon selection, and the same issue on the left and right sides of the bottom bar.

## Established rules

- **Only icons in the top and bottom bars**, with the name in the `aria-label` and hover `title`. Numbers like page number, zoom percentage, and number of changes to be made remain as text.
- The words "Back" and "Download" were originally only for screen readers, so they are kept.
- **One size and one line width**: `src/components/react-pdf/bar-icon.ts` has `BAR_ICON = { size: 16, strokeWidth: 1.75 }`.
▾ Use `BAR_CARET` (12). Previously, there was a mix of 14/15/17/18px sizes and line widths of 2/2.1/2.15/2.2/2.25, along with two hand-drawn SVGs (bookmark and dark mode).
Testing: Both bars use `{...BAR_ICON}`, and the size is no longer specified manually.

## Icons used for each

| Position | Button | Previously | Now (lucide) |
|---|---|---|---|
| Top left | Back | ChevronLeft 18 | ChevronLeft |
| Top left | Search (left bar) | Search 14 + "Search" | Search (number of changes to be made will be added later) |
| Top center | Original / Comparison / Translation | Only text in the previous step | FileText / Columns2 / Languages (added back, text removed) |
| Top right | Ask a question | MessageCircleQuestion + text | MessageCircle (the question mark bubble clashes with the help question mark) |
| Top right | Markdown | Hand-drawn "M↓" box + text | BookText (text version of this book) |
| Top right | Download | Download 15 | Download |
| Bottom left | Bookmark | Hand-drawn SVG 14 + text | Bookmark (filled version) |
| Bottom left | Favorite | Star 14 + text | Star |
| Bottom center | Dark mode | Hand-drawn semi-black circle 14 | Contrast |
| Bottom center | Zoom out / Zoom in | Minus / Plus 14 | Minus / Plus |
| Bottom right | Pen | Colored dot + text | PenLine, with a 6px dot of the current pen color in the lower right corner (a single dot doesn't look like a pen) |
| Bottom right | Screenshot | Crop 14 + text | Scan (viewfinder; Crop means "crop") |
| Bottom right | Shortcut explanation | "?" text | CircleHelp |

The icons in the top bar (real-time translation, jump to the latest page, view comparison after completion) and the three types of PDF in the download menu are also changed to the same size and line width.
The hand-drawn `MarkdownIcon.tsx` is no longer used, so it will be deleted.

## Measured values (demo mode 1440x900)

All 20 visible icons in the two bars are 16px with a line width of 1.75. The top bar only has the title text, and the bottom bar only has "1/4" and "50%".

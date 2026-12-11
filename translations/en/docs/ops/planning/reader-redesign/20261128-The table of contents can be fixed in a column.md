> English translation of [docs/ops/planning/reader-redesign/20261128-目录可以固定成一栏.md](../../../../../../docs/ops/planning/reader-redesign/20261128-目录可以固定成一栏.md). The Chinese original is authoritative.

# Directory can be fixed to a column (2026-11-28)

User: "Add a 'pin' button to the directory pop-up on the left side, so it can be fixed to the left."

Then, [move the top bar to the right edge of the page area](20261128-Move%20the%20top%20banner%20to%20the%20right%20edge%20of%20the%20page.md): The "Directory" button on the top bar in the previous version only kept the pop-up card open, and the card still covered the left side of the page. This time, it is truly fixed to the left.

## What was done

- Added a line of text at the top of the directory card: "Directory" on the left, and a pin icon ( `Pin` / `PinOff` for "fixed to the left" / "unfixed") on the right.
- The pin icon and the "Directory" button on the top bar are **the same switch** (`tocPinned`, held by the reader).
- When the screen is wide enough (≥ 900px, and uses the same line as the left column with `finderState.pinned`), fixed means it occupies one column on the far left of the central workspace (`nav.reader-toc-dock`, 248px, with a paper-like background and a line on the right, similar to the left column). The page area shifts to the right, and the short horizontal line at the left edge of the page area is not drawn. This also takes into account whether it fits (`compareFitsStage(..., sideDocked || leftDocked || tocDocked)`).
- On a narrow screen, fixing only means the card remains open (floating above the page area), and you can close it with `Esc` – it doesn't occupy a column to avoid the page area being too narrow.
- The directory column and the left column (search / bookmarks / to be modified) can be open simultaneously: the directory is on the far left, and the left column is to its right.
- The fixing status is only remembered for the current session, not persistently: As of 11-28, when the left column is fixed, the directory is fixed as well.

## Verification

Demo mode 1440×900: There is a pin icon in the upper right corner of the card when hovering. After clicking, the directory column is 0-248, the page area starts from 248, the short horizontal line disappears, and the "Directory" button on the top bar is pressed. Clicking "4 Limitations" goes to 4/4, and the column is still there. Opening the left column: the directory is 0-248, the left column is 248-496. After unfixing with the pin icon, the page area returns to 0-1440, and the short horizontal line reappears. On a narrow screen (760), fixing does not occupy a column, and the card remains open.

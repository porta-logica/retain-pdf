> English translation of [docs/ops/planning/reader-redesign/20261129-提问窗第二批：多段出处和定位.md](../../../../../../docs/ops/planning/reader-redesign/20261129-提问窗第二批：多段出处和定位.md). The Chinese original is authoritative.

# Question Window, Second Batch: Multiple Citations, Citation Management, Question Mark Positioning

2026-11-29, Following the suggestions from the user's perspective after the [three buttons on the question window input field](20261129-Question%20Input%20Field%20with%20Three%20Buttons.md), the user chose to implement all of them. This is the second batch of changes.

## "Replace this section / Add another section" Functionality

- The `ContextOfferBar` component and the `extras` (maximum of two additional sections) remain. The feature that automatically added citations during character selection (user: "Disable AI, selectionchange automatically inserts citations") was removed on 11-28, along with the associated question.
- This time, only the user-initiated actions are implemented: When a section is already included, clicking the selection bar's "Ask" button, right-clicking "Ask this section," or pressing the question mark (?) key (`use-reader-ask.tsx`'s `openAsk` function).
- Instead of directly replacing the existing section, a prompt appears above the input field: "Replace this section / Add another section."
- Clicking the same section again will not trigger a question (`sameSpot`).
- The `selectionchange` event is ignored, and the tests remain unchanged. The `setOffer(anchor)` function is only allowed within the `openAsk` function.
- On a real device (828df8): Selecting the first section and pressing ?, then selecting the second section and pressing ?, displays: "You have selected Page 1, 70 characters. Replace this section / Add another section." Clicking "Add another section" results in the citation being displayed as: "Page 1, 1 Introduction + another section on the same page."

## Tightening the Input Field Area

- Previously, the citation, quote, "replace / add," and frequently asked questions were stacked vertically. Now, they are grouped within a `.ask-composer-bars` container (`answer-quote.tsx`'s `ComposerBars`):
- Citations and quotes are displayed in capsules and are arranged side-by-side if there is enough space.
- When a quoted section is expanded, it occupies the entire row.
- "Replace / Add" occupies one row.
- The frequently asked questions are displayed in a single row and are scrollable horizontally if they don't fit.

## Question Mark Positioning and Navigation

- Previously, clicking the question mark (?) in the main dialog only opened the main dialog. Now:
- `use-ask-conversation.ts` includes `locate(library number)`: If the specified section is not found, it searches backward, up to a maximum of 20 pages. It then returns the section's number within the window (the numbers of the sections being asked about in this case are different).
- `load` immediately stores the loaded content in `viewRef` without waiting for a re-render, allowing the loop for backward scrolling to immediately display the new page.
- The question window includes `focusMessage` (`focus-message.ts`): It searches for `[data-message-id]`, scrolls to the middle of the message, and flashes it (`data-ask-flash`). If the newly added message cannot be found, it continues searching every frame for a maximum of 1.5 seconds.
- This book's first page does not have a question mark. On a real device, clicking the question mark does not work. The unit test is fixed to: "Find and scroll, flash; if not rendered yet, do not scroll, scroll after rendering."

## Miscellaneous

- `AskWindow.tsx` must be within 380 lines: The KaTeX stylesheet code is moved to `katex-link.ts`, and the agent switching prompt is moved to `switch-note.tsx`.

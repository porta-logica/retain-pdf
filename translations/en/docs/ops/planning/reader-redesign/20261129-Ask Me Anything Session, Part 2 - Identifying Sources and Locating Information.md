> English translation of [docs/ops/planning/reader-redesign/20261129-提问窗第二批：多段出处和定位.md](../../../../../../docs/ops/planning/reader-redesign/20261129-提问窗第二批：多段出处和定位.md). The Chinese original is authoritative.

# Question Window, Batch 2: Multiple Citations, Citation Tightening, "?" Button Positioning

2026-11-29. Following the suggestions from the user perspective provided after the [three buttons in the question window input box](20261129-Question%20Input%20Field%20with%20Three%20Buttons.md), the user chose to implement all of them. This is the second batch of changes.

## "Replace with this section / Add another section" Functionality

- The `ContextOfferBar` component and `extras` (maximum of two additional sections) remain. The functionality removed on 11-28 was the automatic insertion of citations during character selection (user feedback: "When AI is enabled, the selectionchange automatically inserts a citation"). This also removed the corresponding question.
- This time, only the user-initiated actions are implemented: When a section is already included, clicking the character selection bar's "Ask" button, right-clicking "Ask this section," or pressing "?" (from `use-reader-ask.tsx`'s `openAsk` function) will trigger the functionality.
- Instead of directly replacing the section, a prompt "Replace with this section / Add another section" appears above the input box.
- Clicking the same section again will not trigger the question (using `sameSpot`).
- The `selectionchange` event is ignored, and the test remains as is. The `setOffer(anchor)` function is only allowed to be used within the `openAsk` function.
- On a real device (828df8): Selecting the first section and pressing "?", then selecting the second section and pressing "?", displays "You have selected Page 1 · 70 characters · Replace with this section · Add another section." Clicking "Add another section" results in the citation displaying as "Page 1 · 1 Introduction + another section on the same page."

## Tightening of the Input Box Area

- Previously, the quote, citation, "Replace / Add," and frequently asked questions were stacked vertically in layers. Now, they are grouped within a `.ask-composer-bars` container (from `answer-quote.tsx`'s `ComposerBars`):
- The quote and citation are displayed as pills and are placed side-by-side if there is enough space.
- When a quoted section is opened, it occupies the entire row.
- "Replace / Add" occupies one row.
- The frequently asked questions are displayed in a single row and can be scrolled horizontally if they don't fit.

## Positioning the "?" Button and Scrolling to the Question

- Previously, clicking the "?" button in the main dialog only opened the main dialog. Now:
- `use-ask-conversation.ts` includes `locate(library number)`: If the desired content is not found immediately, it searches backward, up to a maximum of 20 pages. It returns the position of the content within the window (this time, the positions of the content on either side of the question are different).
- `load` immediately stores the content into `viewRef` without waiting for a re-render, allowing the loop to display the new page.
- The question window includes `focusMessage` (from `focus-message.ts`): It searches for `[data-message-id]`, scrolls to the middle of the message, and briefly flashes (using `data-ask-flash`). If the newly added messages cannot be found, it continues to search every frame for a maximum of 1.5 seconds.
- This book does not have a "?" on page 1, and on a real device, clicking it does nothing. The unit test is configured to "scroll and flash when found; if not rendered yet, do not scroll, but scroll after rendering."

## Other Changes

- `AskWindow.tsx` needs to be kept within 380 lines: The KaTeX style sheet section has been moved to `katex-link.ts`, and the agent switching prompt has been moved to `switch-note.tsx`. The translation MUST contain these exact terms: usage.

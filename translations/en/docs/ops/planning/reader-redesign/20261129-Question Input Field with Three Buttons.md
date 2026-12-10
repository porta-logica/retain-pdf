> English translation of [docs/ops/planning/reader-redesign/20261129-提问窗输入框三颗按钮.md](../../../../../../docs/ops/planning/reader-redesign/20261129-提问窗输入框三颗按钮.md). The Chinese original is authoritative.

# Question Input Box: ACP, Model, and Thinking Buttons

2026-11-29.

## User Feedback

- "We can't adjust the thinking level of our own AI on the front end."
- "The 'Who will answer' dropdown in the screenshot is very messy and should be implemented as a popup window with a scrollable area."
- "Split it into two columns": Below the input box, there's "+ Image ACP Model".
- "The thinking intensity should have its own section, and clicking on it should reveal a vertical slider from the bottom up"; "We need to reduce the amount of text and use more animations."

## Thinking Level Adjustment Issue

- This is not a front-end issue. The user's connection is using the qwen3.8-flash model with the Responses protocol in Baichuan.
- The back-end only provides five levels for the Chat protocol, so the Responses protocol defaults to a generic setting. This setting is a guess, and the documentation states that "it may not work."
- The back-end has now added the five levels for Responses, in the feat/dashscope-responses-thinking branch (PR #257). The front-end should follow the `configOptions` and doesn't need to be modified.

## Proposed Design

Previously, there was a single "Who will answer" button, and clicking it revealed a dropdown list containing dozens of agent capsules (mostly labeled "Install First"), a list of models, and a thinking slider. Now, the row below the input box is "+ Image ACP Model Thinking":

- **ACP:** Only an agent icon, with the name appearing on hover. Clicking it opens a centered popup window:
- Usable agents are displayed in a row, and clicking one selects it and closes the popup.
- Agents that need to be installed are grouped under "More Agents · N agents to install ›". Clicking this expands the popup to a second page, where you can find the installation command for each agent.
- "Back" or Esc keys return you to the first page, and Esc closes the popup.
- **Model:** Displays the vendor's icon and the model name. Clicking it opens a page with a list of models (with a search function for more than 8 models). Selecting a model closes the popup.
- **Thinking:** Displays a brain icon and a row of signal bars. No text is displayed.
- The number of signal bars corresponds to the number of levels (an empty state doesn't count as a level). The more bars lit up, the higher the thinking level. The colors are gray → green → orange → red, based on the level's position in the list.
- When changing levels, the bars light up sequentially from left to right, and the icon bounces slightly.
- For levels with a slider: Clicking the button reveals a vertical slider capsule that grows from the top of the button. Dragging it upwards increases the thinking intensity. The slider snaps to the nearest level. You can also use the arrow keys (up/down), Home, and End to change levels.
- For levels that can only be turned on/off: Clicking the button toggles the state without revealing any extra elements.
- Level names, descriptions for the current level, and descriptions for this item (with a note like "may not work" if the level is a guess) are placed in the tooltip and don't take up space below the button.

## Implementation

- `answerer-dialog.tsx`:
- `SlideDialog` is a modal window with two pages that can be swiped. It uses Radix Dialog, spans 200% of the width, and uses `translateX(-50%)` for sliding. The page that is not visible is `inert`, and when swiped, the focus follows.
- `AgentDialog` and `ModelDialog` both use this.
- `thinking-dial.tsx`: This file contains the "thinking" button. The multi-level popover uses Radix Popover, and inside is an `EffortSlider`.
- `effort-slider.tsx` with `orientation="vertical"`:
- It still uses the same `<input type="range">`, but CSS uses `writing-mode: vertical-lr; direction: rtl` to make it vertical, with the minimum value at the bottom and the maximum value at the top.
- Snapping, spring effect, and keyboard navigation remain unchanged. The track, fill, and scale marks are changed to vertical.
- Switching to a different model will restart the session (the model is determined during the handshake):
- Previously, a new session would only be started after the next question, so the "thinking" level would always be for the previous model. Now, after `setConfig` closes the session, a new session is immediately started, and the "thinking" level for the new model is immediately available.
- For new sessions that have not yet sent a question, the first question automatically includes the previous context, so there is no need to close and reopen the session (`sentHistory` check within the `run` function).
- The copied `model-selector.tsx` file has been removed because it is no longer used.

## Verification

- Unit tests: Verify that the modal window can be swiped between two pages, that the "back" button and "Esc" key work, that the modal closes when a selection is made, that the ACP only displays an icon, that the "thinking" button toggles correctly, that the signal bars light up correctly, that the colors are correct, that the hover effect works, that the up/down arrow keys on the vertical slider adjust the value, and that switching models immediately restarts the session.
- In a headless Chromium browser, render the three buttons: Verify that they look correct in both light and dark modes. Use the mouse to drag the vertical slider, pull it all the way up to Max, pull it all the way down to Off, and verify that the arrow keys can adjust the value.

## Future: A list of suggestions from the perspective of the usage (first batch)

The user submitted a list of suggestions for the question window from the user's perspective, and after reviewing the code, most of them are correct. The user has selected all of the suggestions. First batch:

- **Pop-up window appears above the button:** The ACP and model pop-up, which previously used a centered dialog with a dimmed background, have been changed to a Radix Popover, similar to the vertical slider.
- Reason: When the question window is positioned on the right, clicking it doesn't force the user's focus to jump to the center of the screen, and the left-hand page doesn't become dimmed.
- The height adjusts based on the content of the current page (determined using ResizeObserver), resizing when the page changes, with a maximum height of 440px or the remaining space above.
- **Prompts when switching agents:** A line of text appears above the input field: "Switching to X; previous conversation will be carried over," and then fades away after 2.6 seconds.
- **The bottom row always remains a single line:**
- The code from `thread.aui.tsx` has been adapted. The left-hand group has been changed to `min-w-0 flex-1`, and the entire row uses `flex-nowrap`.
- The model buttons are limited to a maximum width of 168px; if the text is too long, it will be truncated.
- "Include this page" has been replaced with a FileImage (a single image representing the page) to distinguish it from the "+" button for file uploads.
- **Displays the current page when no text is selected:**
- If no source is available, the text "Page N" appears above the input field, and updates when the page is changed (the page number is determined by listening for scroll events on the document and then reading the page number after a 200ms delay; the reader updates the page number slightly later than the scroll event).
- Clicking the "x" button will not include the current page. The current page is included only when navigating to a different page.
- The next question includes the text "I am currently on page N (which section)," but this is not included in the `_meta` data, so a "?" mark is not displayed on the page.
- For structured sources, the default agent will not include this text. However, even when `_meta` is not present, this text is still included (in `acp/adapter.ts`).
- **Frequently asked questions adapt based on the situation:** (`startersFor`)
- If there is an image, the question will focus on the image, and clicking the image will trigger its sending (attachments are sent through the input field).
- Only when both the original text and the translation are available will the question "Is the translation accurate?" be asked.
- When only the page number is included, it does not occupy a full row above the input field.
- **Visible error when screenshot fails:** The "Include this page" button is not positioned on top of the window (in `attach-tools.tsx`, specifically the `fail` state).

In the development environment, the reader was tested (828df8):
- The input field scrolled to "Page 3".
- The bottom row is 28px high and a single line.
- The ACP pop-up appears above the button; it is 395px high on the first page and expands to 440px when scrolling to "More agents."

The second batch of changes (including "add a section," compressing the source to a single line, clicking "?" to scroll to the question), prompts during answering, and saving as annotations/learning cards, will be implemented in a separate branch and in separate files.

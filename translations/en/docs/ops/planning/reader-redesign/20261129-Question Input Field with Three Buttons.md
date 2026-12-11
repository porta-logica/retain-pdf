> English translation of [docs/ops/planning/reader-redesign/20261129-提问窗输入框三颗按钮.md](../../../../../../docs/ops/planning/reader-redesign/20261129-提问窗输入框三颗按钮.md). The Chinese original is authoritative.

# Question Input Field: ACP, Model, and Thinking Buttons

2026-11-29.

## User Feedback

- "Our frontend AI's thinking function cannot have adjustable levels."
- "The 'Who will answer' dropdown in the screenshot is very messy and should be implemented as a pop-up window with a scrollable area."
- "The scoring should be divided into two columns." Below the input field is: "+ Image ACP Model".
- "The thinking intensity should also have its own section, and clicking it should bring up a vertical slider from the bottom." "We need to reduce the amount of text and use more animations."

## Thinking Level Adjustment Issue

- This is not a frontend issue. The user's connection is using the qwen3.8-flash model via the Responses protocol in Baichuan.
- The backend only provides five levels for the Chat protocol, so the Responses protocol falls back to the general on/off switch. This switch is a guess, and the documentation states "May not be recognized, and the switch may not work."
- The backend has added the five levels for Responses in the feat/dashscope-responses-thinking branch (PR #257). The frontend should follow the `configOptions` and does not need to be modified.

## Desired Implementation

Previously, there was a "Who will answer" button. Clicking it opened a dropdown with dozens of agent capsules (most of which said "Install first"), a list of models, and a thinking slider. Now, the input field row is: "+ Image ACP Model Thinking":

- **ACP**: Only an agent icon, with the name displayed on hover. Clicking it opens a centered pop-up window:
- Available agents are displayed in a row. Clicking one selects it and closes the pop-up.
- Agents that are not installed are grouped under "More agents · N agents need to be installed ›". Clicking this scrolls the pop-up to the second page, where clicking an agent displays the installation command.
- "Back" or Esc keys return to the first page, and Esc closes the pop-up.
- **Model**: Manufacturer icon and model name. Clicking opens a page with a list of models (with a search function for more than 8 models). Selecting a model closes the pop-up.
- **Thinking**: A brain icon with a row of signal bars, without any text.
- The number of signal bars corresponds to the number of levels (the off state doesn't count as a level). The more levels turned on, the more signal bars light up. The colors are gray → green → orange → red, based on the position in the list.
- When changing levels, the signal bars light up sequentially from left to right, and the icon bounces.
- For levels with a slider: Clicking opens a vertical capsule slider above the button, which grows upwards from the button. Pulling it upwards increases the thinking intensity. The slider snaps to the nearest level when it approaches a marker. Releasing it returns it to the nearest level. The arrow keys, Home, and End keys can also be used to change levels.
- For levels that can only be turned on/off: Clicking toggles the state without displaying anything.
- Level names, descriptions of the current level, and descriptions of the item are placed in the hover tooltip instead of being displayed below.

## Implementation

- `answerer-dialog.tsx`:
- `SlideDialog` is a modal window with two pages that can be swiped. It uses Radix Dialog, is 200% wide, and uses `translateX(-50%)` for sliding. The invisible page is `inert`, and the focus follows the swipe.
- `AgentDialog` and `ModelDialog` both use it.
- `thinking-dial.tsx`: This is the "thinking" button. The multi-level popover uses Radix Popover, and inside it is the `EffortSlider`.
- `effort-slider.tsx` with `orientation="vertical"`:
- It's still the same `<input type="range">`, but CSS uses `writing-mode: vertical-lr; direction: rtl` to make it vertical, with the minimum value at the bottom and the maximum value at the top.
- The snapping, spring effect, and keyboard navigation remain unchanged. The track, fill, and scale marks are now vertical.
- Switching to a different model will restart the session (the model is determined during the handshake):
- Previously, the session would only restart after the next question, so the "thinking" level would always be for the previous model. Now, after `setConfig` closes the session, it immediately restarts, and the "thinking" level for the new model is immediately applied.
- For new sessions that haven't sent any questions yet, the first question automatically includes the previous context, so there's no need to close and restart the session (determined by `sentHistory` within the `run` function).
- The copied `model-selector.tsx` has been removed because it's no longer used.

## Verification

- Unit tests: Verify that the modal window has two swipeable pages, that it can be closed with the back button or Esc, and that selecting an option closes the window. Verify that the ACP only shows the icon. Verify that the "thinking" button toggles, the signal bars light up correctly, the colors are correct, and the hover effect is correct. Verify that the up arrow on the vertical slider changes the value deeper. Verify that switching models immediately restarts the session.
- In a headless Chromium browser, draw all three buttons: Check both the light and dark themes. Use a real mouse to drag the vertical slider, pull it all the way up to Max, pull it all the way down to Off, and verify that the arrow keys can adjust it.

## Future: A list of suggestions from the perspective of the usager (first batch)

The user submitted a list of suggestions for the question window from the perspective of a usager, and after reviewing the code, most of them are correct. The user has selected all of the suggestions. First batch:

- **Pop-up window appears above the button:** The ACP and model pop-up from a centered dialog with a dark overlay, changed to a Radix Popover, similar to the vertical slider.
- Reason: When the question window is on the right, clicking it doesn't force the user's focus to the center of the screen, and the left-hand page doesn't dim.
- The height adjusts based on the content of the current page (determined by ResizeObserver), scaling when the page changes, with a maximum height of 440px or the remaining space above.
- **Prompt when switching agents:** A line of text appears above the input field, "Switching to X, previous conversation will be carried over," and fades away after 2.6 seconds.
- **The bottom row always stays in a single line:**
- In the copied `thread.aui.tsx` file, the left-hand group is changed to `min-w-0 flex-1`, and the entire row is `flex-nowrap`.
- The model button is limited to a maximum width of 168px; if it doesn't fit, the text is truncated.
- "Include this page" is replaced with a FileImage (one image per page) to distinguish it from the "+" button for file uploads.
- **Displays the current page when no text is selected:**
- If there's no source, the text "Page N" appears above the input field, and changes as the page is turned (scroll events are captured in the document, and the page number is read after a 200ms delay; the reader calculates the page number slightly later than the scroll event).
- Clicking the "x" button does *not* include the current page; it only includes the current page when navigating to a different page.
- The next question includes the text "I am on page N (which section)," but this is not included in the `_meta` data, so a "?" is not displayed on the page.
- For structured sources, the default agent previously did not include this text; now, even when `_meta` is not present, it is included (in `acp/adapter.ts`).
- **Frequently asked questions change based on the situation:** (`startersFor`)
- If there's an image, the question is about the image, and clicking the image sends it along (if there are attachments, they are sent through the input field).
- Only when there's both an original text and a translation is the question "Is the translation accurate?" asked.
- When only the page number is included, it doesn't take up a row above the input field.
- **Screenshot failures are visible:** The "Include this page" option is not displayed at the top of the window (in `attach-tools.tsx`, the `fail` section).

In the development environment, the reader was opened and reviewed (828df8):
- The input field scrolls to display "Page 3".
- The bottom row is 28px high and occupies a single line.
- The ACP pop-up appears above the button; on the first page, it's 395px high, and when scrolling to "More agents," it expands to 440px.

The second batch of changes (including "add another section," compressing the source to a single line, clicking "?" scrolls to the question), prompts during answering, and the scheme for saving as annotations/learning cards will be implemented in a separate branch and a separate file.

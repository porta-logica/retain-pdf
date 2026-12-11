> English translation of [docs/ops/planning/reader-redesign/20261128-顶栏读的时候藏起来.md](../../../../../../docs/ops/planning/reader-redesign/20261128-顶栏读的时候藏起来.md). The Chinese original is authoritative.

# The top bar should be hidden when reading

2026-11-28. The top bar was recently changed to [floating capsules](20261128-Change%20the%20top%20bar%20to%20a%20floating%20design.md). A user then said: "When the page is stationary, the three buttons at the top should not be displayed. I think this would create a stronger sense of immersion. What do you think?"
I agree and provided a solution. When asked if the return button should be hidden as well, the user replied, "Yes, it should be hidden together." During the implementation, the user also said, "These buttons should appear when scrolling, otherwise the user might not be able to see them."
Therefore, they appear when scrolling through pages.

## When to show, when to hide

- **The top bar appears only when the mouse is within 72px of the top of the page area** (`TOPBAR_REVEAL_ZONE_PX`). Moving the mouse cursor only within the page area (hovering over paragraphs, selecting text) will not cause it to appear. Otherwise, it will flicker.
- **It also appears when scrolling through pages** and fades out after 1.5 seconds. This applies regardless of whether scrolling up or down, and also includes scrolling triggered by page jumps or directory navigation.
- **It fades out after 1.5 seconds when the mouse leaves the area or moves out of the page area** (`TOPBAR_HIDE_DELAY_MS`, fades out in 180ms). It initially appears for 2 seconds (`TOPBAR_FIRST_SHOW_MS`) when first opened, so the user knows where it is.
- **It flashes for 1.2 seconds when switching modes** (`TOPBAR_FLASH_MS`), allowing the user to see which mode has been selected.
- **It is hidden together with the back button and tabs**, and appears together.
- **The following cases do not trigger hiding:**
- When translating or having just finished translating, the group next to the tabs is displayed (the progress must be visible).
- When the "Reference" ▼ is open.
- When the `Tab` key is used to navigate to it.
- On touch devices (not hidden outside of `@media (hover: hover)`, as there is no hover state there, and hiding it would prevent it from appearing).
- The top of the page still provides 56px of space (`--reader-float-bar-room`) so that the page does not jump up or down when the top bar appears or disappears.

## How it was implemented

- `src/components/react-pdf/use-topbar-reveal.ts`:
- Listens for `pointermove` / `pointerleave` events on the page area (the parent element of the top bar) to determine if the mouse is near the top.
- `scroll` events do not bubble, so a capturing phase is used on the page area. The timer is reset with each scroll.
- The height of the top of the page area is only measured when the component is initialized or when the window size changes, not on every mouse movement (WebKit re-layouts the entire page every time it's measured).
- The result is written to the `data-revealed` attribute of the top bar.
- `chrome.css`: Under `(hover: hover)`, if `data-revealed="false"` and there is no `.reader-bar-tools-popup` (the menu ▼ is only present when open) or `.reader-live-strip`, the two capsules have `opacity: 0; pointer-events: none`.
- The buttons are still included in the `Tab` order.
- The fade-in/fade-out effect is not applied when the system is set to "reduce motion."
- **Keyboard focus is not determined using CSS's `:has(:focus-visible)`:**
- If the user clicks on a tab and then presses `1`, `2`, or `3`, the browser will treat that button as `:focus-visible`, causing the top bar to remain visible.
- In testing, checking `:focus-visible` while hidden also causes a lag.
- The implementation now remembers whether the focus was obtained via the keyboard when the `focusin` event occurs; this flag is cleared when the mouse is pressed on the top bar.

## Measurements (demo mode 1440x900)

| Situation | Result |
|---|---|
| Immediately after opening / 2.6 seconds later | Visible / Both fade out, no click response |
| Mouse moves from 500 to 300 in the middle of the page | Nothing happens |
| Mouse moves to the top (30 pixels) | Appears; remains visible for 2.5 seconds |
| Moves back to 400: 0.7 seconds / 1.9 seconds | Visible / Fades out |
| Pressing `1` | Appears briefly, then fades out after 1.65 seconds, switches to original mode |
| Clicking "Compare", moving the mouse away, then pressing `3` | Fades out after 1.7 seconds (without freezing) |
| `Tab` key moves to the top bar | Appears; the focus remains on it for 2 seconds and it is still visible |
| The progress bar group is attached next to the tab | Appears immediately when attached; disappears when detached |
| 390-width touchscreen | Always visible |

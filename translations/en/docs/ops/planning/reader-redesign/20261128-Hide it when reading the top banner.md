> English translation of [docs/ops/planning/reader-redesign/20261128-顶栏读的时候藏起来.md](../../../../../../docs/ops/planning/reader-redesign/20261128-顶栏读的时候藏起来.md). The Chinese original is authoritative.

# The Top Bar: Hidden by Default

2026-11-28. The top bar has recently been changed to [two floating capsules](20261128-Change%20the%20top%20bar%20to%20a%20floating%20design.md). A user commented, "When the page is stationary, the three buttons at the top shouldn't be displayed. I think this enhances the reading experience. What do you think?"
I agreed and implemented this change. When asked whether to hide the back button along with the top bar, the user replied, "Yes, hide them together." During the implementation, the user also pointed out, "These buttons need to appear when scrolling, otherwise the user might not see them."
Therefore, the buttons are displayed during scrolling.

## When to Show, When to Hide

- **The top bar appears when the mouse is within 72px of the top edge of the reading area** (`TOPBAR_REVEAL_ZONE_PX`). It does not appear when the mouse is hovering over paragraphs or selecting text within the reading area, as this would cause it to flicker.
- **The top bar also appears during scrolling** and fades out after 1.5 seconds. This applies regardless of the scrolling direction, and also includes scrolling triggered by page turns or directory navigation.
- **The top bar fades out 1.5 seconds after the mouse leaves the reading area** (`TOPBAR_HIDE_DELAY_MS`, fade out duration 180ms). It initially appears for 2 seconds (`TOPBAR_FIRST_SHOW_MS`) upon opening, to indicate its presence.
- **The top bar flashes for 1.2 seconds when switching modes** (`TOPBAR_FLASH_MS`), allowing the user to see which mode has been selected.
- **The top bar is hidden and displayed together with the back button and tabs.**
- **The following elements are not hidden:**
- When the user is actively translating or has just finished translating, the associated progress indicator (which needs to be visible) is displayed next to the tabs.
- When the "Reference" dropdown (▾) is open.
- When the user uses the `Tab` key to navigate to the top bar.
- On touch screen devices (the top bar is not hidden outside of the `@media (hover: hover)` rule, as there is no hover state; hiding it would prevent it from being displayed).
- The top of the reading area remains reserved for a height of 56px (`--reader-float-bar-room`), ensuring that the reading area does not shift up or down when the top bar appears or disappears.

## Implementation Details

- `src/components/react-pdf/use-topbar-reveal.ts`:
- Listens for `pointermove` and `pointerleave` events on the reading area (the parent element of the top bar) to determine if the mouse is near the top edge.
- `scroll` events do not bubble, so a capture phase is used to listen for scroll events within the reading area. The 1.5-second timer is reset with each scroll event.
- The height of the reading area is only measured when the component is initialized and when the window size changes, not on every mouse movement (WebKit re-layouts the entire page with each measurement).
- The result (whether the top bar should be revealed) is written to the `data-revealed` attribute on the top bar element.
- `chrome.css`:
- Under the `(hover: hover)` rule, if `data-revealed="false"` and neither the `.reader-bar-tools-popup` (the dropdown menu for the ▾ icon) nor the `.reader-live-strip` is present, the two floating capsules have `opacity: 0; pointer-events: none`.
- The buttons remain in the `Tab` navigation order.
- The fade-in/fade-out effect is disabled when the system setting "Reduce motion" is enabled.
- **Keyboard focus is not determined using the CSS `:has(:focus-visible)`:**
- If the user clicks a tab and then presses `1`, `2`, or `3`, the browser may incorrectly apply `:focus-visible` to that button, causing the top bar to remain visible.
- Testing revealed that checking `:focus-visible` when hiding the top bar also caused issues.
- Instead, the component now remembers whether the focus was obtained via the keyboard. This flag is cleared when the mouse is clicked on the top bar.

## Measurements (Demonstration Mode: 1440x900)

| Situation | Result |
|---|---|
| Immediately after opening / 2.6 seconds later | Visible / Both faded, no click response |
| Mouse moved from 500 to 300 in the middle of the page | Nothing happens |
| Mouse moved to the top (30 pixels) | Appears; remains visible for 2.5 seconds |
| Moved back to 400: 0.7 seconds / 1.9 seconds | Visible / Fades |
| Pressed `1` | Appears, fades after 1.65 seconds, switches to original mode |
| Clicked "Compare," moved the mouse away, then pressed `3` | Fades after 1.7 seconds (no freezing) |
| `Tab` key moved to the top bar | Appears; focus remains on it for 2 seconds, still visible |
| Progress bar attached next to the tab | Appears immediately when attached; disappears when removed |
| 390-width touchscreen | Always visible |

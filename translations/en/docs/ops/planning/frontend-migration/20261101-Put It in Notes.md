> English translation of [docs/ops/planning/frontend-migration/20261101-放在笔记里.md](../../../../../../docs/ops/planning/frontend-migration/20261101-放在笔记里.md). The Chinese original is authoritative.

# Inside Notes (Studio): Embedding Mode and "Add to Notes"

2026-11-01. For backend handoff details, see [backend-changes-handoff](../../../core/frontend/backend-changes-handoff.md).  "Talking to it when placed inside Notes (Studio)".
See the solution at [Combining Books and Notes](../studio-workbench/20261101-Connect-Books-and-Notes.md).  Message format: `contracts/studio-bridge.v1.schema.json`.

## What was done

- **`?embed=studio`**: `app/bootstrap/studio-embed.ts` (executed during the startup of all three pages, using `shell-boot`) adds the attribute `data-embed="studio"` to the `<html>` element when a parent window exists. The logo is not displayed in the top bar of the homepage (Studio has its own branding). The library/collection/AI Q&A sections are retained, as they contain content specific to RetainPDF.
- **Handshake:** Only messages with `event.source === window.parent` and an origin that is a local loopback address (`http://localhost`, `127.0.0.1`, `[::1]`, any port) are accepted.
  Upon receiving a `hello` message, the origin is recorded, the light/dark mode is toggled, and a `ready` message is sent back (including `theme`, `navigate`, and `quote` information).  Subsequent messages are only accepted from this origin, and all messages sent will also specify this origin.
- **Theme:** For light mode, the native theme is used if it's a light theme; otherwise, the default light theme is used. For dark mode, the native theme is used if it's a dark theme; otherwise, the "night" mode is used.  Only the `<html data-theme>` attribute is changed (a new `showTheme` attribute is added).  The native stored settings are not written.  The reading page's own `bootTheme` will override this later.
- **Navigate:** The entire page is opened with `reader.html?job_id=&page_idx=&block_id=&embed=studio`.
- **Add to Notes:** The reader package includes optional `notesQuote` adapters (with `available` and `send` options). The web host only provides this feature when embedded. It is displayed only after the handshake is complete and the URL contains a job ID.
  A "Add to Notes" option is added next to the "Copy" option in the hover box.  This sends the block ID, the original page number (starting from 0), the original text, and the entire translated passage. The host supplements this with the job ID, book ID, and book title (retrieved based on the job ID) and sends a `quote` message.

## Differences from the standard handoff

- **The reading layer is not "soft-opened" in embedding mode.**  Normally, opening a reading page from the library involves nesting an iframe within the homepage (soft opening). In this case, the parent window of the reading page is the RetainPDF homepage. This prevents the Studio's `hello` message from being received and prevents excerpts from being sent. When embedding (with `embed=` in the URL), the page is redirected to the reader.  The iframe in the Studio layer is replaced with the reading page, and a new handshake is initiated after the page is loaded.
  When the reading page is "closed," it no longer attempts to soft-close by finding the parent page (previously, a close message would be sent to Studio, but Studio would not receive it, and the button would not respond). Instead, it directly redirects to `index.html?embed=studio`.
  When navigating to pages within the same site, the `embed` parameter is automatically added (`carryEmbed`).
- **Minor improvements:** The loading progress message for the reading page was previously sent to the parent window using `'*'` (the host incorrectly used the default port of the reader package). When placed inside Studio, this message would be sent to Studio.  This has been changed to only send the message to the same-origin parent page (the soft-reading layer), with no change in behavior.
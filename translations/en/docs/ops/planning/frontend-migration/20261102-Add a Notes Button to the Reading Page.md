> English translation of [docs/ops/planning/frontend-migration/20261102-阅读页笔记按钮.md](../../../../../../docs/ops/planning/frontend-migration/20261102-阅读页笔记按钮.md). The Chinese original is authoritative.

# "Notes" Button on the Reading Page (when used within the Notes Studio)

2026-11-02. Following up on [placing it within notes](20261101-Put%20It%20in%20Notes.md). Backend handover details can be found at [backend-changes-handoff](../../../core/frontend/backend-changes-handoff.md).
"Triggering notes from the reading page" - the proposed solution is described in [Reading Page Notes Trigger](../studio-workbench/20261101-Open-Notes-from-Reader.md). The contract `contracts/studio-bridge.v1.schema.json` is only being added to, not modified.

## What was done

- **hello.features**: During the handshake, the system records which messages the Studio recognizes. Older versions of the Studio only recognized the `quote` feature.
  The "Extract to Notes" feature will also follow this behavior (if the Studio lists features but doesn't include `quote`, it won't be available). The `ready` features now include `notes`.
- **"Notes" Button**: Located in the top toolbar of the reading page (next to download and close), it displays only an icon (NotebookPen). Hovering over it displays "Open notes for this book" / "Collapse notes: Book Title".
  After the handshake, when the Studio recognizes `open-notes`, and when there is a task associated with it, the button appears. When collapsed, it sends `open-notes` (task, book ID, book title, same as `quote`). When expanded, it sends `close-notes`.
- **Button Behavior**: The button only changes state when it receives the `notes` event (it doesn't automatically flip between states). The Studio will notify us when it collapses or changes the notes. When pressed, the button changes color.
- **Reader Package**: The reader package includes an optional adapter for `notesPanel` (`getState`, `subscribe`, `toggle`). The button uses `useSyncExternalStore` to read the state.
  It shares the toolbar button with "Close" (`ReaderCloseHome.tsx`'s `ReaderTrayButton`). The toolbar allocates an additional 44px of width for the button.

## What was verified

Using a mock Studio page (on a different local port) displaying RetainPDF: During the handshake and when opening the notes, the iframe shrinks to 56% (approximately 800px). The reading page reflows accordingly, the toolbar doesn't interfere with the column switching.
When collapsed, it returns to its original size. Only GET requests were sent.
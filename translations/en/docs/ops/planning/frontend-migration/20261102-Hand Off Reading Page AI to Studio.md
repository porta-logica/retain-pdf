> English translation of [docs/ops/planning/frontend-migration/20261102-阅读页AI交给Studio.md](../../../../../../docs/ops/planning/frontend-migration/20261102-阅读页AI交给Studio.md). The Chinese original is authoritative.

# "AI" Feature on the Reading Page: Handed Over to Studio (ask-ai)

2026-11-02. Following this, [tell Studio what you're reading](20261102-Tell%20Studio%20Where%20Reading%20Left%20Off.md). The `AskAiMessage` contract, located in `contracts/studio-bridge.v1.schema.json` (added in the backend feature branch `feat/studio-bridge-ask-ai`, added but not modified), is now handled as described in [backend-changes-handoff](../../../core/frontend/backend-changes-handoff.md). This "AI" feature on the reading page now opens Studio's AI.

## Why

Users were reading and taking notes in Studio, but found the connection between the book and their notes to be awkward. They observed that the "AI" panel on the right side of the reading page opened a RetainPDF-specific agent terminal (requiring login), while Studio's AI was in a separate panel on the right, and the two AIs were not connected. Users opted to only use Studio's AI within the Studio environment.

## What was done

- In `hello.features`, when Studio is enabled and lists `ask-ai` (which has its own AI), clicking the "AI" button on the reading page no longer opens the dock's terminal panel, but instead sends an `ask-ai` request.
- Before sending the request, the current reading position (`reading`) is immediately sent, bypassing the 600ms debounce, so that when Studio receives the `ask-ai` request, it already knows which page the user is on.
- Previously, an open terminal panel would be saved (the reading page would restore the panel). Now, after the handshake, this panel is closed to prevent users from immediately seeing another AI.
- When Studio is not enabled (older versions) or when not within the Studio environment, the terminal panel is still opened as before.
- The reader package now includes an optional adapter for `hostAi` (`available`, `subscribe`, `ask`) and a hook `useReaderHostAi`. When "AI" is selected, the host is queried first. If the host accepts the request, the panel is not opened. The host implementation is located in `app/bootstrap/studio-embed.ts` (`askAi`).

## What was verified

A separate Studio instance (from the `notes-studio` feature branch `feat/notes-and-book`) was set up with the reading page from this worktree. A book with 89 pages (using only GET requests) was loaded in the development environment. When notes were open, clicking the "AI" button on the reading page did not open the terminal panel. The Studio right-side panel reappeared, focusing on the AI, and the server remembered that the user was on page 2 of the book.
> English translation of [docs/ops/planning/frontend-migration/20261102-告诉Studio读到哪.md](../../../../../../docs/ops/planning/frontend-migration/20261102-告诉Studio读到哪.md). The Chinese original is authoritative.

# Informing Studio about the current reading position

2026-11-02.  Following [the "Reading Page Notes" button](20261102-Add%20a%20Notes%20Button%20to%20the%20Reading%20Page.md).  The `ReadingMessage` from the `contracts/studio-bridge.v1.schema.json` contract (added by the backend in the `feat/studio-bridge-reading` feature branch – added, not modified), is passed on as described in [backend-changes-handoff](../../../core/frontend/backend-changes-handoff.md) to "tell Studio what page it's currently reading."

## Why

The user requirement: Notes within Studio should only use Studio's own AI, which reads books from RetainPDF (the `notes-studio` component includes `list_books`, `search_books`, `read_book`, and `read_passage` functionalities, using RetainPDF's read-only API). The AI is currently unable to answer questions like "which book is the author currently reading?" or "what is on this page" because it doesn't have access to that information.

## What was done

- Added the `reading` feature to the `ready` state.
- **What is sent:** `{job_id, document_id, title, page_idx, page_count}`. `page_idx` starts from 0; all values are null when not on a reading page (homepage, details page).
  The job ID is obtained from the reading page URL. The book ID and title are queried once (using the same system as `quote` and `open-notes`), and the results are returned in a separate report. If the page number is not available, `page_idx` is set to null.
- **When is it sent:** Once after each handshake (including when the page is reloaded in Studio); if the page number has not been reported, a null value is sent; the reader pauses for 600ms (`READING_DEBOUNCE_MS`) after turning a page before sending an update.  No duplicates are sent. Only sent to the origin involved in the handshake.
- The reader component includes an optional adapter for `readingPosition` (`report(pageIdx, pageCount)`), which reports changes in the current page and total page count. Debouncing and sending are handled by the host component (`app/bootstrap/studio-embed.ts`). If not running within Studio, the host component does not provide this functionality and the reader component performs no actions.

## What was verified

A mock Studio page (running on a different local port) was used with this worktree's reading page.  A 620-page book (only GET requests were used) was loaded in the development environment. The following sequence of events was observed: upon entering the reading page, the initial report was all null, followed by a report containing only the job ID, then a report with the book title and page 0/620, and finally, after scrolling a few screens and pausing, only one report was received (page 6). Returning to the homepage resulted in a report of all null values.
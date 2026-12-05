> English translation of [docs/ops/planning/frontend-migration/20261102-同一本书原地翻页.md](../../../../../../docs/ops/planning/frontend-migration/20261102-同一本书原地翻页.md). The Chinese original is authoritative.

# Studio: Opening a different section of the same book – navigating to the next page

2026-11-02.  Modifying the "navigate to the entire reading page" feature, which was previously [placed in the notes](20261101-Put%20It%20in%20Notes.md). The contract `contracts/studio-bridge.v1.schema.json` remains unchanged; no changes are needed for Studio.

## Why

User: Every click requires a PDF reload. The "RetainPDF" flag in the upper right corner of the excerpt in the notes, the "Read Original Book" option in the top bar, and the source link in the AI responses – all these are sent by Studio via `navigate`. When the reading page is received, regardless of whether it's the current book being read, the entire page is opened with `reader.html?job_id=&page_idx=&block_id=`, which causes the PDF to reload from the beginning and the page to re-render.

## What was done

- The reader package now includes an optional adapter `hostNavigation` (using `subscribe`). Once the reading page is successfully opened (with the PDF and block positions available), it registers: If the host provides the same task, it uses the reading page's own `jumpToAnchor` to navigate to the next page (using `block_id` to navigate to the page where the block is located, or `page_idx` if `block_id` is not available), and returns `true`.
- `studio-embed` receives the `navigate` event. It first checks the registered reading page. If a reading page is registered and handles the event, the process stops there. If no reading page is registered (e.g., for a different book, or when the book is in the library or details page, or the reading page is still loading), the entire page is opened as before.
- After navigating to the next page, the reading page itself writes the current page number back to the address bar using `replaceState`, and the page refreshes to that point. The `reading` event is still sent to Studio as usual.

## What was tested

A standalone Studio (notes-studio main) was used with this worktree's reading page. A book with 89 pages was loaded in the development stack (using only GET requests). First, page 3 was opened. Then, Studio was instructed to open page 41 of the same book. The reading page did not reload (the markers on the window remained, there were no new document requests, and no new PDF requests), and it stopped at page 41/89. The address bar displayed `page_idx=40`.
> English translation of [docs/ops/planning/studio-workbench/20261103-按书跳转.md](../../../../../../docs/ops/planning/studio-workbench/20261103-按书跳转.md). The Chinese original is authoritative.

# Book-Based Navigation (navigate + document_id in studio-bridge.v1)

2026-11-03.  During the Studio session check, the following issue was raised: The merged task ID (`merged-<book>-<fingerprint>`) changes after several pages are turned, and the `retainpdf:` link, "read original book," and the last page read are all recorded based on the task, which points to the old task. User request: Add this functionality.

## What was implemented:

- The `navigate` function now includes an optional `document_id`. This is only sent when the RetainPDF `ready.features` includes `navigate-document`. `navigate-document` is not a new message type, but rather a use case of `navigate`, so it's placed within the `features` section and not in the `messages` table.
- **`job_id` remains a required field.** It serves as a fallback when the book cannot be found (e.g., the book is deleted, no readable translation is available, or the request fails) and allows RetainPDF instances without this capability to continue functioning. The contract is "add, but don't change": Existing fields are not modified.
- When a `document_id` is provided, RetainPDF calls `GET /api/v1/documents/:document_id/reading` to retrieve the task associated with that book and opens it.
- **Page Number:** When opening a book-based task, there are only two possibilities: a task that covers the entire book starting from page 1, or a merged task. In both cases, the pages are numbered sequentially for the entire book. Therefore, `page_idx` represents the page number of the entire book (starting from 0) and does not require conversion. Studio has two sources for the page number of the entire book: `document_page` from the full-text search result (added on the same day), or the `page_idx` received in the `reading` or `quote` messages for a book-based task.
- `block_id` is searched for within the opened task. If not found, it simply navigates to that page (as with a regular `navigate` call, without sending a response).

## What was not implemented:

- The embedded system only recognizes HTTP loopback sources and does not perform a handshake when opening from the iPad gateway (HTTPS). This feature is deferred based on user request.
- The `page_idx` received by Studio for a standalone task (not a book-based task) is the page number of that specific task and cannot be directly used as the page number of the entire book. If this is required, the `reading` and `quote` messages will be updated to include the book-level page number in the future.

## Who is responsible:

- The backend session (modified files: `contracts/studio-bridge.v1.schema.json`, `contracts/tests/studio-bridge-contract.test.mjs`).
- The frontend session (location: `frontend/web/src/platform/studio-bridge/`) is responsible for recognizing the `document_id` and reporting `navigate-document` in the `ready` section.
- Studio is responsible for using `document_id` instead of the previous method.
> English translation of [docs/ops/planning/frontend-migration/20261103-大书打开要快.md](../../../../../../docs/ops/planning/frontend-migration/20261103-大书打开要快.md). The Chinese original is authoritative.

# Faster Loading of Large Books: Page Loading Without Waiting for All Data Blocks

2026-11-03. Following [Improvements to the Reading Page: Addressing the Most Painful Issues](20261103-Fix%20the%20Most%20Annoying%20Issues%20on%20the%20Reading%20Page%20First.md).

## Measured Performance

Users selected "Faster Loading of Large Books." The following measurements were taken (development stack, headless browser, local machine, cold open):

| Book | First Page Load | Reader/Regions | Two PDFs |
|---|---|---|---|
| 89 pages | 0.8 seconds | 0.37 seconds, 1.4 MB | 0.04 seconds each |
| 726 pages | 3.3 seconds | 3.0 seconds, 8.4 MB | 0.1 seconds (10 + 13 MB) |
| 720 pages | 4.0 seconds | 3.5 seconds, 8.3 MB | 0.3 seconds (45 + 36 MB) |

The bottleneck is the loading of data blocks (regions). The backend calculates these each time, without compression or caching headers. For the same book, the second load still takes around 3 seconds. The reading page waits for these (and page size metadata) before removing the loading mask, while the PDF itself is downloaded much earlier. The backend needs to implement caching (e.g., storing pre-calculated data, gzip compression, ETag) – this is a task for the backend team.

## Changes Made (Frontend)

- `session-assets.ts`: When loading optional assets, the PDF is considered ready after downloading, and the data blocks and page size are added to the session later (`regionsSettled` is set). These are only used for hover effects, highlighting, the table of contents, search, and citations; the rendering relies on the PDF itself. If the PDF download fails, an error is reported immediately, without waiting for the data blocks.
- `use-url-anchor-jump.ts`:  Only handles anchors with `block_id` when the corresponding block is loaded (doesn't write the first page to the URL or clear the `block_id`). It jumps to the page containing the block when the block is loaded.  Additionally, if `page_idx` is provided, it initially jumps to the page and then adjusts to the correct page based on the loaded block.

## Results After Changes

| Book | Before | After |
|---|---|---|
| 89 pages | 0.8 seconds | 0.3 seconds |
| 726 pages | 3.3 seconds | 0.5 seconds |
| 720 pages | 4.0 seconds | 0.75 seconds |

The data blocks are still loaded (hover, table of contents, search are available after the block is loaded; large books take about 3 seconds to fully load). Testing: The two parallel loading operations have been changed to the new order (ready only after the block is loaded, error reported immediately if the PDF download fails). A new feature "only handle anchors for blocks when the block is loaded" has been added.
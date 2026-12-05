> English translation of [docs/ops/planning/translation-package/20261101-OCR做完哪页翻哪页.md](../../../../../../docs/ops/planning/translation-package/20261101-OCR做完哪页翻哪页.md). The Chinese original is authoritative.

# OCR: Processing Pages and Streaming Results

2026-11-01. Following up on [Parallel submission of Paddle chunks](20261101-Parallelize%20Paddle%20by%20Chunk.md). User: "Okay, I'll proceed as you suggested."

## Problem

Processing the entire Paddle stack end-to-end (34 pages, using glm-5.3-flash) takes 75 seconds, which is slower than using GLM-OCR (39 seconds) for the same document:

| Time (seconds) | Event |
|---|---|
| 0 | 4 chunks submitted |
| 7 | Pages 21-34 completed for two chunks |
| 15 | Pages 1-10 and 11-20 are still in the queue for two chunks each. One more chunk is submitted for each range, and those are also queued. |
| 37 | Pages 11-20 completed |
| 46 | Pages 1-10 completed; OCR finished |
| 46-69 | Translation of 34 pages |

With streaming, only completed pages are published. The first chunk was queued, but no pages were received until 46 seconds. Submitting another chunk to prevent stalling didn't work (the server was still overall queued).

## Solution

- **Manifest ( `retainpdf_base/ocr_stream.py`, still `ocr_stream_v1`, with added fields):** The manifest now includes `ready_page_indices` (the indices of the ready pages, starting from 0) and `ready_pages` (the number of ready pages). Document pages in the stream are placed in their original order, with empty pages acting as placeholders for incomplete pages. Manifests without these fields use the first `ready_pages` pages. GLM is not used, and only the first few pages are included. Rust failures are preserved as is, and completion writes all pages.
- **Paddle ( `paddle_chunked.py`):** Each completed chunk publishes its results. Completed chunks contain the actual results, while incomplete chunks contain empty pages with the same dimensions as the original PDF for the corresponding page numbers. The global numbering offset is changed from "the maximum number of the previous chunks" to "starting page * 1000". This ensures that the number can be calculated even if some of the previous chunks haven't finished, and that the published page number matches the final overall page number for the entire document.
- **Translation ( `streaming_flow.py`):** Reads only the ready pages, no longer relying on prefixes. All pages within a range are translated when they are available (or marked as `done`). The block retention mechanism is extended from "the last block at the end of the previous page that can be connected to the next page" to "the blocks on either side of the missing page". This includes the surrounding concatenation groups. The order remains the same as before.
- **Cross-page concatenation:** The existing rule of only concatenating adjacent pages (checked by `continuation.rules` for a page number difference of 1) remains unchanged.
- **Context window ( `services/context/windows.py`):** Previously, the context window included all pages flattened, potentially including pages from before the current page if they weren't contiguous. This resulted in the 21st page starting with the 10th page's ending. This has been changed to only include pages within the contiguous sequence. When pages are contiguous, the behavior is identical to the previous version (the prompt snapshot remains unchanged).

## Verification

- **Translation:** The translation process follows the order in which pages are received (e.g., page 3 arrives first, then page 1, then page 2), and the translation, concatenation, and entire document translation are performed block by block. No block is translated twice, and correctly concatenated blocks are no longer sent to the model. Unit tests verify the blocks retained on either side of missing pages and that the context window doesn't cross over unreceived pages. The translation unit tests pass for 1920 sequences (both forward and backward), and the integration tests (including the prompt snapshot) pass against the code in this branch.
- **Paddle:** A complete driver run using a mock interface confirms that the second chunk is completed first: The stream contains 25 document pages, with blocks only for pages 11-20. The manifest only lists these pages, and the published pages match the corresponding pages in the overall document.
- **Comparison with the original 4-chunk run:** When using 3 or 4 chunks, or 2, 3, or 4 chunks, the ready pages match the corresponding pages in the entire document (14/14, 24/24, 20/20), and placeholder pages are all empty. The total number of chunks is 243, and the text matches the results from the previous run.
- **End-to-end processing of the Paddle stack:** See the merge description.
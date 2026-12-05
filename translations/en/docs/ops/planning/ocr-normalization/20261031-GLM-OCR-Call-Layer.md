> English translation of [docs/ops/planning/ocr-normalization/20261031-GLM-OCR调用层.md](../../../../../../docs/ops/planning/ocr-normalization/20261031-GLM-OCR调用层.md). The Chinese original is authoritative.

# GLM-OCR Calling Layer

2026-10-31, Step 2 for integrating with GLM-OCR (Step 1 is described in [GLM-OCR Adapter](20261031-GLM-OCR-Adapter.md)). User: "Continue development."

## Decisions

- **Run in the provider worker:** Similar to command-line OCR and the Paddle official CLI, the API calls, image cropping, and normalization are all handled within the Python process. Rust only starts the process and injects credentials.
  We will not implement polling in Rust, as with Paddle HTTP: GLM-OCR is a synchronous interface, and there is no task ID to poll. The changes to Rust in Step 3 will also be minimal.
- **Chunking: 10 pages per chunk, sequential processing** (configurable, with a server-side limit of 100 pages): See the actual measurements below. Smaller chunks are more cost-effective, and provide finer-grained progress and checkpointing. Increasing concurrency does not significantly improve performance.
- **Checkpointing: Based on the SHA256 hash of the original text + chunk number:** If the original text and chunk number match during a re-run, the request is not sent again (to avoid unnecessary costs). Changing the chunk size will force a complete re-processing, preventing inconsistencies in the results.
- **Report progress for each chunk:** The timeout for the task "how long has there been no progress" (and stage timeouts) is calculated based on this. A large book will not be terminated as long as chunks are being processed.
- **Page selection:** First, extract a sub-PDF as the original text, consistent with the approach used by Paddle in Rust. The page numbers in the downstream processing will match.
- **Images:** GLM does not return images. Bounding boxes are extracted from the original image at 200 dpi and saved to `md/images/page-<N>/imgs/…` (in the same location as Paddle, so reading pages and AI tools can find them).
  The keys in the image table are prefixed with the page number to avoid conflicts when the same bounding box appears on different pages (a problem that was identified during development).
- **Only support uploaded local files:** Web uploads are always local files. Step 3 declares that `source.file_url` is not supported.
- Use `import fitz`: Using `import pymupdf` causes the dependency report to list the same package twice.

## Verification

- 8 mock API unit tests: Chunking and concatenation, checkpointing (re-requesting only the chunk that was deleted, re-requesting everything when the chunk size is changed), page selection, image cropping and attaching to chunks (each of the three pages with the same bounding box is placed in its own chunk),
  Replace placeholders in `full.md` with the generated image map (the page number of the second chunk needs to be offset), error when the number of pages is incorrect, 4xx errors report a server-side issue and do not include any keys.
- Use the actual results from an external CLI cache (a 34-page paper) to run a complete driver against the mock API: 4 chunks, 0 re-requests, all 16 images are cropped and attached (including the cropping of Fig. 1),
  No placeholders remain in `full.md`. The actual results are not committed to the repository.
- Real paid calls (user-selected option: 34-page paper to test chunking and concurrency, approximately 0.06 yuan):
  - 10 pages per chunk, sequential: 48.7 seconds, 4 chunks, each chunk takes approximately 12 seconds, all 193 chunks are processed, all 16 images are cropped and attached, 109802 tokens (the external CLI takes 109799 tokens for 34 pages).
  - 10 pages per chunk, 2-way concurrency: 50.6 seconds, no significant speed improvement, no 429 errors encountered.
  - Based on this, the default is 10 pages per chunk, sequential processing.
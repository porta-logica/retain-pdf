> English translation of [docs/ops/planning/translation-package/20261101-Paddle按片并行.md](../../../../../../docs/ops/planning/translation-package/20261101-Paddle按片并行.md). The Chinese original is authoritative.

# Paddle Parallel Chunk Submission

2026-11-01. User: "If this is the case, can our PaddleOCR also translate page by page?" → Experiment → "Yes."

## Why We Can't Simply Copy GLM

The official Paddle interface is "submit task → poll → download result after completion." Polling shows the number of pages recognized, but doesn't provide access to completed pages. Therefore, we split the document into chunks and submit each as a separate task.

## Experiment (34-page document, with different content in each chunk to avoid server-side caching)

| Round | Single Task (entire document) | Split into 4 chunks, submitted simultaneously |
|---|---|---|
| 1 | 42.8 seconds | 79.6 seconds (the first chunk of 4 pages took 79 seconds to start) |
| 3 | 46.1 seconds | 10.9 seconds |
| 4 | 94.1 seconds | 23.8 seconds |

- Multiple tasks for the same token are truly parallel (GLM uses a queue, which is not parallel).
- Queueing time varies significantly; sometimes a chunk starts within seconds, other times it takes over a minute.
- Resubmitting the same document results in the server returning cached results (the 0.4-second result in Round 2 is not counted).

## Decision

- `paddle_chunked.py`: Each chunk contains 10 pages, with a maximum of 4 chunks submitted simultaneously. If there are no chunks waiting to be submitted, a new chunk is submitted after 15 seconds if the current one hasn't completed (even if only one page has been processed). The fastest one to complete wins.  (This scenario actually happened: the first chunk waited for 20 seconds, then a newly submitted chunk completed quickly, resulting in a total of 33 seconds for the 34 pages).  Failed submissions are retried up to 3 times.  Resumption is based on the original sha256 hash.
- When concatenating, add a global offset to each chunk's ID. The Paddle adapter uses `global_group_id` to identify continuation groups. Each chunk is numbered starting from 0, so without an offset, blocks from different chunks would be concatenated into the same group.
- This is only used when OCR and translation are running in parallel (Rust `execute_ocr_job_streaming`). For official cloud services, official HTTP, and uploaded files, the standard approach is to submit the entire document.  For self-built services (`paddle_api_url`), we can use this chunked approach. The standard Rust implementation still submits the entire document – this approach has a mechanism for distributing tasks and preventing duplicate submissions if a process crashes during submission. The chunked approach doesn't have this; if a process crashes, any in-progress chunks will be resubmitted. Resubmitting a chunk is also intended to mitigate potential hangs.
- If OCR completes but the checklist hasn't marked it as complete, Rust creates a "done" entry pointing to the last complete document ( `ensure_ocr_stream_done`), and translation doesn't wait.
- The entry point for this parallel OCR process is separate ( `execute_ocr_job_streaming`), with the provider specification explicitly setting `ocr.stream_pages: true`. Python only uses this chunked approach with this flag. The original path for submitting the entire document in Python remains, and it has associated tests.
- Initially, the logic used "if a parent task exists, proceed," which bypassed Rust's task distribution and logging mechanisms.  The three tests related to this were also modified to use this explicit entry point, reducing the scope.  Adding an extra layer makes the future too large, leading to stack overflows in the test threads, so it's necessary to refactor.

## Verification

- 6 unit tests for the mock interface (parallel processing, prefix publishing, resubmission after a hang, retry on failure and abandonment, resumption, and ID offset).
- Unit tests to verify which OCR components support streaming.
- Unit tests to verify that the checklist marks items as complete.
- Full integration test with the real Paddle: 34 pages in 33.4 seconds (including one resubmission), all 243 blocks and 16 images were processed, and the checklist was updated with "done" at the end.
- End-to-end testing on the development stack: see the merge description.
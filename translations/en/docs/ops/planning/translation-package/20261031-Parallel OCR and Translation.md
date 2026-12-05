> English translation of [docs/ops/planning/translation-package/20261031-OCR和翻译并行.md](../../../../../../docs/ops/planning/translation-package/20261031-OCR和翻译并行.md). The Chinese original is authoritative.

# OCR and Translation in Parallel

2026-10-31. GLM-OCR end-to-end test on a 34-page document: 74 seconds. OCR: 33 seconds (using a queue with priorities, approximately 0.9 seconds per page, concurrency remains unchanged), translation: 26 seconds, rendering: 9 seconds.
The three stages are strictly sequential. The user selected "OCR and translation in parallel" ("I think using 3 is the best, that way we can reach the limit of speed").

## User Decision

- Cross-page and inter-page concatenation are handled as a separate **monitoring** step: "As soon as OCR completes two pages, we start monitoring, concatenate them, and then pass them to the translator... this way we don't have to wait until the end."
  The monitoring process checks each pair of pages (candidate selection and model verification) after OCR.  Complete and confirmed paragraphs are immediately sent to the translation pool. The translator receives pre-concatenated units, avoiding re-translation.
  Only the last paragraph of a page waits for the next page to arrive; cross-page concatenation only considers the current page, allowing decisions to be made as soon as page 1 arrives.
- Only applicable to GLM-OCR (which can publish results incrementally) and the legacy translation engine. The translation agent must first read the entire document, as it still waits for OCR to complete. Rendering is not parallelized in this case (approximately 9 seconds).

## Three Steps

1. **OCR Streaming Output** (`feat/ocr-stream-manifest`): The GLM driver writes the normalized content of each completed page to `ocr/stream/document.v1.json` after each page is processed.
   The readiness manifest is `ocr/stream/manifest.json` (`ocr_stream_v1`: `seq`, `ready_pages`, `total_pages`, `done`, `failed`, `error`). The manifest is written atomically after the document.
   The contract is defined in `retainpdf_base/ocr_stream.py` (Step 2 moves the pipeline logic to the base package: the translation package also needs to read it, so it cannot depend on the pipeline).
2. **Monitoring + Translation:** Streaming mode for the translation worker.  The process runs in a loop, processing new pages using the page strategy. The monitoring process re-calculates continuations on known pages (instantaneously) and sends only newly identified candidate pairs to the model for verification.
   Completed and concatenated units are added to the translation pool and processed. The next manifest is then awaited. A periodic progress report is sent during the wait to prevent timeouts. Checkpoints are verified by page (currently using a hash of the entire document plus page range, which invalidates if the document changes).
   After OCR is complete, the last paragraph of the last page is finalized, translated, and then the final steps are performed (e.g., character encoding correction, missing translation completion, quality control, manifest update).
3. **Rust:** When OCR streaming support is enabled for book tasks, the OCR sub-task and the translation stage are started simultaneously. If OCR fails or the task is canceled, the translation process is stopped. Otherwise, the process is sequential.

## Validation of Step 1

- Measurement: 100 pages are normalized in 0.44 seconds (0.29 for adaptation + 0.15 for scaling). Therefore, each page starts with a complete re-processing of the prefix, without concatenation. The result is identical to the original PDF in terms of position.
- Prefix pages and the entire 100-page document are byte-identical in the prefix (the actual result shows that the first 50 pages of the prefix are identical to the entire 100-page document, with no differences). The translation uses the block numbering and content from the prefix, ensuring stability.
- Unit tests: Each page is published once (pages 2, 4, and 5), and the last version includes the entire document and is marked as "done". Images in the prefix are cropped and added. When resuming, the pages in the checkpoint are published before the request is made.
  If the request fails, it is marked as "failed" with the error message, and the `ready_pages` counter is set to the number of pages that have already been published. Publishing is done on the main thread, and the request for the next page is processed simultaneously, without waiting for each other.

## Step 2: Monitoring + Translation (`feat/translation-stream`)

- The code for the streaming process is located in `workflow/streaming_flow.py` (at the same level as `book_flow.py`), and the architecture rules are documented there. The final steps after batch translation are extracted from `book_flow.py` into `finish_book_translation`, which is used by both processes. Streaming is only used for the legacy engine, and no pre-translation preparation is performed. The agent and pre-translation steps wait for OCR to complete and then translate the entire document.
- **Which block is held:** Cross-page concatenation only occurs between "the last block that can be concatenated on the previous page" (`continuation.rules.eligible`) and "the first block that can be concatenated on the next page".
  Therefore, only the last block that can be concatenated on the current page is held in each round. This block is held as a whole group within the pending translation items (`pending_translation_items(deferred_item_ids=…)`).
- **Monitoring:** In each round, the rules are recalculated on the known pages (which first clears any previous concatenations). The results of the model verification are stored as a tuple (previous block, next block) and are not resubmitted to the model if they have already been verified.
- **Checkpoint:** The process can only move forward. After the second round, monitoring is recorded in the "translating" state. New pages are processed using the page strategy and then added to the checkpoint. The gatekeeper that prevents "a completed page from reverting to a translation state" only checks for pages that are already present in the checkpoint.
  The fingerprint is based on the sha256 hash of the original PDF. The diagnostic section now displays the cumulative time spent in each stage.
- The contract logic is moved from the pipeline to the base package `retainpdf_base/ocr_stream.py` (the translation package cannot depend on the pipeline).  `wait_for_ocr_stream` and `OcrStreamFailed` have been added.
- The `inputs.ocr_stream_dir` specification for the translation stage (optional; the old specification did not have this) is now available: if provided, it does not require the `source_json` to exist at the beginning.

Validation:
- Equivalence: A three-page document with two columns (including cross-page and cross-column paragraphs) is created using a mock model (only changing the HTTP endpoint). The entire document is translated once, and then translated page by page using streaming. The translated text and the concatenation groups are identical for each block.
  In the streaming process, each block is translated only once, the total number of translations is the same, and the candidate pairs that have been verified are not resubmitted to the model. One block is held in the first two rounds, and no blocks are held in the last round.
- Counterfactual: Disabling the holding mechanism results in the last block of the first page being translated in the first round, which is then concatenated with the second page. This triggers an immediate "completed page reverted to translation state" error, which is the behavior that needs to be avoided.
- Integration test (using a mock transmission to the real translation endpoint) requires child processes in the worktree to use the translation package from the worktree (their PYTHONPATH only includes the pipeline, and the translation package is installed from the virtual environment in the main checkout). A temporary `sitecustomize` script is used to run these tests, and it is removed after the tests complete.

## Step 3: Starting Rust Concurrently (`feat/ocr-translate-parallel`)

- When `JobRecord::ocr_streams_pages()` (currently only for `glm_ocr`) is true, and OCR is followed by translation, the `run_job_with_ocr` function calls `run_ocr_and_translation_together`, which starts the OCR sub-task and the translation stage simultaneously using `tokio::join!`. The translation stage uses the pre-defined path (the entire document `ocr/normalized/document.v1.json`, the uploaded original document, and the `ocr/` directory as a stream). The stage specification includes `inputs.ocr_stream_dir`.
  The rendering preparation does not start concurrently with the translation.
- The same line of code is not written in both places: after the OCR worker starts, only the lines of code for the sub-task are written (the parent task's image only exists during the initial process startup).
- If OCR fails (e.g., failure, cancellation, process termination, timeout), the driver updates the manifest with `failed` (in `job_runner/ocr_stream.rs`), and the waiting translation process is terminated. The parent task performs the final steps based on the OCR result. If OCR fails in Python, it has already marked itself as done/failed, so those statuses are not modified.
- If both succeed, the OCR results are returned to the parent task using CAS. The rendering process uses the original document located in the task directory (which is a subset of the original PDF when pages are selected).
- The finalization of the OCR sub-task result using CAS is extracted into `persist_ocr_child_result`, which is used by both the sequential and parallel paths. The code guard for scanning the source code is modified to require that both paths execute it, and it must be a CAS operation.
- Frontend: When the parent task is in the "translating" state while OCR is still running, the translation displays the progress with `substage=ocr_stream` (the number of pages from OCR that have arrived), and the frontend session is notified.

## Issues Discovered After Merging and End-to-End Testing (2026-10-31)

For a 34-page document, the translation followed the OCR for 4 rounds. After the OCR delivered the last page, the translation was completed in 4.4 seconds (when translated sequentially after OCR, it takes 26 seconds) - indicating that the parallelism is working.
However, the task "succeeded" before rendering: after the OCR results were returned to the parent task in step 3, a library was written again, the translation was in an intermediate state, the status was already "Succeeded" in memory, and writing this state caused the parent task to transition to the final state. The CAS operation started by the rendering stage was rejected. The fix: the library is no longer written in that location; instead, the results are written along with the start of the rendering stage (`fix/parallel-render`), and a code guard is added to scan the source code.
During this test, OCR itself was also slow (77, 14, 12, and 26 seconds for the four pages; in the morning, the same document took 8, 12, 5, and 3 seconds; the first page was waiting for the translation and had no other requests). This was due to fluctuations on the GLM server.

## Re-testing After the Fix, Rendering Preparation Moved Earlier (2026-11-01)

After fixing the rendering process, the same 34-page document takes 55 seconds (74 seconds in the sequential process). OCR takes 31 seconds (GLM is back to normal), translation is completed in 3.4 seconds after the OCR delivers the last page, and rendering takes 16 seconds.
The rendering is slower than in the sequential process (9 seconds) because, in the sequential process, the "rendering preparation" (page analysis, text layer removal, etc., tasks that do not involve translation) overlaps with the entire translation stage. In the parallel process, it requires the entire document, and step 3 was not started. The user: "Okay, let's move the rendering preparation earlier". Now, rendering is started as soon as OCR is complete (`perf/render-prepare-after-ocr`), overlapping with the last round of translation, making the translation wait for the rendering to complete. If translation fails or is canceled, the handle is discarded (`kill_on_drop`).
Also, the description for entering the "translating" state in the parent task has been changed in the parallel mode to "OCR is in progress, translation starts following OCR" (previously, it was "OCR is complete, translation starts").
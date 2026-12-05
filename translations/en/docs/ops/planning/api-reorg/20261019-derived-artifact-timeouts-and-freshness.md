> English translation of [docs/ops/planning/api-reorg/20261019-派生产物超时与新鲜度.md](../../../../../../docs/ops/planning/api-reorg/20261019-派生产物超时与新鲜度.md). The Chinese original is authoritative.

# Timeouts and Freshness of Generated Artifacts

2026-10-19, branch `fix/derived-artifact-timeouts`. This fixes issues detailed in:
[Audit of Correctness and State Consistency](20261019-correctness-and-state-consistency-audit.md)
Specifically, sections 8 and 9 of:
[3. Disk Products and Cache](20261019-correctness-and-state-consistency-audit-details/3-disk-artifacts-and-cache.md), and the Rust portion of section 7.

## Problem

- Section 8: Page previews, covers, and thumbnails use `Command::status()` in Python, and currently have no timeouts. File exports share 2 slots from `DownloadGeneration`.  Requests that are accepted are not canceled if the client disconnects, leading to the slots being filled if a process hangs twice.  This causes all subsequent file requests (including `translated.pdf`) to queue up, requiring a server restart.
- Section 9: The cache for PDFs, Word documents, linearized PDFs, and page previews only checks the modification time (`product >= each input`). During the generation process, the input file can be replaced or renamed. The resulting artifact has a timestamp older than the new input, but contains the old content and is considered fresh.  Even on filesystems with low timestamp precision, rewriting an input file within the same tick will still be considered fresh due to the `>=` comparison.
- Section 7 (Rust portion): The cover is written directly to the target file. If the process is killed midway, a partial JPG file is left behind, which is then used as if it were a complete file.

## Solution

1. **Page previews, covers, and thumbnails will use the same `build_with_command` as PDFs and Word documents:** with a timeout of 60 seconds.
   (Rendering a single page typically takes hundreds of milliseconds to a few seconds. Comparing a PDF takes 120 seconds, and a Word document takes 600 seconds, representing an entire book).  The process will write to a temporary file and then rename it.
   If the timeout is reached, a `500` error with the name "builder timed out" will be returned, just like with PDFs and Word documents.  A new status code will not be created.
   The exit code 3 for page out-of-bounds errors will remain 404 (`build_with_command_and_exit_check` will still check the exit status).
2. **`run_supervised` timeouts will kill the entire process group:** When a subprocess is spawned, it creates its own process group. A timeout will send a SIGKILL signal to the entire group.
   Previously, only the direct subprocess was killed (`child.kill()`). With Word exports (which start a node in a pipeline) and merging translations (which also start subprocesses), child processes would remain alive, continuing to consume CPU and write to the output directory.
   The trade-off: When Ctrl-C is used to stop the development server, running generation processes will no longer receive SIGINT and will either complete or time out.
3. **Freshness will be determined by the input timestamp recorded before generation:**  Before generation begins, the timestamp (path, size, modification time in nanoseconds, inode) of each input file will be recorded.
   This data will be written to a `.inputs.json` file next to the generated artifact, along with the artifact's own timestamp (taken from the temporary file before renaming).
   When checking freshness, the recorded artifact timestamp must match the current timestamp of each input file.
   - If an input file changes during generation: The timestamp of the *old* input is recorded. This request will proceed normally (generating the artifact from the input as it existed at the time of the request, ensuring consistency). The next request will fail because the timestamps will not match, triggering a regeneration.  If "discard results and regenerate" is not selected, a Word document that takes ten minutes to generate will repeatedly regenerate if the input file changes.  If "return an error" is not selected, the original request was valid.
   - If a file is rewritten within the same tick: The inode is atomically replaced, the size is often changed with a rewrite, and even on filesystems with sufficient precision, the nanosecond timestamp will be different, allowing for differentiation.  The only scenario where this will not be detectable is "a file is rewritten in place, the size remains the same, and the modification time falls within the same tick," which is a highly improbable event.
   - If writing the record fails, this request will still proceed, but the next check will fail, and the artifact will be regenerated.
4. **Caches for files without records will still be checked based on modification time (`>=`):** Before this change, caches for artifacts without records were created. Treating all of these as stale would force the regeneration of every Word document (which can take several minutes).  They will be recorded *after* the input has changed and a new generation has started.
   For artifacts that are recorded but are not from the current machine (due to synchronization across multiple devices or manual copying), the modification time will be used for checking freshness.  This is because the record cannot definitively state whether the artifact was generated on the local machine.  Treating them as stale would cause devices to continuously rebuild and synchronize, creating a loop.  The record file itself will be synchronized, and the inode mismatch on the other side will again revert to the modification time, preventing a misclassification as fresh.  If the record cannot be read or the version is incorrect, the artifact will be treated as stale.
5. **Covers and thumbnails will continue to use the "file exists, use it" approach, without recording the input:** (The source PDF remains unchanged).  Merged table of contents will be named based on the content fingerprint and will not be subject to this change.

## Out of Scope

- The audit sections 3 and 4 (related to translation revisions not being cached in Word cache keys, and merging fingerprints) are not affected.
- The non-atomic write of background cache cleanup during the rendering phase (the Python portion of section 7) is not affected.
- The subprocess that counts the number of PDF pages during upload (`retainpdf-ingest`'s `uploads/pdf.rs`) already has a timeout and is not affected.

## Impact on Frontend

No impact: The address and return structure remain unchanged.  Previously, a hanging render would wait indefinitely. Now, a timeout will result in a `500` error, which will appear as a normal load failure on the frontend (e.g., the image doesn't load, or the download fails).  No frontend changes are required.
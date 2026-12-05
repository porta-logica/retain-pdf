> English translation of [docs/ops/planning/backend-review/20261028-数页数时不留流的内容.md](../../../../../../docs/ops/planning/backend-review/20261028-数页数时不留流的内容.md). The Chinese original is authoritative.

# Reducing Memory Usage When Counting Pages (2026-10-28)

[Uploaded data written to disk](20261024-Stream%20Uploads%20to%20Disk.md) - Leftover note: "lopdf parses the entire document into memory, and the memory budget is based on the file size."

## Problem

After uploading, the number of pages is counted (`retainpdf-ingest`'s `uploads/pdf.rs`). Previously, `lopdf::Document::load` was used: the entire file was read into a `Vec`, and then each object was parsed. **A copy of the content of each stream (images, page content, fonts) was retained within the `Document` object.** This resulted in a peak memory usage of more than twice the file size, while the memory budget (`RUST_API_UPLOAD_BUFFER_MIB`, default 512) was only allocated based on the file size. When multiple large files were uploaded simultaneously, the allocated memory was insufficient.

Only the page tree (directory -> page tree node -> page) is needed to count pages. These streams are not used.

## Solution

- Replaced `Document::load` with `Document::load_filtered`, using a filter function `keep_page_tree_objects`: regular streams are discarded (returning `None`), while dictionaries and arrays are kept. Object streams (`ObjStm`) must be retained, as the page tree dictionary may be contained within them; lopdf reads and then unpacks them.
- A detail about the filter function in lopdf 0.32 is noted in the comments: the outermost object retained is the one passed in (the return value is only checked for `None`), while objects extracted from the object stream are the values returned. Streams are not stored in object streams, so the object stream can return anything.
- The peak memory usage is now: the entire file read into memory, plus the stream currently being read, plus the page tree and object stream. The memory budget still depends on the file size, and now aligns with the actual memory usage.
- No new dependencies were added. `mmap` (mapping the file into memory) was not used because files mapped on Windows cannot be renamed, and renaming is part of the upload process; the benefits do not outweigh the complexity.

## Results

9 real-world papers in the repository (`tests/fixtures/pdfs/`, 0.6 MB to 20 MB, containing object streams, cross-reference streams, and 166 pages):

| File | File Size | Streams Retained (Original) | Streams Retained (New) |
|---|---|---|---|
| d3cs00837a-69p.pdf | 20.1 MB | 19.8 MB | 0 |
| yakubenko-halogen-lithium-10p.pdf | 9.3 MB | 9.3 MB | 25 KB |
| cr5c00021-55p.pdf | 5.7 MB | 5.9 MB | 254 KB |
| navier-stokes-166p.pdf | 3.0 MB | 3.2 MB | 474 KB |
| 1.pdf | 2.2 MB | 2.2 MB | 81 KB |
| Remaining 4 | 0.6–2.7 MB | Approximately the file size | 0 |

Now, only object streams are retained.

## Verification

- A new test `uploads::pdf::tests::page_counts_match_a_full_load_without_keeping_the_streams`: compares the page count of 9 papers, one at a time, using the filtered method and the full load method. The filtered method produces the same page count as the full load method, and matches the page count written in the filename. Only object streams are retained, and the number of bytes is equal to the object streams obtained from the full load.
- The test that checks for the fix (reverting to `Document::load`) fails (turns red) and then passes (turns green) when the change is reverted.
- All tests for `retainpdf-ingest` pass. See the merge instructions for the complete pre-merge checks.

## Not Done

- The entire file is still read into memory at once (see the `mmap` note above).
- Fixing corrupt PDFs is still handled by a PyMuPDF subprocess. The memory usage of that subprocess is not managed by this component, and this remains unchanged.
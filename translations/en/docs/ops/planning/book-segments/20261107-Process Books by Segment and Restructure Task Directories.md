> English translation of [docs/ops/planning/book-segments/20261107-书按段走和任务目录新结构.md](../../../../../../docs/ops/planning/book-segments/20261107-书按段走和任务目录新结构.md). The Chinese original is authoritative.

# Book Structure Changes: Segment-Based Approach (2026-11-07)

## Background

User (2026-11-07): "There are still some issues with the segmented translation of our articles in the backend, and with the segmented OCR. We need to synchronize these processes. Additionally, we need to design the file system structure for storing these files."

After reviewing the current status and the proposed solution: "We can reorganize the book into segments as you suggested, using the structure you outlined. We will disregard the old approach."

## Current Status

### OCR and Translation are Parallel, but Each Side Re-processes the Entire Book

(2026-10-31, 2026-11-01) [OCR and Translation Parallelization](../translation-package/20261031-Parallel%20OCR%20and%20Translation.md), [OCR Completion and Page Turn](../translation-package/20261101-Translate%20Each%20Page%20as%20OCR%20Finishes.md)
GLM-OCR and the official Paddle split the book into sections of 10 pages each.
After completing a section, the results are published, and the translation process follows. The problem lies in the fact that both OCR and translation currently treat the entire book as a single unit:

- **OCR Side:** GLM normalizes all pages of a completed section, writing a single `ocr/stream/document.v1.json` file (`glm_ocr_driver.py`'s `publish` function. The module description states: "Normalizing 100 pages takes 0.4 seconds, so the entire prefix is re-created for each section"). Paddle rebuilds the entire document for each section, even if some pages are missing, creating empty pages. For a 6574-page book, this results in approximately 658 sections, and each document rewrite requires approximately 658 operations, resulting in a 570MB file.
- **Translation Side:** Each section (`streaming_flow.py`) re-reads the entire streamed document, performing cross-page and inter-paragraph stitching, verification, page layout, and context window calculations on all available pages. The results are then written back to disk (`save_pages` without specifying a page range), and breakpoints are updated for all pages.
- The total workload for both sides increases quadratically with the number of pages. The translation speed has only been measured on a 34-page document.
- Additionally, during the full-book translation preparation (which does not follow the OCR process), the entire book is stored three times (`book_flow.py`'s three instances of `save_pages`), which takes several minutes per copy for large books (this issue was noted on 2026-11-03). Paddle submissions do not record intents, causing processes to crash during submission, leading to re-submissions and duplicate charges for the same sections.

### Task Directory: Single Large Files, Duplicate Copies, and Inconsistent Data

- **File Naming:** Both sides write the file names in different places: Rust (`retainpdf-core/src/storage_paths/constants.rs`) and Python (`retainpdf_base/output_layout.py`). The Python side uses literal strings throughout the `md/` and `specs/` directories, while Rust allows for environment variable changes.  `.translation-checkpoints` is defined in 4 places, and `revisions.v1.jsonl` in 3 places. The documentation at `docs/core/api/storage.md` is missing information about `md/`, `specs/`, and several recent additions.
- **File Size:** The OCR `ocr/normalized/document.v1.json` file for a 6574-page book is 570MB, and the `ocr/stream/document.v1.json` file is also 570MB (the task failed, so hard links were not created). The diagram book (`artifacts/render_prepare/obstacle_scan/scan.json`) is 3.78GB, and the `drawings.json` file for `rpr_fit` is 1.74GB (this caused the Typst engine to crash). Other large files include `translation_debug_index.json` (68MB), `translation_diagnostics.json` (41MB), translation stdout logs (180MB), request logs (113MB), and checkpoints (9.8MB), which are parsed every time they are read.
- **Redundancy:** `artifacts/output.linearized.pdf` (344MB) and the translated PDF in `rendered/` (342MB) are duplicated. The `book-overlay.typ` file and `book-overlay-sources/*.typ.prebuilt` files are identical byte-for-byte, with two copies of each (39MB each). GLM segments are stored once in the task and once in the shared cache.
- **Inconsistent Data:** Stage logs are appended. `visual_profile_pages/` uses a key based on "path + size + modification time," leading to an ever-increasing number of files (11,376 files for a 6574-page book). The `overlay_book.py` script falls back to the `book-sanitize/` directory under the output root if a temporary directory is not specified, and this directory is shared across tasks, leading to accumulation of files (currently 2557 files).
- **Versioning:** Only the previous version is renamed to `.previous.pdf`. When successfully cleaned, it is deleted.
- **Reusing OCR Tasks:** Reusing OCR tasks from other jobs creates empty `source/` and `ocr/` directories (`JobPaths::create_all` creates 8 directories).
- **Shared Cache:** The shared cache (`_glm_ocr_chunk_cache/`, `_translation_unit_cache/`, etc.) and task directories are located in `data/jobs/`. There are two old caches in `data/` from 2026-10-31.

## Decisions

### 1. Segmentation

- **Segment:** A segment is a continuous sequence of pages (e.g., pages 1-10 are segment 1, pages 11-20 are segment 2, etc.). The number of pages per segment (`segment_pages`) is fixed for each task and defaults to 10, matching the page size used for splitting by GLM and Paddle. A single environment variable will be used to define this value. The last segment may have fewer pages.
- OCR, translation, and layout processes will track progress and store data on a per-segment basis, ensuring consistency in the segment numbering. Layout processes will be divided into chunks of 1024 pages for compilation (`overlay_chunk_compile.py`), and this will be adjusted to use whole segments.
- Page ranges will still be extracted into separate PDF files, with the segment number based on the page number within the child PDF.

### 2. Segmented OCR Storage

- After completing each section, only the pages within that section will be normalized (along with a few surrounding pages for cross-page processing, as described in the "Cross-Page Handling" section below). These pages will be written to individual files in the `ocr/pages/` directory (e.g., `page-0001.json`), representing the original page content. The segment manifest will be updated in `ocr/segments.json`.
- Document-level fields (excluding the `pages` section in `document.v1`) will be written to `ocr/document.json`.
- `ocr/segments.json` will replace `ocr/stream/manifest.json`:  It will have a schema (`schema=ocr_segments_v1`), a sequence number (`seq`), the number of pages in the segment (`segment_pages`), the total number of pages, and information about each segment, including `index`, `first_page`, `last_page`, `state` (pending, ready, failed), `failed_pages`, `done`, `failed`, and `error`.  Pages will be written before the manifest, using an atomic operation, similar to the current process.
- The full `ocr/normalized/document.v1.json` file will be retained initially but will only be combined once during the OCR completion process (instead of for each section) to provide a complete document for readers (rendering, viewers, downloads, `normalized_document_sha256`). The `ocr/stream/` directory will no longer be used. Once readers have switched to reading pages individually, a decision will be made about whether to convert the entire file into a download-on-demand format.
- New read and write interfaces will be added to `retainpdf_base`: `OcrPages.read(indices)`, `iter_pages()`, `ready_pages()`, and `assemble()` (for combining the entire document). OCR, translation, and rendering processes will only use these interfaces, avoiding direct path manipulation.

### 3. Incremental Translation by Segment

- Each round will only process newly arrived segments. The system will read new pages, perform cross-page and inter-paragraph stitching and verification only on the "new pages plus one page before and after" (specific window details are in the "Cross-Page Handling" section below), and apply page layout and context window calculations only to the new pages and any pages within the window that have been modified.
- Only modified pages will be written back (`save_pages` with a page range), and checkpoints will be stored by segment (see `translated/checkpoint/` in the directory structure). Each round will only update the segments that have been processed.
- The full-book translation preparation phase will also be modified to either store the entire book once or store it by segment.
- Any steps that require information about the entire book (if any) will be performed only in the "last round."

### 4. Segmented Layout

- The results of the layout preparation process will be stored by segment: Instead of a single, large `scan.json` file, `obstacle_scan` will store individual files for each segment (e.g., `render/prepare/obstacle_scan/0001.json`).
- The `visual_profile_pages/` files will be merged into segment-based files, and the modification time will no longer be included in the keys (so that the size does not continuously increase when a segment is recomputed).
- The input `drawings.json` file for `rpr_fit` will be split into separate files for each layout chunk.
- The working directories for the rendering engine (Typst, rpr_fit, book-sanitize) will be located in the task's own `render/work/` directory and will be cleaned after the task is completed, instead of being written to the output root directory.

### 5. New Task Directory Structure

```
jobs/<task_id>/
├── layout.json               Directory version: {"schema":"job_layout","version":2,"segment_pages":10}
├── specs/                    Inputs for each stage (as before, rewritten on each run)
├── source/<filename>.pdf
├── ocr/
│   ├── raw/<service_provider>/         Original results from the service provider: split chunks (e.g., chunk-0001-0001-0010.json) + chunks.json; Paddle split PDF; MinerU unbundled output
│   ├── pages/page-0001.json  Normalized pages, one per segment
│   ├── document.json         Document-level fields
│   ├── segments.json         Segment manifest (used by OCR and translation for synchronization)
│   ├── report.json           Normalization report
│   └── normalized/document.v1.json   Transition period: combined once upon completion
├── md/                       Full Markdown file, images/page-N/ (as before, for readers and downloads)
├── translated/
│   ├── pages/page-0001.json  Translated pages
│   ├── manifest.json
│   ├── checkpoint/           head.json + segments/0001.json (per segment)
│   ├── journal/              Request logs (per file)
│   ├── generations/          Historical snapshots (formerly .translation-checkpoints/, hard links)
│   ├── revisions.v1.jsonl
│   └── memo/                 Cross-page stitching records, domain context, etc.
├── render/
│   ├── prepare/<step>/       Original artifacts/render_prepare/; segment-based storage for each step
│   ├── prewarm/              Original artifacts/render_prewarm/
│   ├── work/                 Engine working directory, cleaned after task completion
│   └── outputs/
│       ├── 0001/<filename>-translated.pdf   Rendering pass #1
│       └── 0002/…
├── reports/                  Diagnostics, QA, debugging index, token usage, pipeline summary (original JSON files from artifacts/)
├── exports/                  Generated on demand for downloads: linearized PDF, side-by-side view, docx, preview; can be deleted at any time
└── logs/
    ├── events.jsonl          Task events (Rust)
    ├── pipeline_events.jsonl Pipeline events (Python)
    └── runs/<sequence_number>-<stage>.stdout.log / .stderr.log   One log file per run, not appended
data/cache/                   Shared cache for all tasks, moved from data/jobs/
├── glm-ocr-chunks/
├── translation-units/
├── agent-requests/
└── domain-context/
```

- Only directories that are used will be created: Tasks that reuse OCR from other jobs will no longer have empty `source/` and `ocr/` directories.
- **Rendering Versions:** A new directory will be created for each rendering pass, including a version number. The database will record the path to the current version (`output_pdf`), and the default is to keep the current and previous versions (`RETAIN_RENDER_KEEP_VERSIONS`, default 2). Older versions will be deleted periodically. The previous version will no longer be deleted after a successful run.
- **Duplicate Files:** The duplicate copies of `book-overlay.typ` will be reduced to one. The possibility of the rendering process directly generating a linearized PDF will be explored to avoid creating a separate linearized PDF (if possible, the `exports/` directory will not be used for this purpose; otherwise, it will be created as needed but not considered a duplicate).
- **File Size Limits:** Files will be split into pages and segments whenever possible. Large files such as the debugging index and diagnostics will be split into segments or generated only when needed.

### 6. Naming Conventions

- A new `contracts/job-layout.v1.json` file will be created, defining the directory version, each directory, and the relative path of each file (with placeholders, such as `ocr/pages/page-0001.json`).
- Constants in Rust (`retainpdf-core/src/storage_paths/`) and Python (`retainpdf_base/output_layout.py`) will remain in the code, and tests will verify that they match the new table. Any mismatches will result in test failures. Directory names defined using environment variables in Python will be removed. Duplicate constants (`.translation-checkpoints` in 4 places, `revisions.v1.jsonl` in 3 places) will be reduced to one.
- The `docs/core/api/storage.md` file will be updated to reflect the new table.

### 7. Legacy Task Handling

- Existing tasks will not be migrated or have new features applied. Only new tasks (`layout.json` version 2) will use the new structure.
- Existing tasks will still be accessible and downloadable. The system will maintain records of the paths to the various artifacts (e.g., `output_pdf`, `normalized_document_json`) in the database. These paths will be used to locate the files. A message will be displayed to users indicating that new features are only available for tasks that have been re-run using the new structure, similar to the existing `LEGACY_JOB_UNSUPPORTED_MESSAGE`.
- Existing tasks that are re-run will continue to use the old structure until they are re-run as new tasks. The new structure will not be written to the old directories.

## Implementation Plan

Each change will be implemented in a separate branch, and all checks will be performed before merging.

| Step | Branch        | Description                                                                                                                                                                                               |
|------|---------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1    | `feat/job-layout-contract` | Create `contracts/job-layout.v1.json`; tests for Rust and Python constants against the table; create `layout.json`; create directories only when used; remove duplicate constants; rewrite `storage.md`. |
| 2    | `feat/ocr-segments` | Implement OCR storage by segment:  `retainpdf_base` read/write interfaces for pages; GLM and Paddle normalize only new segments, write to `ocr/pages/` and `ocr/segments.json`; combine into a single file at completion; remove `ocr/stream/`; modify Rust OCR stream marker to recognize the segment manifest; create a single `segment_pages` environment variable. |
| 3    | `feat/translation-segment-rounds` |  Translation processing for each round will only handle new segments and boundary windows; the segment number will be determined by the first chunk; only write modified pages; modify the full-book translation preparation to store by segment.                                                                    |
| 3b   | `feat/translation-checkpoint-segments` | Store checkpoints by segment (`head.json` + segment file); recalculate only the segments that have been processed in each round; snapshot only the modified pages; Rust code for reading checkpoints will also be modified.                                                                 |
| 4    | `fix/paddle-dispatch-intent` | Ensure that Paddle submissions record intents, so that re-submissions do not result in duplicate charges.                                                                                                |
| 5    | `feat/render-segments` | Implement segmented storage for rendering: `obstacle_scan` will no longer be a single large file, but will be split into individual files for each segment; merge `visual_profile_pages/` into segment-based files; the working directory for the rendering engine (Typst, rpr_fit, book-sanitize) will be placed in the task's own `render/work/` directory and cleaned after task completion; create a new directory for each rendering pass (including a version number). |
| 6    | `feat/job-layout-v2` | Implement the new directory structure for new tasks (including `reports/`, `exports/`, `logs/runs/`, `translated/pages/`, etc.), and update the database, downloads, and viewers accordingly.                                                                                             |
| 7    | `feat/shared-cache-dir` | Move the shared cache to `data/cache/` (the old cache in `data/jobs/` will be cleaned up).                                                                                                                            |

Steps 2 and 3 are the core of the "OCR and Translation Synchronization" effort. Step 1 will be completed first, and new paths will be added to the table in each subsequent step.  The interfaces, download addresses, and artifact keys (e.g., `output_pdf` in `artifacts`) will remain unchanged for the frontend. Any changes will be documented in `docs/ops/planning/api-reorg/` and communicated to the frontend team.

## Verification

- **Per-Step Verification:** For each step, verify that the results for a 34-page document (one instance of GLM and one instance of Paddle) are identical to the old approach. Verify that the translated text is the same as the translation unit cache (no additional charges).
- **Large Book Verification:** Use a diagram book (1265 pages) to re-run OCR + translation. GLM segments will use the shared cache, so no additional charges will be incurred for OCR. Translation segments that hit the translation unit cache will also not incur charges; segments that do not hit the cache will be charged. Ask before running the large book to ensure that there are sufficient funds. Track the following metrics: time taken for each section to be published, time taken for translation preparation in each round (with a goal of not increasing with the number of pages received), the largest individual file size, and the total directory size.

## Cross-Page Handling

The following describes the cross-page handling process, which was reviewed step-by-step on 2026-11-07.

### OCR Normalization

- **Page-by-Page Processing:** The OCR normalization process currently operates on a page-by-page basis. The main obstacle to segmenting is the page number.
- **Dependencies on Other Pages:** The following elements depend on the page number: directory listings, text streams, block classification, page overflow cropping, GLM duplicate title detection (only within the same page), image captions linked to images, estimated row geometry, and cross-page splitting.
- **Changes Required:** When segmenting, each of these elements needs to be modified to reference the "segment start page" instead of the absolute page number. After making these changes, tests will be added to ensure that the normalized output for a given page remains the same whether it is processed individually or as part of a segment (GLM output should be byte-for-byte identical, and Paddle output should be identical when segments are aligned).
- **Document-Level Fields:** Document-level fields (e.g., `assets` (a table of images for the entire document), `derived.provider_signals` (summaries for each page), `page_overflow_clamped_block_count`) are currently calculated by scanning the entire document. In the segmented approach, each segment will only contain the data for that segment, and the full document data will be combined only once when creating the entire document.

### Translation Preparation

- **Page Policy:** The page policy ( `run_page_policy_stage`) is currently

- Checkpoint storage by segment: `translated/checkpoint/head.json` (identity, stage, iteration, progress summary) + `segments/0001.json` (hash, fingerprint, and blocks awaiting translation for each page in this segment). Each update only recalculates and rewrites the segments that have been modified; the progress summary is accumulated by segment.
- Snapshots only include pages that have been changed; unchanged pages retain the links from the previous iteration (they are still linked in the next iteration's catalog, but their hashes are not recalculated).
- The "Are the translation units determined?" check is now performed by querying the members of each unit, rather than scanning the entire book for each unit.
- The three Rust modules for reading checkpoints ( `translation_checkpoint_resume.rs` for resuming after a failure, `translation_revisions.rs` for writing back changes, and `live_translation.rs` for real-time progress) are now updated to read `head.json` and the segment files.

## Undecided

- When will the entire `ocr/normalized/document.v1.json` file no longer be written? This will be determined when rendering, the reader, and downloading are all changed to read page by page; a separate decision will be made at that time.
- Can the PDF be linearized directly from the layout process (step 5)?
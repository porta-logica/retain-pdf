> English translation of [docs/ops/problems/20260606_渲染提速.md](../../../../../docs/ops/problems/20260606_渲染提速.md). The Chinese original is authoritative.

# 20260606 Rendering Speed Improvement: PDF Physical Deletion Optimization Log

## Background

Currently, the most time-consuming part of the rendering phase in RetainPDF is not the Typst text rendering itself, but the cleaning and preprocessing of the original PDF, particularly the "physical deletion of the original text" process.

For a typical editable PDF, the ideal process is:

1. Find the original text regions to be deleted based on OCR/normalized document bounding boxes (bboxes).
2. Parse and rewrite the page content stream using pikepdf.
3. Delete the text rendering tokens within the identified regions.
4. Render the translated text using Typst.

This approach results in a cleaner output, reduces reliance on white block masking, and minimizes the issue of background text artifacts in browser-based PDF rendering. However, with large PDFs, PDFs with many Form XObjects, numerous vector paths, or complex page objects, this implementation can be very slow.

The goal of this optimization is not to continue adding rules, but to reduce the algorithmic complexity and redundant I/O at the underlying level, bringing the physical deletion time for a 500-page PDF within an acceptable range. The current goal is to ensure that most normal PDFs complete the cleaning of the original PDF within seconds, while complex pages have a clearly defined fallback mechanism to avoid slowing down all pages.

## Original Bottlenecks

### 1. Excessive Page Geometry Scanning

The previous logic frequently called PyMuPDF's `page.get_bboxlog()` to determine if a given bbox contained images, lines, formulas, or complex objects. This interface expands the page rendering log.

The problem is:

- It's acceptable for normal pages.
- Form XObject pages are expanded into internal objects.
- Vector graphics, charts, and complex backgrounds can generate a large number of path/image/fill/stroke records.
- During the planning phase, it's only necessary to determine "whether it's potentially problematic" and "which regions might conflict," not necessarily to expand all underlying objects.

Therefore, the previous logic performed an expensive page-level scan to determine "whether to delete text" for complex pages.

### 2. Full-Scan of `item x rect`

Many checks essentially involve rectangle intersection problems:

- Whether an OCR item bbox overlaps an unsafe vector rect.
- Whether a target rect intersects a drawing rect.
- Whether the deletion area needs to avoid a guard rect.

The previous implementation often used nested loops:

```text
for item in items:
    for rect in unsafe_rects:
        if overlap(item, rect):
            ...
```

If a page contains hundreds of OCR items and thousands of drawing rects, this `O(n*m)` scan quickly escalates. When multiplied by the number of pages in a large PDF, the overall time becomes unstable.

### 3. Global Rect Merging Approaching `O(n^2)`

The candidate rectangles need to be merged to avoid generating too many small strips. The previous merging method frequently involved repeated comparisons between all rectangles, potentially approaching `O(n^2)` in the worst case.

This problem is amplified in pages with tables of contents, reference lists, tables, and dense formulas.

### 4. Uneven Load on Rewrite Worker

Parsing and rewriting the content stream with pikepdf is CPU-bound. If the previous logic divided the PDF into chunks based on page number, a worker might receive a particularly heavy page, while other workers have already finished, causing the overall process to wait for the last heavy chunk.

A typical scenario is that the total number of pages isn't excessive, but the last segment of the rewrite takes a long time.

### 5. Repeated Calculation of Stable Facts During Prewarming and Rendering

Information such as whether a page contains Form XObjects, the size of the content stream, and the candidate pages for deletion is relatively stable within a job. The previous implementation involved repeated scanning and checking during planning, prewarming, and rendering, leading to the same cost being incurred multiple times.

## Current Underlying Optimization Plan

### Execution Flow

The current physical deletion process can be divided into four layers:

```text
normalized document / translated items
    ↓
planning: Generates strip rects, protected rects, and skips metadata for each page.
    ↓
manifest: Caches page features and candidate deletion plans.
    ↓
rewrite: Parses the page content stream with pikepdf and deletes text rendering operations.
    ↓
render source: Determines whether to enter a fallback based on changed, skipped, or no-effect pages.
```

The corresponding files are approximately:

```text
source_cleanup/planning/planner.py
    Responsible for converting OCR/translated items into page-level deletion plans.

source/prewarm_manifest_io.py
source/prewarm_contracts.py
    Responsible for persisting candidate deletions, page features, and skip results.

source_cleanup/pdf/document.py
    Responsible for opening the PDF, concurrently rewriting page content streams, and saving the output.

source_cleanup/pdf/stream_engine.py
    Responsible for actually parsing content stream tokens and determining whether text rendering (e.g., Tj/TJ) hits the deletion region.

source/render_source.py
    Responsible for connecting the physical deletion results to the subsequent rendering source selection and fallback.
```

It's important to note that planning should only answer "which pages and regions are worth trying to delete." The rewrite phase actually modifies the PDF. The fallback mechanism should not retroactively influence the underlying fact-based judgment of planning, otherwise, rule conflicts will continue to arise.

### 1. Using Spatial Index to Replace Full Rectangle Scanning

Core file:

- `backend/scripts/render/source_cleanup/planning/spatial_index.py`

A `RectOverlapIndex` is introduced to sort the rectangles on a page in the y direction, then use `bisect_right` to find the potentially overlapping candidate ranges, and then perform a quick rejection in the x direction.

This solves problems such as:

```text
item bbox -> Does it intersect an unsafe vector rect?
target rect -> Does it intersect a drawing rect?
```

The current implementation is very lightweight:

```text
RectOverlapIndex
    rects: Rectangles sorted by y0.
    y0_sorted: A separate array of y0 values used for `bisect`.

overlaps_any(target_rect)
    1. Use `target_rect.y1` to perform a binary search on `y0_sorted` to get the potential prefix for intersection.
    2. Skip rectangles where `y1 < target.y0`.
    3. Perform a quick rejection using x0/x1.
    4. Finally, calculate the actual intersection area.
```

The previous logic scanned all rects for each item. The new logic first prunes the candidates based on the y-range and only checks a small number of potentially intersecting rects.

The underlying complexity is reduced from approximately:

```text
O(items * rects)
```

to something closer to:

```text
O(rects log rects + items * local_candidates)
```

where `local_candidates` is typically much smaller than the total number of rects on a page.

### 2. Grouping Page Coordinates and Bboxlog Once

Core file:

- `backend/scripts/render/source_cleanup/planning/coordinate_resolver.py`

The previous logic often repeatedly read the same page's geometry information in different checks. Now, the extraction of page coordinates, text/image/vector rects is streamlined into a single grouping.

This is important because:

- The same page's geometry information is only parsed once.
- Text rects, image rects, and unsafe vector rects are returned in the same result.
- The planner only consumes structured results and no longer scans the page itself.
- It also selects the coordinate interpretation method for OCR bboxes, reducing coordinate system errors like "left/upward offset."

This is not just for code cleanliness, but to avoid each strategy module calling the underlying PDF scan multiple times.

The key structure here is:

```text
PageBBoxResolver
    text_rects
    text_index
    image_rects
    unsafe_vector_rects
    unsafe_vector_index
    preferred_candidate
```

`preferred_candidate` uses the overlap ratio between OCR bboxes and the page's text rects to select the coordinate interpretation method. This is more stable than guessing `top_left` / `pdf_matrix` in the business layer.

### 3. Fast Planning for Pages with Form XObjects, Without Expanding Internal Geometry

Core file:

- `backend/scripts/render/source_cleanup/planning/page_probe.py`
- `backend/scripts/render/source_cleanup/planning/planner.py`

Pages with Form XObjects were a common source of slowdown. Because MuPDF expands the contents of XObjects, and pikepdf's page-level content stream rewriting cannot reliably delete text within XObjects.

Therefore, the new strategy is:

1. Use a cheap method like `page.get_xobjects()` or page feature detection to determine if a page contains Form XObjects.
2. During the planning phase, do not expand the internal bboxlog of XObjects.
3. For these pages, only generate page-level candidates based on OCR bboxes.
4. In the execution phase, preserve the `skipped_form_xobject` metadata.
5. If the physical deletion is ineffective for these pages, fall back to the cover or visual background rendering.

The key to this design is acknowledging the limitations: page-level pikepdf rewriting is not a universal solution. When text within a Form cannot be deleted, it should not slow down the planning phase for the entire book just to "attempt deletion."

This is not abandoning deletion, but separating the cost and semantics:

```text
If text can be deleted in the page stream: pikepdf strip
If the text inside a Form is uncertain: mark as `skipped_form_xobject`
If there is still residual text: use cover/visual background fallback
```

This allows for easier troubleshooting later, avoiding confusion between "the planning phase skipped complex internal expansion" and "residual English text remains."

### 4. Caching Page Features in Prewarm Manifest

Core file:

- `backend/scripts/render/source_cleanup/planning/page_features.py`
- `backend/scripts/render/source/prewarm_manifest_io.py`
- `backend/scripts/render/source/prewarm_contracts.py`

A `PageCleanupFeatures` is introduced to record:

- `content_stream_size`
- `has_form_xobjects`

This information is used during planning, scheduling, and fallback and is relatively stable. It will now be read and written with the prewarm manifest to avoid re-probing during the rendering phase.

The manifest version has been updated to:

```text
bbox_text_strip_v18_page_features_lpt
```

### 5. Y-Band Rect Merging to Avoid Global Pairwise Comparisons

Core file:

- `backend/scripts/render/source_cleanup/planning/rects.py`

Rect merging has been changed from a global brute-force comparison to maintaining an active window based on y-bands.

Intuitively, if the y-distance between two rectangles is large, they are unlikely to merge and do not need to be compared. The new implementation takes advantage of this fact and only attempts to merge within a local y-window.

This can significantly reduce the merging cost for pages with tables of contents, reference lists, and dense formulas.

### 6. Applying Spatial Index to Vector Text Cleanup

Core file:

- `backend/scripts/render/source/vector_text.py`

The vector text cleanup previously also had a scan of `drawing x target_rects`. Now, the target rects also have a spatial index, and only potentially intersecting target regions are queried for drawing.

This optimization is consistent with the approach used in source cleanup: all rectangle intersection problems should not be implemented as a double full scan by default.

### 7. Using LPT Scheduling for pikepdf Rewrite

Core file:

- `backend/scripts/render/source_cleanup/pdf/document.py`

The pikepdf rewrite phase uses the decoded content stream size to estimate the weight of each page and then uses Longest Processing Time first (LPT) scheduling to assign chunks.

The process is:

1. Estimate the rewrite weight for each page.
2. Sort the pages in descending order of weight.
3. Assign the heaviest page to the worker with the currently smallest cumulative weight each time.

This reduces the long-tail problem where a worker receives the heaviest page at the end.

Currently, the weight is based on the decoded content stream size:

```text
_page_content_stream_weight(pdf, page_idx)
    If /Contents is a single stream: len(read_bytes())
    If /Contents is an array: sum of lengths of multiple streams
    If reading fails: return /Length
```

This weight is not perfect, but it is cheap enough and usually correlates with the pikepdf parse/unparse cost.

The logs will output `top_chunks`, which is helpful for observing whether there are still extremely heavy pages:

```text
top_chunks=34p/3289283b/11.41s,...
```

### 8. Preserving Runtime Skip Metadata

Related structures:

- `BBoxTextStripCandidates`

Now, the following information is preserved:

- `skipped_form_xobject`
- `strip_no_effect`
- `page_features`

This information will be written and read with the manifest round-trip. Subsequent rendering, events, and fallback can clearly know:

- Which pages are due to the presence of Form XObjects and were not subjected to precise deletion.
- Which pages have attempted physical deletion but were ineffective.
- Which pages were not intended to undergo heavy scanning.

This is more reliable than simply returning "deletion successful/failed" and is also helpful for subsequent strategy layering.

## Why These Optimizations Do Not Change the Core Deletion Semantics

This round of optimizations primarily focuses on improving "candidate selection" and "execution scheduling" and does not change the rules for deleting text tokens.

Parts that do not change:

- `RectOverlapIndex` only reduces the number of candidate intersections but still uses actual rect intersection for the final determination.
- Y-band merging only skips rectangles that are very far apart in the y direction; it still uses the original `rects_should_merge` within the local window.
- LPT only changes the assignment order of workers but does not change the final result written back to the page index.
- `PageCleanupFeatures` is a cache of stable page facts and does not directly decide which tokens to delete.

Parts where the strategy boundaries have intentionally changed:

- Pages with Form XObjects no longer expand internal geometry during the planning phase.
- These pages explicitly expose the `skipped_form_xobject` metadata for fallback.

This change is to avoid expensive and semantically unreliable internal expansion. Because page-level pikepdf content stream rewriting is not a universal solution, when text inside a Form cannot be deleted, it should not slow down the planning phase for the entire book.

This is not abandoning deletion, but separating the cost and semantics:

```text
If text can be deleted in the page stream: pikepdf strip
If the text inside a Form is uncertain: mark as `skipped_form_xobject`
If there is still residual text: use cover/visual background fallback
```

This allows for easier troubleshooting later, avoiding confusion between "the planning phase skipped complex internal expansion" and "residual English text remains."

## Current Results

Baseline sample:

```text
job_id: 20260606121415-e49002
```

In the previous problematic scenario, physical deletion and preprocessing could take several minutes due to complex pages. In the most recent run, the optimized path took approximately 13.08 seconds, compared to 27.9 seconds before optimization.

The latest overall statistics:

```text
FULL PLAN elapsed 0.58s
candidate_pages 200
skipped_complex 5
features 263

FULL STRIP elapsed 13.08s
changed 156
removed 14130
skipped_form 200
no_effect 44
features 263
```

Phase breakdown:

```text
candidates=0.59s
rewrite=11.64s
save=0.66s
top_chunks=34p/3289283b/11.41s,...
```

It can be seen that the largest time consumption is now concentrated in the pikepdf content stream rewrite, which is reasonable. The planning phase has now been reduced from a major bottleneck to a sub-second level.

## Verification

Executed:

```bash
python3 -m compileall -q backend/scripts/render
```

Related tests:

```bash
pytest \
  backend/scripts/devtools/tests/rendering/test_bbox_text_strip_document.py \
  backend/scripts/devtools/tests/rendering/test_vector_text_cleanup.py \
  backend/scripts/devtools/tests/rendering/test_render_prewarm.py
```

Result:

```text
62 passed
```

## How to Locate the Next Bottleneck

First, look for this line in the backend logs:

```text
bbox text strip: mode=strip pages=... text_show_ops=... candidates=... open=... rewrite=... apply=... make_stream=... assign=... save=... top_apply_pages=... top_chunks=...
```

The meaning of the fields is:

- `candidates`: Time spent on planning candidate generation.
- `open`: Time spent opening the source PDF.
- `rewrite`: Time spent parsing/stripping the content stream.
- `apply`: Time spent writing the rewritten stream back to pikepdf objects.
- `make_stream`: Time spent creating new PDF streams.
- `assign`: Time spent replacing page `/Contents`.
- `save`: Time spent saving the output PDF.
- `top_apply_pages`: The slowest pages during the write-back phase.
- `top_chunks`: The slowest chunks in the rewrite worker.

To diagnose:

```text
If `candidates` is slow:
    Prioritize checking if planning has introduced repeated bboxlog or full rectangle scans.

If `rewrite` is slow:
    Prioritize checking for particularly large pages, uneven worker chunk distribution, or repeated parsing.

If `save` is slow:
    Prioritize checking the number of output PDF objects, compression parameters, and whether intermediate files are repeatedly generated.

If `top_chunks` is significantly slower for a single chunk:
    Prioritize checking whether the LPT weight underestimates the weight of a certain type of page.

If `skipped_form_xobject` is high and there is still residual English text:
    Prioritize checking whether the fallback mechanism covers skipped/no-effect pages instead of continuing to add physical deletion rules.
```

## Design Principles

### Avoid Patching with Job/Page Rules

Deletion problems cannot be solved by repeatedly adding:

```text
If page x
If bbox is similar to a formula
If a certain block ID
```

These rules will conflict with each other and will slow down large PDFs. The current approach is to break down PDF pages into stable, underlying facts:

- Whether a page contains a Form XObject.
- The size of the content stream.
- Which OCR bboxes need to be deleted.
- Which candidate regions are ineffective for physical deletion.
- Which pages should directly use a cover fallback.

The strategy only consumes these facts and does not directly depend on specific job/page exceptions.

### Acknowledge Boundaries for Complex Pages

Page-level content stream rewriting with pikepdf is suitable for deleting text in the page stream. However, if the text is hidden inside a Form XObject, there is only a `Do` call in the page stream, and forcibly deleting text at the page level is not reliable.

Therefore, the new strategy is to:

1. Use a cheap method like `page.get_xobjects()` or page feature detection to determine if a page contains Form XObjects.
2. Do not expand the internal bboxlog of XObjects during the planning phase.
3. For these pages, only generate page-level candidates based on OCR bboxes.
4. In the execution phase, preserve the `skipped_form_xobject` metadata.
5. If the physical deletion is ineffective for these pages, use cover or visual background rendering as a fallback.

The key to this design is acknowledging the limitations: page-level pikepdf rewriting is not a universal solution. When the text inside a Form cannot be deleted, it should not slow down the planning phase for the entire book just to "attempt deletion."

This is not abandoning deletion, but separating the cost and semantics:

```text
If text can be deleted in the page stream: pikepdf strip
If the text inside a Form is uncertain: mark as `skipped_form_xobject`
If there is still residual text: use cover/visual background fallback
```

This allows for easier troubleshooting later, avoiding confusion between "the planning phase skipped complex internal expansion" and "residual English text remains."

### Prioritize Indexing for All Rectangle Problems

In the rendering cleanup process, a large number of logic are essentially rectangle overlap problems. When adding new features in the future, the default should not be to write `A x B` full scans, but to ask:

- Is the number of rectangles likely to grow?
- Can an index be created based on the page?
- Can it be pruned based on y-band / x-range?
- Can it be cached during the prewarming phase?

## Boundaries for Code Changes Going Forward

### Planning Layer

Should include:

- Bbox coordinate transformations.
- Page-level feature detection.
- Generation of strip rects and protected rects.
- Skip reasons and candidate metadata.
- Fast and cacheable rectangle judgments.

Should not include:

- Actual deletion of text tokens.
- Rewriting a large number of PDF objects.
- Business-specific rules for individual jobs/pages.
- Logic coupled with frontend event display.

### PDF Rewrite Layer

Should include:

- Opening, parsing, rewriting, and saving with pikepdf.
- Concurrent scheduling.
- Content stream weight estimation.
- Statistics on the number of deleted tokens, changed pages, and time spent.

Should not include:

- OCR item semantic judgments.
- Translation status judgments.
- Business classifications such as "is this part of the main text/formula/title?"

### Render Source / Fallback Layer

Should include:

- Selecting the source PDF based on the physical deletion results.
- Enabling cover or visual background for pages with `skipped_form_xobject` / `strip_no_effect`.
- Outputting the background source used by Typst/PDF synthesis.

Should not include:

- Re-scanning the entire book to generate a deletion plan.
- Modifying the underlying candidate logic of the planner.

This boundary is crucial. Otherwise, we risk falling back into a cycle where "rendering discovers residual English text -> fallback to planner -> planner affects physical deletion speed."

## Future Optimization Opportunities

### 1. Further Reduce Parse/Unparse Operations in the Rewrite Layer

Currently, the primary time consumption is within the pikepdf rewrite process.  Future efforts should focus on:

- Checking for redundant page parsing.
- Caching decoded content using object streams.
- Rewriting only streams that contain matched tokens.
- Merging multiple small streams to reduce overhead in the Python layer.

### 2. Move More Stable Preprocessing Steps to After OCR

After OCR is complete, we already have the source PDF, the normalized document, and most bounding boxes. We can immediately perform the following tasks:

- Page feature probing
- Candidate planning
- Background/pseudo-copyable determination
- Generation of deletion candidate manifests

This allows the rendering preprocessing to complete in parallel, and the render stage only consumes the pre-existing manifests.

### 3. Implement More Granular Strategies for Form/XObject Pages

The current strategy is "fast plan + skip metadata + fallback."  We can further refine this by:

- Applying visual-only background processing to pages with a high proportion of text within Forms.
- Continuing to use pikepdf physical stripping for regular pages.
- Only stripping text at the page level for mixed pages, while ensuring that Form regions are fully covered.

The key is to base the strategy on page features, not on hardcoded job rules.

### 4. Add Performance Fields to Events and Logs

To facilitate the identification of slow pages in the future, it is recommended to continuously output the following:

- Planning elapsed time
- Rewrite elapsed time
- Save elapsed time
- Number of candidate pages
- Number of changed pages
- Number of skipped forms
- Number of operations with no effect
- Size of the largest chunks

This will allow the front-end to determine whether the slowness is due to planning, rewrite, saving, or excessive fallback triggers.

## Current Conclusions

The essence of this speed improvement lies in three key areas:

1. **Reducing Expensive Page Scans:** Complex pages are not fully expanded, and stable page data is cached into manifests.
2. **Reducing Algorithmic Complexity:** Spatial indexing is used for rectangle intersection, and y-band merging is used for rectangle merging.
3. **Minimizing Rewrite Bottlenecks:**  pikepdf rewrite prioritizes pages based on their weight (LPT - Least Priority Time).

This resulted in a reduction in the physical deletion time for a 500-page sample from nearly half a minute to approximately 13 seconds, with the planning time itself reduced to about 0.6 seconds.  Future improvements will focus on optimizing the number of parse/unparse operations in the pikepdf content stream rewrite process, implementing more granular page classification, and parallelizing preprocessing after OCR.
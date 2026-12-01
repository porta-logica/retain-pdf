> English translation of [experiments/problem/layout-fit-cross-page-fix.md](../../../../../experiments/problem/layout-fit-cross-page-fix.md). The Chinese original is authoritative.

# Layout-Fit: Issues with Cross-Page/Cross-Column Layout

## Problem Description

In the PDF overlay preview of `layout-fit/html/pretext.html`, while individual blocks appear to fit well, significant errors occur when dealing with cross-page or cross-column paragraphs:

- The bottom of page three and the beginning of page four, which should be part of the same paragraph, are re-formatted as separate blocks.
- In some cases, the English original text is displayed instead of the Chinese translation.
- The automatically calculated height, line count, and line breaks appear "slightly off," but these are actually systematic deviations.

## Root Cause

This issue is not due to a single cause but rather the result of multiple errors compounding:

### 1. Cross-Page Continuation Paragraphs Treated as Independent Blocks

The upstream translation process and Typst, for ease of processing, split a cross-page paragraph into two separate items.

For example:

- `p003-b0005 -> p004-b0000`
- `p005-b0005 -> p006-b0000`
- `p007-b0004 -> p008-b0000`
- `p009-b0006 -> p010-b0000`

Within the Typst overlay, these are treated as two independent `pX_item_*` entries, rather than as a single, continuous flow.

However, the original preview treated each "sample" as an independent text box. This results in:

- Only the first half of the paragraph being displayed at the bottom of the previous page.
- The subsequent page starting the formatting from the beginning of its own text.

This prevents cross-page paragraphs from being correctly concatenated.

### 2. Missing Translations in Translation JSON Files

In some cases, the translation JSON files do not contain translations for certain continuation blocks.

For example:

- `p003-b0005`
- `p004-b0000`

In `translated/page-003-deepseek.json` and `translated/page-004-deepseek.json`, the `translated_text` fields for these blocks are empty strings.

Therefore, the original logic falls back to the `source_text`, which displays the English original.

### 3. Mixing `pretext` Measurement Units with PDF Coordinate Units

`pretext` is based on browser pixels, while the PDF's bounding box is defined in "pt" (points). The original implementation directly passed the PDF's "pt" dimensions to `pretext` and then used the resulting values in "pt" for the overlay and scoring, leading to:

- Unstable line breaks
- Deviations in line height and overall height scoring
- An overall impression that the layout "doesn't quite fit"

## Solutions

### 1. Restore Cross-Page Blocks as Flow Groups

In the script `[extract_block_samples.py](/home/wxyhgk/tmp/Code/experiments/layout-fit/scripts/extract_block_samples.py)`, cross-page continuation detection has been added:

- It sequentially scans OCR text blocks.
- If the previous block ends with an English word and the next block starts with a lowercase letter or a continuation marker, and they are adjacent across pages,
- They are marked as belonging to the same `flow`.

This `flow` information is then written to the fixture:

- `group_id`
- `index`
- `count`
- `prev_block_id`
- `next_block_id`
- `block_ids`

This prevents the frontend from treating these blocks as independent entities.

### 2. Modify the Frontend to Use a Multi-Box Stream Instead of Single-Box Independent Fitting

In `[pretext.html](/home/wxyhgk/tmp/Code/experiments/layout-fit/html/pretext.html)`:

- For multiple boxes belonging to the same `flow`, the text is concatenated into a single continuous paragraph.
- The `pretext.layoutNextLine()` function is used to consume lines sequentially for each box.
- Any remaining text that doesn't fit in the previous box is flowed into the next box.

This fixes the fundamental issue of cross-page and cross-column layouts.

### 3. Fallback to Typst Markdown Text When Translations are Missing

Within the same extraction script, parsing of Typst overlay's `*_md` fields has been added.

If a block:

- Has an empty `translated_text` field,
- But has a corresponding `markdown_text` field in Typst,

The Typst's Chinese markdown is used as a fallback for `translated_text` / `fit_text`.

This resolves the issue of the English original being displayed at the bottom of page three and the beginning of page four.

### 4. Unify the Unit Systems of `pretext` and PDF

The frontend fitting process has been modified to:

- First convert font size, width, and line height to pixels based on the PDF page's pixel density.
- Use `pretext` to layout the text within this pixel coordinate system.
- Then convert the results back to PDF "pt" for scoring and overlay drawing.

This ensures that line breaks and the PDF overlay are using the same coordinate system.

## Current Results

After the fixes:

- The bottom of page three and the beginning of page four will display Chinese text.
- These sections will no longer be formatted separately but will flow continuously as a single paragraph.
- The preview layer can now recognize and handle multiple cross-page continuations.

The following cross-page flows have been identified:

- `p003-b0005 -> p004-b0000`
- `p005-b0005 -> p006-b0000`
- `p007-b0004 -> p008-b0000`
- `p009-b0006 -> p010-b0000`

## Lessons Learned

This type of problem cannot be solved solely by adjusting "font size, line height, and alignment."

If the upstream translation/layout process breaks down paragraphs for engineering convenience, the preview layer must restore the semantic meaning of "paragraph flow." Otherwise, regardless of how `pretext` is tuned, structural errors will occur in cross-page and cross-column scenarios.
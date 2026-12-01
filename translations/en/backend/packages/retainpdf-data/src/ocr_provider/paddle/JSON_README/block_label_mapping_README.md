> English translation of [backend/packages/retainpdf-data/src/ocr_provider/paddle/JSON_README/block_label_mapping_README.md](../../../../../../../../../backend/packages/retainpdf-data/src/ocr_provider/paddle/JSON_README/block_label_mapping_README.md). The Chinese original is authoritative.

# Paddle block_label Initial Mapping Table

This document is based on the actual enumerated results from `layoutParsingResults[*].prunedResult.parsing_res_list[*].block_label` in the `json_full.json` file ([../json_full.json](../../../../../../../../../backend/packages/retainpdf-data/src/ocr_provider/paddle/json_full.json)), with the goal of providing a stable initial mapping for the `Paddle -> document.v1` adapter.

> This is a record of observations based on a sample, and does not represent the complete set of Paddle labels. See the official 25-class baseline, current implementation coverage, and upgrade requirements in [`docs/core/paddle_ocr_api/layout-labels.md`](../../../../../../../../docs/core/paddle_ocr_api/layout-labels.md).

## 1. Observed block_label in the Current Sample

The following labels were enumerated from the current three-page sample:

| block_label | Count | Description |
|---|---|---|
| `text` | 25 | Ordinary body text paragraph |
| `paragraph_title` | 12 | Paragraph title / subsection title |
| `header` | 6 | Header |
| `footer` | 6 | Footer |
| `figure_title` | 4 | Figure caption or table caption |
| `table` | 2 | Table body, content is an HTML table |
| `image` | 1 | Image body, content is typically an `<img>` HTML tag |
| `algorithm` | 1 | Code / algorithm block |
| `display_formula` | 1 | Inline formula |
| `vision_footnote` | 1 | Visual footnote / table note / annotation |

## 2. Sample Excerpts

### `text`
- Page 1 / block 4
  A large paragraph of text in a mix of English and Chinese.
- Page 1 / block 6
  An ordinary body text paragraph with an inline formula and explanatory text.

Recommendation:
- Use as the main entry point for normalized body text blocks.

### `paragraph_title`
- Page 1 / block 3
  `## 1. JSON Split Profile`
- Page 1 / block 5
  `### 1.1. Structural Overview`

Recommendation:
- Treat as a title block, and do not include within ordinary `text`.

### `header`
- `PaddleOCR JSON Split Research`
- `March 31, 2026 · Provider: Paddle`

Recommendation:
- By default, retain as a structural block, but the main translation pipeline should typically skip it.

### `footer`
- `Confidential Draft`
- `Page page.number / pages.count`

Recommendation:
- By default, retain as a structural block, and the main translation pipeline should also typically skip it.

### `figure_title`
- Figure caption
- Table caption

Note:
- This label in the Paddle sample covers both "figure caption" and "table caption," and cannot be simply equated to `image_caption`.

### `table`
- Content is a complete HTML table string

Recommendation:
- Initially preserve the original HTML content.
- Subsequently, decide whether to further break down the cells into a structured table schema.

### `image`
- Content is typically a `<img src=...>` fragment

Recommendation:
- Treat as the main block for the image area, and do not treat `block_content` as the main body text.

### `algorithm`
- In the current sample, it is a code block / command line block.

Recommendation:
- Initially map to `code`.
- If Paddle has true algorithm pseudocode in the future, then decide whether to further sub-categorize it as `algorithm_block`.

### `display_formula`
- Content is `$$ ... $$`

Recommendation:
- Directly map to `formula`.
- Preserve the original LaTeX/Math string.

### `vision_footnote`
- In the current sample, it is `表注：数值只是示意，不代表真实 benchmark 结论.` (Note: The values are for illustration only and do not represent the actual benchmark results.)

Recommendation:
- Initially treat as a footnote / caption_note class.
- This type of field often appears near charts and tables, and the adjacency relationship should be preserved.

## 3. Initial Normalized_document_v1 Mapping Recommendations

Here are some recommendations for a "conservative" and "stable" mapping, not aiming for perfection from the start.

| Paddle block_label | normalized type | normalized sub_type | Notes |
|---|---|---|---|
| `text` | `text` | `body` | Main body text |
| `paragraph_title` | `text` | `heading` | Can be further sub-categorized based on numbering / level |
| `header` | `text` | `header` | Usually skipped in translation |
| `footer` | `text` | `footer` | Usually skipped in translation |
| `figure_title` | `text` | `caption` | Initially unified as caption, then determine whether it is a figure or table caption based on adjacent blocks |
| `table` | `table` | `table_html` | Preserve the original HTML |
| `image` | `image` | `image_body` | Do not process with ordinary text extraction logic |
| `algorithm` | `code` | `code_block` | Initially unified as a code block |
| `display_formula` | `formula` | `display_formula` | Inline formula |
| `vision_footnote` | `text` | `footnote` | Table notes / image annotations are initially grouped into this category |

## 4. Fields That Need to Be Preserved in the Raw Trace

For each normalized block, it is recommended to preserve the following provider trace:

- `provider = "paddle"`
- `source_page_index`
- `source_block_index`
- `source_block_label`
- `source_block_id` (if available)
- `source_group_id` (if available)
- `source_bbox`
- `source_polygon`

Reasons:
- `figure_title` needs to be distinguished between figure caption and table caption based on adjacent relationships.
- `vision_footnote` may need to be further divided into `table_footnote` / `image_footnote`.
- `table` is currently an HTML string, and if it is structured and broken down into a table later, it is necessary to trace it back to the original block.

## 5. The Three Most Important Things to Do First

1. Write a simple mapping function for `block_label -> normalized type/sub_type`.
2. Initially map `figure_title` and `vision_footnote` to `caption/footnote`.
3. Do not immediately deeply decompose `table` and `image`, but first stably preserve them as blocks.

## 6. Engineering Conclusions Revealed by the Current Sample

- The `figure_title` label in Paddle is clearly a mixed label, and in the future, it must be combined with the relationship between the preceding and following blocks to determine whether it is a "figure caption" or a "table caption".
- The `block_content` of `table` and `image` is more like "rich text or embedded fragments," and cannot be directly processed using ordinary text extraction logic.
- `algorithm` is currently more like a code block, and a separate and complex branch should not be created.
- `display_formula` has its own label, which is more direct than MinerU, and should be prioritized.

## 7. Recommended Subsequent Files

If you start writing an adapter, it is recommended to directly add the following:

- `paddle/block_labels.py`
  Only handles label mapping and label determination.
- `paddle/adapter.py`
  Only handles the conversion from `json_full` to `document.v1`.
- `paddle/trace.py`
  Only handles the landing point of the provider raw trace.

This way, when new labels are encountered in the future, only `block_labels.py` needs to be modified, without polluting the main adapter.
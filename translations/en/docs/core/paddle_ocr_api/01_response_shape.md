> English translation of [docs/core/paddle_ocr_api/01_response_shape.md](../../../../../docs/core/paddle_ocr_api/01_response_shape.md). The Chinese original is authoritative.

# 01 Response Shape

## Top-Level Structure

The top-level fields currently used by the Paddle adapter are primarily:

- `layoutParsingResults`: A list of parsing results for each page.
- `dataInfo`: Metadata such as page dimensions.
- `preprocessedImages`: A list of preprocessed images (optional).

The minimum required conditions for recognition are defined in:

- `backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/paddle/adapter.py`

## Page-Level Structure

For each page, the adapter currently reads:

- `prunedResult`
- `prunedResult.parsing_res_list`
- `prunedResult.layout_det_res.boxes`
- `markdown.text`
- `markdown.images`

The order of precedence for page dimensions is:

1. `dataInfo.pages[i].width / height`
2. `prunedResult.width / height`
3. Default to `0`

## Block-Level Structure

The block reader currently reads the following fields:

- `block_label`
- `block_bbox`
- `block_content`
- `block_polygon_points`
- `block_id`
- `group_id`
- `global_block_id`
- `global_group_id`
- `block_order`

Notes:

- `block_label` determines the main structure mapping.
- `block_content` is the primary source of text.
- `group_id / global_group_id / block_order` are primarily used for `continuation_hint`.

## Current Page Construction Process

The current page adapter process is:

1. Read a page payload from `layoutParsingResults[page_index]`.
2. Construct a `PaddlePageContext` object.
3. Construct block specifications iteratively from `prunedResult.parsing_res_list`.
4. Add page-level metadata.
5. Pass the data to the common builder to generate `document.v1`.

Code entry points:

- `backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/paddle/payload_reader.py`
- `backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/paddle/page_reader.py`

## Document Maintenance Recommendations

If the Paddle API structure changes in the future, the following file should be updated first:

1. Have the top-level fields changed?
2. Have the page-level field paths changed?
3. Have the block-level field paths changed?
4. Which fields are no longer reliable?
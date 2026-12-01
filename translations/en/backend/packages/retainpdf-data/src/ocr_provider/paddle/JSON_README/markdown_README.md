> English translation of [backend/packages/retainpdf-data/src/ocr_provider/paddle/JSON_README/markdown_README.md](../../../../../../../../../backend/packages/retainpdf-data/src/ocr_provider/paddle/JSON_README/markdown_README.md). The Chinese original is authoritative.

# Markdown Layer Description

## 1. Layer Definition

`layoutParsingResults[*].markdown` is a human-readable Markdown/HTML string generated from the `prunedResult`, providing a quick preview of the OCR text, paragraph structure, and embedded resources. Each `layoutParsingResults` item can include its own `markdown.text` (the Markdown content of the entire page) and `markdown.images` (image assets referenced by `<img>` tags).  It is not a new OCR schema, but rather a "flattened" and human-readable representation of the information in the `prunedResult`.

## 2. Field Structure

- `text`: A complete Markdown/HTML script. The content includes headings (e.g., `## 1. JSON Split Profile`), paragraphs, mixed English/Chinese text, inline formulas (e.g., `$ \lambda = 1.5 $`, `$ E = mc^{2} $`), and `<div/>` and `<img/>` tags. It's essentially a coherent narrative constructed by concatenating text fragments from the page. This string contains no coordinates or type markers; all layout/category information has been removed, leaving only the order and formatting.
- `images`: A dictionary where the keys are relative paths used in the Markdown (e.g., `imgs/img_in_image_box_256_840_937_1091.jpg`), and the values are directly accessible HTTP URLs (often with authorization signatures).  You can think of this as a lookup table for the `<img/>` tags in the `text`.  Whenever a `src="imgs/...jpg"` tag appears in the Markdown, `images[key]` provides the location of the actual image file, making it easier to embed previews in the rendering layer.

## 3. Relationship with `prunedResult`

The `markdown` layer is not a structured output of the original OCR; it is a "soft-formatted" view derived from the `prunedResult`. The `prunedResult` remains the canonical structure that upstream and downstream interfaces should rely on. It preserves information such as page size, `parsing_res_list` (including `block_bbox`, `block_label`, and `block_order`), layout/paragraph abstractions, and other metadata. The `markdown` layer simply concatenates the text content and image references into a readable document. The difference between the two means that if you need to locate a specific block, restore X/Y coordinates, or determine whether something is a heading or a table, you must refer to the `prunedResult`; you cannot rely on the `markdown` layer.

## 4. Use Cases and Limitations

- **Suitable for:** Quickly confirming OCR output by human eyes during debugging/troubleshooting; providing page overviews to frontend or document tools; easily replacing screenshots with Markdown/HTML hierarchy (headings, `<img/>`, formulas); verifying the accessibility of assets referenced by `images`.
- **Not suitable for:** As the main input for an adapter; as a downstream schema (e.g., `document.v1`, normalized document); for determining structure tags/types, paragraph boundaries, or table/caption relationships. This information is only represented by order in the `markdown` layer and no longer includes the original categories or coordinates.
- **Caution:** `markdown.images` only provides a URL mapping and does not include location information like `block_bbox`. If you need to recreate the area where an image is located, you must combine the metadata from `prunedResult` and `outputImages`.

## 5. Recommendations for Integrating New Adapters

New adapters or providers should treat the `prunedResult` (or `normalized_document`) as the primary input, with `markdown.text` and `markdown.images` serving as auxiliary debugging views. A common workflow is:

1. Use the `parsing_res_list`, `block_label`, `block_bbox`, and other fields in the `prunedResult` to perform structured processing.
2. If manual confirmation of the extracted results is needed, read `markdown.text` in the debugging script to quickly check the coherence of headings, body text, and formulas.
3. `markdown.images` can be used to render previews or output images as `![alt](URL)` in the Markdown, but do not use it to determine image ownership or coordinates.

Maintaining this approach helps ensure that the primary schema remains consistent and is not deviated from by a "document-like" Markdown representation.
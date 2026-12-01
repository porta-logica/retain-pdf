> English translation of [docs/core/paddle_ocr_api/layout-labels.md](../../../../../docs/core/paddle_ocr_api/layout-labels.md). The Chinese original is authoritative.

# PaddleOCR Official Layout Labels and RetainPDF Normalization Baseline

> Last Updated: 2026-09-03
> Applies to: Provider adapters before PaddleOCR layout analysis results enter `document.v1`.
> Current Status: Explicit mappings exist for 21 out of 25 official classes; 4 classes will default to `unknown`.

## 1. Why Maintain This Baseline

PaddleOCR layout labels describe "what is detected on the page," while RetainPDF's
`document.v1` describes "what translation, rendering, and the frontend can reliably depend on." These are not the same, so we cannot rely solely on a mapping table derived from a limited sample set.

This document defines three things:

1. The complete set of layout labels published by the official Paddle models.
2. The current normalization results for each label in RetainPDF.
3. The compatibility checks that must be performed when a provider adds or changes labels.

It does not describe Paddle task submission, polling, `jobId`, `extractProgress`, or result download protocols.
These fields belong to the provider transport layer and do not enter `document.v1`.

## 2. Official Source and Version Scope

The official Layout Analysis documentation states that PP-DocLayoutV2 covers 25 common layout elements and is responsible for restoring the reading order of these elements:

- [PaddleOCR Layout Analysis Module User Guide](https://www.paddleocr.ai/latest/en/version3.x/module_usage/layout_analysis.html)
- [Source file of the above document in the PaddleOCR official repository](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/module_usage/layout_analysis.en.md)
- [The `label_list` in the official PP-DocLayoutV2 model configuration](https://huggingface.co/PaddlePaddle/PP-DocLayoutV2/blob/main/inference.yml)

RetainPDF currently defaults to using the PaddleOCR-VL-1.6 configuration with PP-DocLayoutV3; its official
pipeline configuration still uses the same 25 class names and IDs:

- [Official pipeline configuration for PaddleOCR-VL-1.6](https://github.com/PaddlePaddle/PaddleX/blob/release/3.7/paddlex/configs/pipelines/PaddleOCR-VL-1.6.yaml)

Therefore, the table below represents the current compatibility baseline and is not a permanent commitment for future versions. When upgrading Paddle models,
PaddleX, or the official API, you must re-compare the actual model configuration and the actual returned data.

## 3. Official 25 Classes and Current Mapping

The current implementation is based on the `map_block_kind` function in
`backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/paddle/block_labels.py`.

| Paddle `block_label` | Meaning | Current `document.v1` Mapping | Status and Notes |
|---|---|---|---|
| `abstract` | Abstract | `text/body` | Mapped, preserving the "abstract" role. |
| `algorithm` | Algorithm or code block | `code/code_block` | Mapped. |
| `aside_text` | Sidebar or marginal text | `text/metadata` | Mapped, defaults to skipping translation. |
| `chart` | Chart | `image/image_body` | Mapped, but canonical semantics are flattened into a regular image. |
| `content` | Table of contents | `text/table_of_contents` | Mapped. |
| `display_formula` | Display formula | `formula/display_formula` | Mapped. |
| `doc_title` | Document title | `text/title` | Mapped. |
| `figure_title` | Figure, table, or chart title | `text/figure_caption` | Mapped; relationship layer can further determine the actual target. |
| `footer` | Footer text | `text/footer` | Mapped, defaults to skipping translation. |
| `footer_image` | Footer image | `image/image_body` | Mapped, but canonical semantics are flattened into a regular image. |
| `footnote` | Page footnote | `text/footnote` | Mapped, defaults to skipping translation. |
| `formula_number` | Formula number | `text/formula_number` | Mapped, defaults to skipping translation. |
| `header` | Header text | `text/header` | Mapped, defaults to skipping translation. |
| `header_image` | Header image | `image/image_body` | Mapped, but canonical semantics are flattened into a regular image. |
| `image` | Image | `image/image_body` | Mapped. |
| `inline_formula` | Inline formula | `unknown` | **Unmapped; this is already appearing in real tasks.** |
| `number` | Page number | `text/page_number` | Mapped, defaults to skipping translation. |
| `paragraph_title` | Chapter or paragraph title | `text/heading` | Mapped. |
| `reference` | References section or container | `unknown` | **Unmapped**; may only appear in the detection layer and not form a parsable block. |
| `reference_content` | Reference entry | `text/reference_entry` | Mapped, defaults to skipping translation. |
| `seal` | Seal | `unknown` | **Unmapped.** |
| `table` | Table | `table/table_html` | Mapped; currently preserves HTML without breaking down into cells. |
| `text` | Regular body text | `text/body` | Mapped. |
| `vertical_text` | Vertical text | `unknown` | **Unmapped.** |
| `vision_footnote` | Visual annotation near figures, tables, or charts | `text/footnote` | Mapped; categorized as either a table or a figure (`paddle/relations.py`'s `resolve_vision_footnote`): starts with "Table Note / Table / Tab." or "Figure Note / Figure / Fig." → The immediately preceding block is a table or a figure → Whole word "table(s)" / "figure(s)" / "fig." in the body text (starting 2026-10-29; previously, the substring "table" appearing first was treated as a table note, and "stable" and "suitable" were also classified as table notes). |

`formula` is a current additional compatible alias that maps to
`formula/display_formula`; it is not one of the official 25 classes.

## 4. Meaning of "Mapped"

"Mapped" only means that the adapter will not directly convert the label to `unknown`. It does not mean that all provider
semantics have entered the canonical core:

- `chart`, `header_image`, and `footer_image` are currently normalized to a regular `image_body`.
- `table` preserves the table HTML but does not have unified row, column, and cell objects.
- `figure_title` requires adjacent relationships to distinguish between figure titles, table titles, or chart titles.
- The original Paddle labels, coordinates, polygons, order, and block IDs should continue to be preserved in the
  provenance/provider trace for debugging and future reconstruction.

Even if the canonical mapping is not yet complete, the original block should not be discarded. Unknown labels must go into the
`unknown` block and preserve the raw label, rather than being silently deleted.

## 5. Acceptance Rules for Normalization Completeness

The Paddle adapter should eventually meet the following requirements:

1. Explicit mapping decisions exist for all 25 official labels; mapping to conservative types is allowed, but reliance on the default branch is not.
2. Parameterized contract tests are established for the 25 classes; tests must fail and prompt updates to the mapping when the official adds a new label.
3. `document.v1.report.json` records `unmapped_provider_labels` and the count of each label.
4. At least a warning is generated when an unknown label appears; in strict mode, `complete` must be `false`.
5. The regression dataset must include `inline_formula` and gradually be supplemented with real or official fixtures for `seal`, `vertical_text`, and
   `reference`.
6. Block/page count conservation must be verified to ensure that normalization has not silently dropped any blocks.
7. Provider transport fields remain at the API boundary and are not written to `document.v1` simply because a label has been added.

## 6. Change Process

When upgrading Paddle versions or observing new labels:

1. Save the sanitized provider raw fixture.
2. Verify the label name and semantics against the official model configuration.
3. Update the explicit mapping in `block_labels.py`.
4. Update this table, the normalization report, and the complete label contract tests.
5. Verify that translation, rendering, and the frontend overlay correctly handle the new canonical types.
6. Perform a raw block vs. normalized block count conservation check on real tasks.

The old sample statistics document
`backend/packages/retainpdf-data/src/ocr_provider/paddle/JSON_README/block_label_mapping_README.md`
is still used to explain the samples in the repository, but it is no longer the official complete list of labels.
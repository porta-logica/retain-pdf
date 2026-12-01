> English translation of [docs/reference/mineru_api/output-types.md](../../../../../docs/reference/mineru_api/output-types.md). The Chinese original is authoritative.

# MinerU Official Output Types and RetainPDF Normalization Baseline

> Review Date: 2026-09-03
> Applicable Scope: MinerU `middle.json` / `content_list_v2.json` providers prior to entering `document.v1`.
> Current Primary Input: `middle.json` (the compatible file name within the repository is `layout.json`).

## 1. Guiding Principles

MinerU labels describe the layout elements detected by the provider. RetainPDF types describe the stable behaviors for translation, rendering, and what the frontend can rely on. These two do not have a one-to-one mapping of public contracts:

- The original `type` and `sub_type`, bounding box (bbox), angle, and raw path from MinerU are preserved in provenance/metadata.
- RetainPDF only exposes its own `content.kind`, layout/semantic/structure role, and policy.
- Inline formulas are treated as text spans, while only independent formulas become `formula` blocks.
- The segment type for inline formulas is `inline_formula`, and the native bbox for lines/spans is marked as `bbox_precision=provider_layout`.
- `abstract` refers to the body layout and body translation behavior, and does not use heading font sizes.
- Unknown provider labels are conservatively categorized as untranslatable metadata/unknown and written to the normalization report.

## 2. Official Sources and Format Differences

- [MinerU Official Output File Documentation](https://opendatalab.github.io/MinerU/reference/output_files/)
- [MinerU Official `BlockType` / `ContentType` Enumerations](https://github.com/opendatalab/MinerU/blob/master/mineru/utils/enum_class.py)
- [MinerU Official `middle.json` Generation Code](https://github.com/opendatalab/MinerU/blob/master/mineru/backend/pipeline/pipeline_middle_json_mkcontent.py)

The current official documentation clearly distinguishes three types of structured output:

1. `model.json` is the raw output from the model and is not intended as a stable input for secondary development.
2. `content_list_v2.json` has been available since MinerU 3.0, but is still marked as a development version.
3. `middle.json` preserves page dimensions, hierarchy, lines/spans, and original coordinates. It is the current primary input for RetainPDF's in-place PDF rendering.

The output after VLM 2.5 is not fully compatible with the old pipeline backend. Therefore, the adapter must work based on the payload structure and original labels, and cannot simply guess the format based on `model_version=vlm`.

## 3. `middle.json` Label Mapping

The following is a stable, high-level mapping. Granular identities are retained within the role and provenance.

| MinerU Label | RetainPDF Projection | Translation Behavior |
| --- | --- | --- |
| `text`, `vertical_text` | `text/body` | Translate |
| `abstract` | `text/body` + `semantic_role=abstract` | Translate, body layout |
| `doc_title` | `text/title` | Translate, title layout |
| `title`, `paragraph_title` | `text/heading` | Translate, heading layout |
| `list`, `index` | `text/body` + `layout_role=list_item` | Translate |
| `ref_text`, `list[sub_type=ref_text]` | `text/reference_entry` | Do not translate by default |
| `interline_equation`, `equation` | `formula/display_formula` | Do not send for translation |
| `image`, `image_body`, `chart`, `chart_body` | `image/figure` | Do not send for translation |
| `table`, `table_body` | `table/table_body` | Do not send for translation |
| `code`, `code_body`, `algorithm` | `code/code_block` | Do not send for translation |
| `*_caption`, `caption` | `text` + caption role | Translate |
| image/table/chart/code `*_footnote` | `text` + footnote role | Translate |
| `header`, `footer`, `page_number`, `aside_text`, `page_footnote` | metadata/footnote | Do not translate by default |
| `phonetic`, `formula_number`, `discarded` | metadata | Do not translate by default |
| `header_image`, `footer_image` | `image/figure` | Do not send for translation |

The completeness of the official block enumeration is enforced by:
`backend/pipeline/devtools/tests/document_schema/test_mineru_adapter.py`. When new labels are added in the official version, the label directory, projection decisions, this document, and the fixture must be updated simultaneously.

## 4. Hierarchy and Bounding Box Rules

`middle.json` is not a flat list of blocks. Images, tables, charts, and code are often parent containers, and their `blocks` contain the body, caption, and footnote. Normalization follows these rules:

1. Parent containers only express grouping and do not generate consumable blocks simultaneously with their child blocks.
2. The body, caption, and footnote each generate a separate block, and the relationship is preserved using group metadata.
3. Captions/footnotes point to the stable `block_id` of the corresponding body within the group.
4. Lists/indexes aggregate child rows into a single translation unit, avoiding redundant output of parent and child text.
5. The aggregated bounding box must cover all preserved child row bounding boxes, and the original parent bounding box is preserved in the provenance.
6. `discarded_blocks` are not silently discarded, but are included in the normalization result as untranslatable auxiliary blocks.

This prevents the parent container's bounding box (often containing the header area) from being incorrectly interpreted as the image/table body, and also avoids the same text being translated or rendered twice.

### Image Resource Contract

The `image_path` in MinerU body spans is typically in the format `images/<name>`, but the Reader's authentication image interface only reads images from the `md/images/page-N/...` directory within the task directory. During the normalization phase, the following projection is performed:

1. Absolute paths, URLs, and provider paths containing `..` are rejected.
2. The canonical asset ID uses `page-N/<relative-path>`.
3. The top-level `assets[*].uri` uses `md/images/page-N/<relative-path>`.
4. Hard links are created from the unpacked directory's `images/...` to the page-scoped level. If cross-filesystem, this degrades to copying.
5. Images, tables, charts, and their corresponding captions and footnotes reuse the body's asset ID and preserve the relationship.
6. If a file is not found, the OCR block and provider path are preserved, but `missing_page_asset_count` is recorded, and a URL to a directory outside the task directory is not generated.

The table body also preserves the preview asset and `content.table_html`. This allows the Reader/Markdown to prioritize using the structured table. Only when the table HTML is not available does it fall back to the image preview or an empty non-text block.

## 5. Localization of `content_list_v2`

Common types in the official V2 include `title`, `paragraph`, `equation_interline`, `image`, `table`, `chart`, `code`, `algorithm`, `list`, `index`, and page auxiliary blocks. Inline content may also include `equation_inline`, `hyperlink`, `phonetic`, `md`, and `code_inline`.

The repository retains the V2 adapter for experimentation and regression testing, but its bounding boxes are mapped from 0-1000 and lack the actual page dimensions of the PDF. It currently cannot replace `middle.json` as the authoritative input for in-place rendering. If a switch is made in the future, page dimensions and coordinate de-normalization contracts must also be provided.

## 6. Upgrade Checklist

When upgrading MinerU or observing new labels:

1. Save the sanitized `middle.json` and `content_list_v2.json` fixtures. The repository currently has fixed samples: `mineru_middle_v3.golden.json` and `mineru_content_list_v2.golden.json`.
2. Verify hierarchy, coordinate units, and field meanings against the official enumeration and output documentation.
3. Unknown labels must be added to `unknown_block_types` and cannot be silently discarded.
4. Check for redundant output from parent containers, caption/body relationships, and bounding box inclusion.
5. Run the MinerU adapter, document contract, translation payload, and rendering regression tests.
6. Perform a visual verification by overlaying the normalized output with the final PDF.
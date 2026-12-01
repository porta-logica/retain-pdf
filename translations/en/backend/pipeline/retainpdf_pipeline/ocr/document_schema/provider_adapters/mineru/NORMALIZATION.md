> English translation of [backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/mineru/NORMALIZATION.md](../../../../../../../../../backend/pipeline/retainpdf_pipeline/ocr/document_schema/provider_adapters/mineru/NORMALIZATION.md). The Chinese original is authoritative.

# MinerU Normalization Guide (provider_adapters/mineru)

> Maintainer Documentation: This document explains how the two inputs of MinerU are transformed into `document.v1`.
> Background and overall process are described in the [document_schema README](../../README.md) and
> [MinerU process README](../../../mineru_provider/README.md). This document does not repeat this information.

Official symbols are marked by section; anything inconsistent with the code should be considered as the code.

## 1. Input Shape and Bounding Box Units/Origin

This directory only consumes **middle.json** (main path); `content_list_v2` (experimental path) is consumed by the adjacent
`../mineru_content_list_v2_adapter.py`. The old `content_list.json` (v1) has **no adapter** in this repository
(`grep content_list_v1` will return no results). If you send the wrong input, it will only result in a detection failure or an unknown label.

| Input | Shape (for each level of keys) | Detection (`adapters.py` registration order: generic → v2 → mineru → paddle, stops at the first match) |
|---|---|---|
| middle.json | `pdf_info[]` → each page `para_blocks[]` + `discarded_blocks[]` (L1 root, sorted by `block.index`, see `ordered_page_roots`) → `block.blocks[]` (L2 sub-blocks) → `lines[]` → `spans[]`; page size `page_size`; version signal `_backend` / `_version_name` | `mineru/__init__.looks_like_mineru_layout`: `pdf_info` is a list, and either empty or the first page contains `para_blocks` |
| content_list_v2 | Top level is a `list` (each page is a list) → block `{type, bbox, sub_type?, content}`; text-related values are taken from `*_content` keys, `list`/`index` from `content.list_items[]` (`item_content`), `code`/`algorithm` from `code_content`/`algorithm_content`, inline formulas from `math_content` (see `extract_text_structure`) | `looks_like_mineru_content_list_v2`: Top-level list, the first block contains `type` + `content` |

Bounding Box Units/Origin:

| Input | Block/line/span bbox format | Page size | `source` marker for saving |
|---|---|---|---|
| middle.json | Provider passes through as is (`effective_block_bbox`); only the union of effective sub-line bounding boxes is taken for `list`/`index` aggregation | `page_size` as is, `unit="pt"` | `raw_unit="pt"`, `raw_origin="top_left"`, `raw_path=/pdf_info/{i}/…` |
| content_list_v2 | `common/normalize.normalize_bbox` only converts to float (invalid → `[0,0,0,0]`, no scaling) | Fixed at `1000x1000`, including margins and blank pages; `unit="pt"` is the nominal intermediate contract value, and must be re-scaled according to the original PDF page size to be the physical point | `raw_unit="normalized_1000"`, `raw_origin="top_left"`, no `raw_path` |

Span types are normalized (the two paths are consistent): `inline_equation` → `inline_formula`,
`interline_equation`/`equation` → `formula`, others → `text`;
Sub-spans of `hyperlink` are flattened and merged ( `iter_spans` / v2 `normalize_segments`).
v2 also has a label translation layer `_V2_TO_MIDDLE_LABEL`:
`paragraph` → `text`, `equation_interline` → `interline_equation`,
`page_header` → `header`, `page_footer` → `footer`, `page_aside_text` → `aside_text`,
followed by the reuse of the same `project_mineru_block`.

### 1.1 Cross-Page Paragraphs Must First Restore the Physical Page

The `para_blocks` in MinerU middle might merge text from the next page into a paragraph on the previous page, keeping the next page's
coordinates and setting `cross_page: true` on the span. The original position becomes an empty "shell" in `lines_deleted`.
Before emitting records by page, `cross_page.restore_cross_page_spans` uses the original span type, text,
coordinates to uniquely match with `preproc_blocks`, restores the target paragraph, and removes the cross-page replica from the previous page.
It only restores if the original span is complete and the target paragraph is unique; errors will occur if there is a missing or ambiguous situation, and page numbers are not guessed.
Empty shells merged on the same page are still skipped, and disconnected lines still use the original orphan splitting rule.

The restored payload does not modify the original payload. Normalized blocks preserve the actual page number, target `raw_path`, and the restored source metadata;
The report includes `cross_page_recovered_block_count` / `cross_page_recovered_span_count`.
After being split, the segment from the previous page and the segment from the next page are linked into a group using `continuation_hint` (`source=provider`, `scope=cross_page`, roles are
head → … → tail, `group_id = mineru-cross-page-<block_id_of_the_head_segment>`), and the report records `cross_page_linked_group_count`
(in `adapter.py`'s `link_cross_page_continuations`, starting October 29, 2026; previously, after splitting, no association was left, and each half was handled independently).
An existing task can rebuild the directory offline using `backend/pipeline/devtools/repair_mineru_cross_page.py`:
This requires one-to-one correspondence of text blocks, reusing translations, and generating new checkpoints. It must be accepted and backed up before being released;
When released, it is also necessary to submit a new snapshot through the persistent state interface; you cannot simply replace the PDF or tamper with the old snapshot hash.

## 2. Label Mapping Table

The facts are in `label_catalog.py` (`MinerULabelDefinition`: `provider_label` /
`element_type` / `hierarchy` / `content_carrier` / `relation_intents`,
`MINERU_MIDDLE_TAXONOMY_PROFILE="mineru.middle.current"`);
The RetainPDF strategy is in `projection.py:project_mineru_block`.
The table below shows `type/sub_type` as `MinerUBlockProjection.content_kind/sub_type`,
and `role` as layout / semantic / structure.

### 2.1 Text-Related ( `content_carrier="text"` )

| raw label | type / sub_type | role | Translation | Emission method |
|---|---|---|---|---|
| `text`, `paragraph`, `vertical_text` | text / body | paragraph / body / body | ✅ `provider_body_whitelist:text` | Directly emitted |
| `abstract` | text / body | paragraph / abstract / body | ✅ `provider_body_whitelist:abstract` | Directly emitted (derived role=abstract, 0.98) |
| `title` | text / heading | heading / unknown / heading | ✅ `provider_heading_candidate` | Directly emitted |
| `doc_title` | text / title | title / unknown / document_title | ✅ `provider_title_candidate` | Directly emitted |
| `paragraph_title` | text / heading | heading / unknown / heading | ✅ `provider_heading_candidate` | Directly emitted |
| `list`, `index` (catalog indicates container) | text / body (layout=list_item) | list_item / body / body | ✅ `provider_body_whitelist:list` | **Aggregated emission**: `MINERU_TEXT_AGGREGATE_CONTAINERS`, text from child and grandchild rows are merged, and bounding boxes are unioned; the container itself is not split |
| `list`/`index` + `sub_type∈{ref_text,reference_list}` | text / reference_entry | paragraph / reference / reference_entry | ❌ `provider_non_body:reference_entry` | Aggregated emission (same as above) |
| `ref_text` | text / reference_entry | paragraph / reference / reference_entry | ❌ Same as above | Directly emitted |
| `caption`, `image_caption`, `table_caption`, `chart_caption`, `code_caption`, `algorithm_caption` | text / raw label itself | caption / unknown / figure_caption | table_caption | code_caption | caption | ✅ `provider_caption_whitelist:<raw>` | Directly emitted; if it belongs to an image/table/chart/code group and has a target of kind∈{image,table,code} within the group, it is attached in reverse using `relations.attach_mineru_group_relations` (derived role=caption, 0.98) |
| `footnote` | text / footnote | footnote / metadata / footnote | ❌ `provider_non_body:footnote` | Directly emitted |
| `image_footnote`, `table_footnote`, `chart_footnote`, `code_footnote` | text / raw label itself | footnote / metadata / footnote | ✅ `provider_footnote_whitelist:<raw>` | Directly emitted (group attachment is the same as above) |
| `page_footnote` | text / page_footnote | footnote / metadata / footnote | ❌ `provider_non_body:page_footnote` | Directly emitted (see §2.3 for asymmetry) |

### 2.2 Metadata-Related (translation is completely disabled, tags contain `metadata` + `skip_translation`)

| raw label | type / sub_type | role | reason |
|---|---|---|---|
| `header` / `footer` | text / metadata | header / footer / metadata | `provider_non_body:<raw>` |
| `page_number` | text / page_number | page_number / metadata / metadata | Same as above |
| `aside_text`, `phonetic`, `formula_number`, `discarded` | text / metadata | unknown / metadata / metadata | Same as above (note that `discarded_blocks` root is still traversed by `ordered_page_roots`, but the content is judged as metadata) |

### 2.3 Non-Text-Related (translation is completely disabled)

| raw label | type / sub_type | reason / tags | Emission method |
|---|---|---|---|
| `interline_equation`, `equation` (v2 `equation_interline` is first mapped to here) | formula / display_formula | `provider_non_text:formula` / `formula` | Directly emitted |
| `image`, `image_body`, `chart`, `chart_body`, `header_image`, `footer_image` | image / figure | `provider_non_text:image` / `image,skip_translation` | If has children → **do not split and emit** (`skipped_container_count++`, `provider_group_type/bbox/raw_path` are passed down to child blocks from the parent group); if no children → conservatively revert to emitting |
| `table`, `table_body` | table / table_body | `provider_non_text:table` / `table,skip_translation` | Same as above |
| `code`, `code_body`, `algorithm` (or `sub_type=="algorithm"`) | code / code_block | `provider_non_text:code` / `code,skip_translation` | Same as above |
| Unknown label | If contains text → text/metadata; if does not contain text → unknown/"" | `provider_non_body:<label>` / `provider_unknown:<label>` | Directly emitted; counted into `derived.provider_signals.unknown_block_types` (see §5) |

### 2.4 Known Gaps (Facts, not planned)

- `chart_body` is merged into `image/figure`: The adapter layer does not have a `chart` kind, and the `contract_v1` asset statistics recognize
  `content.kind∈{image,chart}`, but `chart` actually doesn't reach the MinerU branch.
- `page_footnote` is not translated, while the four types of `*_footnote` are translated (`projection._footnote`'s `visual` set).
- `formula_number` is metadata and not associated with the formula block; since 2026-11-26, it will be shared by various parties ( `document_schema/formula_numbers.py`)
  and geometrically associated with inline formulas on the same page (the formula block's `content.formula_number` and the block number's `content.number_of_block_id`), see
  `document_schema/README.md` "Inline Formula Number".
- `index` containers are aggregated into paragraph translations.
- Group attachment only recognizes the first child block with `kind∈{image,table,code}` as the target ( `_build_page_record.visit_block`),
  and only attaches related blocks with `layout_role∈{caption,footnote}`; `caption_target_block_id` /
  `footnote_target_block_id`, and `relation_source="provider_container"` are written by
  `attach_mineru_group_relations`, and the target side `content.caption(s)` /
  `caption_block_ids` (footnote is symmetric) are filled back.

## 3. Coordinate Journey (Who does what)

1. **Pass-through (adapter)**: `records.build_block_record` / v2 `build_block_spec`
   Copies the provider bounding box (block/line/span at three levels) as is;
   `block_id=p{page:03d}-b{order:04d}`;
   Validity is only filtered by `valid_bbox` (4 floats, x1≥x0, y1≥y0), and if invalid, it reverts to the provider's original value.
   Spans and lines with valid bounding boxes are marked with `bbox_precision="provider_layout"`.
2. **Fill in defaults (same function → `adapters.adapt_payload_to_document_v1_with_report` → `defaults.apply_document_defaults_with_report(in_place=true)`)**:
   Missing `HARD_REQUIRED_*` keys will result in an error; soft defaults are `SOFT_DEFAULT_DOCUMENT_FIELDS={derived,markers}`,
   `SOFT_DEFAULT_PAGE_FIELDS={}`, `SOFT_DEFAULT_BLOCK_FIELDS={reading_order,tags,metadata,source}`;
   The counts of matches are added to the report `defaults` (`document_defaults/page_defaults/block_defaults` + `pages_seen/blocks_seen`).
3. **Fill in contract (same function → `contract_v1.enrich_document_contract_v1`)**:
   Fills in `doc_id/page/reading_order/geometry/content/layout_role/semantic_role/structure_role/block_class/policy/provenance`;
   Summarizes `document.assets`. `_build_policy` **preserves** the `translate` boolean provided by the adapter
   (re-calculates only if missing); `_build_provenance` moves the adapter's `source` to
   `provenance` (`raw_type` is taken from `raw_label`); `_build_content` derives `content.asset_id/asset_ids` from
   `metadata.asset_keys` (adds `page-{n}/` prefix to markdown figures).
4. **Rescale to PDF points ( `normalize_pipeline.build_normalized_artifacts` →
   `document_schema/pdf_geometry.rescale_document_geometry_to_pdf`, before October 29, 2026, in `ocr_provider/paddle_normalize.py`)**:
   Calculates `scale_x/scale_y` (independent dual axes, 3 decimal places) for each page using the fitz actual page rectangle, and rewrites
   page width and height (`unit="pt"`) and block/geometry/line/span/segment at five levels of bounding boxes;
   Pages with zero size only correct the page size without rescaling sub-blocks. Subsequently, `derived.coordinate_space="pdf_point"`,
   and rebuilt validation via `_refresh_report_for_final_document`, and marked with
   `validation.coordinate_space="pdf_point"`.

## 4. Text / Formula / Table / Image / Code

- **Text:** The `normalize_text` function first applies `repair_math_control_chars` (which only fixes legacy MinerU math control bytes: `[\x00-\x08\x0b\x0c\x0e-\x1f]`) and then performs whitespace collapsing. Only the `code/code_body/algorithm` section uses `preserve_lines` (preserving line breaks and joining `\n` characters), while all other spaces are collapsed. Empty spans are discarded (`normalized_line_and_segments`).  In v2, the semantic processing is similar to what `common/build_text_segments/build_line_records` and `text_flow.classify_text_flow` do.
- **Formula:** Blocks with `kind="formula"` are distinguished as inline or block-level based on the `type` attribute (`inline_formula` or `formula`).  **During the adaptation/OCR phase, there is no `formula_map`** (the `build_block_record` function never writes this key). The mapping from placeholders to LaTeX is handled by the downstream `document_schema/protected_formula_tokens.py` file (and the `formula_map`/`protected_text` on the rendering side). If a formula segment is encountered without a map in the downstream process, it should be treated as "unprotected original text" and not attempt to infer a mapping.
- **Table:** The first span within a block is treated as an HTML table. The `content` is set to `{kind: "table", table_html}`.  Metadata includes `metadata.provider_table_html_available/count` and `content_format="html_table"` (`provider_payload_metadata` / `first_provider_table_html`).
- **Image:** The `image_path` span is placed only in the metadata, not in the content. This goes to `provider_payload_metadata → provider_image_paths + assets.build_mineru_asset_metadata → asset_key(s)/asset_path(s)`, `asset_kind="markdown_image"`, `asset_resolved=False`, `asset_resolved_count=0`. At the page level, these are aggregated as `metadata.markdown.images: {relative: md/images/page-{n}/{relative}}`. The `normalize_mineru_image_path` function cleans the path: it escapes backslashes, removes the `./` prefix, rejects absolute paths/URLs/`..`, and strips the `images/` or `md/images/` prefix. The actual `content.asset_id` and the top-level `assets` are derived by `contract_v1._build_content/_collect_assets`, and the file landing links are completed by `mineru_provider/artifacts.py` (which consumes `provider_image_paths` and uses the same cleaning function).
- **Code:** The `preserve_lines` function is used to preserve line breaks and join `\n` characters from the original text. The `kind="code"` attribute is used to ensure that the grouping and translation strategies treat the code block as non-text.

## 5. Validation / Reporting Fields and Downstream Trust Assessment

The `adapt_*_with_report` functions (in `adapters.py:152-239`) produce a `(document, report)` tuple:

- The top level of the `report` includes: `source_json_path`, `document_id`, `provider`, `provider_version`, `defaults`, `validation`, and `provider_signals` (if present). The path-based version adds `detected_provider`, `detection{matched,provider,attempts}`, `provider_was_explicit`, and `provider_mismatch_allowed`. If the explicit provider doesn't match the detected provider and is not explicitly allowed, an error is raised (no guessing).
- `derived.provider_signals` (in `adapter.build_mineru_document`): `taxonomy_profile` (from `mineru.middle.current`), `backend`, `mineru_version`, `raw_block_type_counts` (a complete count of the original labels), `unknown_block_types`, and `structural_containers_not_emitted` (a count of structural containers that were not emitted).
- `validation` (in `validator.build_validation_report`, which first calls `validate_document_payload`): An error `DocumentSchemaValidationError` is raised directly if the payload is invalid, so `valid` is always true. `complete = not warnings`. Counts are provided for `page/block/asset/referenced/unreferenced`. Also includes `provider_markdown_image_count/covered/uncovered`, `asset_block/linked/unlinked`, `zero_segment_bbox_count` (missing bounding boxes), `approximate_segment_bbox_count` (`bbox_precision∈{block,line}`), `provider_segment_bbox_count`, `formula_segment_count`, `provider_formula_segment_bbox_count`, `approximate_formula_segment_bbox_count`, `line_bbox_precision_counts`. `geometry_bbox_consistent` and `segment_bbox_within_block` are currently hardcoded to `True` (no actual geometric validation is performed, see the end of the function).
- `reporting.build_normalization_summary` is a downstream summary of the report: `provider`, `detected_provider`, `provider_was_explicit`, `pages_observed`, `blocks_observed`, `defaulted_*_fields`, `any_defaults_applied`, `valid`, `complete`, `warnings`, `…counts`, `coordinate_space`, `geometry_bbox_consistent`, `detection_matched`, `detection_attempts`. To get just the summary, read `document.v1.report.json` directly instead of re-running the adapter.

Downstream trust rules: If `valid==False`, the document cannot be persisted (error is raised early). If `complete==False`, examine the `warnings` individually (e.g., `unlinked` asset blocks, `uncovered` Markdown images, zero-bounding box segments are common indicators of untrusted data).  `coordinate_space=="pdf_point"` is the only proof that a rescaling has occurred.  `provider_segment_bbox_count` vs. `approximate/zero` indicates the geometric trustworthiness.  Non-empty `unknown_block_types` indicates that labels have been dropped from the §2 table, and the data should be emitted along the "unknown" path (often metadata or an unknown kind).
## 6. Authoritative Symbol Index

- Input/Detection: `mineru/__init__.looks_like_mineru_layout`, `mineru_content_list_v2_adapter.looks_like_mineru_content_list_v2`, `build_mineru_content_list_v2_document`, `build_block_spec`, `extract_text_structure`, `TEXTUAL_BLOCK_TYPES`, `_V2_TO_MIDDLE_LABEL`, `adapters._ADAPTER_BUILDERS/_ADAPTER_DETECTORS/register_ocr_adapter`, `providers.PROVIDER_MINERU/PROVIDER_MINERU_CONTENT_LIST_V2`, `mineru/contracts.MINERU_CONTENT_LIST_V2_FILE_NAME`.
- Orchestration (`adapter.py`): `build_mineru_document`, `build_normalized_document_from_layout_payload/_path`, `_build_page_record.visit_block` (container recursion, grouping, page metadata), `_collect_raw_label_counts`.
- Record Assembly (`records.py`): `ordered_page_roots`, `build_block_record`, `block_record_from_lines`, `effective_block_bbox`, `make_raw_path`, `default_derived`, `derived_for_projection`, `provider_payload_metadata`, `first_provider_table_html`.
- Text Extraction (`text.py`): `extract_text_structure`, `normalized_line_and_segments`, `iter_spans`, `iter_child_blocks`, `iter_descendant_lines`, `iter_direct_lines`, `iter_layout_pages`, `join_line_texts`, `normalize_text`, `repair_math_control_chars`.
- Geometry (`geometry.py`): `valid_bbox`, `intersect_bbox`, `clamp_descendant_bboxes`, `split_orphan_line_runs`.
- Directory/Projection/Relations/Assets: `label_catalog.get_mineru_label_definition/is_mineru_structural_container`, `MINERU_TEXT_AGGREGATE_CONTAINERS/MINERU_MIDDLE_BLOCK_LABELS/MINERU_MIDDLE_SPAN_LABELS`, `projection.project_mineru_block/MinerUBlockProjection`, `relations.attach_mineru_group_relations`, `assets.normalize_mineru_image_path/build_mineru_asset_metadata`.
- Pipeline/Validation/Summary: `adapters.adapt_payload_to_document_v1_with_report/adapt_path_to_document_v1_with_report/detect_ocr_provider_with_report`, `defaults.apply_document_defaults_with_report`, `contract_v1.enrich_document_contract_v1`, `normalize_pipeline.build_normalized_artifacts/_refresh_report_for_final_document`, `pdf_geometry.rescale_document_geometry_to_pdf`, `validator.build_validation_report/validate_document_payload`, `reporting.build_normalization_summary/load_normalization_report`.
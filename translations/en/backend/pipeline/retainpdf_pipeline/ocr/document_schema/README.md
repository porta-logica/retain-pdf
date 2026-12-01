> English translation of [backend/pipeline/retainpdf_pipeline/ocr/document_schema/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/ocr/document_schema/README.md). The Chinese original is authoritative.

```
# Document Schema Explanation

The `retainpdf_pipeline/ocr/document_schema/` directory defines a unified intermediate document structure.

The currently official schema is:

- Schema name: `normalized_document_v1`
- Schema version: `1.1`
- Default filename: `document.v1.json`
- Default report filename: `document.v1.report.json`
- Machine-readable schema: `document.v1.schema.json`
- Python validator: `validator.py`

This JSON file is now the standard OCR input for the translation/rendering pipeline.

## Stage Boundaries

The `document_schema` layer is responsible only for the handoff between the OCR/Normalization stages and does not carry downstream translation or rendering responsibilities.

The official input and output are fixed as follows:

- Input:
  The provider's raw OCR payload, the provider's raw file directory, and the necessary context of the source PDF.
- Output:
  `document.v1.json` and `document.v1.report.json`

The following are explicitly not the responsibility of this layer:

- Managing translation policies, terminology control, and persisting translation results.
- Handling layout formatting, Typst compilation, and final PDF output.
- Exposing provider-specific fields as the main contract in downstream stages.

Stable Handoff Points:

- When the OCR stage ends, downstream components should only rely on `document.v1.json`.
- `document.v1.report.json` is intended for validation, debugging, and compatibility summaries, and is not the main input for translation/rendering.
- Provider-specific trace information is retained for debugging but should not become a direct dependency in the translation/rendering logic.

## Field Layering Convention

The fields within `document.v1` should no longer be treated as a "dump."  They are currently divided into three layers:

1. Core structure layer
2. Common trace layer
3. Provider raw trace layer

### 1. Core Structure Layer

This layer contains stable fields that can be directly relied upon by translation, rendering, and policy code.

Top-level:

- `schema`
- `schema_version`
- `document_id`
- `doc_id`
- `source.provider`
- `page_count`
- `pages`
- `assets`
- `derived`
- `markers`

Page-level:

- `page`
- `page_index`
- `width`
- `height`
- `unit`
- `blocks`

Block-level:

- `block_id`
- `page_index`
- `order`
- `reading_order`
- `geometry`
- `content`
- `block_class`
- `layout_role`
- `semantic_role`
- `structure_role`
- `policy`
- `provenance`
- `type`
- `sub_type`
- `bbox`
- `text`
- `lines`
- `segments`
- `tags`
- `derived`
- `continuation_hint`

Principles:

- Downstream logic should prioritize reading only this layer.
- When a new provider is integrated, the initial goal is to map the original JSON to this layer.
- The main pipeline should primarily consume `geometry/content/layout_role/semantic_role/structure_role/policy/provenance`.
- The older `type/sub_type/bbox/text/lines/segments` fields are currently retained for compatibility but will no longer be expanded semantically.
- The default translation pipeline should not attempt to infer the main text from `type/sub_type/tags/derived/source.raw_*`.
- `policy.translate` is the official entry point for determining whether the text should enter the translation pipeline.

Content-related layout fields:

- `content.text`: Block-level text, preserving necessary line breaks provided by the provider.
- `content.line_texts`: List of line-level texts within the block, representing stable line records explicitly created by the provider or the adapter.
- `content.text_flow`: Downstream layout contract, currently values are `flow` or `preserve_lines`.

Responsibilities of `text_flow`:

- `flow` indicates regular text, and translation and rendering can process it as a continuous stream, without forcing the preservation of OCR-visual line breaks.
- `preserve_lines` indicates that the line structure within the block has semantic value, such as in tables of contents, numbered lists, bulleted lists, or structured short-line blocks.
- The determination of `preserve_lines` must be done in the normalize/adapter layer. The rendering layer should only consume this contract and should not use regular expressions to re-guess the list structure.
- Providers like Paddle, if they only provide `block_label=text`, but the `block_content` already has stable explicit line breaks, the adapter should upgrade these line breaks to `line_texts + text_flow` instead of exposing provider-specific fields to the downstream.

### 2. Common Trace Layer

This layer is not a hard dependency for the main pipeline but is recommended for multiple providers to aim for.

The following fields are currently available and can continue to be used:

- `content_is_rich`
- `content_format`
- `content_length`
- `content_line_count`
- `asset_key`
- `asset_url`
- `asset_resolved`
- `markdown_match_text`
- `markdown_match_found`
- `markdown_match_count`

Principles:

- This layer primarily serves for debugging, optimization, and future enhancements.
- It can be cautiously read by policy code.
- It should not replace `type/sub_type/tags/derived`.

### 3. Provider Raw Trace Layer

This layer is only for debugging and should not be directly depended upon by downstream business logic.

It includes, but is not limited to:

- `source.raw_*`
- `metadata.raw_*`
- `layout_det_*`
- Provider-specific IDs/paths/scores/labels
- Paddle's `model_settings`
- Paddle's `layout_det_res`
- Paddle's original `markdown.images`
- Other provider's original detection fields

Principles:

- This layer can be retained completely.
- It should not be considered a unified semantic entry point.
- If a field is stably provided by multiple providers in the future, it can be considered for promotion to the "common trace layer".

### Downstream Reading Principles

Recommended order:

1. Read the core structure layer first.
2. Read the common trace layer if necessary.
3. Only read the raw trace layer for debugging or provider-specific scripts.

In other words:

- The main translation/rendering pipeline should primarily use `geometry/content/layout_role/semantic_role/structure_role/policy/provenance`.
- You can cautiously read common trace fields like `content_format` for enhanced judgment.
- Do not directly base main logic on `layout_det_score`, `source.raw_type`, or `metadata.raw_*`.

## Design Goals

- Isolate the original structure of the upstream OCR provider in the adapter layer.
- Provide a stable intermediate contract for translation, rendering, policy, and API.
- Avoid over-designing and avoid forcing OCR-difficult-to-determine semantics into the main type system.

## Current Pipeline

Main pipeline conventions:

1. The upstream provider first outputs its raw results.
2. The adapter converts the raw results into `normalized_document_v1`.
3. `translate` and `render` only work around this unified structure.

For example, with the current provider implementation:

- Raw OCR: `ocr/unpacked/layout.json`
- Unified intermediate layer: `ocr/normalized/document.v1.json`
- Normalization report: `ocr/normalized/document.v1.report.json`
- Stage specification: `specs/normalize.spec.json` (`normalize.stage.v1`)

Note:

- The raw `layout.json` is retained for the adapter, debugging, and tracing.
- The main translation/rendering pipeline primarily consumes `document.v1.json`.
- `document.v1.report.json` is used for adapter detection, default value completion, and schema validation summaries.
- The Rust workflow calls the normalize worker with `--spec <job_root/specs/normalize.spec.json>`.
- For manual schema/adapter verification, see the "Entry Points" section below.

Adapter Order (within `adapters.py`, `adapt_payload_to_document_v1_with_report`): builder → default value completion → contract field completion → slightly-overflowing blocks are pushed back into pages
(within `page_bounds.py`, each edge exceeding the page edge by no more than 1%; lines and fragments follow the block; blocks that overflow are clamped back in with `metadata.page_overflow_clamped`, the document's `derived` and report record `page_overflow_clamped_block_count`; blocks that overflow more are not moved and will cause the entire document to fail validation. Starting 2026-10-29, a block exceeding one or two points will cause the entire document to fail validation)
→ inline formula numbering is attached to the formula (using `formula_numbers.attach_formula_numbers`: numbering blocks are matched by geometry, unnumbered formulas are taken from LaTeX's `\tag`, 2026-11-26)
→ validation.

Order within the normalize worker (within `normalize_pipeline.py`, `build_normalized_artifacts`): adapter → scaling to PDF
(using `pdf_geometry.rescale_document_geometry_to_pdf`; after scaling, the original text layer is used to restore garbled characters and find numbering for lines that do not have numbering, the scan page screenshot recognizes the numbering and restores the missing points) → line reconstruction (using `pdf_geometry.rebuild_estimated_text_geometry`, estimated lines are in `estimated_lines.py`) → re-validation;
the last three steps are in `finalize.finalize_normalized_document`, and the command-line OCR and MinerU Python are also called by it. Scaling, line补, and line estimation are in `ocr_provider/paddle_normalize.py` and `provider_adapters/paddle/content_extract.py` (Paddle-specific locations) before 2026-10-29, but now they are in the core package and only depend on the document model and `provider_adapters/common/normalize.py` ( `devtools/architecture_checks/ocr_layers.py` pins: no imports from any adapter or calling layer).

- Scaling matches pages by position: the nth page of the OCR matches the nth page of the original (the page is selected in the task, and the original has already been cut into the selected pages). If OCR has more pages than the original, an error occurs; if it has fewer pages, it scales normally and records it in `derived.page_count_mismatch`; if a block has an original size, it will cause an error (starting 2026-10-29, it used to fail silently).
- Line reconstruction is only for blocks without real lines: if a block has a line with `bbox_precision = provider_layout` (MinerU's middle.json has a box for each line), the original line is preserved, and the block edge is not tightened according to the text height; only the original line is used to generate table of contents entries. Previously, all providers were rebuilt, causing MinerU's multi-line paragraphs to be compressed into a single line, and the line markers in the line were lost (repaired on 2026-10-29). Paddle only provides blocks, so it is rebuilt.

## Adapter Conventions

The original OCR output should not directly enter the main translation/rendering pipeline.

The unified entry point is:

- `ocr/document_schema/adapters.py`

Current adapter interface:

- `detect_ocr_provider(payload)`
- `adapt_payload_to_document_v1(...)`
- `adapt_payload_to_document_v1_with_report(...)`
- `adapt_path_to_document_v1(...)`
- `adapt_path_to_document_v1_with_report(...)`
- `register_ocr_adapter(...)`

Shared convention entry point:

- `ocr/document_schema/providers.py`
  Stable OCR provider identifier constants, adapters, fixture registries, and regression scripts should prioritize using this layer.
- `services/pipeline_shared/`
  Mainly shared `pipeline_summary.json`; stdout tags and JSON IO are in the base package `retainpdf_base`.
- `ocr/mineru_provider/contracts.py`
  Only keeps MinerU provider-specific original filename and directory conventions.

Currently, the official provider adapters are:

- `mineru -> document.v1`
- `mineru_content_list_v2 -> document.v1`
- `generic_flat_ocr -> document.v1`
- `paddle -> document.v1`
- `glm_ocr -> document.v1` (Geemay GLM-OCR, 2026-10-31)

## Provider Adapter Layering

The adapters are now divided into two layers:

1. General skeleton
2. Provider-specific adaptation layer

The general skeleton is located in:

- `ocr/document_schema/provider_adapters/common/`

Currently includes:

- `document_builder.py`
  Responsible for assembling the top-level `document.v1` uniformly.
- `page_builder.py`
  Responsible for assembling page records uniformly.
- `block_builder.py`
  Responsible for assembling block records uniformly.
- `normalize.py`
  Responsible for common normalization helpers for `bbox/polygon/segments/lines`.
- `relations.py`
  Provides a page-level relationship skeleton for "inferring the semantic meaning of the current block based on the previous anchor point".
- `specs.py`
  Defines the intermediate block specifications that providers initially fall back on.

Principles:

- `common/` should not directly read the original field names of a specific OCR provider.
- `common/` only receives intermediate specifications that have already been parsed by the provider.
- This makes it easier to integrate new OCR providers in the future, only requiring them to convert the original JSON to a specification and then pass it to the general builder.

The provider-specific adaptation layer is located in:

- `ocr/document_schema/provider_adapters/`

Within:

- `paddle/`
  Uses a directory-based structure to parse the original Paddle `layoutParsingResults` into common specifications.
  Currently, it is further divided into reader, relations, page trace, and rich-content trace.
  The reader layer now converges interfaces through page/block context, no longer passing markdown/layout trace parameters.
- `glm_ocr/`
  Geemay GLM-OCR's `layout_details`. The layout detection is the same as PaddleOCR-VL, so it is converted to the same format as Paddle's `parsing_res_list`, and GLM's markdown formatting (headings with `#`, `<div align="center">`, `<table border="1">`) is cleaned up to be the same as when requesting Paddle, and then uses Paddle's page and block parsing, and changes the source to GLM. Group numbers are not added, and no provider connection prompts are provided; image blocks are attached to the image table, and files are cut from the original text by the calling layer.
- `mineru_content_list_v2_adapter.py`
  Has been integrated into the general builder but has not yet been fully directory-organized like Paddle.
- `generic_flat_ocr_adapter.py`
  Currently, it is the thinnest passthrough adapter.
- `mineru/`
  The adapter for MinerU's `layout.json` (in `adapter.py`), mapping rules are in the `NORMALIZATION.md` file in the same directory.

In other words, when extending a new OCR provider in the future, the priority is not to continue to pile up "large adapter files," but rather:

1. Define the field placement rules first,
   That is, first determine which fields go into `content/layout_role/semantic_role/structure_role/policy`, which only stay in `tags/derived`, and which only stay in `metadata/source`.
2. Prepare a minimal raw fixture
   Place it in `backend/pipeline/devtools/tests/document_schema/fixtures/`.
3. Write and register the adapter
   Prioritize reusing the shared provider constants in `providers.py`. When the original structure is complex, prioritize the division of responsibilities into `payload_reader / block_labels / relations / content_extract / trace` instead of continuing to pile up a single file.
4. Register the fixture in `fixtures/registry.py`.
5. Run `regression_check.py`
   Let the detector, adapter, validation, and extractor pass a smoke test.

```

```python
python backend/pipeline/devtools/tests/document_schema/regression_check.py
python backend/pipeline/devtools/tests/document_schema/regression_check.py --write-report /tmp/document-schema-regression.json
```

This regression script now performs strict checks instead of simply printing logs:

- The adapter registry must include the current production provider.
- The current `document.v1.json` file must pass schema validation.
- Raw layouts, `content_list_v2.json`, generic fixtures, and paddle fixtures must all be automatically detected, adapted, and pass schema validation.
- The path to the provider must be explicitly specified to prevent cases where "automatic detection works, but explicit invocation fails."
- Paddle providers require additional semantic assertions to ensure stability:
  - `header/footer`
  - `image_caption/table_caption`
  - `table_footnote`
  - `display_formula -> formula segment`

Recommendations:

- New providers should include at least one "provider semantic assertion."
- Do not only look at `pages/blocks` because this can easily cause regression tests to miss issues in other areas.

## Block class decision differences

Changes to internal category assignments cannot be determined by manual review. The repository provides:

- A reusable audit module: `ocr/document_schema/decision_diff.py`
- A corpus CLI: `backend/pipeline/devtools/audit_block_class_decisions.py`

This tool calculates the following for each block:

- Old decision: Reads only `content.kind/type + sub_type + tags`.
- New decision: Reads `block_class + layout_role/semantic_role/structure_role`.
- Downstream predicate vector: `caption/footnote/reference/algorithm/body_candidate/document_title`.

By default, it scans `data/jobs/**/ocr/normalized/document.v1.json`:

```bash
PYTHONPATH=backend/pipeline \
python backend/pipeline/devtools/audit_block_class_decisions.py
```

By default, the tool uses strict checks. If changes are detected or an explicit `block_class` conflicts with the derived canonical fields, the script exits with a non-zero exit code. To observe changes without blocking the process, run:

```bash
PYTHONPATH=backend/pipeline \
python backend/pipeline/devtools/audit_block_class_decisions.py \
  --report-only \
  --write-report /tmp/block-class-decision-diff.json
```

The only allowed changes are:

- `body -> title`, where `semantic_role = "abstract"`.

This rule corresponds to the internally defined major categories in RetainPDF. All other differences must be corrected or explicitly registered with a reason using an allowlist:

```json
{
  "schema": "block_class_decision_diff_allowlist_v1",
  "rules": [
    {
      "name": "reviewed-document-exception",
      "document_id": "document-id",
      "block_id": "p001-b0001",
      "old_class": "title",
      "new_class": "body",
      "reason": "Reviewed against the source page"
    }
  ]
}
```

Allowlist rules must specify at least one matching field and must include a `reason`. Do not add global wildcard rules without document, block, role, or class constraints.

The reviewed predicate changes for the current corpus are stored in
`backend/pipeline/devtools/block_class_decision_allowlist.json`. To run the strict validation:

```bash
PYTHONPATH=backend/pipeline \
python backend/pipeline/devtools/audit_block_class_decisions.py \
  --allowlist backend/pipeline/devtools/block_class_decision_allowlist.json
```

The abstract class allowlist does not automatically allow changes to `body_candidate`; predicate rules must explicitly declare
`change_kind` or `predicate`. The temporary rule for Paddle `algorithm` only confirms compatibility differences and does not add the provider label to RetainPDF's canonical taxonomy.

## Default value completion rules

The current version of `document.v1.json`, generated by the adapter, has stable default values applied before it enters the main pipeline.

### Mandatory fields

These fields cannot be automatically inferred and should be considered a structural error if they are missing:

- Document level:
  - `schema`
  - `schema_version`
  - `document_id`
  - `source`
  - `pages`
- Page level:
  - `width`
  - `height`
  - `unit`
  - `blocks`
- Block level:
  - `block_id`
  - `geometry`
  - `content`
  - `layout_role`
  - `semantic_role`
  - `structure_role`
  - `policy`
  - `provenance`

### Optional fields

These fields can have default values applied by the default value completion layer:

- Document level:
  - `derived -> {}`
  - `markers -> {}`
  - `page_count -> len(pages)`
- Page level:
  - `page_index -> current page index`
- Block level:
  - `page_index -> current page index`
  - `order -> current block order`
  - `reading_order -> order`
  - `geometry -> {bbox:[0,0,0,0]}`
  - `content -> {kind:"unknown", text:""}`
  - `layout_role -> "unknown"`
  - `semantic_role -> "unknown"`
  - `structure_role -> ""`
  - `policy -> {translate:false, translate_reason:"missing_contract_fields"}`
  - `provenance -> {provider:"", raw_label:"", raw_sub_type:"", raw_bbox:[0,0,0,0], raw_path:""}`
  - `tags -> []`
  - `derived -> {role:"", by:"", confidence:0.0}`
  - `continuation_hint -> {source:"", group_id:"", role:"", scope:"", reading_order:-1, confidence:0.0}`
  - `metadata -> {}`
  - `source -> {}`

Principles:

- The default value completion layer only adds fields with "well-defined stable default values."
- The default value completion layer only fills in missing values; the formal semantic contract is still enforced by `contract_v1.py`.
- True structural errors are intercepted by the validator.

## Top-level structure

Top-level fields:

- `schema: str`
  Fixed to `normalized_document_v1`.
- `schema_version: str`
  The current latest version is `1.1`.
  The validator only accepts the current version `1.1`.
- `document_id: str`
  Document identifier, typically corresponding to a job or input document.
- `source: dict`
  Top-level source information, recording the provider and original file.
- `page_count: int`
  Number of pages.
- `pages: list[dict]`
  List of pages.
- `derived: dict`
  Document-level derived information or post-processing notes.
- `markers: dict`
  Document-level stable markers, such as reference start points.

Example:

```json
{
  "schema": "normalized_document_v1",
  "schema_version": "1.1",
  "document_id": "20260330145544-14ab20",
  "source": {},
  "page_count": 1,
  "pages": [],
  "derived": {},
  "markers": {}
}
```

## Page structure

Each page object currently contains:

- `page_index: int`
  Starting from `0`.
- `width: number`
  Page width.
- `height: number`
  Page height.
- `unit: str`
  Currently uses `pt`.
- `blocks: list[dict]`
  List of page blocks.

Constraints:

- `pages[i].page_index` should be consistent with the array order.
- The order of blocks within `blocks` is explicitly specified by `order`.

## Block structure

Each block currently contains:

- `block_id: str`
  Stable block ID, such as `p001-b0000`.
- `page_index: int`
  Page number.
- `order: int`
  Order within the page.
- `reading_order: int`
  Normalized reading order.
- `geometry: dict`
  Stable geometry fields, currently including at least `bbox`.
- `content: dict`
  Stable content fields, currently including at least `kind` and `text`.
  - `asset_id` is the backward-compatible main resource ID.
  - `asset_ids` stores the complete list of resources associated with the block. The first item must equal `asset_id`.
  - `formula_number` (number on inline formula blocks) and `number_of_block_id` (which formula block the numbered block belongs to) can be found in "Inline Formula Numbering."
- `block_class: str`
  A major category defined by RetainPDF that spans providers: `title/body/formula/image/table/code/caption/footnote/metadata/unknown`.
  - `abstract` falls under the `title` category, with details preserved as `semantic_role = "abstract"`.
  - `formula` only represents standalone inline formula blocks.
  - Inline formulas belong to the `segments/spans` within a text block and are not formula blocks.
  - Formula numbering belongs to the `metadata` category, with `structure_role = "formula_number"`; its relationship to the formula block is described in "Inline Formula Numbering."
- `layout_role: str`
  Explicit layout role.
- `semantic_role: str`
  Explicit semantic role.
- `structure_role: str`
  Explicit structural role.
- `policy: dict`
  Explicit execution policy, currently including at least `translate`.
- `provenance: dict`
  Provider's original labels and traceability information.
- `type: str`
  Compatible main type.
- `sub_type: str`
  Compatible subtype.
- `bbox: [x0, y0, x1, y1]`
  Compatible block-level bounding box.
- `text: str`
  Normalized plain text of the block.
- `lines: list[dict]`
  Line structure.
- `segments: list[dict]`
  Flattened span/segment structure.
- `tags: list[str]`
  Lightweight derived tags.
- `derived: dict`
  Stronger derived semantic conclusions.
- `continuation_hint: dict`
  Paragraph continuity hints provided by the provider or the upstream structural layer.
- `metadata: dict`
  Debugging/mapping metadata.
- `source: dict`
  Provider's original source information.

## `continuation_hint` conventions

`continuation_hint` is a stable field at the block level, used to carry hints from OCR providers or subsequent structural layers indicating that "these blocks belong to the same paragraph."

Current fields:

- `source`
  Currently limited to `"" | "provider"`.
- `group_id`
  Stable ID of the same continuous group.
- `role`
  `"" | "single" | "head" | "middle" | "tail"`.
- `scope`
  `"" | "intra_page" | "cross_page"`.
- `reading_order`
  Group-internal reading order provided by the provider; unknown is `-1`.
- `confidence`
  `0.0 ~ 1.0`.

Current behavior constraints:

- `document.v1` is only responsible for stably storing the hints and does not hardcode any provider-specific fields in the schema.
- The main translation pipeline currently prioritizes hints with `source="provider"` and `scope="intra_page"`.
- `cross_page` hints are only consumed in the translation layer if certain conditions are met, such as adjacent pages, clear order, safe layout zone boundaries, and sufficient text length. The schema layer only defines and stores the contract.
- If new OCR providers can reliably output continuous group information, they should preferably write it to this field rather than exposing raw fields directly to downstream processes.
- The following providers currently write to this field: Paddle (`paddle/continuation.py`, by `block_order` / `group_id`); MinerU only writes cross-page paragraphs (since 2026-10-29, the page has been split into two halves and concatenated into a group with `scope=cross_page`, see `mineru/NORMALIZATION.md` 1.1).

## Inline formula numbering

Starting 2026-11-26 ( `formula_numbers.py`, `formula_number_ocr.py`, plan `docs/ops/planning/ocr-normalization/20261126-行间公式编号.md`, `20261126-扫描件公式编号小模型.md`). Three providers handle numbering differently: PaddleOCR-VL, MinerU put the number in a separate block (Paddle with `structure_role = "formula_number"`, MinerU in `metadata`, the original label `provenance.raw_label = "formula_number"`), without linking it to the formula; GLM-OCR has no numbering block, and a few formulas have the number recognized inside a LaTeX expression (`\tag{2.19}`). The normalization process adds the number in a specific order, regardless of the provider:

1. `layout_block`: Numbers in page-level blocks are matched to inline formula blocks (`content.kind = "formula"`). The vertical center of the number should be within 0.4 times the height of the formula, on the top and bottom edges, and horizontally spaced no more than half the page width on the right side (also recognized on the left). Blocks separated by other formulas, numbers, tables, or multi-line paragraphs are not matched. Blocks that are horizontally adjacent but not vertically adjacent (different columns) are not matched. If the difference in cost between two candidates is less than 0.02 (2% of the page width), it is considered ambiguous and not matched. If several numbers are selected for the same formula, only the one that falls between the top and bottom edges of the formula is selected; otherwise, none are matched. It does not span pages. The text of the number block must be a number (e.g., `(1)`, `(2.19)`, `(3)`, `(A.1)`, `(3a)`); something like "by Eq. 1.2" is not matched.
2. `latex_tag`: If a number block is not matched, the text inside a `\tag{X}` (rendered as `(X)`) or `\tag*{X}` (displayed as is) in the LaTeX is extracted. Several different `\tag`s are not taken.
3. `pdf_text_layer`: If a number cannot be found in a block or a LaTeX tag, the text layer of the PDF is searched for the number: on the same line (within 0.2 times the height of the formula, vertically, and horizontally) from the formula, or on a whole line (e.g., `(1)`, `(2.19)`, `(3a)`, `(A.1)`); do not take anything that is in another block or that spans columns. If there is no text layer (e.g., a scanned page), this step is not performed.
4. `ocr_crop` (`formula_number_ocr.py`, immediately following step 3): If no text can be extracted (and step 3 is not performed), and the page is not blank, the OCR is used to recognize the number on the inline formulas. Each page is rendered in grayscale approximately 2000 pixels wide and processed once; a narrow image is taken only for detection on the right side of the formula (or on the left if nothing is on the right), and only text that looks like a number is recognized (e.g., `(1.2)`); if there is no text on the same line on the right side, the left side is checked. If several different texts are recognized, none are taken. If a text block falls within another block or spans columns, it is not taken (same rules as step 3). If two formulas recognize the same text, none are taken. The engine is the PP-OCRv6 small detection and recognition model included in the `rapidocr` package (ONNX, CPU). The SHA256 is verified, and it is downloaded only if not present; `rapidocr` and `onnxruntime` are extras in `retainpdf-pipeline[scan-ocr]`; if they are not installed, the model is not found, and the loading fails, the script skips this step (recording the reason), and the normalization proceeds. The environment variable `RETAINPDF_FORMULA_NUMBER_OCR=0` disables this.

Finally, separators are added (`repair_formula_number_separators`): The number ( `layout_block`, `latex_tag`, `ocr_crop`; the text layer is the original text and is not modified) that is recognized has the period after the number removed (e.g., `(57)`) or if the period is recognized as a space or comma (e.g., `(5 20)`); for a connected sequence, if the separator is missing between two "chapter.order" numbers, and the same font is used, and there is only one way to add the separator, it is added as `(5.7)`. If the separator cannot be added, the original text is preserved; if the original text is preserved, the same is done.

When a number block and a `\tag` are present, the number block takes precedence (because it is a separately printed block and can be linked to the block ID); `in_latex = true` is recorded to indicate that the formula in the LaTeX already has a number.

Fields (only added, not modified):

- Formula block `content.formula_number`:
  - `text`: The number as is, e.g., `"(2.19)"` (`\tag{2.19}` is recorded as `"(2.19)"`, `\tag*{…}` is recorded as is).
  - `label`: The label without parentheses, e.g., `"2.19"`.
  - `source`: `layout_block` / `latex_tag` / `pdf_text_layer` / `ocr_crop`.
  - `in_latex`: Indicates whether the formula in the LaTeX already has a `\tag`.
  - `block_id`: The block ID of the number block (only available for `layout_block`).
  - `repaired`, `repaired_from`: Indicates that the separator has been added ( `true` ), and the original text that was read before (e.g., `"(57)"`); if it has not been added, these fields are not present.
- Number block `content.number_of_block_id`: The formula block to which it belongs; the block ID is also appended to `content.related_block_ids`.
- Document `derived.formula_numbers` (a copy in the report): `formula_count`, `numbered` (count by source), `number_block_count`, `unpaired_number_blocks` (reasons for not being matched: `not_a_number` / `no_candidate` / `ambiguous` / `formula_contested`), `repaired` (number of separators added). When OCR is performed (when text cannot be extracted and the page is not blank), the following are also recorded: `pages`, `formulas` (tried for several formulas), `rejected` (reasons for rejection count: `no_text` no text on either side, `crowded` adjacent to other text, `not_a_number` not a number, `other_block` falls within another block or spans columns, `contested` the same text recognized for two formulas, `ocr_error` OCR error), and the engine is skipped if not available (`ocr_engine_unavailable` not installed / not found in the package, `ocr_model_unavailable` no model found, `ocr_engine_failed` loading failed, `disabled` disabled). If there are no formulas or number blocks, the document is not written.

The validator checks: `formula_number` should only be associated with formula blocks, all three strings must be non-empty, `source` must have one of four possible values, `repaired` must be a boolean, and `repaired_from` should only be present if the item has been repaired.
`block_id` and `number_of_block_id` should be on the same page and refer to each other.

```json
{
  "block_id": "p012-b0007",
  "content": {
    "kind": "formula",
    "text": "E = m c^{2}",
    "formula_number": {"text": "(2.19)", "label": "2.19", "source": "layout_block", "in_latex": false, "block_id": "p012-b0008"}
  }
}
```

Screenshot from a scanned document showing a repaired item:

```json
{"text": "(5.7)", "label": "5.7", "source": "ocr_crop", "in_latex": false, "repaired": true, "repaired_from": "(57)"}
```

## `type / sub_type` Conventions

The `type / sub_type` fields are intended to represent stable structures and should not be used to force-fit high-level semantic information that is difficult for OCR to reliably determine.

Current main types:

- `text`
- `formula`
- `image`
- `table`
- `code`
- `unknown`

Current examples of used `sub_type` values:

- `title`
- `body`
- `metadata`
- `header`
- `footer`
- `page_number`
- `footnote`
- `display_formula`
- `figure`
- `table_body`
- `code_block`

Rules:

- `content.kind` should only answer "What type of content is this?" (e.g., text, inline formula, image, table, or code).
- `block_class` should only answer "Which broad category are we using to process this?" and should not accept provider-specific labels.
- Detailed information about titles, body text, captions, footnotes, and metadata should be placed in `layout_role / semantic_role / structure_role`.
- `type / sub_type` is only a compatibility projection and should no longer be used as the basis for classifying new code.
- Ask "Is this the content type, a broad category, or a detailed semantic element?" to avoid expressing the same concept redundantly in different fields.

Examples:

- Paragraph of body text:
  - `content.kind = "text"`
  - `block_class = "body"`
- Abstract title:
  - `content.kind = "text"`
  - `block_class = "title"`
  - `semantic_role = "abstract"`
- Header:
  - `content.kind = "text"`
  - `block_class = "metadata"`
  - `layout_role = "header"`
- Inline formula:
  - `content.kind = "formula"`
  - `block_class = "formula"`
- Code block:
  - `content.kind = "code"`
  - `block_class = "code"`
- Text that OCR cannot reliably classify, but can confirm is text:
  - `content.kind = "text"`
  - `block_class = "body"` or `metadata`
  - Uncertain details should be marked as `unknown`.

When interacting with providers, only map to the internal fields listed above. Provider-original labels must be preserved in the `provenance` field and should not be used to directly extend `content.kind` or `block_class`.
- Information like `author/date/affiliation/doi`, which is often difficult for OCR to reliably classify and varies significantly between providers, should not be expanded into new, stable `sub_type` values.

## `tags / markers / derived` Hierarchy

This is the most important design principle for the current schema.

### `tags`

`tags` are lightweight, block-level markers.

Suitable for:

- `caption`
- `image_caption`
- `table_caption`
- `table_footnote`
- `image_footnote`
- `reference_heading`
- `reference_entry`
- `reference_zone`

Characteristics:

- Lightweight
- Can be multiple
- Suitable for rules to quickly consume

Examples of what to put in `tags`:

- A block is both a `caption` and can be further subdivided as an `image_caption`.
- A block is already in the references section and is additionally tagged as `reference_zone`.

Examples of what not to put in `tags`:

- Stable structures like body text or headers/footers.
- Temporary debugging fields from the provider.

### `markers`

`markers` are document-level, stable markers.

Currently used:

- `reference_start`

Example:

```json
{
  "reference_start": {
    "page_index": 10,
    "block_id": "p011-b0021",
    "order": 21
  }
}
```

Examples of what to put in `markers`:

- Document-level `reference_start`.

Examples of what not to put in `markers`:

- The semantics of a single block.
- Debugging information that is only meaningful for a specific page.

### `derived`

`derived` represents stronger, derived semantic conclusions.

Block-level `derived` structure:

- `role: str`
- `by: str`
- `confidence: float`

Examples:

- `role = "caption"`
- `role = "reference_heading"`
- `role = "reference_entry"`

Meaning of `derived`:

- Allows provider rules to be written.
- Allows local rules to be written.
- Also allows LLMs to be written in the future.

In other words, `derived` is the primary entry point for continued semantic evolution.

Examples of what to put in `derived`:

- `role = "caption"`
- `role = "reference_heading"`
- `role = "reference_entry"`
- `role = "algorithm"`, but only if this conclusion comes from local rules or a higher-level judgment, not by simply copying provider-original fields into the main contract.

Examples of what not to put in `derived`:

- The original `raw_type` from the provider.
- Structures that can be stably placed in `type / sub_type`.
- Temporary markers that are only meaningful to a specific local script.

A useful guideline:

- If the downstream logic wants to "quickly filter a batch of blocks," prioritize `tags`.
- If the downstream logic wants to "treat this block as a specific semantic object," prioritize `derived.role`.
- If this is a fundamental layout fact, do not put it in `tags/derived`; place it directly in `type / sub_type`.

## Boundaries between `metadata` and `source`

### `metadata`

`metadata` is for local mappings, debugging, and structure tracking information.

Current examples of use:

- `raw_index`
- `raw_angle`
- `raw_sub_type`
- `parent_block_id`

Characteristics:

- Primarily for local implementation.
- Primarily for debugging/tracking.
- Not intended for strong business logic binding at the upper layers.

### `source`

`source` is for provider-specific information.

Current examples of use:

- `provider`
- `raw_page_index`
- `raw_path`
- `raw_type`
- `raw_sub_type`
- `raw_bbox`
- `raw_text_excerpt`

Characteristics:

- Preserves the original mapping.
- Facilitates traceability back to the provider's output.
- Should not be a long-term dependency for translation/rendering logic.

## Line and Paragraph Structure

The `lines[*]` field currently contains:

- `bbox`
- `spans`

The `lines[*].spans[*]` field currently contains:

- `type`
- `raw_type`
- `text`
- `bbox`
- `score`

The `segments[*]` field currently contains:

- `type`
- `raw_type`
- `text`
- `bbox`
- `score`

Conventions:

- `segments` is a flattened sequence within a block, making it easier for translation and formula protection.
- `lines` preserves line-level structure, making it easier for layout and granular analysis; `lines[*].bbox_precision = provider_layout` indicates that the line bounding box is provided by the service and that the line should not be rebuilt after scaling (see "Current Chain" above).
- Inline formulas are not the main type of a block but are kept in the text block's `segments/spans`. New products should be written as `type = "inline_formula"`.
- `content.kind = "formula"` only indicates a block-level formula; the `type = "formula"` segment in older products is still compatible for reading.

## Stable Contracts and Unstable Fields

The following fields are currently considered part of the stable contract:

- Top-level: `schema`, `schema_version`, `document_id`, `page_count`, `pages`, `markers`
- Page: `page_index`, `width`, `height`, `unit`, `blocks`
- Block: `block_id`, `page_index`, `order`, `geometry`, `content`, `block_class`, `layout_role`, `semantic_role`, `structure_role`, `policy`, `provenance`, and compatibility projection fields.
- `derived.role/by/confidence`

The following parts are not recommended for external strong binding:

- Details within `metadata`.
- The specific set of fields within `source.raw_*`.
- Provider-specific `tags`.

In other words:

- The upper layers should prioritize `type / sub_type / tags / derived / markers`.
- Do not treat provider-original fields as the main contract.

## Evolution Principles

`v1` is currently available, but it is not the ultimate, "set it and forget it" version.

Evolution principles for the future:

- Make small changes by adding fields rather than changing semantics.
- If it is necessary to break the existing stable contract, upgrade to `v2`.
- Provider adapters are responsible for absorbing upstream changes and should not directly expose changes to the main pipeline.

### Current Conclusion

It is not recommended to start `document.v2` at this time.

Reasons:

- The main line has just completed the "raw -> adapter -> defaults -> validator -> document.v1" process, and the primary goal is to stabilize `v1`.
- Most new requirements are currently extensions of the adapter, semantic沉淀 in `tags/derived/markers`, and regression coverage enhancements, and do not yet require breaking the contract.
- Starting `v2` too early would bring in the provider integration, translation pipeline, rendering pipeline, and historical task compatibility, which would not be as beneficial as stabilizing `v1`.

### Only consider starting `v2` if the following conditions are met:

At least one of the following conditions must be met:

1. The existing stable fields in `v1` must be completely replaced.
   For example:
   - The `type / sub_type` system needs a major overhaul.
   - The basic organization of `lines / segments` needs to change.
   - The responsibilities of `tags / derived / markers` need to be completely redefined.

2. There is a long-term, common need across providers that cannot be expressed by adding fields.
   For example:
   - Multiple OCR providers consistently produce a certain structure, but `v1` cannot accommodate it without loss.
   - The semantics of existing fields have become so restrictive that downstream code is constantly writing compatibility branches.

3. The cost of maintaining historical compatibility is starting to become significantly higher than the cost of upgrading.
   For example:
   - The default layer is increasingly resembling a "partial rewrite."
   - The validator and the main pipeline need to maintain two sets of assumptions that are constantly in conflict.

### Default strategy before the above conditions are met:

- Prioritize extending the adapter rather than the main contract.
- Prioritize adding semantics to `tags / derived / markers` rather than changing `type / sub_type`.
- Prioritize adding machine-readable schemas and regression samples rather than upgrading the version number.

## Current Most Important Implementation Principle

- The main line should focus on `document.v1.json`.
- The adapter layer is responsible for `raw -> normalized`.
- The business layer should prioritize:
  - `type / sub_type`
  - `tags`
  - `derived`
  - `markers`

Do not treat the original JSON structure of MinerU as the main translation/rendering contract.

## Collaboration Rules

This layer is the most important protocol boundary between OCR and downstream modules.

- `document.v1.json` is the official contract that translation/rendering can directly depend on.
- `document.v1.report.json` is used for validation, debugging, and compatibility summaries and is not a primary input for downstream modules.
- When adding new fields, prioritize adding them to the core structure layer or the generic trace layer, and avoid forcing downstream modules to rely on raw traces.
- If the structure, field semantics, or default filename of `document.v1` are modified, the adapter, README, fixture, schema validation, and downstream compatibility tests must also be updated.
- If the translation/rendering team needs more semantics, they should first define them clearly and then implement them in their respective modules, rather than bypassing this layer to read provider-specific fields.
> English translation of [backend/api/RENDER_OPTIONS_CONTRACT.md](../../../../../backend/api/RENDER_OPTIONS_CONTRACT.md). The Chinese original is authoritative.

# Render Options Contract

This document defines the `render` parameters that the Rust API accepts. The principle is:

- The Rust API serves as the entry point for parameter contracts, responsible for default values, allowed values, and basic validation.
- The Python worker only consumes the stage spec written by Rust and no longer makes its own assumptions about default semantics.
- Any new rendering options must be updated in the following places: this document, `docs/api/05-渲染/01-渲染参数.md`, Rust validation, and the logic for writing stage specs.

## Current Fields

| Field | Type | Default Value | Allowed Values / Range | Description |
|---|---|---|---|---|
| `render.render_mode` | string | `auto` | `auto`, `overlay`, `typst`, `typst_visual`, `dual` | Specifies the rendering mode. `auto` allows Python to select the appropriate mode based on PDF editability and page characteristics. |
| `render.compile_workers` | integer | `0` | `>= 0` | Number of concurrent Typst compilation workers. `0` indicates the use of the worker's default strategy. |
| `render.typst_font_family` | string | `Source Han Serif SC` | Unstructured string | Default Typst font family for Chinese characters. |
| `render.pdf_compress_dpi` | integer | `0` | `>= 0` | DPI for PDF image compression. `0` indicates no additional image compression. |
| `render.translated_pdf_name` | string | `""` | Any filename string | Output PDF filename. An empty value uses the backend's default naming. |
| `render.body_font_size_factor` | number | `0.95` | `> 0` and finite | Global font size multiplier for the body text. |
| `render.body_leading_factor` | number | `1.08` | `> 0` and finite | Global line spacing multiplier for the body text. |
| `render.font_unify_mode` | string | `role_min` | `role_min`, `off` | Font unification strategy. `role_min` unifies fonts to a stable lower bound based on roles; `off` disables unification but keeps fit/collision/background rules enabled. |
| `render.source_cleanup_strategy` | string | `pikepdf_text_strip` | `typst_fill`, `pikepdf_text_strip`, `bbox_text_strip`, `legacy`, `redact_restore_formulas` | Strategy for handling the original source. The default performs text-op deletion at the path level, followed by visual coverage using Typst background blocks. `typst_fill` explicitly disables the deletion. |
| `render.engine` | string | `rpr_fit` | `rpr_fit`, `rpr`, `typst` | Rendering engine. `rpr_fit` (default): A custom rendering engine that uses retain-pdf-rendering to determine font size, layout, and writes an overlay PDF directly (without going through Typst), using MathJax for formulas. `rpr`: The same engine, but with font size/line spacing limits based on retain-pdf rules. `typst`: The original Typst rendering path. In `dual` mode, with fonts other than Source Han Serif, when Node is unavailable (requires ≥ 22.8), or when the engine dependencies are missing or the engine fails, it automatically falls back to `typst`. The reason for the fallback is written to `pipeline_summary` and `fit_report.reason`, and the task does not fail. |
| `render.inner_bbox_shrink_x` | number | `0.0` | `>= 0` and finite | Horizontal inward shrinkage for regular bounding boxes. |
| `render.inner_bbox_shrink_y` | number | `0.0` | `>= 0` and finite | Vertical inward shrinkage for regular bounding boxes. |
| `render.inner_bbox_dense_shrink_x` | number | `0.0` | `>= 0` and finite | Horizontal inward shrinkage for dense bounding boxes. |
| `render.inner_bbox_dense_shrink_y` | number | `0.0` | `>= 0` and finite | Vertical inward shrinkage for dense bounding boxes. |

## `source_cleanup_strategy`

This is the most important rendering behavior switch.

- `typst_fill`
  Preserves the original PDF text layer and does not run bbox text strip. Each translatable text block is covered by a Typst-generated block with a background color, translating the original text.
- `pikepdf_text_strip`
  The default strategy. Before rendering, it uses pikepdf to delete text display operations from the original PDF content stream based on bounding boxes. When encountering `formula` / `display_formula` bounding boxes, it acts as a protective area and does not delete the text inside the formula, nor does it skip the entire page if there is an inline formula on a page. During the overlay phase, it skips old in-page redaction/visual coverage by PyMuPDF based on `source_text_precleaned_page_indices`. Visual coverage is still provided by the Typst text block background.
- `bbox_text_strip`
  An alias, with the same behavior as `pikepdf_text_strip`. Reserved for old configurations and historical tasks.
- `redact_restore_formulas`
  An alias for the old name, with the same behavior as `pikepdf_text_strip`. The name is preserved for historical tasks and legacy specs to allow replay; do not extend it with the semantics of "delete and paste back the formula."
- `legacy`
  An alias for the old strategy, with the same behavior as `pikepdf_text_strip`.

The reason for using `pikepdf_text_strip` by default:

- Minimizes the likelihood of the original text leaking from the edges of the Typst background block.
- Path-level text-op deletion by pikepdf is more suitable for writing formal PDFs than the old PyMuPDF redaction.
- `formula` / `display_formula` bounding boxes act as protective areas, with visual coverage still provided by the Typst background block.
- If a certain type of PDF has a higher risk of deletion, `typst_fill` can be explicitly set to only provide coverage.

## Stage Spec Mapping

The stage spec written by Rust must include the following fields:

- `provider.spec.json.render.source_cleanup_strategy`
- `book.spec.json.render.source_cleanup_strategy`
- `render.spec.json.params.source_cleanup_strategy`
- `render.spec.json.params.engine` (in addition to `provider.spec.json.render.engine` / `book.spec.json.render.engine`)

`translate.spec.json` no longer includes `render_prewarm_source_cleanup_strategy`. After the stage decoupling, the overall render prewarm process runs in the render stage (`render/workflow/prewarm_entry`). The translate stage no longer performs prewarming, so this parameter is no longer needed. It was passed through three layers: Rust writing, Python loader, and stage function, but ultimately no consumer existed. The `source_cleanup_strategy` used for prewarm is provided by `render.spec.json.params.source_cleanup_strategy`, which is naturally the same value as the final rendering, so there is no possibility of fingerprint mismatches.

## Job Snapshot

When each job is created, the Rust API writes the resolved render parameters to:

```text
DATA_ROOT/jobs/<job_id>/artifacts/render_config.json
```

This file is the authoritative rendering configuration snapshot for debugging a historical task, with the artifact key being `render_config_json`. The Python `pipeline_summary.json` can provide additional information about the execution results and diagnostics, but should not replace this Rust-side configuration snapshot.

## Modification Rules

When adding or modifying render parameters, the following must be completed:

1. Update the default values in the Rust `RenderInput`.
2. Update the Rust validation.
3. Update the stage spec writing and Python loader.
4. Update `docs/api/05-渲染/01-渲染参数.md` and this document.
5. Add at least one new Rust validation test or stage spec test.

Do not allow Python to silently accept unknown values and fall back to default values. Unknown values should directly return a `400` error at the Rust API level, so that frontend issues can be exposed early.
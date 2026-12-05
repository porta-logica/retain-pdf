> English translation of [docs/api/05-渲染/01-渲染参数.md](../../../../../docs/api/05-渲染/01-渲染参数.md). The Chinese original is authoritative.

# Rendering Parameters

Rendering parameters are located within the `render` object of the create task request.

## Common Fields

```json
{
  "render": {
    "render_mode": "auto",
    "compile_workers": 0,
    "typst_font_family": "Source Han Serif SC",
    "pdf_compress_dpi": 0,
    "translated_pdf_name": "book-translated.pdf",
    "body_font_size_factor": 0.95,
    "body_leading_factor": 1.08,
    "font_unify_mode": "role_min",
    "source_cleanup_strategy": "pikepdf_text_strip",
    "engine": "typst"
  }
}
```

Field Descriptions:

- `render_mode`: Rendering mode.
- `compile_workers`: Number of Typst compilation workers. `0` indicates the use of the default strategy, with a maximum of 64.
- `typst_font_family`: Font family used by Typst.
- `pdf_compress_dpi`: DPI for PDF image compression. The default value of `0` indicates no additional compression; the maximum value is 1200.
- `translated_pdf_name`: Output PDF file name.
- `body_font_size_factor`: Global font size multiplier for the body text, with a default value of `0.95`.
- `body_leading_factor`: Global line spacing multiplier for the body text, with a default value of `1.08`.
- `font_unify_mode`: Font unification strategy. Options are `role_min` (default) or `off`. `role_min` unifies font sizes based on the role within a block, resulting in more consistent body text font sizes throughout the entire book. `off` disables font size unification, but other layout adjustments, line height calculations, collision handling, and background cleaning remain active.
- `source_cleanup_strategy`: Strategy for processing the source text. The default value is `pikepdf_text_strip`. See the [source_cleanup strategies](02-source-cleanup%20Strategy.md) for available options.
- `inner_bbox_shrink_x`, `inner_bbox_shrink_y`, `inner_bbox_dense_shrink_x`, `inner_bbox_dense_shrink_y`: Amount by which the text bounding box is shrunk inwards, with a default value of `0.0`.
- `engine`: Rendering engine. Options are `rpr_fit` (default) or `typst`. `rpr_fit` is a proprietary rendering engine that performs precise line breaks, determines font sizes based on measurements, and directly writes the overlaid PDF (without going through Typst). Formulas are rendered using MathJax. `typst` follows the original Typst approach. The previous value `rpr` (same engine, uses font sizes calculated by retain-pdf) will no longer be a separate option starting November 2, 2026. It will continue to be accepted and rendered as `rpr_fit`. In `dual` mode, when using fonts other than Source Han Serif, when Node is unavailable (requires ≥ 22.8), or when engine dependencies are missing or the engine fails, it automatically falls back to `typst`. The reason for the fallback is recorded in the `pipeline_summary` warning, and the task will not fail. Invalid values will return a 400 error.

Unrecognized values for `render_mode`, `font_unify_mode`, `source_cleanup_strategy`, and `engine` will result in a 400 error (including retried `overrides.render.engine`).

See `backend/api/RENDER_OPTIONS_CONTRACT.md` for the complete specification.
> English translation of [backend/pipeline/retainpdf_pipeline/render/layout/inline_content/README.md](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/layout/inline_content/README.md). The Chinese original is authoritative.

# Inline Content Rendering Documentation

The `render/layout/inline_content/` directory is responsible for one thing:

Transforming "inline content containing formulas, Markdown, and Typst" into a format suitable for the layout stage.

This directory does not handle:

- OCR formula detection
- Translation model calls
- PDF page layout
- Typst full-page compilation

It is simply a small module in the rendering chain, responsible for how "formula text enters the main rendering pipeline."

## Current Design Principles

Currently, this area has been split into two separate branches:

- `core/`:
  The main branch.  Contains logic that all normal rendering paths will pass through.
- `fallback/`:
  The fallback branch. Contains code for historical compatibility, placeholder paths, LaTeX-ish fixes, and formula PNG rendering.

Do not use ambiguous directory names like `shared/` or `modes/`.

## Current Directory Structure

```text
layout/inline_content/
  README.md
  __init__.py
  mode_router.py
  core/
    __init__.py
    inline_math.py
    markdown.py
  fallback/
    __init__.py
    placeholder_markdown.py
    png_renderer.py
```

## How the Main Branch Works

The current default approach is:

1. The upstream provides `protected_text`, `formula_map`, and `math_mode`.
2. `mode_router.py` determines which path to take.
3. If it's `direct_typst`:
   It goes directly to `core/inline_math.py` + `core/markdown.py`.
4. If it's `placeholder`:
   It goes to `fallback/placeholder_markdown.py`.
5. Finally, the output is Markdown/plain text, which is passed to the layout/Typst/redaction stages.

In other words:

- `mode_router.py` is only responsible for routing.
- `core/` is responsible for the main branch text processing.
- `fallback/` is responsible for legacy paths and fallback functionality.

## File Responsibilities

### `mode_router.py`

The sole responsibility of this file is to select the path based on `math_mode`.

It should currently only contain:

- `item_render_math_mode`
- `is_direct_typst_math_mode`
- `build_render_markdown`
- `build_item_render_markdown`

Formula cleaning details should not be added here.

### `core/inline_math.py`

This file is responsible for lightweight processing of inline math.

It mainly handles:

- Recognizing existing `$...$` sequences.
- Performing text replacements only on non-math fragments.
- Performing minimal compatibility cleaning in the `direct_typst` mode.
- Adding necessary spaces to inline formulas.

This file should remain lightweight and should not contain placeholder logic.

### `core/markdown.py`

This file is responsible for building the main branch Markdown text.

It mainly handles:

- Building renderable Markdown from plain text.
- Enhancing inline math.
- Handling citation-like text.
- Providing assistance for building plain text.

This file represents the "actual formula text rules that the main path wants to preserve."

### `fallback/placeholder_markdown.py`

This file is responsible for the placeholder formula path.

The input typically includes:

- `protected_text`
- `formula_map`

The responsibilities are:

- Splitting the text into tokens.
- Filling in formulas using `formula_map`.
- Converting citations back to plain text when necessary.
- Finally, calling the main branch's Markdown text processing.

If the placeholder functionality is completely removed in the future, this file will shrink.

### Formula Normalization (Moved to Formula Package)

The original `fallback/latex_normalizer.py` is now located in `retainpdf_math.normalize` (backend/math), and the pre-rendering modification of individual formulas is in `retainpdf_math.render_prep`. The same rules are used for formula rendering checks during the translation stage.

This file is responsible for legacy LaTeX-ish formula normalization.

It is not a core capability of the main branch but rather a compatibility layer:

- It corrects common OCR noise.
- It handles legacy formats.
- It provides a more stable input for placeholders/PNG fallbacks.

If a rule only serves legacy data, do not put it in `core/`; put it here.

### `fallback/png_renderer.py`

This file is responsible for converting individual formulas into PNG images.

This functionality is primarily used for:

- Redaction paths
- Fallback paths when certain formulas cannot be rendered directly as text.

It does not represent the main branch.

Currently, the main branch prioritizes text/direct Typst rendering, not converting all formulas into images.

## Dependency Direction

This layer must adhere to the following dependency direction:

- `mode_router -> core`
- `mode_router -> fallback`
- `fallback -> core`
- `core` does not depend on `fallback` in reverse.

In other words:

- `core` should only contain truly fundamental, stable, and main branch components.
- `fallback` can call `core`.
- `core` should not import from `fallback`.

Otherwise, even if the directories are split, the coupling remains.

## What to Expose to the Outside World

External modules should typically only depend on these stable interfaces:

- `render.layout.inline_content.mode_router`
- `render.layout.inline_content.core.markdown`
- `render.layout.inline_content.core.inline_math`
- `render.layout.inline_content.fallback.placeholder_markdown`
- `render.layout.inline_content.fallback.png_renderer`

Do not reference deprecated paths, such as:

- `services.rendering.formula.*` (This path has been removed and should not be used.)
- `services.rendering.layout.inline_content.math_utils`
- `services.rendering.layout.inline_content.normalizer`
- `services.rendering.layout.inline_content.typst_formula_renderer`
- `services.rendering.layout.inline_content.shared.*`
- `services.rendering.layout.inline_content.modes.*`

## Modification Suggestions

If you need to modify this area, follow this order:

1. Is this essential logic for the main branch?
   If yes, prioritize putting it in `core/`.
2. Is this for the placeholder, legacy LaTeX, PNG fallback, or historical compatibility?
   If yes, put it in `fallback/`.
3. Is this for path selection?
   Put it in `mode_router.py`.
4. Is this for testing edge cases?
   Move it to:
   [`devtools/tests/translation/test_formula_math_markers.py`](../../../../../../../../backend/pipeline/devtools/tests/translation/test_formula_math_markers.py)

## The File You Should Read First

If you want to quickly understand this area, read the files in this order:

1. [`mode_router.py`](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/layout/inline_content/mode_router.py)
2. [`core/markdown.py`](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/layout/inline_content/core/markdown.py)
3. [`core/inline_math.py`](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/layout/inline_content/core/inline_math.py)
4. [`fallback/placeholder_markdown.py`](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/layout/inline_content/fallback/placeholder_markdown.py)
5. [`fallback/png_renderer.py`](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/layout/inline_content/fallback/png_renderer.py)
6. Formula Normalization: `backend/math/retainpdf_math/{normalize,render_prep}.py`

## Current Status

The following organization has been completed:

- The `direct_typst` main branch and the placeholder fallback branch are separated.
- Ambiguous boundary directories like `shared/` and `modes/` have been removed.
- Circular imports between `core` and `fallback` have been resolved.

The remaining non-logical issues are:

- There are `.ipynb_checkpoints` files in the directories.
- There are `__pycache__` directories in the directories.

These do not affect the operation but can affect readability. They can be removed directly later.
> English translation of [docs/core/contributing/python-pipeline.md](../../../../../docs/core/contributing/python-pipeline.md). The Chinese original is authoritative.

# Python Pipeline Contribution Guidelines

## Layering Structure

Overall layering:

```text
entrypoints -> runtime/pipeline -> services/* -> foundation
```

Basic rules:

- Raw payloads from the OCR provider must first go through `document_schema` to produce `document.v1`.
- The translation pipeline only consumes `document.v1` and the translation stage specification.
- The rendering pipeline only consumes the source PDF, the translation manifest, the per-page translation payload, and the render stage specification.
- `runtime/pipeline` is only responsible for orchestration and does not absorb the details of providers, LLMs, Typst, or redaction.
- `translation` does not import `render` and does not consume raw JSON from providers.
- `ocr_provider` does not import `translate` or `render`.

More detailed rules can be found in [Python Backend Architecture Boundaries](../python/architecture.md).

## Modification Rules

- New logic should be placed in existing layer directories whenever possible to avoid cross-layer imports.
- The boundaries for translation, rendering, and OCR providers should adhere to the guidelines in `docs/core/python/architecture.md`.
- When adding new rule-based logic, prioritize writing the smallest possible regression tests, especially for formulas, terminology, bounding boxes, and payload transformations.
- Translation consistency, terminology lists, formula protection, and rendering strategies should be communicated as much as possible through stable manifests/specifications, rather than relying on reading internal temporary files across modules.
- Modifications to rendering and PDF processing should clearly state whether they change the output PDF content, size, first-screen preview experience, or copyable text.

## Common Checks

Python translation-related:

```bash
BACKEND_ROOT="$(python3 .github/scripts/resolve_backend_source.py --print-path)"
python3 -m compileall -q "$BACKEND_ROOT/translation/retainpdf_translation" "$BACKEND_ROOT/pipeline/retainpdf_pipeline/translate"
uv run --project "$BACKEND_ROOT" python -m pytest "$BACKEND_ROOT/translation/tests" -q
uv run --project "$BACKEND_ROOT" python -m pytest "$BACKEND_ROOT/pipeline/devtools/tests/translation" -q
python3 "$BACKEND_ROOT/pipeline/devtools/check_pipeline_architecture.py"
```

Python document schema / provider-related:

```bash
BACKEND_ROOT="$(python3 .github/scripts/resolve_backend_source.py --print-path)"
uv run --project "$BACKEND_ROOT" python -m pytest "$BACKEND_ROOT/pipeline/devtools/tests/document_schema" -q
python3 "$BACKEND_ROOT/pipeline/devtools/check_pipeline_architecture.py"
```

Rendering-related:

```bash
BACKEND_ROOT="$(python3 .github/scripts/resolve_backend_source.py --print-path)"
uv run --project "$BACKEND_ROOT" python -m pytest "$BACKEND_ROOT/pipeline/devtools/tests/rendering" -q
python3 "$BACKEND_ROOT/pipeline/devtools/check_pipeline_architecture.py"
```

The location of the backend source code is determined by the package manifest, see [Embedded Backend Package](./backend-package.md) for details.

## PR Description

PRs involving the Python pipeline must include the following information:

- Which part of OCR, translation, or rendering is affected.
- Whether it changes `document.v1`, the translation manifest, the render payload, or stage events.
- Whether it affects the re-rendering of existing jobs, breakpoint recovery, or diagnostics.
- What samples were used for validation, and whether they include formulas, figure captions, footnotes, long paragraphs, or large-page PDF files.
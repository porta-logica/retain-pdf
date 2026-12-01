> English translation of [backend/pipeline/retainpdf_pipeline/render/analysis/route/README.md](../../../../../../../../backend/pipeline/retainpdf_pipeline/render/analysis/route/README.md). The Chinese original is authoritative.

# rendering/analysis/route

## Responsibilities

This module is responsible for the single-page route decision layer. It consumes `RenderPageProfile` and outputs `RenderPageRoute`.

The code executed by the upper layer can only consume the factual fields from either the route or the profile. For example, decisions regarding whether to use `typst_visual`, whether to strip hidden text, or whether to physically delete characters during source cleanup should all be derived from the same page profile. Avoid making localized judgments within the overlay or source cleanup processes by re-scanning `page_has_large_background_image()`.

## External Interfaces

- `builder.py`
- `models.py`

## What Not To Do

- Do not re-scan PDFs.
- Do not perform redaction.
- Do not generate Typst code.
- Do not modify the actual rendering behavior unless the upper layer explicitly integrates with the route.

When adding new route judgments, maintain a one-judgment-per-file structure, for example, `redaction_route.py` and `background_route.py`.
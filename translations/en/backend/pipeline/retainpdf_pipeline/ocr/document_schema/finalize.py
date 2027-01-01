"""The documentation produced by the adapter is aligned with the original text PDF The final few steps，All normalized paths share the same directory（See `finalize_normalized_document`）.

Standalone modules, relying solely on scaling and validation：`normalize_pipeline` Import MinerU The module，MinerU of Python Running straight（`job_flow`）Also, use this step，
Place it `normalize_pipeline` This will involve looping imports. Adjust and fix 2026-10-29 Started `pdf_geometry.py`（Previously, in `ocr_provider/paddle_normalize.py`）.
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from retainpdf_pipeline.ocr.document_schema.validator import build_validation_report
from retainpdf_pipeline.ocr.document_schema.pdf_geometry import (
    rebuild_estimated_text_geometry,
    rescale_document_geometry_to_pdf,
)


def finalize_normalized_document(
    document: dict,
    report: dict,
    source_pdf: Path,
) -> tuple[dict, dict]:
    """The documentation produced by the adapter is aligned with the original text PDF：Reduce PDF Coordinates → No actual block reconstruction row → Re-validate and refresh the report based on the final document.

    Formal normalize worker、Imperative OCR Return the original outputMinerU of Python I only use this one（2026-10-29 Start）。 Previously, there were only
    normalize worker Do：Imperative OCR Submit Paddle The original output places the coordinates in pixels, but also indicates that pt（Validation is performed based on the page's own width and height，Cannot be found）.
    """
    document = rescale_document_geometry_to_pdf(document, source_pdf)
    document = rebuild_estimated_text_geometry(document)
    return document, refresh_report_for_final_document(report, document)


def refresh_report_for_final_document(report: dict, document: dict) -> dict:
    refreshed = dict(report)
    pages = document.get("pages", []) or []
    defaults_report = dict(report.get("defaults") or {})
    defaults_report["pages_seen"] = len(pages)
    defaults_report["blocks_seen"] = sum(
        len(page.get("blocks", []) or []) for page in pages
    )
    refreshed["defaults"] = defaults_report
    validation = build_validation_report(document)
    validation["coordinate_space"] = "pdf_point"
    refreshed["validation"] = validation
    provider_signals = dict(
        (document.get("derived") or {}).get("provider_signals") or {}
    )
    if provider_signals:
        refreshed["provider_signals"] = provider_signals
    formula_numbers = (document.get("derived") or {}).get("formula_numbers")
    if isinstance(formula_numbers, dict):
        refreshed["formula_numbers"] = deepcopy(formula_numbers)
    return refreshed


__all__ = ["finalize_normalized_document", "refresh_report_for_final_document"]

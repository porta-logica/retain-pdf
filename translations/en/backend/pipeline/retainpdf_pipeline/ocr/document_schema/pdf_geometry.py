"""Align the document to the original text PDF Geometric processing，Common terms for all service providers（2026-10-29 From `ocr_provider/paddle_normalize.py` Moving here）.

- `rescale_document_geometry_to_pdf`：Layout based on position，Take the coordinates from each page OCR Scale down the original text to an equivalent size within my own organization PDF The dot；
  Zoomed in，Contains replacement characters `�` The blocks, using the original text PDF Text layer recovery（`pdf_text_recovery.py`，PR #157）；The equations between lines that haven't been numbered yet need to be found from the text layer
  （`formula_numbers.py`，2026-11-26），Capture screenshots of pages from scanned documents using CPU Small model number recognition（`formula_number_ocr.py`，2026-11-26），
  If you recognize a number that's missing a digit, use the preceding and following numbers to complete it（`formula_numbers.repair_formula_number_separators`）.
- `rebuild_estimated_text_geometry`：There is no actual text block（Paddle,content_list_v2、Generic Command Format）Estimate travel distance and tighten block edges based on text and block dimensions；
  There are `bbox_precision = provider_layout` Real-world blocks（MinerU）Preserve as is. Determine based on whether there are actual rows in the data，Don't judge based on the service provider's name.
  Previously named `post_rescale_rebuild_paddle_text_geometry`，That name is `paddle_normalize.py` I'll keep it.

Relying solely on documentation models and estimating travel time（`estimated_lines.py`），Do not import any adapter code or code that calls services from third-party vendors（Architecture review, focused on the key elements）.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable

from retainpdf_pipeline.ocr.document_schema.estimated_lines import build_lines as build_estimated_lines
from retainpdf_pipeline.ocr.document_schema.estimated_lines import (
    tighten_text_bbox as tighten_estimated_text_bbox,
)
from retainpdf_pipeline.ocr.document_schema.formula_number_ocr import attach_formula_numbers_from_page_images
from retainpdf_pipeline.ocr.document_schema.formula_numbers import attach_formula_numbers_from_pdf_text
from retainpdf_pipeline.ocr.document_schema.formula_numbers import repair_formula_number_separators
from retainpdf_pipeline.ocr.document_schema.pdf_text_recovery import recover_corrupted_pdf_text
from retainpdf_pipeline.ocr.document_schema.provider_adapters.common.normalize import (
    inherit_missing_segment_bboxes,
)
from retainpdf_pipeline.ocr.document_schema.toc import build_toc_entries
from retainpdf_pipeline.ocr.document_schema.symbol_pages import split_symbol_blocks_with_text_layer
from retainpdf_pipeline.ocr.document_schema.toc_pages import split_toc_blocks_with_text_layer

BuildLinesFn = Callable[..., list]
TightenBBoxFn = Callable[..., list[float]]


def rescale_document_geometry_to_pdf(document: dict, source_pdf_path: Path) -> dict:
    import fitz

    pdf = fitz.open(source_pdf_path)
    try:
        pages = document.get("pages", []) or []
        # OCR The 第 n Page, click on position to corresponding original text n Page（I chose the "Pages" task，The original text has been truncated to the selected page）.OCR When the number of pages is different from the original text，
        # Previously, any extra pages would remain in their original coordinates, and we would continue to move downwards；Now, directly report the error. It's shorter than the original（For example, the blank page at the end was not included）Zoom in/out as normal，Make a note of it.
        if len(pages) > len(pdf):
            raise RuntimeError(
                f"OCR returned {len(pages)} pages but the source PDF has {len(pdf)}: "
                "pages cannot be matched to the PDF"
            )
        if len(pages) < len(pdf):
            document.setdefault("derived", {})["page_count_mismatch"] = {
                "ocr_pages": len(pages),
                "pdf_pages": len(pdf),
            }
            print(
                f"normalize: OCR returned {len(pages)} pages for a {len(pdf)}-page source PDF; "
                "matching pages by position",
                flush=True,
            )
        for page_index, page in enumerate(pages):
            pdf_page = pdf[page_index]
            pdf_w = float(pdf_page.rect.width)
            pdf_h = float(pdf_page.rect.height)
            raw_w = float(page.get("width", 0) or 0)
            raw_h = float(page.get("height", 0) or 0)
            if raw_w <= 0 or raw_h <= 0:
                # Without the original page dimensions, it's impossible to scale it：The page throws an error directly（Previously, I changed it to PDF Dimensions, keep the blocks in their original coordinates）；An empty page is irrelevant.
                if page.get("blocks"):
                    raise RuntimeError(
                        f"OCR page {page_index + 1} has no usable size ({raw_w} x {raw_h}) "
                        "but has blocks: its coordinates cannot be scaled to the PDF"
                    )
                page["width"] = pdf_w
                page["height"] = pdf_h
                page["unit"] = "pt"
                continue
            scale_x = pdf_w / raw_w
            scale_y = pdf_h / raw_h
            page["width"] = pdf_w
            page["height"] = pdf_h
            page["unit"] = "pt"
            for block in page.get("blocks", []) or []:
                block["bbox"] = scale_bbox(block.get("bbox", []), scale_x, scale_y)
                geometry = block.get("geometry") or {}
                if geometry:
                    geometry["bbox"] = scale_bbox(geometry.get("bbox", []), scale_x, scale_y)
                for line in block.get("lines", []) or []:
                    line["bbox"] = scale_bbox(line.get("bbox", []), scale_x, scale_y)
                    for span in line.get("spans", []) or []:
                        span["bbox"] = scale_bbox(span.get("bbox", []), scale_x, scale_y)
                for segment in block.get("segments", []) or []:
                    if isinstance(segment, dict):
                        segment["bbox"] = scale_bbox(segment.get("bbox", []), scale_x, scale_y)
            document.setdefault("derived", {})["coordinate_space"] = "pdf_point"
        recover_corrupted_pdf_text(document, pdf)
        # There are no yet-numbered line-by-line formulas：When the text is layered, look for the formula on the same line or around it `(1)`,`(2.19)` Such a number（The scanned document does not have a text layer，Don't do）
        attach_formula_numbers_from_pdf_text(document, pdf)
        # The characters are not appearing on the page（Scanned copy）：Screenshot of the same formula row，Use CPU The little one on top OCR Model identification number（Not installed rapidocr Skip to，Reasons recorded in the statistics）
        attach_formula_numbers_from_page_images(document, pdf)
        # The license plate number, without the chapter code, is missing the dot after the chapter code（`(57)`,`(5 20)`）：The numbering must be continuous from front to back to complete it `(5.7)`，Remove the parts that cannot be recognized by the screenshot
        repair_formula_number_separators(document)
        # Table of Contents：When there are text layers, break them down into smaller chunks（Re-draw chapter numbers and headings, along with page numbers, in their original positions，The header should remain on the original image）；The same as before, read the entire item
        split_count = split_toc_blocks_with_text_layer(document, pdf)
        if split_count:
            document.setdefault("derived", {})["toc_blocks_split"] = split_count
        # Symbol Table（Nomenclature / Notation / Abbreviations）：When there are text layers, break them down into individual, self-contained blocks，Original replacement instructions, symbols, and units to remain in the original diagram
        # （2026-11-29 User-defined，symbol_pages.py）；Unfamiliar, the same piece all the way through
        symbol_count = split_symbol_blocks_with_text_layer(document, pdf)
        if symbol_count:
            document.setdefault("derived", {})["symbol_entries_split"] = symbol_count
    finally:
        pdf.close()
    return document


def scale_bbox(value: list[float], scale_x: float, scale_y: float) -> list[float]:
    if not isinstance(value, list) or len(value) != 4:
        return value
    # Outward rounding (floor min corner, ceil max corner) preserves nesting:
    # if inner ⊆ outer pre-scale, the scaled boxes keep that relation, so
    # rescaling can never introduce a containment violation by itself.
    return [
        math.floor(float(value[0]) * scale_x * 1000) / 1000,
        math.floor(float(value[1]) * scale_y * 1000) / 1000,
        math.ceil(float(value[2]) * scale_x * 1000) / 1000,
        math.ceil(float(value[3]) * scale_y * 1000) / 1000,
    ]


def rebuild_estimated_text_geometry(
    document: dict,
    *,
    build_lines: BuildLinesFn = build_estimated_lines,
    tighten_text_bbox: TightenBBoxFn = tighten_estimated_text_bbox,
) -> dict:
    for page in document.get("pages", []) or []:
        for block in page.get("blocks", []) or []:
            block_type = str(block.get("type", "") or "")
            sub_type = str(block.get("sub_type", "") or "")
            text = str(block.get("text", "") or "")
            raw_label = str((block.get("source") or {}).get("raw_type", "") or "")
            original_bbox = list(block.get("bbox", []) or [])
            # Provider layout geometry is more precise than our text-height
            # heuristic.  A second post-scale tightening pass must not move the
            # canonical block edge across an already matched formula segment.
            has_provider_segment_bbox = any(
                isinstance(segment, dict)
                and str(segment.get("bbox_precision", "") or "") == "provider_layout"
                for segment in block.get("segments", []) or []
            )
            # The service provider provided a real bank account number（MinerU of middle.json Each row has a box）：Both the rows and columns are aligned with it as a reference，Don't estimate based on text height.
            # This step was previously performed for all service providers，Take MinerU The original "行换" has been replaced with a line count-based calculation（The in-line formula markers have also been lost）.
            has_provider_lines = any(
                isinstance(line, dict)
                and str(line.get("bbox_precision", "") or "") == "provider_layout"
                for line in block.get("lines", []) or []
            )
            tightened_bbox = (
                original_bbox
                if has_provider_segment_bbox or has_provider_lines
                else tighten_text_bbox(
                    bbox=original_bbox,
                    text=text,
                    block_type=block_type,
                    sub_type=sub_type,
                )
            )
            if tightened_bbox != original_bbox:
                block["bbox"] = tightened_bbox
                geometry = block.get("geometry") or {}
                if geometry:
                    geometry["bbox"] = list(tightened_bbox)
                metadata = block.get("metadata") or {}
                metadata["provider_bbox_tightened"] = True
                metadata["provider_bbox_original"] = original_bbox
                block["metadata"] = metadata
            if has_provider_lines:
                rebuilt_lines = [line for line in block.get("lines", []) or [] if isinstance(line, dict)]
            else:
                rebuilt_lines = build_lines(
                    bbox=block.get("bbox", []),
                    segments=block.get("segments", []) or [],
                    text=text,
                    raw_label=raw_label,
                    block_type=block_type,
                    sub_type=sub_type,
                )
            if rebuilt_lines and not has_provider_lines:
                inherit_missing_segment_bboxes(
                    bbox=block.get("bbox", []),
                    segments=block.get("segments", []) or [],
                    lines=rebuilt_lines,
                )
                block["lines"] = rebuilt_lines
            if rebuilt_lines:
                content = block.get("content") or {}
                if str(block.get("structure_role", "") or "").strip().lower() == "table_of_contents":
                    line_texts = content.get("line_texts") or []
                    if isinstance(line_texts, list):
                        toc_entries = build_toc_entries(
                            lines=rebuilt_lines,
                            line_texts=[str(line) for line in line_texts],
                        )
                        if toc_entries:
                            content["toc_entries"] = toc_entries
                            content["text_flow"] = "preserve_lines"
                            block["content"] = content
    return document


__all__ = [
    "rebuild_estimated_text_geometry",
    "rescale_document_geometry_to_pdf",
    "scale_bbox",
]

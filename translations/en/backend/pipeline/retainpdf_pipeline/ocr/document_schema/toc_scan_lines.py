"""Table of contents for the scanned document：Detect text lines in the image，When analyzing the context of a specific fragment（2026-11-29 User-defined "yolo "Select and apply the model, then iterate through it."）.

No text layer, or the text layer is invisible（Scanned documents on OCR Layer）Table of Contents，The position of the text layer is unreliable, and the text on the image cannot be erased. Here, the directory area is rendered as an image，
Use rapidocr The text detection identifies each row's bounding box（Use the same engine as the document scanning formula number，``formula_number_ocr.load_default_engine``）；
First, use the words inside the box OCR Words within the box，Not used anymore rapidocr Agree. The input box is one circle larger than the text，Return PDF When the four corners are enclosed within the frame ``INSET_RATIO``.
Font size, baseline according to（Seize the sides）The detection box is too large，Use the same font size as the text layer：With textual elements 6 Page content（16ddda,3bfb0b,d4f8c4,80c3ad,14e352,
d41f5f，514 Row）Compared to the previous one，Text layer, font size / Median of the height of the detection boxes 0.79（Each book 0.73–0.86），The baseline goes up from the bottom of the box 0.26 The height of the box（2026-11-29，
R3 Find the product of the frame after subtracting the side 0.75 Estimate，The font size is about 30% smaller）.

Not installed rapidocr（``retainpdf-pipeline[scan-ocr]``）、If the model doesn't match or rendering fails, how to reset and the reasons，Skip to next page，As before.
"""
from __future__ import annotations

from typing import Callable

from retainpdf_pipeline.ocr.document_schema.formula_number_ocr import EngineUnavailable
from retainpdf_pipeline.ocr.document_schema.formula_number_ocr import load_default_engine

# Rendering：The image width is approximately this many pixels（Just like with the formula number step）
TARGET_PAGE_WIDTH_PX = 2000
INSET_RATIO = 0.15
SIZE_PER_BOX_HEIGHT = 0.79
BASELINE_UP_PER_BOX_HEIGHT = 0.26
MIN_TEXT_SCORE = 0.5
RECOGNIZE_PAD_PX = 4

ScanLines = Callable[..., tuple[list[dict], str]]


def _render(pdf_page):
    import fitz
    from PIL import Image

    zoom = TARGET_PAGE_WIDTH_PX / max(float(pdf_page.rect.width), 1.0)
    pixmap = pdf_page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csGRAY, alpha=False)
    return Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples), zoom


def _layer_text(pdf_page, box: list[float]) -> str:
    """OCR The words contained within this box（Calculate based on the center of each character）."""
    x0, y0, x1, y1 = box
    found = []
    for block in pdf_page.get_text("rawdict").get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                for char in span.get("chars", []):
                    cx0, cy0, cx1, cy1 = char["bbox"]
                    cx, cy = (cx0 + cx1) / 2, (cy0 + cy1) / 2
                    if x0 <= cx <= x1 and y0 <= cy <= y1:
                        found.append((cy0, cx0, char.get("c", "")))
    found.sort(key=lambda item: (round(item[0]), item[1]))
    return " ".join("".join(c for _y, _x, c in found).split())


def scan_line_detector(engine=None) -> ScanLines:
    """``detect(pdf_page, region) -> (Row, Reasons)``：Okay ``{bbox, text, text_source}``（PDF The dot），There is no reason given as to why.
    ``engine`` Test injection（``detect(image, region_px)``,``recognize(image, region_px)``，Regarding the interface at the corresponding step in the formula）."""

    def detect(pdf_page, region: list[float]) -> tuple[list[dict], str]:
        try:
            ocr = engine if engine is not None else load_default_engine()
        except EngineUnavailable as error:
            return [], error.reason
        try:
            image, zoom = _render(pdf_page)
        except Exception as error:  # noqa: BLE001 - Not installed Pillow such as
            return [], f"render_failed: {type(error).__name__}"
        x0, y0, x1, y1 = (float(value) for value in region)
        region_px = (max(0.0, x0 * zoom), max(0.0, y0 * zoom), min(float(image.width), x1 * zoom), min(float(image.height), y1 * zoom))
        boxes = [box for box in ocr.detect(image, region_px) if box[2] > box[0] and box[3] > box[1]]
        lines = []
        for box in sorted(boxes, key=lambda item: ((item[1] + item[3]) / 2, item[0])):
            inset = (box[3] - box[1]) * INSET_RATIO
            bbox = [round((box[0] + inset) / zoom, 2), round((box[1] + inset) / zoom, 2),
                    round((box[2] - inset) / zoom, 2), round((box[3] - inset) / zoom, 2)]
            text, source = _layer_text(pdf_page, bbox), "ocr_layer"
            if not text:
                padded = (max(0.0, box[0] - RECOGNIZE_PAD_PX), max(0.0, box[1] - RECOGNIZE_PAD_PX),
                          min(float(image.width), box[2] + RECOGNIZE_PAD_PX), min(float(image.height), box[3] + RECOGNIZE_PAD_PX))
                text, score = ocr.recognize(image, padded)
                text, source = " ".join(str(text or "").split()), "rapidocr"
                if score < MIN_TEXT_SCORE:
                    text = ""
            if text:
                height = (box[3] - box[1]) / zoom
                lines.append({"bbox": bbox, "text": text, "text_source": source,
                              "size": round(height * SIZE_PER_BOX_HEIGHT, 2),
                              "baseline": round(box[3] / zoom - height * BASELINE_UP_PER_BOX_HEIGHT, 2)})
        return lines, "" if lines else "no_lines"

    return detect


__all__ = ["scan_line_detector"]

"""Formula number in the scanned document, line by line：Screenshot usage CPU The little one on top OCR Model recognition（Source `ocr_crop`，2026-11-26，The plan is as follows:
`docs/ops/planning/ocr-normalization/20261126-Formula number for scanned document (small model).md`）.

The scanned document does not have a text layer，`pdf_text_layer` I couldn't reach that character；GLM-OCR Also, they often don't provide a number for it. This step follows directly after the text layer's bottom-up process（`pdf_geometry` Inside，
The coordinates are already PDF The dot），Only create pages where "you can't extract even one word from the page, and there are also things on the page."，Only the first three steps are missing the corresponding numbered formulas：

1. Render only once per page：Based on page width of approximately 2000 Pixels, grayscale（Not fixed dpi：Small books, in terms of page count 110 dpi Rendering，The font is too small, and it's not detected）.
2. On the right side of the formula box, draw a narrow chart for the range in the same row（Loosen the formula height on both the top and bottom 15%、At least 4 Pixel；Horizontally, from the right edge of the formula +4 Pixel to page width 97%），
   Only perform text detection，Select the text box that is closest to the current cursor position（The leftmost）.
3. This text box has been expanded on all four sides 6 Pixel，Cut out from the entire page image，Only perform text recognition；The entire text should be numbered（`(1.2)`,`(1.3a)`,`(A.1)`,`(5-37)`，
   Also recognizes full-width parentheses）Just received.
4. There is no word box on the right side，Use the same method to examine the formula on the left（The one closest to the formula is the one on the far right）.

It's better to err on the side of caution than to make a mistake：The word box that is closest to the formula, and other words that are adjacent to it（After the number, there is text, which is a paragraph）Not accepting；There are other blocks separating it from the other block and the formula
No running in hurdles（Use the same rules for both the text layer and the underlying layer，`formula_numbers.number_position_blocked`）；Both formulas reject the same word box.
Lost and forgotten（`(57)`,`(5 20)`）Hand over `formula_numbers.repair_formula_number_separators` Use the preceding and following numbers to fill in the blanks，Remove the ones that cannot be repaired.

Model：rapidocr（Apache-2.0）The bag comes with its own [item] PP-OCRv6 small Detection and recognition models（ONNX，onnxruntime In CPU Starting run）。The path directly points to the package
Documents, first verify sha256，Don't rapidocr Go modelscope Download.rapidocr,onnxruntime Yes `retainpdf-pipeline[scan-ocr]` This extra：
If the model is not installed, the model is not aligned, or the loading fails, skip this step，`derived.formula_numbers.ocr_crop.skipped` Note the reason，Normalization and translation will proceed as usual.
Set the environment variable `RETAINPDF_FORMULA_NUMBER_OCR=0` Also, skip（`disabled`）.
"""

from __future__ import annotations

import hashlib
import os
import re
import time
from pathlib import Path
from typing import Callable, Protocol

from retainpdf_pipeline.ocr.document_schema.formula_numbers import SOURCE_OCR_CROP
from retainpdf_pipeline.ocr.document_schema.formula_numbers import attach_found_number
from retainpdf_pipeline.ocr.document_schema.formula_numbers import block_bbox
from retainpdf_pipeline.ocr.document_schema.formula_numbers import count_numbered
from retainpdf_pipeline.ocr.document_schema.formula_numbers import number_position_blocked
from retainpdf_pipeline.ocr.document_schema.formula_numbers import page_size
from retainpdf_pipeline.ocr.document_schema.formula_numbers import pending_formulas

# Rendering：The page width is approximately this many pixels.
TARGET_PAGE_WIDTH_PX = 2000
# Narrow strip：The ratio of increasing the height of the formula on both the top and bottom（At least STRIP_MIN_PAD_PX），Away from the edge of the formula STRIP_GAP_PX Start，To the page width of STRIP_EDGE_RATIO As of now.
STRIP_PAD_RATIO = 0.15
STRIP_MIN_PAD_PX = 4
STRIP_GAP_PX = 4
STRIP_EDGE_RATIO = 0.97
# The narrow strip is too narrow（The formula is placed along the page margin）I won't screenshot it.
STRIP_MIN_WIDTH_PX = 16
# The character box's sides are expanded by so many pixels during recognition.
CROP_PAD_PX = 6
# The text box closest to the formula，Compared to other text boxes（Stacked vertically）The horizontal spacing should be less than the "character box height." × "This ratio"：Adjacent to other characters，Decline.
CROWDED_GAP_RATIO = 1.5
# The confidence level for the identified object is below the threshold.
MIN_TEXT_SCORE = 0.5
# The detected text box is one circle larger than the actual text（DB Testing method unclip_ratio Expand outwards）：Compare its position to other blocks，Each side includes "frame height" × "This ratio."
# I won't accept it，The numbering box will overlap with the bottom edge of the preceding paragraph block（In real-world data, one 1 If the points overlap, then (5.8) Considered as being located within a paragraph）.
GLYPH_INSET_RATIO = 0.2

ENV_SWITCH = "RETAINPDF_FORMULA_NUMBER_OCR"

# rapidocr 3.10.0 The model is included in the package（wheel of RECORD Inside），Fasten sha256：If you've updated the version or the files are incorrect, then don't use it，Do not download.
RAPIDOCR_MODELS = {
    "det": ("PP-OCRv6_det_small.onnx", "090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f"),
    "rec": ("PP-OCRv6_rec_small.onnx", "6f327246b50388f3c176ae304bd95767ea6dc0c9ae92153ef8cbe210b3c14884"),
}

Box = tuple[float, float, float, float]

_OPEN = "(（"
_CLOSE = ")）"
_CERTAIN_LABEL_RE = re.compile(r"^(?:[A-Z]{1,3}[.\-]?)?\d{1,4}(?:[.\-]\d{1,4}){0,3}[a-z]?$")
# There should be a space or comma between the two numbers：Most likely, I didn't recognize it，Only include chapters that have corresponding chapters before and after, completing the "chapter" sequence."Only accept payment upon delivery."
_UNCERTAIN_LABEL_RE = re.compile(r"^(\d{1,3})(?:\s*,\s*|\s+)(\d{1,4})([a-z]?)$")


class EngineUnavailable(RuntimeError):
    """OCR The engine is not working；`reason` Record progress."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason


class FormulaNumberOcrEngine(Protocol):
    """Screenshot recognition engine.`page_image` It is a grayscale image spanning an entire page（PIL），`region` It was one of them（Pixel，x0, y0, x1, y1）."""

    def detect(self, page_image, region: Box) -> list[Box]:
        """`region` Text box within（Pixel coordinates for the entire page）."""

    def recognize(self, page_image, region: Box) -> tuple[str, float]:
        """`region` The row of text and the confidence level."""


class RapidOcrEngine:
    """rapidocr The bag comes with its own [item] PP-OCRv6 small Detection, Identification（onnxruntime，CPU）.

    rapidocr of `use_det`,`use_rec`,`use_cls` The value passed in the previous call will be used in the next call，Therefore, whenever you call three, make sure to write them all out completely.
    """

    def __init__(self) -> None:
        try:
            import rapidocr
            from rapidocr import RapidOCR
        except Exception as exc:  # noqa: BLE001 —— Not installed, or installed but import Failure（Missing system library）None of them are usable
            raise EngineUnavailable("ocr_engine_unavailable", f"{type(exc).__name__}: {exc}") from exc
        model_dir = Path(rapidocr.__file__).resolve().parent / "models"
        paths = {}
        for task, (name, sha256) in RAPIDOCR_MODELS.items():
            path = model_dir / name
            if not path.is_file() or _sha256(path) != sha256:
                raise EngineUnavailable("ocr_model_unavailable", f"{name} missing or sha256 mismatch")
            paths[task] = str(path)
        try:
            self._ocr = RapidOCR(
                params={
                    "Global.log_level": "error",
                    "Global.use_cls": False,
                    "Det.model_path": paths["det"],
                    "Rec.model_path": paths["rec"],
                    # Without any restrictions，The inspection process will enlarge the narrow strip to its shortest side 736 Pixel，A formula should 2 Seconds.
                    "Det.limit_type": "max",
                    "Det.limit_side_len": 960,
                }
            )
            # Let's each run once first：The model is only loaded during the first call，You'll know if the loading fails here.
            from PIL import Image

            blank = Image.new("L", (64, 32), 255)
            self._ocr(blank, use_det=True, use_cls=False, use_rec=False)
            self._ocr(blank, use_det=False, use_cls=False, use_rec=True)
        except Exception as exc:  # noqa: BLE001
            raise EngineUnavailable("ocr_engine_failed", f"{type(exc).__name__}: {exc}") from exc

    def detect(self, page_image, region: Box) -> list[Box]:
        x0, y0 = int(region[0]), int(region[1])
        result = self._ocr(
            page_image.crop(tuple(int(value) for value in region)), use_det=True, use_cls=False, use_rec=False
        )
        boxes = getattr(result, "boxes", None)
        if boxes is None:
            return []
        found = []
        for polygon in boxes:
            xs = [float(point[0]) for point in polygon]
            ys = [float(point[1]) for point in polygon]
            found.append((x0 + min(xs), y0 + min(ys), x0 + max(xs), y0 + max(ys)))
        return found

    def recognize(self, page_image, region: Box) -> tuple[str, float]:
        result = self._ocr(
            page_image.crop(tuple(int(value) for value in region)), use_det=False, use_cls=False, use_rec=True
        )
        texts = list(getattr(result, "txts", None) or [])
        scores = [float(score) for score in (getattr(result, "scores", None) or [])]
        return "".join(str(text) for text in texts), (min(scores) if scores else 0.0)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


_ENGINE_CACHE: dict[str, object] = {}


def load_default_engine() -> FormulaNumberOcrEngine:
    """Load only once within the process（Failure is just one attempt）. Cannot be thrown `EngineUnavailable`。"""
    if "engine" not in _ENGINE_CACHE:
        try:
            _ENGINE_CACHE["engine"] = RapidOcrEngine()
        except EngineUnavailable as exc:
            _ENGINE_CACHE["engine"] = exc
    engine = _ENGINE_CACHE["engine"]
    if isinstance(engine, EngineUnavailable):
        raise engine
    return engine  # type: ignore[return-value]


def parse_ocr_number(text: str) -> tuple[str, str] | None:
    """The identified text segment → (Original number, Label)；Unlike the numbered return None.

    Need to use parentheses（Recognize both full-width and half-width characters）.`·`,`．` Treat as a dot，`–`,`—` As a hyphen，Remove the spaces on either side of the separator. The only allowed characters between two numbers are spaces or commas
    （`(5 20)`,`(5,20)`），Recorded `(5 20)` / Label `5 20`：I couldn't identify most of them，For the final step, the delimiter，If it can't be filled in, then remove it.
    """
    raw = str(text or "").strip()
    if len(raw) < 3 or len(raw) > 24 or raw[0] not in _OPEN or raw[-1] not in _CLOSE:
        return None
    inner = raw[1:-1].strip()
    inner = inner.replace("·", ".").replace("．", ".").replace("–", "-").replace("—", "-").replace("－", "-")
    certain = re.sub(r"\s*([.\-])\s*", r"\1", inner)
    if _CERTAIN_LABEL_RE.match(certain):
        return f"{raw[0]}{certain}{raw[-1]}", certain
    uncertain = _UNCERTAIN_LABEL_RE.match(inner)
    if uncertain:
        label = f"{uncertain.group(1)} {uncertain.group(2)}{uncertain.group(3)}"
        return f"{raw[0]}{label}{raw[-1]}", label
    return None


def _render_page(pdf_page):
    import fitz
    from PIL import Image

    zoom = TARGET_PAGE_WIDTH_PX / max(float(pdf_page.rect.width), 1.0)
    pixmap = pdf_page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csGRAY, alpha=False)
    return Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples)


def _blank(image) -> bool:
    """The entire page is completely blank（Blank page）：Nothing to identify."""
    from PIL import ImageOps

    return ImageOps.invert(image).getbbox() is None


def _crowded(nearest: Box, boxes: list[Box]) -> bool:
    height = nearest[3] - nearest[1]
    for other in boxes:
        if other is nearest:
            continue
        vertical = min(other[3], nearest[3]) - max(other[1], nearest[1])
        if vertical <= 0.5 * min(height, other[3] - other[1]):
            continue
        gap = max(other[0] - nearest[2], nearest[0] - other[2], 0.0)
        if gap < CROWDED_GAP_RATIO * height:
            return True
    return False


def _strip(side: str, formula_px: Box, image_size: tuple[int, int]) -> Box | None:
    width, height = image_size
    fx0, fy0, fx1, fy1 = formula_px
    pad = max(STRIP_MIN_PAD_PX, STRIP_PAD_RATIO * (fy1 - fy0))
    top, bottom = max(0.0, fy0 - pad), min(float(height), fy1 + pad)
    if side == "right":
        left, right = fx1 + STRIP_GAP_PX, STRIP_EDGE_RATIO * width
    else:
        left, right = (1 - STRIP_EDGE_RATIO) * width, fx0 - STRIP_GAP_PX
    if right - left < STRIP_MIN_WIDTH_PX or bottom - top < 1:
        return None
    return (left, top, right, bottom)


def _read_side(engine, image, side: str, formula_px: Box) -> tuple[str, Box | None, tuple[str, str] | None]:
    """On one side：(Results, Text box, Number). The result is `found` / `no_text` / `crowded` / `not_a_number`."""
    region = _strip(side, formula_px, image.size)
    if region is None:
        return "no_text", None, None
    boxes = [box for box in engine.detect(image, region) if box[2] > box[0] and box[3] > box[1]]
    if not boxes:
        return "no_text", None, None
    nearest = min(boxes, key=lambda box: box[0]) if side == "right" else max(boxes, key=lambda box: box[2])
    if _crowded(nearest, boxes):
        return "crowded", nearest, None
    crop = (
        max(0.0, nearest[0] - CROP_PAD_PX),
        max(0.0, nearest[1] - CROP_PAD_PX),
        min(float(image.size[0]), nearest[2] + CROP_PAD_PX),
        min(float(image.size[1]), nearest[3] + CROP_PAD_PX),
    )
    text, score = engine.recognize(image, crop)
    parsed = parse_ocr_number(text) if score >= MIN_TEXT_SCORE else None
    if parsed is None:
        return "not_a_number", nearest, None
    return "found", nearest, parsed


def _glyph_box(box: list[float]) -> list[float]:
    inset = GLYPH_INSET_RATIO * (box[3] - box[1])
    inset_x = min(inset, 0.25 * (box[2] - box[0]))
    return [box[0] + inset_x, box[1] + inset, box[2] - inset_x, box[3] - inset]


def _overlaps(a: list[float], b: list[float]) -> bool:
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def attach_formula_numbers_from_page_images(
    document: dict,
    pdf,
    *,
    engine_loader: Callable[[], FormulaNumberOcrEngine] | None = None,
) -> int:
    """The text cannot be extracted from the page（Scanned copy）of the page，Please identify the formula screenshot without a number first. Then, return to fill in the missing numbers（Add the delimiter, and remove any that cannot be completed in the next step）.

    The coordinates must already be PDF The dot（`rescale_document_geometry_to_pdf` Then, after adjusting the text layer, proceed to the next step）. When doing it（There are pages like this, with ink on them
    Are there any formulas that should be included?）Engine is loading...；Document `derived.formula_numbers.ocr_crop` Record `pages`,`formulas`,`rejected`（Reasons for confiscation），
    The engine is not working `skipped`.
    """
    summary = (document.get("derived") or {}).get("formula_numbers")
    stats: dict = {"pages": 0, "formulas": 0, "rejected": {}}
    engine = None
    attached = 0
    started = time.perf_counter()
    for page_index, page in enumerate(document.get("pages", []) or []):
        if page_index >= len(pdf):
            break
        blocks = [block for block in page.get("blocks", []) or [] if isinstance(block, dict)]
        pending = [formula for formula in pending_formulas(blocks) if block_bbox(formula)]
        if not pending:
            continue
        pdf_page = pdf[page_index]
        # Align with the same level of detail as the text layer：Having text on a page means there is a text layer，That's the way to do it.
        if pdf_page.get_text("words"):
            continue
        if "skipped" in stats:
            # I already know that I can't do it：Count only，No longer render.
            stats["pages"] += 1
            stats["formulas"] += len(pending)
            continue
        image = _render_page(pdf_page)
        if _blank(image):
            continue
        stats["pages"] += 1
        stats["formulas"] += len(pending)
        if engine is None:
            if os.environ.get(ENV_SWITCH, "").strip().lower() in {"0", "off", "false", "no"}:
                stats["skipped"] = "disabled"
                continue
            try:
                engine = (engine_loader or load_default_engine)()
            except EngineUnavailable as exc:
                stats["skipped"] = exc.reason
                print(f"normalize: formula number OCR skipped ({exc})", flush=True)
                continue
        attached += _attach_on_page(engine, image, page, blocks, pending, stats["rejected"])
    if stats["pages"] and isinstance(summary, dict):
        if "skipped" not in stats:
            print(
                f"normalize: formula number OCR read {attached} of {stats['formulas']} formulas "
                f"on {stats['pages']} scanned pages in {time.perf_counter() - started:.1f}s",
                flush=True,
            )
        summary[SOURCE_OCR_CROP] = stats
    count_numbered(document, SOURCE_OCR_CROP, attached)
    return attached


def _reject(rejected: dict, reason: str) -> None:
    rejected[reason] = int(rejected.get(reason, 0)) + 1


def _attach_on_page(engine, image, page: dict, blocks: list[dict], pending: list[dict], rejected: dict) -> int:
    page_width, page_height = page_size(page)
    scale = image.size[0] / max(page_width, 1e-6)
    found: list[tuple[dict, list[float], tuple[str, str]]] = []
    for formula in pending:
        formula_px = tuple(value * scale for value in block_bbox(formula))
        try:
            result, box_px, parsed = _read_side(engine, image, "right", formula_px)
            side = "right"
            if result == "no_text":
                # Only read the words on the left if there are no words on the right（The left-hand side numbering requires that the formula on the right-hand side of the same row has no characters，Just like the bottom layer of text）.
                result, box_px, parsed = _read_side(engine, image, "left", formula_px)
                side = "left"
        except Exception:  # noqa: BLE001 —— Not recognizing a formula doesn't affect the rest
            _reject(rejected, "ocr_error")
            continue
        if result != "found":
            _reject(rejected, result)
            continue
        box = _glyph_box([value / scale for value in box_px])
        if number_position_blocked(box=box, side=side, formula=formula, blocks=blocks, page_height=page_height):
            _reject(rejected, "other_block")
            continue
        found.append((formula, box, parsed))
    attached = 0
    for index, (formula, box, (text, label)) in enumerate(found):
        if any(_overlaps(box, other) for other_index, (_f, other, _p) in enumerate(found) if other_index != index):
            # Two formulas recognize the same string of characters（The number is located between the two formulas）：None accepted.
            _reject(rejected, "contested")
            continue
        attach_found_number(formula, text=text, label=label, source=SOURCE_OCR_CROP)
        attached += 1
    return attached


__all__ = [
    "ENV_SWITCH",
    "EngineUnavailable",
    "FormulaNumberOcrEngine",
    "RAPIDOCR_MODELS",
    "RapidOcrEngine",
    "attach_formula_numbers_from_page_images",
    "load_default_engine",
    "parse_ocr_number",
]

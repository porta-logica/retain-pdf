"""GLM-OCR When merging two columns into one，Use the original text PDF Split the text into two parts, left and right.

2026-11-01 User report：GEDIIS That article（JCTC，Two columns）No. 1 1 Page，GLM I merged the first paragraph from the left column with the box at the top of the right column（Span across two columns），
The translation should be arranged as a large block spanning two columns, holding down the right-hand column，The main text on the right side has been pushed to the footer；The text on this piece is still"I. Introduction"Introduction，And repeated from the individual title blocks.
Checked all items in my possession GLM Results（Appointment 170 Two-column page）Only here——GLM The grading categories are clearly defined，Therefore, here, we only focus on evidence that is conclusive：

1. Both the left and right columns on this page contain normal-width text blocks，Meanwhile, this section consists of the main content, which is wider than the page width 70%；
2. The following section contains textual content，And in the middle（Wide block 30%–70%）There is a vertical gap with no words crossing it，Each side has a sufficient number of words——
   A truly full-width line of text（For example, the comment at the top of the index page）There are no seams in the middle，Won't be dismantled；The scanned document does not have a text layer，Also, do not disassemble；
3. The first few words on the right-hand side can be used to GLM I found the text within（Just compare the letters）. If you can't find it, don't disassemble it，It's better to leave it as is than to cut it haphazardly.

After opening, the left piece is narrowed on the left side, and the right piece is placed in the right column according to the reading order（Place the existing block in the right column, in front of the first block below it）.
Original slice（`glm_ocr_raw/`）Unmoved，The removed pieces are noted in the result `_meta.cross_column_splits` Inside.
"""

from __future__ import annotations

import re
from pathlib import Path

import fitz

BODY_LABELS = frozenset({"text", "abstract"})
NARROW_FRACTION = 0.55
SPANNING_FRACTION = 0.7
MIN_GUTTER_PT = 8.0
MIN_WORDS_PER_SIDE = 10
KEY_WORDS = 5

_LETTERS = re.compile(r"[^a-z]")


def _label(block: dict) -> str:
    return str(block.get("native_label") or block.get("label") or "")


def _bbox(block: dict) -> list[float]:
    bbox = block.get("bbox_2d")
    return [float(v) for v in bbox] if isinstance(bbox, list) and len(bbox) == 4 else [0.0, 0.0, 0.0, 0.0]


def _center_x(bbox: list[float]) -> float:
    return (bbox[0] + bbox[2]) / 2


def _spanning_candidates(blocks: list[dict], width: float) -> list[int]:
    body = [(i, _bbox(b)) for i, b in enumerate(blocks) if _label(b) in BODY_LABELS]
    narrow = [bbox for _i, bbox in body if (bbox[2] - bbox[0]) < NARROW_FRACTION * width]
    if not any(_center_x(b) < width / 2 for b in narrow) or not any(_center_x(b) >= width / 2 for b in narrow):
        return []
    return [i for i, bbox in body if (bbox[2] - bbox[0]) > SPANNING_FRACTION * width]


def _gutter(words: list[tuple], x1: float, x2: float) -> tuple[float, float] | None:
    """The widest vertical gap, with no words spanning across it, is located in the middle of the block（Coordinates）."""
    lo, hi = x1 + 0.3 * (x2 - x1), x1 + 0.7 * (x2 - x1)
    spans = sorted((w[0], w[2]) for w in words)
    best: tuple[float, float] | None = None
    reach = x1
    for start, end in spans:
        if start > reach:
            gap = (max(reach, lo), min(start, hi))
            if gap[1] - gap[0] >= MIN_GUTTER_PT and (best is None or gap[1] - gap[0] > best[1] - best[0]):
                best = gap
        reach = max(reach, end)
    return best


def _char_index_of(content: str, words: list[str]) -> int | None:
    """`words` Connect them（Just compare the letters）In `content` The position of the first character that appears in the string."""
    key = _LETTERS.sub("", " ".join(words).lower())
    if len(key) < 8:
        return None
    letters = [(index, char.lower()) for index, char in enumerate(content) if char.isalpha()]
    position = "".join(char for _index, char in letters).find(key)
    return letters[position][0] if position >= 0 else None


def _split_block(block: dict, others: list[list[float]], page: fitz.Page, scale: tuple[float, float]) -> tuple[dict, dict] | None:
    sx, sy = scale
    x1, y1, x2, y2 = _bbox(block)
    px1, py1, px2, py2 = x1 * sx, y1 * sy, x2 * sx, y2 * sy
    # Extend one or two rows outwards in the vertical direction：GLM The boxes are usually smaller than the text（GEDIIS The first line of the first row on the right-hand side is just above the top of the box）
    margin = 14.0
    other_pt = [[o[0] * sx, o[1] * sy, o[2] * sx, o[3] * sy] for o in others]

    def inside_other(word: tuple) -> bool:
        cx, cy = (word[0] + word[2]) / 2, (word[1] + word[3]) / 2
        return any(o[0] <= cx <= o[2] and o[1] <= cy <= o[3] for o in other_pt)

    words = [
        w
        for w in page.get_text("words")
        if w[0] >= px1 - 2 and w[2] <= px2 + 2 and w[1] >= py1 - margin and w[3] <= py2 + margin and not inside_other(w)
    ]
    gutter = _gutter(words, px1, px2)
    if gutter is None:
        return None
    left = [w for w in words if w[2] <= gutter[0] + 0.5]
    # Arrange according to page layout position（List in the order of priority）：The first and subsequent rows in the right-hand column are in PDF The elements within might belong to different text blocks，The meetings are not organized in a logical order
    right = sorted((w for w in words if w[0] >= gutter[1] - 0.5), key=lambda w: (round(w[1] / 3), w[0]))
    if len(left) < MIN_WORDS_PER_SIDE or len(right) < MIN_WORDS_PER_SIDE:
        return None
    content = str(block.get("content") or "")
    cut = _char_index_of(content, [w[4] for w in right[:KEY_WORDS]])
    if cut is None or cut <= 0 or cut >= len(content) - 1:
        return None
    left_block = {
        **block,
        "bbox_2d": [x1, y1, gutter[0] / sx, max(w[3] for w in left) / sy],
        "content": content[:cut].rstrip(),
    }
    right_block = {
        **block,
        "bbox_2d": [gutter[1] / sx, min(w[1] for w in right) / sy, x2, max(w[3] for w in right) / sy],
        "content": content[cut:].lstrip(),
    }
    return left_block, right_block


def split_cross_column_blocks(payload: dict, source_pdf: Path) -> list[dict]:
    """Disassemble on-site `payload` Text blocks that span across two columns，View records of items that have been disassembled（Page, original box, new boxes on the left and right）."""
    pages_meta = (payload.get("data_info") or {}).get("pages") or []
    splits: list[dict] = []
    with fitz.open(source_pdf) as document:
        for page_index, blocks in enumerate(payload.get("layout_details") or []):
            if page_index >= document.page_count or page_index >= len(pages_meta) or not isinstance(blocks, list):
                continue
            meta = pages_meta[page_index] or {}
            width, height = float(meta.get("width") or 0), float(meta.get("height") or 0)
            if width <= 0 or height <= 0:
                continue
            candidates = _spanning_candidates(blocks, width)
            if not candidates:
                continue
            page = document[page_index]
            scale = (page.rect.width / width, page.rect.height / height)
            ordered = sorted(blocks, key=lambda b: (b.get("index") is None, b.get("index") or 0))
            replaced: dict[int, tuple[dict, dict]] = {}
            for i in candidates:
                others = [_bbox(b) for j, b in enumerate(blocks) if j != i]
                result = _split_block(blocks[i], others, page, scale)
                if result is not None:
                    replaced[id(blocks[i])] = result
                    splits.append({"page": page_index + 1, "bbox": _bbox(blocks[i]), "left": result[0]["bbox_2d"], "right": result[1]["bbox_2d"]})
            if not replaced:
                continue
            new_order: list[dict] = []
            right_parts: list[dict] = []
            for block in ordered:
                if id(block) in replaced:
                    left_part, right_part = replaced[id(block)]
                    new_order.append(left_part)
                    right_parts.append(right_part)
                else:
                    new_order.append(block)
            for right_part in right_parts:
                # Move the item to the right column：Place it in the right column, in front of the first block below it；If there isn't one, put it at the end
                top = right_part["bbox_2d"][1]
                at = next(
                    (
                        k
                        for k, other in enumerate(new_order)
                        if _center_x(_bbox(other)) >= width / 2
                        and (_bbox(other)[2] - _bbox(other)[0]) < NARROW_FRACTION * width
                        and _bbox(other)[1] >= top
                    ),
                    len(new_order),
                )
                new_order.insert(at, right_part)
            for position, block in enumerate(new_order):
                block["index"] = position
            blocks[:] = new_order
    if splits:
        payload.setdefault("_meta", {})["cross_column_splits"] = splits
        print(f"glm-ocr: split {len(splits)} cross-column blocks: {splits}", flush=True)
    return splits


__all__ = ["split_cross_column_blocks"]

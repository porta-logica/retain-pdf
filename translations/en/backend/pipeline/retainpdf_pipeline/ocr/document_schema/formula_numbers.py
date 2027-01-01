"""Formula number within the paragraph：Attach the number to the corresponding line-item formula block（2026-11-26，The plan is as follows:
`docs/ops/planning/ocr-normalization/20261126-Formula number within the paragraph.md`,`20261126-Formula number for scanned document (small model).md`）.

The three companies use different numbering systems：PaddleOCR-VL,MinerU Separate the numbering into its own section（`formula_number`），Not associated with the formula；GLM-OCR No numbered block，
Some formulas include numbered identifiers LaTeX（`\\tag{2.19}`），The remaining numbers are missing. This is not related to the service provider，The four sources should be filled in sequentially：

1. `layout_block`：The numbered blocks within the page are assigned to formulas according to their geometric position（`attach_formula_numbers`，Adapter: Generate blocks, complete missing contract fields, run after returning to the inner page，
   The coordinates are still OCR My own company，All thresholds are calculated based on the ratio of page width to formula height）.
2. `latex_tag`：The formula is missing the numbered block，LaTeX Right there is `\\tag{…}` / `\\tag*{…}` Take it out from inside（The same step）.
3. `pdf_text_layer`：The formula is not yet numbered，Original text PDF When there are text layers, place them on the right side of the formula（Or, on the left）Find the same word in a row `(1)`,`(2.19)`,`(3a)`,`(A.1)`
   This single line of text（`attach_formula_numbers_from_pdf_text`，Reduce PDF Run after the dot）The scanned document does not have a text layer，No.
4. `ocr_crop`：The text cannot be extracted from the page（Scanned copy）Time，Place the formula on the right side（Or, on the left）Divide a line into narrow strips，Use CPU The little one on top OCR Model for recognizing and identifying characters
   （`formula_number_ocr.py`，Stay up-to-date with the latest 3 Step）.

The chapter number after the identified number is missing（`(57)`,`(5 20)`）Time，Only fill in the missing parts if the reading order in the book and the numbering are consecutive（`repair_formula_number_separators`，
Record `repaired: true`）.

Also, there are numbered blocks and `\\tag` Use the numbered blocks as the standard：It's a set of characters that can be printed separately on a page, and also hung up in both directions id；LaTeX in `\\tag` It's convenient to use the formula recognition
Recognized，`in_latex` Remember to use the original formula with its corresponding numbering（Don't re-render unnecessarily）.

Notation（Increase only, without modification，The original formula remains unchanged, and the numbering block remains as is metadata、As before, do not translate）：

- Formula block `content.formula_number = {text, label, source, in_latex[, block_id]}`；
- Label block `content.number_of_block_id = <Formula block id>`，`content.related_block_ids` Add the formula block id（The same as the way annotations are written in the figure）；
- Document `derived.formula_numbers` Record statistics（Formula numbers, along with sources, and the reasons for missing numbering blocks）.

It's better to err on the side of caution than to make a mistake：Each formula should have only one number assigned to it, and each number should be assigned to only one formula；The two candidates are almost adjacent, separated by another block（High jump）Those who don't share the same values are not worthy.
Relying solely on document models，Do not import any adapter from any company（`devtools/architecture_checks/ocr_layers.py` Fasten）.
"""

from __future__ import annotations

import re

SOURCE_LAYOUT_BLOCK = "layout_block"
SOURCE_LATEX_TAG = "latex_tag"
SOURCE_PDF_TEXT_LAYER = "pdf_text_layer"
SOURCE_OCR_CROP = "ocr_crop"
FORMULA_NUMBER_SOURCES = (SOURCE_LAYOUT_BLOCK, SOURCE_LATEX_TAG, SOURCE_PDF_TEXT_LAYER, SOURCE_OCR_CROP)
# The delimiter only applies to "recognized" numbers：The text layer consists of the original text，As is.
REPAIRABLE_SOURCES = (SOURCE_LAYOUT_BLOCK, SOURCE_LATEX_TAG, SOURCE_OCR_CROP)

# The vertical center of the numbering block should be positioned within the "formula height" allowance, with the formula height being distributed equally on both sides × Within the range of this ratio.
VERTICAL_TOLERANCE_RATIO = 0.4
# What is the maximum horizontal distance allowed between two numbered equations?（Proportion of page width）：Short formulas centered, with numbering aligned to the right margin, approximately 0.3.
MAX_GAP_RATIO = 0.5
# The difference in cost between the two candidates is less than this（Proportion of page width）Even if there is ambiguity，Not worthy.
AMBIGUITY_MARGIN = 0.02
# The layout with the number on the left, as seen in the formula, is uncommon：Also, recent times prioritize the right side.
LEFT_SIDE_PENALTY = 0.03
# The weight associated with vertical deviation in the cost（See `_candidate`）.
VERTICAL_WEIGHT = 0.5
# When determining if "the number and the formula are in the same column"，Look at paragraphs that are within X and Y lines above and below（Page height to width ratio）.
COLUMN_EVIDENCE_RATIO = 0.1

_OPEN = "(（[［"
_CLOSE = ")）]］"
# The number in the numbered block：Numbering（`2.19`,`3a`,`A.1`,`2-5`,`1'`），I also recognize Roman numerals, individual letters, and the asterisk (*)（The service provider has stated that this is the number）.
_LABEL_CORE = (
    r"(?:[A-Z]{1,3}\s*[.\-]?\s*)?\d{1,4}(?:\s*[.\-–]\s*\d{1,4}){0,3}\s*[a-z]?\s*[′'*]{0,2}"
    r"|[IVXLC]{1,6}|[A-Za-z]|\*{1,3}"
)
_OPEN_RE = "[" + re.escape(_OPEN) + "]"
_CLOSE_RE = "[" + re.escape(_CLOSE) + "]"
_LAYOUT_NUMBER_RE = re.compile(rf"^{_OPEN_RE}?\s*({_LABEL_CORE})\s*{_CLOSE_RE}?$")
# The text layer has stricter bottom-up constraints：Must include parentheses（`[4]` It is a citation）,Must have a number（`(a)`、`(i)` These are usually lists found within the main body of the text）.
_TEXT_LAYER_NUMBER_RE = re.compile(
    r"^[(（]\s*((?:[A-Z]{1,3}\s*[.\-]?\s*)?\d{1,4}(?:\s*[.\-–]\s*\d{1,4}){0,3}\s*[a-z]?)\s*[)）]$"
)
_TAG_RE = re.compile(r"\\tag(\*?)\s*\{((?:[^{}]|\{[^{}]*\})*)\}")
_MATH_WRAPPERS_RE = re.compile(r"^\s*(?:\$\$?|\\\(|\\\[)\s*|\s*(?:\$\$?|\\\)|\\\])\s*$")


def _bbox(block: dict) -> list[float] | None:
    value = (block.get("geometry") or {}).get("bbox", block.get("bbox"))
    if not isinstance(value, list) or len(value) != 4:
        return None
    try:
        box = [float(item) for item in value]
    except (TypeError, ValueError):
        return None
    return box if box[2] > box[0] and box[3] > box[1] else None


def _text(block: dict) -> str:
    content = block.get("content") or {}
    return str(content.get("text", block.get("text", "")) or "").strip()


def is_formula_block(block: dict) -> bool:
    content = block.get("content") or {}
    return str(content.get("kind", block.get("type", "")) or "").strip().lower() == "formula"


def is_formula_number_block(block: dict) -> bool:
    """The ID block provided by the service provider：Paddle,GLM Yes `structure_role = formula_number`；MinerU Gui Cheng metadata，The original tags are still present `provenance`."""
    if str(block.get("structure_role", "") or "").strip().lower() == "formula_number":
        return True
    if str(block.get("sub_type", "") or "").strip().lower() == "formula_number":
        return True
    provenance = block.get("provenance") or {}
    return str(provenance.get("raw_label", "") or "").strip().lower() == "formula_number"


def parse_number_text(text: str, *, strict: bool = False) -> tuple[str, str] | None:
    """Numbered text → (Original numbered text, Remove the tags in parentheses)；Unlike the numbered return None."""
    raw = _MATH_WRAPPERS_RE.sub("", str(text or "")).strip()
    if not raw or len(raw) > 24:
        return None
    match = (_TEXT_LAYER_NUMBER_RE if strict else _LAYOUT_NUMBER_RE).match(raw)
    if not match:
        return None
    # Brackets must either be paired, or not present at all
    has_open = raw[0] in _OPEN
    has_close = raw[-1] in _CLOSE
    if has_open != has_close:
        return None
    label = re.sub(r"\s+", "", match.group(1))
    return (raw, label) if label else None


def latex_tag_number(latex: str) -> tuple[str, str] | None:
    """Formula LaTeX in `\\tag{X}`（Display as `(X)`）/ `\\tag*{X}`（Display as is）。 Just the right one（Or several of the same ones）That's enough."""
    found = []
    for star, inner in _TAG_RE.findall(str(latex or "")):
        inner = inner.strip()
        if not inner:
            continue
        if star:
            text = inner
            parsed = parse_number_text(inner)
            label = parsed[1] if parsed else inner.strip(_OPEN + _CLOSE).strip()
        else:
            text = f"({inner})"
            label = inner
        if label:
            found.append((text, label))
    if not found or len({label for _text, label in found}) != 1:
        return None
    return found[0]


def _number_record(*, text: str, label: str, source: str, in_latex: bool, block_id: str = "") -> dict:
    record = {"text": text, "label": label, "source": source, "in_latex": in_latex}
    if block_id:
        record["block_id"] = block_id
    return record


def _append_unique(values: object, additions: list[str]) -> list[str]:
    existing = [str(value).strip() for value in values if str(value).strip()] if isinstance(values, list) else []
    return list(dict.fromkeys([*existing, *additions]))


def _new_summary() -> dict:
    return {
        "formula_count": 0,
        "numbered": {source: 0 for source in FORMULA_NUMBER_SOURCES},
        "number_block_count": 0,
        "unpaired_number_blocks": {},
        "repaired": 0,
    }


def _count_unpaired(summary: dict, reason: str) -> None:
    unpaired = summary["unpaired_number_blocks"]
    unpaired[reason] = int(unpaired.get(reason, 0)) + 1


def _crosses_other_block(
    *,
    blockers: list[list[float]],
    x_from: float,
    x_to: float,
    y_center: float,
    half_band: float,
) -> bool:
    """Between the formula and the number（Horizontal）There are other blocks separated by a gap on the same line（Other formulas, numbers, charts, and multi-line paragraphs）：Likely, it crossed over to a different column，Or, there might be other content in the middle."""
    if x_to - x_from <= 1e-6:
        return False
    for box in blockers:
        if box[3] <= y_center - half_band or box[1] >= y_center + half_band:
            continue
        overlap = min(box[2], x_to) - max(box[0], x_from)
        if overlap > max(1e-6, 0.1 * (x_to - x_from)) or (box[0] >= x_from and box[2] <= x_to):
            return True
    return False


def _is_paragraph_like(block: dict, box: list[float], number_box: list[float]) -> bool:
    """Multi-line text block（The number is more than double）：Evidence from the column. Short, single-line text（The text following "formula", x > 0"）Not included，Do not use the same number."""
    content = block.get("content") or {}
    if str(content.get("kind", block.get("type", "")) or "").strip().lower() != "text":
        return False
    return (box[3] - box[1]) > 2 * (number_box[3] - number_box[1])


def _different_column(
    *,
    number_box: list[float],
    formula_box: list[float],
    paragraphs: list[list[float]],
    near: float,
) -> bool:
    """The paragraphs describing the sections above and below the coordinate number are not related to the horizontal axis of the formula：The number and the formula are not in the same column."""
    number_cx = (number_box[0] + number_box[2]) / 2
    number_width = number_box[2] - number_box[0]
    for box in paragraphs:
        if box[2] - box[0] < 3 * number_width:
            continue
        vertical_gap = max(box[1] - number_box[3], number_box[1] - box[3], 0.0)
        if vertical_gap > near or not (box[0] <= number_cx <= box[2]):
            continue
        if min(box[2], formula_box[2]) <= max(box[0], formula_box[0]):
            return True
    return False


def _candidate(
    *,
    number_box: list[float],
    formula_box: list[float],
    page_width: float,
) -> tuple[str, float, float] | None:
    """The numbering relative to the formula's position：(side, Horizontal spacing, Cost)；If the items are not close together and too far apart, return None.

    Cost = Horizontal spacing（Proportion of page width）+ 0.5 × Vertical deviation（How far is the Number Center from the Formula Center?，Calculate based on formula height）+ Additional charge for items with a number on the left.
    Vertical weight is important：The two formulas that are adjacent to each other，The number corresponds to the one in the same row，Even if the other one is closer to the side.
    """
    nx0, ny0, nx1, ny1 = number_box
    fx0, fy0, fx1, fy1 = formula_box
    formula_height = fy1 - fy0
    number_height = ny1 - ny0
    number_cy = (ny0 + ny1) / 2
    tolerance = max(VERTICAL_TOLERANCE_RATIO * formula_height, 0.5 * number_height)
    if not (fy0 - tolerance <= number_cy <= fy1 + tolerance):
        return None
    overlap_tolerance = 0.5 * (nx1 - nx0)
    if nx0 >= fx1 - overlap_tolerance:
        side, gap = "right", max(0.0, nx0 - fx1)
    elif nx1 <= fx0 + overlap_tolerance:
        side, gap = "left", max(0.0, fx0 - nx1)
    else:
        # The input box and formula box are stacked horizontally（The service provider has incorporated the number field into the formula box）：Which side of the line in the formula should be counted based on the number?
        side, gap = ("right" if (nx0 + nx1) / 2 >= (fx0 + fx1) / 2 else "left"), 0.0
    if gap > MAX_GAP_RATIO * page_width:
        return None
    vertical = abs(number_cy - (fy0 + fy1) / 2) / max(formula_height, number_height, 1e-6)
    cost = gap / page_width + VERTICAL_WEIGHT * vertical + (LEFT_SIDE_PENALTY if side == "left" else 0.0)
    return side, gap, cost


def _page_size(page: dict, blocks: list[dict]) -> tuple[float, float]:
    boxes = [box for box in (_bbox(block) for block in blocks) if box]
    sizes = []
    for key, index in (("width", 2), ("height", 3)):
        try:
            value = float(page.get(key, 0) or 0)
        except (TypeError, ValueError):
            value = 0.0
        sizes.append(value if value > 0 else (max((box[index] for box in boxes), default=1.0) or 1.0))
    return sizes[0], sizes[1]


def _attach(formula: dict, record: dict, number_block: dict | None = None) -> None:
    content = formula.setdefault("content", {})
    content["formula_number"] = record
    if number_block is not None:
        formula_id = str(formula.get("block_id", "") or "").strip()
        number_content = number_block.setdefault("content", {})
        number_content["number_of_block_id"] = formula_id
        number_content["related_block_ids"] = _append_unique(number_content.get("related_block_ids"), [formula_id])


def _number_inside_formula_rows(number: dict, formula: dict) -> bool:
    number_box, formula_box = _bbox(number), _bbox(formula)
    number_cy = (number_box[1] + number_box[3]) / 2
    return formula_box[1] <= number_cy <= formula_box[3]


def _pair_layout_numbers_on_page(page: dict, summary: dict) -> None:
    blocks = [block for block in page.get("blocks", []) or [] if isinstance(block, dict)]
    formulas = [block for block in blocks if is_formula_block(block) and _bbox(block)]
    numbers = [block for block in blocks if is_formula_number_block(block) and not is_formula_block(block)]
    summary["number_block_count"] += len(numbers)
    if not numbers:
        return
    page_width, page_height = _page_size(page, blocks)
    proposals: dict[int, list[tuple[dict, dict, tuple[str, str]]]] = {}
    for number in numbers:
        parsed = parse_number_text(_text(number))
        number_box = _bbox(number)
        if parsed is None or number_box is None:
            _count_unpaired(summary, "not_a_number")
            continue
        others = [(block, _bbox(block)) for block in blocks if block is not number and _bbox(block)]
        paragraphs = [box for block, box in others if _is_paragraph_like(block, box, number_box)]
        candidates = []
        for formula in formulas:
            formula_box = _bbox(formula)
            found = _candidate(number_box=number_box, formula_box=formula_box, page_width=page_width)
            if found is None:
                continue
            side, _gap, cost = found
            x_from, x_to = (formula_box[2], number_box[0]) if side == "right" else (number_box[2], formula_box[0])
            blockers = [
                box
                for block, box in others
                if block is not formula
                and (
                    is_formula_block(block)
                    or is_formula_number_block(block)
                    or str((block.get("content") or {}).get("kind", "") or "") != "text"
                    or _is_paragraph_like(block, box, number_box)
                )
            ]
            if _crosses_other_block(
                blockers=blockers,
                x_from=x_from,
                x_to=x_to,
                y_center=(number_box[1] + number_box[3]) / 2,
                half_band=max(1e-6, (number_box[3] - number_box[1]) / 4),
            ):
                continue
            if _different_column(
                number_box=number_box,
                formula_box=formula_box,
                paragraphs=paragraphs,
                near=COLUMN_EVIDENCE_RATIO * page_height,
            ):
                continue
            candidates.append((cost, formula))
        if not candidates:
            _count_unpaired(summary, "no_candidate")
            continue
        candidates.sort(key=lambda item: item[0])
        if len(candidates) > 1 and candidates[1][0] - candidates[0][0] < AMBIGUITY_MARGIN:
            _count_unpaired(summary, "ambiguous")
            continue
        formula = candidates[0][1]
        proposals.setdefault(id(formula), []).append((formula, number, parsed))
    for claims in proposals.values():
        if len(claims) > 1:
            # Several numbers are all close to the same formula：There is only one that falls between the upper and lower edges of the formula，That's it（The others are simply within a broader scope）；
            # Several of them are inside（Each formula, with multiple lines, should have a unique number per line），Each formula should have only one number，Better to have nothing at all.
            inside = [claim for claim in claims if _number_inside_formula_rows(claim[1], claim[0])]
            for _claim in claims[1:] if len(inside) == 1 else claims:
                _count_unpaired(summary, "formula_contested")
            if len(inside) != 1:
                continue
            claims = inside
        formula, number, (text, label) = claims[0]
        _attach(
            formula,
            _number_record(
                text=text,
                label=label,
                source=SOURCE_LAYOUT_BLOCK,
                in_latex=latex_tag_number(_text(formula)) is not None,
                block_id=str(number.get("block_id", "") or "").strip(),
            ),
            number,
        )
        summary["numbered"][SOURCE_LAYOUT_BLOCK] += 1


def attach_formula_numbers(document: dict) -> dict:
    """Assign numerical codes to formulas based on their geometric properties，The formula that is missing LaTeX of `\\tag` Take. Modify in place `document`，Return to Statistics（It is also written in `derived.formula_numbers`）.

    Documents that have already been configured（`derived.formula_numbers` 已经）Return as is，The process will not change. There are no formulas or numbered sections in the document, and not a single word has been altered.
    """
    existing_summary = (document.get("derived") or {}).get("formula_numbers")
    if isinstance(existing_summary, dict):
        return existing_summary
    summary = _new_summary()
    for page in document.get("pages", []) or []:
        _pair_layout_numbers_on_page(page, summary)
        for block in page.get("blocks", []) or []:
            if not isinstance(block, dict) or not is_formula_block(block):
                continue
            summary["formula_count"] += 1
            if isinstance((block.get("content") or {}).get("formula_number"), dict):
                continue
            tagged = latex_tag_number(_text(block))
            if tagged is None:
                continue
            text, label = tagged
            _attach(block, _number_record(text=text, label=label, source=SOURCE_LATEX_TAG, in_latex=True))
            summary["numbered"][SOURCE_LATEX_TAG] += 1
    _store_summary(document, summary)
    return summary


def _store_summary(document: dict, summary: dict) -> None:
    if summary["formula_count"] or summary["number_block_count"]:
        document.setdefault("derived", {})["formula_numbers"] = summary


# ---- Text-level grounding（The coordinates are already PDF The dot） -------------------------------------------------------------


def _word_lines(words: list[tuple]) -> list[dict]:
    """PyMuPDF `get_text("words")` The words are arranged according to (Brackets, Line number) Cast in rows."""
    lines: dict[tuple[int, int], dict] = {}
    for word in words:
        x0, y0, x1, y1, text, block_no, line_no = word[:7]
        key = (int(block_no), int(line_no))
        line = lines.setdefault(key, {"bbox": [x0, y0, x1, y1], "words": []})
        box = line["bbox"]
        line["bbox"] = [min(box[0], x0), min(box[1], y0), max(box[2], x1), max(box[3], y1)]
        line["words"].append((x0, y0, x1, y1, str(text)))
    for line in lines.values():
        line["words"].sort(key=lambda item: item[0])
        line["text"] = "".join(item[4] for item in line["words"])
    return list(lines.values())


def _inside(box: list[float], container: list[float], slack: float = 1.0) -> bool:
    return (
        box[0] >= container[0] - slack
        and box[1] >= container[1] - slack
        and box[2] <= container[2] + slack
        and box[3] <= container[3] + slack
    )


def _text_layer_candidates(
    *,
    formula: dict,
    blocks: list[dict],
    words: list[tuple],
    page_width: float,
    page_height: float,
) -> list[tuple[str, str, list[float], str]]:
    formula_box = _bbox(formula)
    if formula_box is None:
        return []
    fx0, fy0, fx1, fy1 = formula_box
    height = fy1 - fy0
    band_top, band_bottom = fy0 - 0.2 * height, fy1 + 0.2 * height
    band_words = [
        word
        for word in words
        if band_top <= (word[1] + word[3]) / 2 <= band_bottom
    ]
    # Words outside the formula box, on the same line（On the left and right）；The words inside the formula box are the formula itself，Do not touch（Superscript `(2)` For example, this can lead to misidentification）.
    outside = [word for word in band_words if word[0] >= fx1 - 1.0 or word[2] <= fx0 + 1.0]
    found = []
    for line in _word_lines(outside):
        parsed = parse_number_text(line["text"], strict=True)
        if parsed is None:
            continue
        box = line["bbox"]
        side = "right" if box[0] >= fx1 - 1.0 else "left"
        gap = box[0] - fx1 if side == "right" else fx0 - box[2]
        if gap > MAX_GAP_RATIO * page_width:
            continue
        # There are other characters on the same line as the formula and the number：Hurdles, or something else.
        x_from, x_to = (fx1, box[0]) if side == "right" else (box[2], fx0)
        line_cy = (box[1] + box[3]) / 2
        half = max(1e-6, (box[3] - box[1]) / 2)
        between_words = [
            word
            for word in band_words
            if word[0] >= x_from - 0.5 and word[2] <= x_to + 0.5 and abs((word[1] + word[3]) / 2 - line_cy) < half
        ]
        if between_words:
            continue
        if side == "left" and any(
            word[0] >= fx1 - 1.0 and abs((word[1] + word[3]) / 2 - line_cy) < half for word in band_words
        ):
            # The left side: "(1)", there are also words on the same line on the right side of the formula（OCR Only highlighted half a line）：This is the list number，This is not a numbered item.
            continue
        if number_position_blocked(box=box, side=side, formula=formula, blocks=blocks, page_height=page_height):
            continue
        found.append((parsed[0], parsed[1], box, side))
    return found


def number_position_blocked(
    *,
    box: list[float],
    side: str,
    formula: dict,
    blocks: list[dict],
    page_height: float,
) -> bool:
    """A sequence of numbers found on the page（PDF The dot，In the formula `side` On one side）What to give up, and what not to：Use these common strategies for both text layer extraction and screenshot recognition.

    - The numbered block has been outlined：Regarding the step involving the numbered block:（The absence of a specific term implies ambiguity，No additional items are included here）；
    - Located in a different block（Quote from the main text `(1)`、Paragraph in the right-hand column）：This is not the formula's number，The entire text, except for the text block with the specified number；
    - There is another block separating the formula and the number on the same line，Alternatively, the numbers and formulas may not be in the same column.
    """
    formula_box = _bbox(formula)
    if formula_box is None:
        return True
    fx0, _fy0, fx1, _fy1 = formula_box
    number_blocks = [other for other in (_bbox(b) for b in blocks if is_formula_number_block(b)) if other]
    if any(_inside(box, number_box) or _overlap_area(box, number_box) > 0 for number_box in number_blocks):
        return True
    other_blocks = [
        (block, other)
        for block, other in ((b, _bbox(b)) for b in blocks)
        if other is not None and block is not formula and not is_formula_number_block(block)
    ]
    covering = [block for block, other in other_blocks if _overlap_area(box, other) > 0]
    if any(parse_number_text(_text(block), strict=True) is None for block in covering):
        return True
    x_from, x_to = (fx1, box[0]) if side == "right" else (box[2], fx0)
    half = max(1e-6, (box[3] - box[1]) / 2)
    covering_ids = {id(block) for block in covering}
    if _crosses_other_block(
        blockers=[other for block, other in other_blocks if id(block) not in covering_ids],
        x_from=x_from,
        x_to=x_to,
        y_center=(box[1] + box[3]) / 2,
        half_band=max(1e-6, half / 2),
    ):
        return True
    return _different_column(
        number_box=box,
        formula_box=formula_box,
        paragraphs=[other for block, other in other_blocks if _is_paragraph_like(block, other, box)],
        near=COLUMN_EVIDENCE_RATIO * page_height,
    )


def _overlap_area(a: list[float], b: list[float]) -> float:
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    return width * height if width > 0 and height > 0 else 0.0


def block_bbox(block: dict) -> list[float] | None:
    """Block frame（`geometry.bbox`，If there isn't one `bbox`）；Invalid form return None."""
    return _bbox(block)


def page_size(page: dict) -> tuple[float, float]:
    """Page width and height；If you don't have the full details, estimate based on the largest and smallest values in each block."""
    return _page_size(page, [block for block in page.get("blocks", []) or [] if isinstance(block, dict)])


def pending_formulas(blocks: list[dict]) -> list[dict]:
    """There are no numbered inline equation blocks yet."""
    return [
        block
        for block in blocks
        if is_formula_block(block) and not isinstance((block.get("content") or {}).get("formula_number"), dict)
    ]


def attach_found_number(formula: dict, *, text: str, label: str, source: str) -> None:
    """The numbers found on the page（Text layer, screenshot recognition，No numbered block）Attach it to the formula."""
    _attach(
        formula,
        _number_record(text=text, label=label, source=source, in_latex=latex_tag_number(_text(formula)) is not None),
    )


def count_numbered(document: dict, source: str, count: int) -> None:
    """Document `derived.formula_numbers.numbered[source]` Add `count`."""
    summary = (document.get("derived") or {}).get("formula_numbers")
    if count and isinstance(summary, dict):
        numbered = summary.setdefault("numbered", {})
        numbered[source] = int(numbered.get(source, 0)) + count


def attach_formula_numbers_from_pdf_text(document: dict, pdf) -> int:
    """The formula is not yet numbered，From the original text PDF Look for the number on the same line as the text in the formula. Then, return the number of missing entries.

    The coordinates must already be PDF The dot（`rescale_document_geometry_to_pdf` Then, after recovering the corrupted data, I adjusted the settings）。 Pages without text layers（Scanned copy）No.
    Find the same formula on both sides, or find the same sequence of characters in two formulas，None of them are worthy.
    """
    attached = 0
    for page_index, page in enumerate(document.get("pages", []) or []):
        if page_index >= len(pdf):
            break
        blocks = [block for block in page.get("blocks", []) or [] if isinstance(block, dict)]
        pending = pending_formulas(blocks)
        if not pending:
            continue
        words = pdf[page_index].get_text("words")
        if not words:
            continue
        page_width, page_height = _page_size(page, blocks)
        claims: dict[tuple, list[tuple[dict, str, str]]] = {}
        for formula in pending:
            found = _text_layer_candidates(
                formula=formula, blocks=blocks, words=words, page_width=page_width, page_height=page_height
            )
            if len(found) != 1:
                continue
            text, label, box, _side = found[0]
            key = tuple(round(value, 1) for value in box)
            claims.setdefault(key, []).append((formula, text, label))
        for claimed in claims.values():
            if len(claimed) != 1:
                continue
            formula, text, label = claimed[0]
            attach_found_number(formula, text=text, label=label, source=SOURCE_PDF_TEXT_LAYER)
            attached += 1
    count_numbered(document, SOURCE_PDF_TEXT_LAYER, attached)
    return attached


# ---- Restore the missing delimiters（`(57)` → `(5.7)`） --------------------------------------------------------------

# "Chapter"."Order" Number：`5.7`,`5-37`,`6.46b`.
_CHAPTER_NUMBER_RE = re.compile(r"^(\d{1,3})([.\-])(\d{1,4})([a-z]?)$")
# Lost the delimiter：`57`,`510`,`57a`（A sequence of numbers），`5 20`（The "点认" was interpreted as a blank space，Capture recognition, create a blank space）.
_JOINED_NUMBER_RE = re.compile(r"^(\d{2,5})([a-z]?)$")
_SPACED_NUMBER_RE = re.compile(r"^(\d{1,3}) (\d{1,4})([a-z]?)$")
# There are a maximum of this many consecutive, unfulfilled task numbers（I won't guess anymore）.
MAX_REPAIR_RUN = 12


def _chapter_number(label: str) -> tuple[int, int, str, str] | None:
    """`5.7` → (Chapter 5, Introduction 7, Letter "", Separator ".")."""
    match = _CHAPTER_NUMBER_RE.match(label)
    if not match or (len(match.group(3)) > 1 and match.group(3).startswith("0")):
        return None
    return int(match.group(1)), int(match.group(3)), match.group(4), match.group(2)


def _separator_splits(label: str) -> list[tuple[int, int, str]] | None:
    """What are the possible ways to separate an ID that is missing a delimiter? (Chapter, Introduction, Letter)；This is not a numbered return None."""
    spaced = _SPACED_NUMBER_RE.match(label)
    if spaced:
        chapter, sequence, letter = spaced.groups()
        pieces = [(chapter, sequence)]
    else:
        joined = _JOINED_NUMBER_RE.match(label)
        if not joined:
            return None
        digits, letter = joined.groups()
        pieces = [(digits[:cut], digits[cut:]) for cut in range(1, len(digits))]
    splits = []
    for chapter, sequence in pieces:
        if chapter.startswith("0") or sequence.startswith("0") or len(chapter) > 3:
            continue
        splits.append((int(chapter), int(sequence), letter))
    return splits


def _follows(previous: tuple[int, int, str], current: tuple[int, int, str]) -> bool:
    """`current` Right after `previous` Next：Increase the chapter number by one（5.6 → 5.7,5.6b → 5.7,5.6 → 5.7a），The letter that comes after the same letter
    （5.6a → 5.6b），Or, the next chapter will start from 1 Start（5.54 → 6.1）."""
    c0, s0, l0 = previous
    c1, s1, l1 = current
    if c1 == c0 and s1 == s0 + 1:
        return l1 in ("", "a")
    if c1 == c0 and s1 == s0 and l0:
        return l1 == chr(ord(l0) + 1)
    return c1 == c0 + 1 and s1 == 1 and l1 in ("", "a")


def _reading_sequence(document: dict) -> list[dict]:
    """All formulas in the book are numbered，Organize the content by page and within each page, following the reading order."""
    blocks = []
    for page in document.get("pages", []) or []:
        page_blocks = [block for block in page.get("blocks", []) or [] if isinstance(block, dict)]
        ordered = sorted(
            enumerate(page_blocks),
            key=lambda item: (
                item[1].get("reading_order") if isinstance(item[1].get("reading_order"), int) else item[0],
                item[0],
            ),
        )
        for _index, block in ordered:
            if is_formula_block(block) and isinstance((block.get("content") or {}).get("formula_number"), dict):
                blocks.append(block)
    return blocks


def _rebracket(text: str, label: str) -> str:
    raw = str(text or "").strip()
    if raw and raw[0] in _OPEN and raw[-1] in _CLOSE:
        return f"{raw[0]}{label}{raw[-1]}"
    return f"({label})"


def repair_formula_number_separators(
    document: dict,
    *,
    sources: tuple[str, ...] = REPAIRABLE_SOURCES,
    drop_sources: tuple[str, ...] = (SOURCE_OCR_CROP,),
) -> tuple[int, int]:
    """The license plate number, without the chapter code, is missing the dot after the chapter code（`(57)`,`(5 20)`,`(510)`）：Read in the order specified in the book，The numbers at the beginning and end are both "Chapter"."Introduction"
    Moreover, there is only one way to disassemble them so that the previous one, these several, and the next one can be arranged in a single sequence（`_follows`），To complete it `(5.7)`，Record `repaired: true`
    Compared to the original `repaired_from`. Back (I've added a few more, Remove a few).

    Rules（It's better to err on the side of caution than to make a mistake）：
    - Just look `sources` Source number（Default numbered block,`\\tag`Screenshot recognition；The text layer consists of the original text，Unmoved）；
    - Complete a few that are missing some pieces（`5.6, (57), (58), 5.9`），There should be "chapters" at both the beginning and the end."Order" number and separator are the same，The method of disassembly must be unique；
    - Unable to connect：A sequence of numbers（`(57)`）Keep it as is，Unless it is sandwiched between two sections within the same chapter."Order" number in the middle（So, it definitely lost some, and it can't be restored）；
      The middle is empty（`(5 20)`）These are not numbers that can be printed，None left. Removing only applies to... `drop_sources` Source（The default is only screenshot recognition），
      Other sources will be kept as is.
    - Document `derived.formula_numbers` of `repaired` Plus, the number of items that have been added，Remove from `numbered` Subtract and record `ocr_crop.rejected.unrepaired`.
    """
    sequence = _reading_sequence(document)
    records = [block["content"]["formula_number"] for block in sequence]
    candidates = [
        str(record.get("source", "")) in sources
        and not record.get("repaired")
        and _separator_splits(str(record.get("label", ""))) is not None
        for record in records
    ]
    repaired = 0
    dropped = 0
    index = 0
    while index < len(records):
        if not candidates[index]:
            index += 1
            continue
        end = index
        while end < len(records) and candidates[end]:
            end += 1
        before = _neighbour_anchor(records, index - 1)
        after = _neighbour_anchor(records, end)
        fixed = _repair_run(records[index:end], before, after)
        repaired += fixed
        if not fixed:
            same_chapter = before is not None and after is not None and before[0] == after[0]
            for block, record in zip(sequence[index:end], records[index:end]):
                source = str(record.get("source", ""))
                if source not in drop_sources:
                    continue
                label = str(record.get("label", ""))
                if _SPACED_NUMBER_RE.match(label) or (same_chapter and _JOINED_NUMBER_RE.match(label)):
                    del block["content"]["formula_number"]
                    dropped += 1
                    _count_dropped(document, source)
        index = end
    summary = (document.get("derived") or {}).get("formula_numbers")
    if isinstance(summary, dict) and (repaired or "repaired" in summary):
        summary["repaired"] = int(summary.get("repaired", 0)) + repaired
    return repaired, dropped


def _neighbour_anchor(records: list[dict], position: int) -> tuple[int, int, str, str] | None:
    if not 0 <= position < len(records):
        return None
    return _chapter_number(str(records[position].get("label", "")))


def _repair_run(
    run: list[dict],
    before: tuple[int, int, str, str] | None,
    after: tuple[int, int, str, str] | None,
) -> int:
    """A series of numbers that are missing some digits，Located between `before`,`after` Two "chapters"."Order" number in the middle：Only one method can be used to assemble the pieces one after another."""
    if before is None or after is None or before[3] != after[3] or len(run) > MAX_REPAIR_RUN:
        return 0
    options = [_separator_splits(str(record.get("label", ""))) or [] for record in run]
    solutions: list[list[tuple[int, int, str]]] = []

    def search(previous: tuple[int, int, str], chosen: list[tuple[int, int, str]]) -> None:
        if len(solutions) > 1:
            return
        if len(chosen) == len(options):
            if _follows(previous, after[:3]):
                solutions.append(list(chosen))
            return
        for option in options[len(chosen)]:
            if _follows(previous, option):
                search(option, [*chosen, option])

    search(before[:3], [])
    if len(solutions) != 1:
        return 0
    separator = before[3]
    for record, (chapter, sequence, letter) in zip(run, solutions[0]):
        label = f"{chapter}{separator}{sequence}{letter}"
        record["repaired_from"] = record.get("text", "")
        record["text"] = _rebracket(str(record.get("text", "")), label)
        record["label"] = label
        record["repaired"] = True
    return len(run)


def _count_dropped(document: dict, source: str) -> None:
    summary = (document.get("derived") or {}).get("formula_numbers")
    if not isinstance(summary, dict):
        return
    numbered = summary.setdefault("numbered", {})
    numbered[source] = max(0, int(numbered.get(source, 0)) - 1)
    if source == SOURCE_OCR_CROP:
        stats = summary.setdefault(SOURCE_OCR_CROP, {})
        rejected = stats.setdefault("rejected", {})
        rejected["unrepaired"] = int(rejected.get("unrepaired", 0)) + 1


__all__ = [
    "FORMULA_NUMBER_SOURCES",
    "REPAIRABLE_SOURCES",
    "SOURCE_LATEX_TAG",
    "SOURCE_LAYOUT_BLOCK",
    "SOURCE_OCR_CROP",
    "SOURCE_PDF_TEXT_LAYER",
    "attach_formula_numbers",
    "attach_formula_numbers_from_pdf_text",
    "attach_found_number",
    "block_bbox",
    "count_numbered",
    "is_formula_block",
    "is_formula_number_block",
    "latex_tag_number",
    "number_position_blocked",
    "page_size",
    "parse_number_text",
    "pending_formulas",
    "repair_formula_number_separators",
]

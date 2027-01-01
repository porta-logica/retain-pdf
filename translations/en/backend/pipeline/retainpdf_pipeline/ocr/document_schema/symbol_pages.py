"""Remove entry from symbol table：Nomenclature / Notation / List of Symbols / Abbreviations This type of "symbol" = Instructions, "Unit" List，
When there are text layers, break the text into individual, small blocks per line（2026-11-29 User-defined，
docs/ops/planning/toc-agent/20261129-User-defined：Symbol table replacement and terminology.md）.

Use in-place replacement, just like with the table of contents（``render/output/toc_replace``）：Symbol column, the middle "="（Or "—"":", just empty opening"）,
Units at the end of the line（The string after the last comma m²,kg/m³,deg……）Keep the original image as is，Only erase the words in the instructions and write the translation in the original position, using the original baseline；Explain the division of the "折行" (折行) according to the original text.
The translated explanation will also be used as the glossary for the main text translation of the book（``metadata.fixed_translation_term_source``，Translation package workflow/fixed_translations.py）.

How to identify：
- Title：The entire text in one block is Nomenclature,Notation,List of Symbols,Abbreviations,Acronyms、Symbol Explanation……（There may be a pause mark at the beginning）.
  The text between the heading and the next heading / Table / The list block represents the candidates（OCR Often, the symbol tables are marked as table、Cut into several pieces, or overlap with the next row）；
  Previous page: Recognized the symbol table，Next page, beginning（Before the first heading）Let's try it once（Index across pages，No title）.
- One line：On the left is the symbol（Short），Next is the delimiter（"=""—""–"":"，A single word）Or, a large, empty space（0.8 More than one character），The following is the explanation；
  Abbreviation Key（Title is Abbreviations / Acronyms）I also recognize 「AFM atomic force microscope"This is just one space apart."
  More than 70% of the items in the block should have their starting points aligned，Separator: Same column or start point of the explanation is in the same column（±4pt），Just recognized.
- Explain line breaks：The next line should align with the previous line, without any symbols, start points, or the start point of the previous instruction，Received the previous one；"Subscript""Greek"This group name should be listed separately."（kind = group）.
- Two-column symbol table（One set on the left, one set on the right）：There should be a large gap of empty space, with no text spanning across, in the middle of a block that is more than three lines long，Divide the text into two columns, with each column reading independently.
- Unit：The last comma in the instructions（Outside the parentheses）The part that can be recognized as an organization later（m,kg/m³,deg,in-lb,knots,nondimensional……，With superscripts and subscripts）；
  Formula（Includes superscripts and subscripts, operators, and single-letter multiplication and division）Keep the original images at the beginning and end（"m/C_D A, ballistic coefficient" " m/C_D A）；
  Please keep the entire sentence, including the formula in the middle, exactly as it is, preserving the original wording（``symbol_entry_keep_original``），Do not wipe, do not write.
- The entire block of unidentified rows is not moving（As before）；The number of items recognized on a single page is less than 3 Neither document moved. Scan of the documents（No text layer）Do not disassemble.
"""
from __future__ import annotations

import copy
import re
import statistics
from dataclasses import dataclass, field

from retainpdf_pipeline.ocr.document_schema import toc_pages as _toc

ENTRY_STRUCTURE_ROLE = "symbol_entry"
KIND_SYMBOL = "symbol"
KIND_GROUP = "group"
# Fragment of role in the item（Understand the context and rendering usage）：symbol Symbols,separator Separator,description Instructions（Words to be replaced）,unit Unit（Original diagram）,
# formula Explain the formulas at the beginning and end（Original diagram）
FRAGMENT_ROLES = ("symbol", "separator", "description", "unit", "formula")

HEADING_RE = re.compile(
    r"^\s*(?:(?:\d+(?:\.\d+)*|[IVXL]+|[A-Z])[.)]?\s+)?"
    r"(nomenclature|notations?|list\s+of\s+(?:symbols|notations?|abbreviations|acronyms)(?:\s+and\s+\w+)?"
    r"|symbols(?:\s+and\s+(?:abbreviations|acronyms|notations?|units))?|(?:list\s+of\s+)?abbreviations(?:\s+and\s+(?:acronyms|symbols))?"
    r"|acronyms(?:\s+and\s+abbreviations)?|glossary\s+of\s+(?:symbols|terms|abbreviations)|principal\s+(?:symbols|notation)"
    r"|Main Symbols(?:Instructions|Table)?|Symbol Explanation|Symbol Table|Symbols and Abbreviations|Symbols and Abbreviations|Abbreviation(?:Table|Instructions)?|Abbreviation(?:Table|Instructions)?|Abbreviation(?:Table)?)"
    r"\s*(?:\(continued\)|（Continue）)?\s*[.:：]?\s*$",
    re.IGNORECASE,
)
ABBREVIATION_HEADING_RE = re.compile(r"abbreviation|acronym|Thumbnail|Abbreviation", re.IGNORECASE)
# Group name in the symbol table（A single line，Not specified）
GROUP_RE = re.compile(
    r"^(?:greek(?:\s+(?:symbols|letters|characters))?|roman(?:\s+(?:symbols|letters))?|latin(?:\s+(?:symbols|letters))?"
    r"|english(?:\s+symbols)?|symbols|other\s+symbols|special\s+(?:symbols|characters)|sub-?scripts?|super-?scripts?"
    r"|acronyms|abbreviations|operators|accents|dimensionless\s+(?:numbers|groups|parameters)|constants|variables"
    r"|indices|units)\s*[:.]?$",
    re.IGNORECASE,
)
SEPARATOR_CHARS = frozenset("=≡—–−:-")
# The space between the symbol and the explanation：Words that are wider than [specified width]
GAP_EM = 0.8
# The empty space on either side of the delimiter：Words that are wider than [specified width]（"=""—"Not adjacent to other characters"）
SEPARATOR_SPACE_EM = 0.12
# Two-column gutter：Words that are wider than [specified width]，Falling on a wide block 35%–65%
COLUMN_GAP_EM = 2.0
COLUMN_BAND = (0.35, 0.65)
ALIGN = 4.0
ALIGN_SHARE = 0.7
MIN_ENTRIES = 3
# This is the largest block of text, with the most characters in it
SYMBOL_MAX_SHARE = 0.45
SYMBOL_MAX_CHARS = 24
# Explain line breaks：The distance between this line and the previous line should not exceed this many lines in height
WRAP_GAP_LINES = 1.9
# Once the symbol table has been recognized，I've also tried starting with the longest versions（Index across pages，No title）
CONTINUE_PAGES = 6
CANDIDATE_TYPES = frozenset({"text", "table", "list", ""})
STOP_ROLES = frozenset({"heading", "title", "document_title", "section_title", "paragraph_title", "doc_title", "metadata",
                        "reference_entry", "references"})
SKIP_ROLES = frozenset({"header", "footer", "page_header", "page_footer", "page_number", "footnote", "table_footnote",
                        "image_footnote", "caption", "figure_caption", "table_caption", "image_caption",
                        "aside_text", "formula", "image", "seal", "toc", "table_of_contents"})
KEEP_TRANSLATE_REASON = "symbol_entry"
MATH_KEEP_REASON = "math_in_description"

# Unit：m,kg/m³,m/s²,J/(kg·K),W/m2-K,in-lb,deg,knots,%,nondimensional……（After taking sub- and superscripted normal characters, it is better than）
_UNIT_ATOM = (
    r"(?:nondimensional|non-dimensional|dimensionless|unitless|degrees?|degs?|radians?|rad|seconds?|secs?|sec|min|hrs?|hours?|"
    r"knots?|kts|feet|ft|inch(?:es)?|in\.?|lbf|lbm|lbs?|psia|psig|psi|psf|slugs?|mph|rpm|percent|Btu|BTU|hp|dB|eV|"
    r"kcal|cal|kmol|mol|ohms?|Ω|[kMGm]?Pa|bar|atm|torr|[kMm]?J|[kMm]?W|[kM]?N|[kMm]?V|mA|A|[kMG]?Hz|K|°[CFR]|°|%|"
    r"[kmcμµn]?m|[km]?g|[mμµ]?s|m?L|g0|day|days|yr|years?)"
)
_UNIT_EXP = r"(?:\^?\s?[-−]?\d|[⁻]?[²³¹⁰⁴⁵⁶⁷⁸⁹]+)?"
_UNIT_TERM = rf"\(?\s*(?:1\s*/\s*)?{_UNIT_ATOM}{_UNIT_EXP}\s*\)?"
UNIT_RE = re.compile(rf"^{_UNIT_TERM}(?:\s*[/·⋅\-*×.]?\s*{_UNIT_TERM})*$")
BRACKET_UNIT_RE = re.compile(rf"^[(\[]\s*({_UNIT_TERM}(?:\s*[/·⋅\-*×.]?\s*{_UNIT_TERM})*)\s*[)\]]$")
_MATH_CHARS = set("=^_∞∂∑∏∫√±×·⋅<>≤≥≈∝∇∆Δ")
_WORD_RE = re.compile(r"[A-Za-zÀ-ɏ]{3,}")
_SLASH_MATH_RE = re.compile(r"(?:^|[^A-Za-z])[A-Za-z]?\d*\s*/|/\s*\(?[A-Za-z]?\d*(?:[^A-Za-z]|$)")


@dataclass
class _Ch:
    c: str
    x0: float
    x1: float
    span: _toc._Span
    index: int
    script: bool = False


@dataclass
class _ParsedRow:
    kind: str  # entry / continuation / group / bad
    chars: list[_Ch]
    symbol: list[_Ch] = field(default_factory=list)
    separator: _Ch | None = None
    description: list[_Ch] = field(default_factory=list)
    mode: str = ""  # separator / gap / inline
    size: float = 0.0
    y: float = 0.0
    line_height: float = 0.0
    column: int = 0

    @property
    def x0(self) -> float:
        return self.chars[0].x0 if self.chars else 0.0

    @property
    def description_x0(self) -> float | None:
        return self.description[0].x0 if self.description else None


@dataclass
class SymbolEntry:
    kind: str
    symbol: str = ""
    symbol_box: list[float] | None = None
    separator: str = ""
    separator_box: list[float] | None = None
    description: str = ""
    description_lines: list[dict] = field(default_factory=list)
    unit: str = ""
    unit_boxes: list[list[float]] = field(default_factory=list)
    formula: str = ""
    formula_boxes: list[list[float]] = field(default_factory=list)
    keep_reason: str = ""
    right_limit: float = 0.0
    mode: str = ""
    rows: list[_ParsedRow] = field(default_factory=list)
    source_text: str = ""

    @property
    def bbox(self) -> list[float]:
        boxes = [line["bbox"] for line in self.description_lines] or [b for b in (self.symbol_box,) if b]
        return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def _median(values, default: float = 0.0) -> float:
    values = [value for value in values if value]
    return statistics.median(values) if values else default


def _row_chars(line: _toc._Line, median_size: float) -> list[_Ch]:
    chars: list[_Ch] = []
    for span in line.spans:
        script = median_size > 0 and span.size < median_size * _toc.SCRIPT_SIZE_RATIO
        if len(span.chars) == len(span.text) and span.chars:
            chars.extend(_Ch(c, x0, x1, span, index, script) for index, (c, x0, x1) in enumerate(span.chars))
        else:
            width, count = span.x1 - span.x0, max(1, len(span.text))
            chars.extend(_Ch(c, span.x0 + width * i / count, span.x0 + width * (i + 1) / count, span, i, script)
                         for i, c in enumerate(span.text))
    chars.sort(key=lambda ch: (ch.x0, ch.x1))
    return chars


def _visible(chars: list[_Ch]) -> list[_Ch]:
    return [ch for ch in chars if ch.c.strip()]


def _text(chars: list[_Ch], size: float) -> str:
    out: list[str] = []
    previous: _Ch | None = None
    for ch in chars:
        if not ch.c.strip():
            if out and out[-1] != " ":
                out.append(" ")
            previous = None
            continue
        if previous is not None and ch.x0 - previous.x1 > 0.2 * size and out and out[-1] != " ":
            out.append(" ")
        out.append(ch.c)
        previous = ch
    return _toc._clean("".join(out))


def _box(chars: list[_Ch]) -> list[float]:
    visible = _visible(chars) or chars
    return [round(min(ch.x0 for ch in visible), 2), round(min(ch.span.y0 for ch in visible), 2),
            round(max(ch.x1 for ch in visible), 2), round(max(ch.span.y1 for ch in visible), 2)]


def _pieces(chars: list[_Ch]) -> list[_toc._Span]:
    """Divide a paragraph into smaller segments based on the original text（The position of the text within the box），To: ``_title_line`` Define the frame and baseline."""
    pieces: list[_toc._Span] = []
    group: list[_Ch] = []

    def flush() -> None:
        if group:
            span = group[0].span
            piece = _toc._slice(span, min(ch.index for ch in group), max(ch.index for ch in group) + 1)
            if piece is not None:
                pieces.append(piece)
            group.clear()

    for ch in chars:
        if not ch.c.strip():
            continue
        if group and (ch.span is not group[-1].span or ch.index != group[-1].index + 1):
            flush()
        group.append(ch)
    flush()
    return pieces


def _description_line(chars: list[_Ch]) -> dict | None:
    pieces = [piece for piece in _pieces(chars) if piece.text.strip()]
    if not pieces:
        return None
    line = _toc._title_line(pieces)
    # Specify the font size and baseline for each line（Subscripts and superscripts are not counted）
    normal = [piece for piece in pieces if not any(ch.script for ch in chars if ch.span is piece)] or pieces
    line["size"] = round(_median([piece.size for piece in normal], line["size"]), 2)
    line["baseline"] = round(max((piece.baseline for piece in normal), default=line["baseline"]) or line["baseline"], 2)
    line["text"] = _text(chars, line["size"] or 10.0)
    return line


# ---- How to read this line? -------------------------------------------------------------------------------------------------------

def _gaps(chars: list[_Ch]) -> list[tuple[int, float]]:
    """The space between two adjacent, visible characters：（The position of the second character，How wide is the space?）."""
    visible = [index for index, ch in enumerate(chars) if ch.c.strip()]
    return [(b, chars[b].x0 - chars[a].x1) for a, b in zip(visible, visible[1:])]


def _parse_row(chars: list[_Ch], size: float, *, width: float, inline: bool) -> _ParsedRow:
    row = _ParsedRow(kind="bad", chars=chars, size=size)
    visible = [index for index, ch in enumerate(chars) if ch.c.strip()]
    if not visible:
        return row
    chars = chars[visible[0]:visible[-1] + 1]
    row.chars = chars
    gaps = _gaps(chars)
    big = next((index for index, gap in gaps if gap >= GAP_EM * size), None)
    separator = None
    limit = big if big is not None else len(chars)
    for index in range(1, len(chars)):
        if index > limit + 1:
            break  # The separator should be placed in the first blank space after the symbol（Or even earlier），In the instructions, the "="Not included"
        ch = chars[index]
        if ch.c not in SEPARATOR_CHARS or ch.script:
            continue
        before = next((other for other in reversed(chars[:index]) if other.c.strip()), None)
        after = next((other for other in chars[index + 1:] if other.c.strip()), None)
        if before is None or after is None:
            break
        spaced_before = ch.x0 - before.x1 >= SEPARATOR_SPACE_EM * size or not chars[index - 1].c.strip()
        spaced_after = after.x0 - ch.x1 >= SEPARATOR_SPACE_EM * size or not chars[index + 1].c.strip()
        if ch.c == ":":
            ok = spaced_after
        elif ch.c == "-":
            ok = spaced_before and spaced_after and after.x0 - ch.x1 >= 0.4 * size
        else:
            ok = spaced_before and spaced_after
        if ok:
            separator = index
            break
    if separator is not None and (big is None or separator <= big + 1):
        row.symbol, row.separator, row.description = chars[:separator], chars[separator], chars[separator + 1:]
        row.mode = "separator"
    elif big is not None:
        row.symbol, row.description = chars[:big], chars[big:]
        row.mode = "gap"
    elif inline:
        space = next((index for index, ch in enumerate(chars) if not ch.c.strip()), None)
        if space is None:
            gap = next((index for index, gap in gaps if gap >= 0.2 * size), None)
            space = gap
        if space is not None:
            row.symbol, row.description = chars[:space], chars[space:]
            row.mode = "inline"
    if row.mode:
        symbol, description = _visible(row.symbol), _visible(row.description)
        symbol_width = (symbol[-1].x1 - symbol[0].x0) if symbol else 0.0
        if (symbol and description and len(symbol) <= SYMBOL_MAX_CHARS and symbol_width <= SYMBOL_MAX_SHARE * width
                and any(ch.c.isalnum() for ch in description)):
            row.description = row.description[next(i for i, ch in enumerate(row.description) if ch.c.strip()):]
            row.kind = "entry"
            return row
        row.symbol, row.separator, row.description, row.mode = [], None, [], ""
    return row


def _inline_ok(row: _ParsedRow) -> bool:
    """The abbreviation list is separated by a single space：Abbreviations（Two or more uppercase letters or numbers，It doesn't start with a lowercase letter），Instructions should begin with a letter."""
    symbol = "".join(ch.c for ch in _visible(row.symbol))
    upper = sum(1 for c in symbol if c.isupper() or c.isdigit())
    return upper >= 2 and not symbol[:1].islower() and row.description_x0 is not None


def _aligned_share(values: list[float]) -> tuple[float, float]:
    if not values:
        return 0.0, 0.0
    best = max(values, key=lambda value: sum(1 for other in values if abs(other - value) <= ALIGN))
    return sum(1 for other in values if abs(other - best) <= ALIGN) / len(values), best


# ---- One（One column）How to read ----------------------------------------------------------------------------------------------

def _column_cut(rows: list[list[_Ch]], sizes: list[float], x0: float, x1: float) -> float | None:
    """Two-column symbol table：There is a large gap, with no text spanning across, in the middle of the block, extending for more than three lines."""
    width = x1 - x0
    if width <= 0:
        return None
    candidates: list[tuple[float, float]] = []
    per_row: list[list[tuple[float, float]]] = []
    for chars, size in zip(rows, sizes):
        visible = _visible(chars)
        gaps = [(a.x1, b.x0) for a, b in zip(visible, visible[1:]) if b.x0 - a.x1 >= COLUMN_GAP_EM * size]
        gaps = [(left, right) for left, right in gaps
                if x0 + width * COLUMN_BAND[0] <= (left + right) / 2 <= x0 + width * COLUMN_BAND[1]]
        per_row.append(gaps)
        candidates.extend(gaps)
    best, best_count = None, 0
    for left, right in candidates:
        x = (left + right) / 2
        count = sum(1 for gaps in per_row if any(a <= x <= b for a, b in gaps))
        if count > best_count:
            best, best_count = x, count
    if best is None or best_count < MIN_ENTRIES or best_count * 5 < len(rows) * 2:
        return None
    for chars in rows:
        if any(ch.x0 < best < ch.x1 for ch in _visible(chars)):
            return None
    return best


def _parse_rows(lines: list[_toc._Line], region: list[float], *, inline: bool) -> list[_ParsedRow]:
    sizes_all = sorted(span.size for line in lines for span in line.spans)
    median_size = sizes_all[len(sizes_all) // 2] if sizes_all else 0.0
    rows_chars = [_row_chars(line, median_size) for line in lines]
    sizes = [_median([ch.span.size for ch in chars if ch.c.strip() and not ch.script], median_size) or median_size
             for chars in rows_chars]
    x0, x1 = float(region[0]), float(region[2])
    cut = _column_cut(rows_chars, sizes, x0, x1)
    columns = [(x0, x1)] if cut is None else [(x0, cut), (cut, x1)]
    parsed: list[_ParsedRow] = []
    for column_index, (left, right) in enumerate(columns):
        for line, chars, size in zip(lines, rows_chars, sizes):
            part = [ch for ch in chars if left <= (ch.x0 + ch.x1) / 2 < right] if cut is not None else chars
            if not _visible(part):
                continue
            row = _parse_row(part, size, width=right - left, inline=inline)
            row.y = line.y
            boxes = [ch.span for ch in _visible(part)]
            row.line_height = max(span.y1 for span in boxes) - min(span.y0 for span in boxes)
            row.column = column_index
            parsed.append(row)
    return parsed, columns


def _classify(rows: list[_ParsedRow], *, inline_allowed: bool) -> str:
    """What kind of material is this?（separator / gap / inline）Where are the symbol column and the description column?，Change each line to entry / continuation / group / bad.
    I can't identify this empty string."""
    entries = [row for row in rows if row.kind == "entry"]
    if len(entries) < MIN_ENTRIES:
        return ""
    modes = [row.mode for row in entries]
    mode = max(("separator", "gap", "inline"), key=modes.count)
    if mode == "inline" and not inline_allowed:
        return ""
    for column in sorted({row.column for row in rows}):
        column_rows = [row for row in rows if row.column == column]
        column_entries = [row for row in column_rows if row.kind == "entry"]
        if not column_entries:
            continue
        symbol_share, symbol_x = _aligned_share([row.x0 for row in column_entries])
        if mode == "separator":
            share, _sep_x = _aligned_share([row.separator.x0 for row in column_entries if row.separator is not None])
            share = share * sum(1 for row in column_entries if row.mode == "separator") / len(column_entries)
        elif mode == "gap":
            share, _desc_x = _aligned_share([row.description_x0 for row in column_entries if row.description_x0 is not None])
        else:
            share = sum(1 for row in column_entries if _inline_ok(row)) / len(column_entries)
        if symbol_share < ALIGN_SHARE or share < ALIGN_SHARE:
            return ""
        _desc_share, desc_x = _aligned_share([row.description_x0 for row in column_entries if row.description_x0 is not None])
        previous: _ParsedRow | None = None
        for row in column_rows:
            wraps = (previous is not None and previous.kind in ("entry", "continuation")
                     and abs(row.y - previous.y) <= WRAP_GAP_LINES * max(previous.line_height, row.line_height, 1.0)
                     and row.x0 > symbol_x + ALIGN
                     and (abs(row.x0 - _description_start(previous)) <= ALIGN or abs(row.x0 - desc_x) <= ALIGN))
            if wraps:
                row.kind, row.description, row.symbol, row.separator = "continuation", row.chars, [], None
            elif row.kind == "entry" and abs(row.x0 - symbol_x) <= ALIGN and (row.mode == mode or row.mode == "separator"):
                if mode == "inline" and not _inline_ok(row):
                    row.kind = "bad"
            elif abs(row.x0 - symbol_x) <= ALIGN and GROUP_RE.match(_text(row.chars, row.size)):
                row.kind, row.description, row.symbol, row.separator = "group", row.chars, [], None
            elif len(_visible(row.chars)) <= 3 and abs(row.x0 - symbol_x) > ALIGN and abs(row.x0 - desc_x) > ALIGN:
                row.kind = "noise"  # The following few words:（In the publisher's logo, the "123」、Misaligned subscripts and superscripts）：Not included，Also, nothing happened
            else:
                row.kind = "bad"
            previous = row if row.kind not in ("bad", "noise") else previous if row.kind == "noise" else None
    return mode


def _description_start(row: _ParsedRow) -> float:
    return row.description_x0 if row.description_x0 is not None else row.x0


# ---- Units and formulas in the instructions ----------------------------------------------------------------------------------------------

def _is_unit(text: str) -> bool:
    text = text.strip()
    return bool(text) and len(text) <= 24 and bool(UNIT_RE.match(text))


def _is_math(chars: list[_Ch]) -> bool:
    visible = _visible(chars)
    if not visible:
        return False
    text = "".join(ch.c for ch in visible)
    if any(ch.script for ch in visible) or any(c in _MATH_CHARS for c in text):
        return True
    spaced = " ".join(ch.c if ch.c.strip() else " " for ch in chars)
    if "/" in text and _SLASH_MATH_RE.search(text):
        return True
    return bool(re.search(r"[A-Za-z]", text)) and not _WORD_RE.search(spaced.replace(" ", ""))


def _is_formula(chars: list[_Ch]) -> bool:
    """Instructions on formulas that can be kept in the original image：Like a formula，And also（Anything other than superscripts and subscripts）Words with more than three letters（"for a rectangular duct"This kind of indirect communication doesn't count."）."""
    if not _is_math(chars):
        return False
    normal = "".join(ch.c if ch.c.strip() and not ch.script else " " for ch in chars)
    return not _WORD_RE.search(normal)


def _segments(chars: list[_Ch]) -> list[tuple[int, int]]:
    """Instructions: Divide the text into segments using commas or semicolons, not within parentheses：（Introduction，Conclusion）Subscript，No commas."""
    out: list[tuple[int, int]] = []
    depth, start = 0, 0
    for index, ch in enumerate(chars):
        if ch.c in "([{":
            depth += 1
        elif ch.c in ")]}":
            depth = max(0, depth - 1)
        elif ch.c in ",;" and depth == 0:
            out.append((start, index))
            start = index + 1
    out.append((start, len(chars)))
    return out


def _split_description(entry: SymbolEntry, rows: list[tuple[_ParsedRow, list[_Ch]]]) -> None:
    """The words in the description（Inter-office）Divide into：Instructions for replacement（desc）、Units or formulas at the end of a row（unit，Original diagram）、The formula at the beginning（formula，Original diagram）.
    Keep the commas separating them in the original image."""
    flat: list[tuple[int, _Ch]] = [(row_index, ch) for row_index, (_row, chars) in enumerate(rows) for ch in chars]
    chars = [ch for _r, ch in flat]
    kinds = ["desc"] * len(flat)
    if entry.kind == KIND_SYMBOL and chars:
        segments = _segments(chars)
        lo, hi = 0, len(segments)
        tail_start = len(chars)
        # The units at the end of the line are in parentheses: «Capsule diameter [m]""Rotor thrust (lb)"
        last_text = _text(chars[segments[-1][0]:segments[-1][1]], 10.0)
        bracket = re.search(r"[(\[][^()\[\]]*[)\]]\s*$", last_text)
        if bracket and BRACKET_UNIT_RE.match(bracket.group(0).strip()):
            open_index = max(i for i, ch in enumerate(chars) if ch.c in "([")
            if any(ch.c.isalpha() for ch in chars[:open_index]):
                tail_start = open_index
        while tail_start == len(chars) and hi - lo > 1:
            start, end = segments[hi - 1]
            piece = chars[start:end]
            if not (_is_unit(_text(piece, 10.0)) or _is_formula(piece)):
                break
            hi -= 1
            # The previous step also involved units or formulas（"1/2ρV², Pa"）Then, leave it
            while hi - lo > 1 and (_is_unit(_text(chars[segments[hi - 1][0]:segments[hi - 1][1]], 10.0))
                                   or _is_formula(chars[segments[hi - 1][0]:segments[hi - 1][1]])):
                hi -= 1
            tail_start = segments[hi][0] - 1  # Keep the image as it is, starting from the comma
        head_end = 0
        while hi - lo > 1 and _is_formula(chars[segments[lo][0]:segments[lo][1]]):
            lo += 1
            head_end = segments[lo][0]  # Up to and including the comma
        for index in range(len(chars)):
            if index >= tail_start:
                kinds[index] = "unit"
            elif index < head_end:
                kinds[index] = "formula"
        unit_chars = [ch for ch, kind in zip(chars, kinds) if kind == "unit"]
        while unit_chars and (unit_chars[0].c in ",;" or not unit_chars[0].c.strip()):
            unit_chars = unit_chars[1:]
        entry.unit = _text(unit_chars, 10.0)
        formula_chars = [ch for ch, kind in zip(chars, kinds) if kind == "formula"]
        while formula_chars and (formula_chars[-1].c in ",;" or not formula_chars[-1].c.strip()):
            formula_chars = formula_chars[:-1]
        entry.formula = _text(formula_chars, 10.0)
        middle = [ch for ch, kind in zip(chars, kinds) if kind == "desc"]
        if _is_math(middle) or sum(1 for ch in middle if ch.c.isalpha()) < 2:
            # The formula is placed in the middle（Superscripts and subscripts, operators）Or, there are no more words left：Preserve the original text in its entirety
            entry.keep_reason = MATH_KEEP_REASON
    for row_index in range(len(rows)):
        mine = [(ch, kind) for (r, ch), kind in zip(flat, kinds) if r == row_index]
        desc = [ch for ch, kind in mine if kind == "desc"]
        while desc and (not desc[-1].c.strip() or desc[-1].c in ",;"):
            desc = desc[:-1]
        while desc and not desc[0].c.strip():
            desc = desc[1:]
        line = _description_line(desc) if _visible(desc) else None
        if line is not None:
            entry.description_lines.append(line)
        for kind, target in (("unit", entry.unit_boxes), ("formula", entry.formula_boxes)):
            kept = [ch for ch, k in mine if k == kind and ch.c.strip() and ch.c not in ",;"]
            if kept:
                target.append(_box(kept))
    entry.description = _toc._clean(" ".join(line["text"] for line in entry.description_lines))


def _build_entries(rows: list[_ParsedRow], mode: str, columns: list[tuple[float, float]]) -> list[SymbolEntry]:
    entries: list[SymbolEntry] = []
    current: list[_ParsedRow] = []

    def flush() -> None:
        if not current:
            return
        head = current[0]
        entry = SymbolEntry(kind=KIND_GROUP if head.kind == "group" else KIND_SYMBOL, mode=mode, rows=list(current))
        size = head.size or 10.0
        if head.kind == "entry":
            entry.symbol = _text(head.symbol, size)
            entry.symbol_box = _box(head.symbol)
            if head.separator is not None:
                entry.separator = head.separator.c
                entry.separator_box = _box([head.separator])
        parts = [(row, row.description) for row in current]
        _split_description(entry, parts)
        entry.right_limit = round(columns[head.column][1] if len(columns) > 1 else columns[0][1], 2)
        entry.source_text = " ".join(_text(row.chars, row.size or size) for row in current)
        if entry.description_lines:
            entries.append(entry)
        current.clear()

    for row in rows:
        if row.kind in ("entry", "group"):
            flush()
            current.append(row)
        elif row.kind == "continuation" and current:
            current.append(row)
        else:
            flush()
    flush()
    return entries


# ---- One page ------------------------------------------------------------------------------------------------------------

def _roles(block: dict) -> set[str]:
    return {str(block.get(key) or "").strip().lower() for key in ("structure_role", "sub_type", "layout_role")}


def _block_text(block: dict) -> str:
    content = block.get("content") if isinstance(block.get("content"), dict) else {}
    return " ".join(str(content.get("text") or block.get("text") or "").split())


def heading_text(block: dict) -> str:
    """This is the title of the symbol table, and it will return the title string，This is not a return to an empty string."""
    text = _block_text(block)
    return text if text and len(text) <= 60 and HEADING_RE.match(text) else ""


def _stops(block: dict) -> bool:
    """The next section begins：Title, References Section（"REFERENCES"Often marked as" metadata）."""
    metadata = block.get("metadata") if isinstance(block.get("metadata"), dict) else {}
    return bool(_roles(block) & STOP_ROLES) or bool(metadata.get("reference_section_heading"))


def _candidate(block: dict) -> bool:
    if str(block.get("structure_role") or "") in (ENTRY_STRUCTURE_ROLE, *_toc.SPLIT_STRUCTURE_ROLES):
        return False
    if str(block.get("type") or "text").lower() not in CANDIDATE_TYPES:
        return False
    return not (_roles(block) & SKIP_ROLES) and len(block.get("bbox") or []) == 4


def _inside(span: _toc._Span, boxes: list[list[float]]) -> bool:
    cx, cy = (span.x0 + span.x1) / 2, (span.y0 + span.y1) / 2
    return any(box[0] - 2 <= cx <= box[2] + 2 and box[1] - 2 <= cy <= box[3] + 2 for box in boxes)


@dataclass
class PageSplit:
    entries: list[SymbolEntry]
    blocks: list[dict]  # The removed block
    region: list[float]
    mode: str
    heading: str
    continued: bool = False  # Continuing with the symbol table from the previous page（Beginning of this page，No title）


def split_symbol_region(pdf_page, blocks: list[dict], *, heading: str) -> PageSplit | None:
    """Read these sections（Candidate blocks following the symbol table title）：Identify the items and sections that need to be removed，Unable to recognize the return None."""
    boxes = [[float(v) for v in block["bbox"]] for block in blocks]
    if not boxes:
        return None
    region = [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]
    spans = [span for span in _toc._spans_in(pdf_page, region) if _inside(span, boxes)]
    if not spans:
        return None
    lines = _toc._visual_lines(spans)
    region[0] = min(region[0], min(span.x0 for span in spans))
    region[2] = max(region[2], max(span.x1 for span in spans))
    inline = bool(ABBREVIATION_HEADING_RE.search(heading))
    rows, columns = _parse_rows(lines, region, inline=inline)
    mode = _classify(rows, inline_allowed=inline)
    if not mode:
        return None
    # One of the pieces had an unfamiliar brand，This entire piece is immobile；The item extends to the immovable block，That one too, please don't（Repeatedly, but without any change）
    owner = [[index for index, box in enumerate(boxes)
              if any(box[0] - 2 <= (ch.x0 + ch.x1) / 2 <= box[2] + 2 and box[1] - 2 <= (ch.span.y0 + ch.span.y1) / 2 <= box[3] + 2
                     for ch in _visible(row.chars))] for row in rows]
    rejected = {index for row, owners in zip(rows, owner) if row.kind == "bad" for index in owners}
    entries = _build_entries(rows, mode, columns)
    while True:
        bad_entries = [entry for entry in entries
                       if any(index in rejected for row in entry.rows for index in owner[rows.index(row)])]
        if not bad_entries:
            break
        for entry in bad_entries:
            for row in entry.rows:
                rejected.update(owner[rows.index(row)])
        entries = [entry for entry in entries if entry not in bad_entries]
    accepted = [block for index, block in enumerate(blocks) if index not in rejected
                and any(index in owner[rows.index(row)] for entry in entries for row in entry.rows)]
    if sum(1 for entry in entries if entry.kind == KIND_SYMBOL) < MIN_ENTRIES or not accepted:
        return None
    return PageSplit(entries=entries, blocks=accepted, region=[round(v, 2) for v in region], mode=mode, heading=heading)


def _policy(parent: dict, keep: bool) -> dict:
    policy = dict(parent.get("policy") or {})
    reason = str(policy.get("translate_reason") or "")
    if policy.get("translate") is False and not reason.startswith("provider_non_text"):
        return policy  # The reason for not translating it is:（References……）As before, no changes
    if keep:
        policy.update(translate=False, translate_reason=MATH_KEEP_REASON)
    else:
        policy.update(translate=True, translate_reason=KEEP_TRANSLATE_REASON)
    return policy


def _entry_block(parent: dict, entry: SymbolEntry, split: PageSplit, parent_ids: list[str]) -> dict:
    block = copy.deepcopy({key: value for key, value in parent.items() if key not in ("lines", "segments", "content", "text")})
    box = [round(v, 2) for v in entry.bbox]
    text = entry.description
    block.update(
        type="text",
        bbox=box,
        text=text,
        sub_type="nomenclature",
        layout_role="list_item",
        semantic_role="unknown",
        structure_role=ENTRY_STRUCTURE_ROLE,
        block_class="body",
        geometry={"bbox": list(box)},
        lines=[{"bbox": list(line["bbox"]), "bbox_precision": "provider_layout",
                "spans": [{"type": "text", "raw_type": ENTRY_STRUCTURE_ROLE, "text": line["text"], "bbox": list(line["bbox"]),
                           "score": None, "bbox_precision": "line"}]} for line in entry.description_lines],
        segments=[{"type": "text", "raw_type": ENTRY_STRUCTURE_ROLE, "text": text, "bbox": list(box), "score": None,
                   "bbox_precision": "line"}],
        content={"kind": "text", "text": text, "line_texts": [line["text"] for line in entry.description_lines]},
        policy=_policy(parent, bool(entry.keep_reason)),
    )
    block["tags"] = ["nomenclature", ENTRY_STRUCTURE_ROLE]
    metadata = {key: value for key, value in dict(block.get("metadata") or {}).items()
                if not key.startswith(("symbol_entry_", "symbol_split_", "fixed_translation"))}
    metadata.update(
        symbol_entry_kind=entry.kind,
        symbol_entry_mode=entry.mode,
        symbol_entry_symbol=entry.symbol,
        symbol_entry_symbol_bbox=entry.symbol_box,
        symbol_entry_separator=entry.separator,
        symbol_entry_separator_bbox=entry.separator_box,
        # Instructions for replacement（Formulas without units and headings/footers）Highlight only the words that are explicitly described in each line：{bbox, baseline, size, text}
        symbol_entry_description=entry.description,
        symbol_entry_description_lines=[dict(line) for line in entry.description_lines],
        symbol_entry_unit=entry.unit,
        symbol_entry_unit_bboxes=[list(b) for b in entry.unit_boxes],
        symbol_entry_formula=entry.formula,
        symbol_entry_formula_bboxes=[list(b) for b in entry.formula_boxes],
        symbol_entry_line_count=len(entry.rows),
        # The translation should be no more than [maximum length]（The right side of this column）：Use this when there are no remaining characters on the right
        symbol_entry_right_limit=entry.right_limit,
        symbol_entry_keep_original=bool(entry.keep_reason),
        symbol_entry_keep_reason=entry.keep_reason,
        symbol_entry_source_text=entry.source_text,
        symbol_entry_heading=split.heading,
        symbol_split_parent_block_id=parent_ids[0] if parent_ids else "",
        symbol_split_parent_block_ids=list(parent_ids),
        symbol_split_parent_bbox=list(split.region),
        structure_role=ENTRY_STRUCTURE_ROLE,
        layout_role="list_item",
        semantic_role="unknown",
    )
    if entry.kind == KIND_SYMBOL and not entry.keep_reason:
        # The glossary, which is also a key part of this book's terminology, is provided below（Translation package workflow/fixed_translations.py Receive）：Explain the original text → Translation:，The unit is not included
        metadata["fixed_translation_term_source"] = entry.description
    block["metadata"] = metadata
    return block


def _page_split(pdf_page, blocks: list[dict], start: int, heading: str) -> PageSplit | None:
    candidates: list[dict] = []
    for block in blocks[start:]:
        if GROUP_RE.match(_block_text(block)) and not heading_text(block):
            # "Greek""Subscripts"These group names have been... OCR Mark as subheadings：Count it in too（Read as a group name: One）
            candidates.append(block)
            continue
        if _stops(block) or heading_text(block):
            break
        if _candidate(block):
            candidates.append(block)
    if not candidates:
        return None
    return split_symbol_region(pdf_page, candidates, heading=heading)


def split_symbol_blocks_with_text_layer(document: dict, pdf) -> int:
    """Break down each page's symbol table into smaller, text-layer-based entries，I managed to retrieve a few. The coordinates are already... PDF The dot."""
    total = 0
    pages = document.get("pages") or []
    continue_heading, continue_left = "", 0
    for page_index, page in enumerate(pages):
        if page_index >= len(pdf):
            break
        blocks = page.get("blocks") or []
        splits: list[PageSplit] = []
        starts: list[tuple[int, str]] = [(index + 1, heading_text(block)) for index, block in enumerate(blocks) if heading_text(block)]
        continued = bool(continue_heading and continue_left > 0)
        if continued:
            # Previous page: Recognized the symbol table：Beginning of this page（Before the first heading）Let's try it once（The table of contents does not have a title）
            starts.insert(0, (0, continue_heading))
        for start, heading in starts:
            split = _page_split(pdf[page_index], blocks, start, heading)
            if split is not None and not any(block is other for done in splits for block in split.blocks for other in done.blocks):
                split.continued = continued and start == 0
                splits.append(split)
        if not splits:
            continue_heading, continue_left = "", 0
            continue
        from_heading = any(not split.continued for split in splits)
        continue_heading = splits[-1].heading
        continue_left = CONTINUE_PAGES if from_heading else continue_left - 1
        removed = {id(block) for split in splits for block in split.blocks}
        rebuilt: list[dict] = []
        for block in blocks:
            split = next((split for split in splits if any(block is other for other in split.blocks)), None)
            if split is None:
                rebuilt.append(block)
                continue
            if block is not split.blocks[0]:
                continue
            parent_ids = [str(other.get("block_id") or "") for other in split.blocks]
            rebuilt.extend(_entry_block(block, entry, split, parent_ids) for entry in split.entries)
            total += len(split.entries)
        if len(rebuilt) == len(blocks) and not removed:
            continue
        page["blocks"] = rebuilt
        _renumber(document, page_index, rebuilt, removed_ids={str(b.get("block_id") or "") for s in splits for b in s.blocks})
    return total


def _renumber(document: dict, page_index: int, blocks: list[dict], *, removed_ids: set[str]) -> None:
    """The "block" refers to the position of the "block" on the current page（Just like splitting a category into individual items）；The old number of the removed block remains only on the item ``symbol_split_parent_block_ids`` Inside."""
    renamed: dict[str, str] = {}
    for index, block in enumerate(blocks):
        new_id = f"p{page_index + 1:03d}-b{index:04d}"
        old_id = str(block.get("block_id") or "")
        if block.get("structure_role") != ENTRY_STRUCTURE_ROLE and old_id and old_id != new_id and old_id not in removed_ids:
            renamed[old_id] = new_id
        block["block_id"] = new_id
        block["order"] = index
        block["reading_order"] = index
    if renamed:
        protected = [block["metadata"].pop("symbol_split_parent_block_ids", None) for block in blocks
                     if block.get("structure_role") == ENTRY_STRUCTURE_ROLE]
        parents = [block["metadata"].get("symbol_split_parent_block_id") for block in blocks
                   if block.get("structure_role") == ENTRY_STRUCTURE_ROLE]
        _toc._replace_ids(document, renamed)
        entries = [block for block in blocks if block.get("structure_role") == ENTRY_STRUCTURE_ROLE]
        for block, ids, parent in zip(entries, protected, parents):
            block["metadata"]["symbol_split_parent_block_ids"] = ids
            block["metadata"]["symbol_split_parent_block_id"] = parent


__all__ = [
    "ENTRY_STRUCTURE_ROLE",
    "FRAGMENT_ROLES",
    "HEADING_RE",
    "KIND_GROUP",
    "KIND_SYMBOL",
    "PageSplit",
    "SymbolEntry",
    "heading_text",
    "split_symbol_blocks_with_text_layer",
    "split_symbol_region",
]

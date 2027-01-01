"""Table of Contents - Broken Down：When there is text involved，Take OCR Please provide the entire table of contents, broken down into individual, clearly labeled sections（2026-11-25）.

OCR Turn a single page of a table of contents into a complete block, with each row enclosed in a frame，Translated, the rows of text are aligned to the left, following the back cover（Page numbers are no longer right-aligned, sections are not indented, and chapters are not separated），
The two-page table of contents will also be combined into a continuous set. After breaking it down into individual title blocks,：

- The header of the original book is not present in any of the sections，Keep it on the original image（The text editing engine only modifies the characters within a specific block）；Place the chapter number within the text of the item and then redraw it；
- Each title should be translated while maintaining its original position and indentation，The box extends all the way to the front of the page number column，Leave space for the translation；
- Each is a separate, short piece（``structure_role = toc_entry``，Not the main content），Not participating in cross-page continuity；
- The item following the page number indicates the page number（``structure_role = toc_page_label``，The frame refers to the position of the page number on the original image），
  "Fixed pagination" refers to the actual page numbers themselves（``metadata.fixed_translation``，Do not send model requests），When formatting, erase the original page numbers and redraw them in their correct positions.
  Many book publishing houses use the same title, layout, page numbers, and even the specific instructions for typesetting，Wiping the title will also erase the page numbers（2026-11-25，
  docs/ops/planning/toc-agent/20261125-Table of Contents Page Number Correction.md）；Follow the dotted line, do not fill in the area，Once it's wiped off, it's gone.

How to read this line?（2026-11-25 Operate with this device 13 This book has undergone a revision，See docs/ops/planning/toc-agent/20261125-Amend item rule.md）：

- Page number：Numbers at the end of the line, Roman numerals，and "1-7""5-35""57.1""S2""A-3"This type of..."；It can be a standalone piece，You can also compare it with the title,
  Line-guided（``. . .``,``....``,``…``,``·``）Written within the same segment（Cut along the position of the character）.
  Reliable page numbers：On the right-hand side（Right-aligned block width 40%），Alternatively, there might be a line guiding you from the front.
  Unstable（阿拉伯 numerals that immediately follow the title, separated only by a space）：I recognize this type of page numbering when it's the most common（A table of contents that does not have page numbers in a single column），
  Once acknowledged, the page numbers will start counting backward，I won't bother rereading it.
- "Leading" refers to the space between a headline and the page number，Remove from the title；Even lines without page numbers should be counted as a separate ending.
- Chapter number：The heading "1""1.2""4-2""A-3""A.""IV."；Also, separate any headings that are attached to paragraphs（By word position）.
- A new project: Where should I start?：Rows with a chapter number,Appendix/Annexure/Chapter/Part（Appendix,Приложение Waiting）The first line,
  The line that is currently being accumulated, which starts further to the left than the original line；Any remaining lines that do not contain page numbers should be treated as headings and broken into multiple lines，Then, save it.

In-place replacement（2026-11-28 User-defined，docs/ops/planning/toc-agent/20261128-User-defined：Replace the table of contents page in-place.md）To find out which words are headings：Each item separately noted
``toc_entry_title_lines``（Highlight each line of the title only：Box, baseline, font size, text）、Chapter number box, label column（"Chapter 1""Annexure I"，
Do not modify, keep the original image）。 The text and boxes in each item should remain as is（Default reordering remains unchanged）. The period at the end of the title（"Summary. . . ."）Incorrect line drawing.

The text layer cannot be read（Scanned document, page numbers reversed, too few entries, many entries lack page numbers）No matter what, things will remain as they are，As before, it's a complete package. The plan is as follows: docs/ops/planning/toc-agent/.

Understand the context（R2，2026-11-28，docs/ops/planning/toc-agent/20261128-R2：Understand the contextagent.md）：``page_draft`` Provide a draft of the proposed rules
（The role of each word number / label / title / leader / page / header / other、Which route should I take?；Even blocks that don't meet the rules are given to candidates），Table of Contents agent Verify pages where the information is unclear；
``apply_toc_context`` Rebuild the item block based on the revised draft（The fields and the ones extracted here are the same，Additionally ``toc_entry_keep_original`` Waiting）. Record individual items separately
Original block of the directory ``toc_split_parent_bbox``，To be used during re-reading.
"""
from __future__ import annotations

import copy
import re
import unicodedata
from dataclasses import dataclass, field

TOC_ROLES = frozenset({"toc", "table_of_contents"})
ENTRY_STRUCTURE_ROLE = "toc_entry"
# Small page numbers：The box indicates the position of the page number on the original image，"Fixed pagination" refers to the actual page numbers themselves，When laying out, erase the original and redraw it in its original place
PAGE_LABEL_STRUCTURE_ROLE = "toc_page_label"
PAGE_LABEL_FIXED_TRANSLATION_SOURCE = "toc_page_label"
SPLIT_STRUCTURE_ROLES = frozenset({ENTRY_STRUCTURE_ROLE, PAGE_LABEL_STRUCTURE_ROLE})
# The segments in a row, according to y Central clustering for visual lines
LINE_Y_TOLERANCE = 3.0
# Superscripts and subscripts：There are so many, and the most, with font sizes less than this middle value 3 One character
SCRIPT_SIZE_RATIO = 0.8
# Page number："12""12a""S2""A-3""1-7""5-35""57.1""16-16.1"，Or Roman numerals
_ARABIC_PAGE = r"(?:[A-Z]{1,2}-?)?\d{1,4}[a-z]?(?:[.\-–]\d{1,4}){0,2}"
_ROMAN_PAGE = (r"(?:(?=[ivxlcdm])m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})"
               r"|(?=[IVXLCDM])M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3}))")
PAGE_TOKEN_RE = re.compile(rf"^(?:{_ARABIC_PAGE}|{_ROMAN_PAGE})$")
ARABIC_PAGE_RE = re.compile(rf"^{_ARABIC_PAGE}$")
PLAIN_PAGE_RE = re.compile(r"^\d{1,4}$")
PAGE_COLUMN_FRACTION = 0.6
# Line-guided：Two or more points（There can be spaces in the middle）
_LEADER_CHARS = r"[.·•…‥⋯∙_・･]"
# Dot and Line：Two or more points；Ellipsis – one is enough（"…"It consists of three points."）
_LEADER_RUN = rf"(?:(?:\s*{_LEADER_CHARS}){{2,}}|\s*[…‥⋯]+)"
LEADER_ONLY_RE = re.compile(rf"^{_LEADER_RUN}\s*$")
# The title at the end of the fragment: + Dot, line, or space + Page number
TRAILING_PAGE_RE = re.compile(
    rf"^(?P<head>.*?)(?P<sep>{_LEADER_RUN}\s*|\s+)(?P<page>{_ARABIC_PAGE}|{_ROMAN_PAGE})\s*$"
)
# The dots and lines at the end of the title（Even with just a few scattered lines, it's considered complete：The scanned text often contains a mix of dots and lines within the text layers-"）
TRAILING_LEADER_RE = re.compile(r"(?:(?:\s*[.·•…‥⋯∙_・･\-–—]){2,}|\s*[…‥⋯]+)\s*$")
# Chapter number：A short number, located on the far left and separated from the following title by a space（"1""1.2""4-2""A-3""A.""IV."）
NUMBER_TOKEN_RE = re.compile(r"^(?:\d{1,3}(?:[.\-–]\d{1,3})*\.?|[A-Z](?:[.\-–]\d{1,3})*\.?|[IVXL]{1,6}\.?)$")
NUMBER_GAP = 4.0  # The letters, Roman numeral chapter number, and title must be at least this far apart（The digital chapter number refers to a single, isolated fragment）
# The chapter number and title should be written in the same section（"10 Using Your …""4-2 Separation …""A-3 Tables"）
JOINED_NUMBER_RE = re.compile(r"^(\s*)(\d{1,3}(?:[.\-–]\d{1,3})*\.?|[A-Z][.\-–]\d{1,3}(?:[.\-–]\d{1,3})*\.?)\s+(\S.*)$")
# These lines, which begin with these words, start a new paragraph（Appendix, Chapter, Section），The word should remain in the title
LABEL_START_RE = re.compile(
    r"^(?:appendix|appendices|annex|annexure|attachment|supplement|chapter|part|приложение|глава|раздел|часть"
    r"|Appendix|Appendix|Appendix)\b",
    re.IGNORECASE,
)
# Tag list："Chapter 1""Annexure I""Part II""Appendix A"（Keywords + Number）. When replacing in-place, the original image remains unchanged（2026-11-28 User-defined），
# Just remember it，Keep the item text as is, along with it
LABEL_PREFIX_RE = re.compile(
    r"^\s*((?i:appendix|annex|annexure|attachment|supplement|chapter|part|приложение|глава|раздел|часть)"
    r"\s*(?:\d{1,3}(?:[.\-–]\d{1,3})*|(?i:(?=[ivxlc])c{0,3}(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3}))|[A-Z])[.:]?)(?=\s|$)"  # Roman numerals are not case-sensitive（The small, uppercase letters read "iV""Xii"）；Letter numbering differentiation："Part a story"Not included"
)
# OCR Missing directory entries（2026-11-29，80c3ad：Chapter 1: The line "that one" does not belong to any blockPreface / Acknowledgements"Text enclosed within a box"）：
# The height of the header and footer blocks, as well as the alignment of page numbers and the directory page numbers, should be within a certain range（±4pt）Text layer and directory
ADJACENT_GAP_LINES = 2.5
PAGE_ALIGN = 4.0
ADJACENT_X_MARGIN = 30.0
ABSORBABLE_ROLES = frozenset({"body", "paragraph", "text", ""})
# This is much longer than the starting point, extending to the left by this amount，This is a new entry
OUTDENT = 8.0
# Page numbers are arranged in a single column：Aligning the page numbers on the left or right side of so many pages（±3pt）
PAGE_COLUMN_SHARE = 0.6
# Header：In this excerpt, from the top of the page, after removing the page numbers, only these words remain
HEADER_BAND = 0.1
HEADER_WORDS = frozenset({"contents", "table of contents", "brief contents", "Table of Contents", "Table of Contents", "Eyes Record", "содержание"})
TITLE_RIGHT_GAP = 6.0
# If there are many small blocks that overlap with other blocks, covering more area than their own, then they should be removed（Keep the original image as is）
LABEL_OVERLAP_SHARE = 0.2
MIN_ENTRIES = 3
# Each page should have a "previous" button（Incorrect page number）
PAGE_DESCENTS_PER = 15
# In the text layer, the emphasis is written as "¨"Add a letter"（"¨o"）：Revert to the previous word
_SPACING_ACCENTS = {"¨": ("̈", "aeiouyAEIOUY"), "´": ("́", "aeiouycnszAEIOUYCNSZ"),
                    "ˆ": ("̂", "aeiouAEIOU"), "˜": ("̃", "anoANO"),
                    "ˇ": ("̌", "cszrnegCSZRNEG"), "˚": ("̊", "auAU")}
_ACCENT_RE = re.compile("([" + "".join(_SPACING_ACCENTS) + r"])\s?([A-Za-z])")


@dataclass
class _Span:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    size: float
    chars: tuple = ()  # For each character（Character，Left，Right）；And text One-to-one correspondence
    baseline: float = 0.0  # Baseline y（Text layer origin）；When using a frame, the bottom edge should be defined
    font: str = ""  # Font Name（When providing context to the model, use different types of bold and italic text，2026-11-28）
    flags: int = 0  # Font logo in the text layer（2 Italic,16 Bold）


@dataclass
class _Line:
    spans: list[_Span]

    @property
    def y(self) -> float:
        return sum((span.y0 + span.y1) / 2 for span in self.spans) / len(self.spans)


@dataclass
class _ParsedLine:
    words: list[_Span]  # Title snippet（Chapter number, page number, and dot-dash notation have been removed）
    number: str = ""
    number_span: _Span | None = None
    page_label: str = ""
    page_span: _Span | None = None
    page_strength: str = ""  # strong：A row on the right, or perhaps just a faint line；weak：Follow the title exactly, with only a single space separating it
    words_with_page: list[_Span] = field(default_factory=list)  # I don't agree weak When referring to the page number, please use this version
    has_leader: bool = False
    starts_label: bool = False
    new_column: bool = False  # The first line of the right-hand column when in a two-column layout：The title with page numbers in the left-hand column ended here
    header: str = ""

    @property
    def page_x0(self) -> float | None:
        return self.page_span.x0 if self.page_span is not None else None

    @property
    def x0(self) -> float | None:
        if self.number_span is not None:
            return self.number_span.x0
        return self.words[0].x0 if self.words else None


@dataclass
class TocEntry:
    title: str
    number: str
    page_label: str
    level: int
    bbox: list[float]  # Text box for the title（It hasn't extended to the page number column yet）
    font_size: float
    line_count: int
    number_x0: float | None = None  # To the left of the chapter number（When there is a chapter number）
    line_boxes: list[list[float]] = field(default_factory=list)  # The boxes in each line of the title（Multi-line titles）
    page_box: list[float] | None = None  # The page number frame（When reading page numbers）
    page_font_size: float | None = None  # Page number font size（When reading page numbers）
    number_box: list[float] | None = None  # The box for chapter number（When there is a chapter number）
    label: str = ""  # Tag list（"Chapter 1"），No time/space
    label_box: list[float] | None = None
    title_only: str = ""  # Remove chapter numbers and labels from the title
    title_lines: list[dict] = field(default_factory=list)  # The title should have each word in a separate line：{bbox, baseline, size, text}
    # Understand the context（R2，2026-11-28）Use：Each paragraph and character in this section（Visual line number，Role，Excerpt）；Role number / label / title / page
    fragments: list[tuple[int, str, "_Span"]] = field(default_factory=list)


@dataclass
class TocPageSplit:
    entries: list[TocEntry] = field(default_factory=list)
    header_lines: list[str] = field(default_factory=list)
    page_column_x0: float | None = None


def _join_accents(text: str) -> str:
    def repl(match: re.Match) -> str:
        mark, letters = _SPACING_ACCENTS[match.group(1)]
        return match.group(2) + mark if match.group(2) in letters else match.group(0)

    return unicodedata.normalize("NFC", _ACCENT_RE.sub(repl, text))


def _clean(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", _join_accents(text or "")).split())


def _spans_in(pdf_page, bbox: list[float]) -> list[_Span]:
    x0, y0, x1, y1 = bbox
    spans = []
    for block in pdf_page.get_text("rawdict").get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                chars = tuple((char.get("c", ""), float(char["bbox"][0]), float(char["bbox"][2]))
                              for char in span.get("chars", []))
                text = "".join(char[0] for char in chars) if chars else span.get("text", "")
                if not text.strip():
                    continue
                sx0, sy0, sx1, sy1 = span["bbox"]
                cx, cy = (sx0 + sx1) / 2, (sy0 + sy1) / 2
                if x0 - 2 <= cx <= x1 + 2 and y0 - 2 <= cy <= y1 + 2:
                    origin = span.get("origin") or (sx0, sy1)
                    spans.append(_Span(text, sx0, sy0, sx1, sy1, float(span.get("size") or 0), chars, float(origin[1]),
                                       str(span.get("font") or ""), int(span.get("flags") or 0)))
    return spans


def _is_script(span: _Span, median_size: float) -> bool:
    """Superscripts and subscripts（H₂⁺ of "2""+"）：The characters are very small, only one or two characters each."""
    return median_size > 0 and span.size < median_size * SCRIPT_SIZE_RATIO and len(span.text.strip()) <= 3


def _visual_lines(spans: list[_Span]) -> list[_Line]:
    sizes = sorted(span.size for span in spans)
    median_size = sizes[len(sizes) // 2] if sizes else 0.0
    scripts = [span for span in spans if _is_script(span, median_size)]
    lines: list[_Line] = []
    for span in sorted((span for span in spans if not _is_script(span, median_size)),
                       key=lambda item: ((item.y0 + item.y1) / 2, item.x0)):
        center = (span.y0 + span.y1) / 2
        if lines and abs(lines[-1].y - center) <= LINE_Y_TOLERANCE:
            lines[-1].spans.append(span)
        else:
            lines.append(_Line([span]))
    # Attach superscripts and subscripts to the nearest row（Previously, it was a standalone operation，It was treated like a directory）；Just as before, maintain your own unique position, regardless of where you are
    for span in scripts:
        center = (span.y0 + span.y1) / 2
        nearest = min(lines, key=lambda line: abs(line.y - center), default=None)
        if nearest is not None and abs(nearest.y - center) <= median_size:
            nearest.spans.append(span)
        else:
            lines.append(_Line([span]))
    lines.sort(key=lambda line: line.y)
    for line in lines:
        line.spans.sort(key=lambda item: item.x0)
    return lines


def _merge_words(spans: list[_Span]) -> list[_Span]:
    """Consecutive segments（Connected characters ﬁ Broken down into individual segments, for example）Form into a single piece，Keep the remaining sections separate."""
    merged: list[_Span] = []
    for span in spans:
        if merged and span.x0 - merged[-1].x1 <= 2.0:
            last = merged[-1]
            chars = last.chars + span.chars if len(last.chars) == len(last.text) and len(span.chars) == len(span.text) else ()
            merged[-1] = _Span(last.text + span.text, last.x0, min(last.y0, span.y0), span.x1, max(last.y1, span.y1),
                               max(last.size, span.size), chars, last.baseline, last.font, last.flags)
        else:
            merged.append(span)
    return merged


def _slice(span: _Span, start: int, end: int) -> _Span | None:
    """In the excerpt [start, end) These words，Calculate the position of the text within the box（If you don't have the exact position, estimate by character count）."""
    text = span.text[start:end]
    if not text.strip():
        return None
    if len(span.chars) == len(span.text):
        chars = span.chars[start:end]
        visible = [char for char in chars if char[0].strip()] or list(chars)
        x0, x1 = min(char[1] for char in visible), max(char[2] for char in visible)
    else:
        chars = ()
        width, count = span.x1 - span.x0, max(1, len(span.text))
        x0, x1 = span.x0 + width * start / count, span.x0 + width * end / count
    return _Span(text, x0, span.y0, x1, span.y1, span.size, tuple(chars), span.baseline, span.font, span.flags)


def _is_header(line: _Line, page_height: float) -> bool:
    if page_height <= 0 or line.y > page_height * HEADER_BAND:
        return False
    words = [_clean(span.text) for span in _merge_words(line.spans)]
    rest = [word for word in words if not PAGE_TOKEN_RE.match(word)]
    return bool(rest) and " ".join(rest).lower() in HEADER_WORDS


def _leaders_from(text: str, start: int) -> int:
    """Which character does the line start from?：The period included in the title（Each dot is separated by a space and is located directly after a letter："Summary. . . ."）Keep it in the title.
    Adjacent to points（"Summary....."）Unable to distinguish，As before, calculate all the lines."""
    if (0 < start < len(text) - 1 and text[start] == "." and (text[start - 1].isalnum() or text[start - 1] in ")]\"'’”")
            and text[start + 1].isspace()):
        return start + 1
    return start


def _strip_trailing_leaders(words: list[_Span]) -> tuple[list[_Span], bool]:
    """Remove the dots and lines after the title：Discard all segments consisting of only lines and points，Cut off the lines and dots at the end of the fragment."""
    words = list(words)
    found = False
    while words and LEADER_ONLY_RE.match(words[-1].text):
        words.pop()
        found = True
    if words:
        match = TRAILING_LEADER_RE.search(words[-1].text)
        if match and LEADER_ONLY_RE.match(re.sub(r"[\-–—]", "", match.group(0)) or ""):
            head = _slice(words[-1], 0, _leaders_from(words[-1].text, match.start()))
            words[-1:] = [head] if head is not None else []
            found = True
    return words, found


def _take_page(words: list[_Span], page_column_from: float) -> tuple[list[_Span], str, _Span | None, str]:
    """Extract the page number from the end of a line：Reply（Remaining title fragments，Page number，Page number fragment，strong / weak / Empty）.
    strong：The page numbers are on the right-hand side，Or, there might be a line at the front；weak：阿拉伯 numerals that immediately follow the title, separated only by a space."""
    if not words:
        return words, "", None, ""
    last = words[-1]
    whole = _clean(last.text)
    if PAGE_TOKEN_RE.match(whole):
        if len(words) == 1:
            # A row with only one number：The page number for a running title should be placed on the following line（I only recognize the right-hand column）
            return ([], whole, last, "strong") if last.x0 >= page_column_from else (words, "", None, "")
        rest, leader = _strip_trailing_leaders(words[:-1])
        if last.x0 >= page_column_from or leader:
            return rest, whole, last, "strong"
        if ARABIC_PAGE_RE.match(whole):
            return rest, whole, last, "weak"
        return words, "", None, ""
    match = TRAILING_PAGE_RE.match(last.text)
    if not match:
        return words, "", None, ""
    leader = bool(LEADER_ONLY_RE.match(match.group("sep")))
    page = match.group("page")
    head_text = last.text[:_leaders_from(last.text, match.start("sep"))] if leader else match.group("head")
    if not leader and (not PLAIN_PAGE_RE.match(page) or not head_text.strip()):
        return words, "", None, ""
    page_span = _slice(last, match.start("page"), match.end("page"))
    if page_span is None:
        return words, "", None, ""
    head = _slice(last, 0, len(head_text)) if head_text.strip() else None
    rest, more_leader = _strip_trailing_leaders(words[:-1] + ([head] if head is not None else []))
    if leader or more_leader or page_span.x0 >= page_column_from:
        return rest, page, page_span, "strong"
    return rest, page, page_span, "weak"


def _box(span: _Span) -> list[float]:
    return [round(span.x0, 2), round(span.y0, 2), round(span.x1, 2), round(span.y1, 2)]


def _split_label(words: list[_Span], *, title_follows: bool = False) -> tuple[str, _Span | None, list[_Span]]:
    """Label at the beginning of the first line of the title（"Chapter 1"）Cut it out：Reply（Label，Tag snippet，Remaining title fragments）。 Labels and numbers can be placed within a single segment,
    It could also be two fragments（"Annexure"｜"IV Commutators …"：The number and title within a paragraph，Cut along the characters）.
    Images without titles after the tags（The entire text is simply ""Appendix A"Then, it becomes the title."）；However, the title appears in the following lines（「CHAPTER 2"On a separate line，
    ``title_follows``）Time，This entire line consists of tags."""
    if not words:
        return "", None, words
    for count in (1, 2):
        if len(words) < count:
            break
        joined = " ".join(span.text for span in words[:count])
        match = LABEL_PREFIX_RE.match(joined)
        if not match:
            continue
        end = match.end(1)
        if count == 2:
            first, second = words[0], words[1]
            cut = end - len(first.text) - 1  # What is the last word of the label in the second paragraph?
            if cut <= 0:
                continue
            number = _slice(second, 0, cut)
            tail = _slice(second, cut, len(second.text))
            if number is None:
                continue
            label_span = _Span(joined[:end].strip(), first.x0, min(first.y0, number.y0), number.x1,
                               max(first.y1, number.y1), first.size, (), first.baseline, first.font, first.flags)
            rest = ([tail] if tail is not None else []) + words[2:]
        else:
            label_span = _slice(words[0], 0, end)
            tail = _slice(words[0], end, len(words[0].text))
            rest = ([tail] if tail is not None else []) + words[1:]
        if label_span is not None and (any(span.text.strip() for span in rest) or title_follows):
            return _clean(match.group(1)), label_span, rest
    return "", None, words


def _title_line(spans: list[_Span]) -> dict:
    """A single line to frame the title text（Chapter number, label, dot-line, and page number have been removed）：Use this box to erase and replace text, and write the translation based on the baseline."""
    baseline = max((span.baseline for span in spans), default=0.0) or max(span.y1 for span in spans)
    sizes = sorted(span.size for span in spans)
    return {"bbox": [round(min(s.x0 for s in spans), 2), round(min(s.y0 for s in spans), 2),
                     round(max(s.x1 for s in spans), 2), round(max(s.y1 for s in spans), 2)],
            "baseline": round(baseline, 2), "size": round(sizes[len(sizes) // 2], 2),
            "text": _clean(" ".join(span.text for span in spans))}


def _take_number(words: list[_Span]) -> tuple[list[_Span], str, _Span | None]:
    if len(words) >= 2:
        first = _clean(words[0].text)
        gap = words[1].x0 - words[0].x1
        # The digital chapter number refers to a single, isolated fragment（The segments were originally separated by 2pt Above）；The letters and Roman numerals should be separated，To avoid the possibility of...A"When the chapter number
        if NUMBER_TOKEN_RE.match(first) and (gap >= NUMBER_GAP or first[0].isdigit()):
            return words[1:], first, words[0]
    if words and (joined := JOINED_NUMBER_RE.match(words[0].text)):
        # Chapter number and title within the same section：Cut along the position of the character（The original image retains the original chapter number）
        first = words[0]
        number_span = _slice(first, joined.start(2), joined.end(2))
        title_span = _slice(first, joined.start(3), len(first.text))
        if number_span is not None and title_span is not None:
            return [title_span] + words[1:], _clean(joined.group(2)), number_span
    return words, "", None


def _parse_line(line: _Line, page_column_from: float, page_height: float) -> _ParsedLine:
    if _is_header(line, page_height):
        return _ParsedLine(words=[], header=_clean(" ".join(span.text for span in line.spans)))
    words = _merge_words(line.spans)
    rest, page_label, page_span, strength = _take_page(words, page_column_from)
    rest, leader = _strip_trailing_leaders(rest)
    rest, number, number_span = _take_number(rest)
    with_page = rest
    if strength == "weak":
        # When you don't recognize this page number，The number should be included in the title
        with_page, _number, _span = _take_number(_strip_trailing_leaders(words)[0])
    first_text = _clean(rest[0].text) if rest else ""
    starts_label = bool(first_text) and not first_text[0].islower() and bool(LABEL_START_RE.match(first_text))
    return _ParsedLine(words=rest, number=number, number_span=number_span, page_label=page_label,
                       page_span=page_span,
                       page_strength=strength, words_with_page=with_page, has_leader=leader, starts_label=starts_label)


def _use_weak_pages(parsed: list[_ParsedLine]) -> bool:
    """Are the numbers in the title considered page numbers?：The page numbers in this section are arranged in a single column（Most are aligned to the left or right）Time is not，Count only when they cannot form a single row."""
    labeled = [line for line in parsed if line.page_strength and line.page_span is not None]
    if not any(line.page_strength == "weak" for line in labeled):
        return False

    def aligned(values: list[float]) -> int:
        return max(sum(1 for other in values if abs(other - value) <= 3) for value in values)

    best = max(aligned([line.page_span.x0 for line in labeled]), aligned([line.page_span.x1 for line in labeled]))
    return best < len(labeled) * PAGE_COLUMN_SHARE


def _page_key(label: str) -> tuple[str, tuple[int, ...]] | None:
    """The "Compare Pages" button：（Prefixes for letters，The numbers）；Roman numerals are not the same."""
    if not ARABIC_PAGE_RE.match(label):
        return None
    prefix = re.match(r"^[A-Z]*", label).group(0)
    return prefix, tuple(int(item) for item in re.findall(r"\d+", label))


def _monotonic(entries: list[TocEntry]) -> bool:
    """Page numbers should not go backward（Words with the same prefix）. For pages with a lot of content, use a single "back" button：The scanner occasionally misreads the text on a page, resulting in an incorrect page number（149 Recognize 159），
    Every 15 Each page should have one title；The index page and the main content are recognized as a table of contents，Flip back and forth between pages，There's much more to it than that."""
    last: dict[str, tuple[int, ...]] = {}
    labeled = descents = 0
    for entry in entries:
        key = _page_key(entry.page_label)
        if key is None:
            continue
        labeled += 1
        prefix, numbers = key
        if prefix in last and numbers < last[prefix]:
            descents += 1
        last[prefix] = numbers
    return descents <= labeled // PAGE_DESCENTS_PER


def _group(parsed: list[_ParsedLine], *, use_weak: bool) -> TocPageSplit:
    result = TocPageSplit()
    pending: list[tuple[str, _Span | None, list[_Span]]] = []  # I haven't encountered multi-line titles with page numbers yet：（Chapter number，Chapter excerpt，Title snippet）
    pending_x0: list[float] = []
    pending_lines: list[int] = []  # Which visual row does each item belong to?（Use context when identifying）
    page_column_x0s: list[float] = []

    def flush(page_label: str, page_span: _Span | None = None, page_line: int = -1) -> None:
        if not pending:
            return
        number = next((item[0] for item in pending if item[0]), "")
        title_spans = [span for _number, _span, spans_ in pending for span in spans_]
        if not title_spans:
            pending.clear()
            pending_x0.clear()
            pending_lines.clear()
            return
        title = _clean(" ".join(" ".join(span.text for span in spans_) for _n, _s, spans_ in pending))
        bbox = [min(s.x0 for s in title_spans), min(s.y0 for s in title_spans),
                max(s.x1 for s in title_spans), max(s.y1 for s in title_spans)]
        sizes = sorted(span.size for span in title_spans)
        number_x0 = next((item[1].x0 for item in pending if item[1] is not None), None)
        line_boxes = [[min(s.x0 for s in spans_), min(s.y0 for s in spans_), max(s.x1 for s in spans_), max(s.y1 for s in spans_)]
                      for _n, _s, spans_ in pending if spans_]
        number_span = next((item[1] for item in pending if item[1] is not None), None)
        label, label_span, title_lines = "", None, []
        fragments: list[tuple[int, str, _Span]] = []
        for index, ((_n, number_span_, spans_), line_index) in enumerate(zip(pending, pending_lines)):
            if number_span_ is not None:
                fragments.append((line_index, "number", number_span_))
            if spans_ and not title_lines and not label:
                label, label_span, spans_ = _split_label(
                    spans_, title_follows=any(later for _n2, _s2, later in pending[index + 1:]))
                if label_span is not None:
                    fragments.append((line_index, "label", label_span))
            if spans_:
                title_lines.append(_title_line(spans_))
                fragments.extend((line_index, "title", span) for span in spans_)
        if page_span is not None:
            fragments.append((page_line if page_line >= 0 else pending_lines[-1], "page", page_span))
        title_only = _clean(" ".join(line["text"] for line in title_lines))
        result.entries.append(TocEntry(title=title, number=number, page_label=page_label, level=0, bbox=bbox,
                                       font_size=sizes[len(sizes) // 2], line_count=len(pending), number_x0=number_x0,
                                       line_boxes=line_boxes,
                                       page_box=[page_span.x0, page_span.y0, page_span.x1, page_span.y1] if page_span else None,
                                       page_font_size=page_span.size if page_span else None,
                                       number_box=_box(number_span) if number_span is not None else None,
                                       label=label, label_box=_box(label_span) if label_span is not None else None,
                                       title_only=title_only, title_lines=title_lines, fragments=fragments))
        pending.clear()
        pending_x0.clear()
        pending_lines.clear()

    for line_index, line in enumerate(parsed):
        if line.header:
            result.header_lines.append(line.header)
            continue
        words, page_label = line.words, line.page_label
        if page_label and line.page_strength == "weak" and not use_weak:
            words, page_label = line.words_with_page, ""
        if not words and line.number_span is None:
            if page_label and pending:
                # Only page numbers（Or use dotted lines with page numbers）One line：The "Fold Here" label is at the end
                if line.page_x0 is not None:
                    page_column_x0s.append(line.page_x0)
                flush(page_label, line.page_span, line_index)
            continue
        x0 = line.x0 if line.x0 is not None else (words[0].x0 if words else 0.0)
        # Rows that are shifted to the left：Items without a heading（On the title line of each paper in the proceedings, the author's name is listed）That concludes this；Items with a serial number are often sorted by serial number
        # Even more left-wing，As before, do as agreed
        outdented = bool(pending_x0) and not any(item[0] for item in pending) and pending_x0[0] - x0 > OUTDENT
        if pending and (line.number or line.starts_label or outdented or line.new_column):
            flush("")  # New entry，The page number title was not displayed as a separate line
        pending.append((line.number, line.number_span, words))
        pending_x0.append(x0)
        pending_lines.append(line_index)
        if page_label:
            if line.page_x0 is not None:
                page_column_x0s.append(line.page_x0)
            flush(page_label, line.page_span, line_index)
        elif line.has_leader:
            flush("")  # There are some pages missing page numbers：This too has reached its end
    flush("")
    result.page_column_x0 = min(page_column_x0s) if page_column_x0s else None
    return result


def _acceptable(result: TocPageSplit) -> bool:
    return not _reject_reason(result)


def _reject_reason(result: TocPageSplit) -> str:
    """Why doesn't the rule apply here?（Reasons for verifying the context model when making predictions）；Acknowledged the return to the empty string."""
    entries = result.entries
    if len(entries) < MIN_ENTRIES:
        return "few_entries"
    # Any item that does not have a page number, accounting for more than two-thirds of the entries, is not a table of contents（Bulleted lists and paragraph blocks are recognized as directory blocks）；
    # In the table of contents for the collection of papers, under each paper, there is a line with the author's name, without page numbers，Occupying half above and half below，Absolutely agree
    labeled = sum(1 for entry in entries if entry.page_label)
    if labeled < 2 or labeled * 3 < len(entries):
        return "few_page_labels"
    return "" if _monotonic(entries) else "pages_not_monotonic"


def split_toc_page(pdf_page, block_bbox: list[float]) -> TocPageSplit | None:
    """Read the following list of items from the text. If you cannot read it（No text layers, too few entries, page numbers are reversed）Reply None."""
    parsed_block = _parse_block(pdf_page, block_bbox)
    if parsed_block is None:
        return None
    _lines, _parsed, result = parsed_block
    if not _acceptable(result):
        return None
    _assign_levels(result.entries)
    return result


# Two-column table of contents（2026-11-29）：In the line, "点线" + There is a wide gap between the "Page Number" and the text that follows，Calculation line；Any column lines that extend beyond three lines
# The same place（±COLUMN_CUT_TOLERANCE）、 Regarding block width 30%–70% I only recognize it after reading the entire line. If I don't recognize it, I will read the whole line（Pass the contextual information to the model）
COLUMN_GAP = 8.0
COLUMN_CUT_LINES = 3
COLUMN_CUT_TOLERANCE = 20.0


def _ends_with_page(words: list[_Span], index: int) -> bool:
    """No. 1 index Duan's work in "Point and Line" + "Page number" – End：The end of the section includes both a line and a page number，Or, this section is the page number, and the previous section was the dotted line."""
    word = words[index]
    match = TRAILING_PAGE_RE.match(word.text)
    if match and LEADER_ONLY_RE.match(match.group("sep")):
        return True
    return bool(PAGE_TOKEN_RE.match(_clean(word.text))) and index > 0 and bool(
        LEADER_ONLY_RE.match(words[index - 1].text) or TRAILING_LEADER_RE.search(words[index - 1].text))


def column_cut(spans: list[_Span], block_bbox: list[float]) -> float | None:
    """Column lines when two columns are placed in a single visual row x；Not a double-column layout None."""
    x0, x1 = float(block_bbox[0]), float(block_bbox[2])
    cuts = []
    for line in _visual_lines(spans):
        words = _merge_words(line.spans)
        for index in range(len(words) - 1):
            if words[index + 1].x0 - words[index].x1 >= COLUMN_GAP and _ends_with_page(words, index):
                cuts.append((words[index].x1 + words[index + 1].x0) / 2)
                break
    if len(cuts) < COLUMN_CUT_LINES:
        return None
    middle = sorted(cuts)[len(cuts) // 2]
    if sum(1 for cut in cuts if abs(cut - middle) <= COLUMN_CUT_TOLERANCE) < COLUMN_CUT_LINES:
        return None
    return middle if x0 + (x1 - x0) * 0.3 <= middle <= x0 + (x1 - x0) * 0.7 else None


def _parse_block(pdf_page, block_bbox: list[float],
                 spans: list[_Span] | None = None) -> tuple[list[_Line], list[_ParsedLine], TocPageSplit] | None:
    spans = _spans_in(pdf_page, block_bbox) if spans is None else spans
    if not spans:
        return None
    block_x0, block_y0, block_x1, block_y1 = (float(value) for value in block_bbox)
    cut = column_cut(spans, block_bbox)
    columns = [(spans, block_x0, block_x1)] if cut is None else [
        ([span for span in spans if (span.x0 + span.x1) / 2 < cut], block_x0, cut),
        ([span for span in spans if (span.x0 + span.x1) / 2 >= cut], cut, block_x1),
    ]
    lines: list[_Line] = []
    parsed: list[_ParsedLine] = []
    for column_spans, left, right in columns:
        page_column_from = left + (right - left) * PAGE_COLUMN_FRACTION
        column_lines = _visual_lines(column_spans) if column_spans else []
        lines += column_lines
        column_parsed = [_parse_line(line, page_column_from, float(pdf_page.rect.height)) for line in column_lines]
        if parsed and column_parsed:
            column_parsed[0].new_column = True
        parsed += column_parsed
    use_weak = _use_weak_pages(parsed)
    result = _group(parsed, use_weak=use_weak)
    if use_weak and not _acceptable(result):
        result = _group(parsed, use_weak=False)
    return lines, parsed, result


# Understand the context（R2，2026-11-28）：The role of the fragment.number Chapter number,label Tag list,title The words in the title,leader Dot and line,page Page number,header Header,
# author Author's name,other Other（The page number and rules that are not assigned to a specific clause）. The rules only apply to the first six types and other，author Modified by the model
FRAGMENT_ROLES = ("number", "label", "title", "leader", "page", "header", "author", "other")


def _fragment(span: _Span, role: str, line_number: int) -> dict:
    return {"line": line_number, "text": _clean(span.text), "bbox": _box(span), "size": round(span.size, 2),
            "baseline": round(span.baseline or span.y1, 2), "font": span.font,
            "bold": bool(span.flags & 16) or "bold" in span.font.lower(),
            "italic": bool(span.flags & 2) or "italic" in span.font.lower() or "oblique" in span.font.lower(),
            "role": role}


def _is_leader_text(text: str) -> bool:
    """Dot and Line（This includes spaces, occasional hyphens, etc.）；One «…"Okay, that's fair.""""
    compact = "".join(str(text or "").split())
    return bool(compact) and set(compact) <= set(".·•…‥⋯∙_・･-–—") and (len(compact) >= 2 or compact in "…‥⋯")


def _leftovers(line: _Line, taken: list[_Span]) -> list[_Span]:
    """The word that doesn't belong in any of the given segments（Dotted and dashed characters）：Find the word based on its position，Combine them into a continuous sequence."""
    def covered(x0: float, x1: float) -> bool:
        center = (x0 + x1) / 2
        return any(span.x0 - 0.5 <= center <= span.x1 + 0.5 for span in taken)

    found: list[_Span] = []
    for word in _merge_words(line.spans):
        if len(word.chars) != len(word.text):
            if not any(min(word.x1, span.x1) - max(word.x0, span.x0) > 0 for span in taken):
                found.append(word)
            continue
        start = None
        for index, (char, x0, x1) in enumerate((*word.chars, ("", 0.0, 0.0))):
            free = index < len(word.chars) and (not char.strip() or not covered(x0, x1))
            if free and start is None and char.strip():
                start = index
            elif not free and start is not None:
                piece = _slice(word, start, index)
                if piece is not None:
                    found.append(piece)
                start = None
    return found


def page_draft(pdf_page, block_bbox: list[float], *, ocr_lines: list[dict] | None = None) -> dict | None:
    """Draft of the rules：Each visual row in this directory（Character, position, font size, bold, italic, rules for characters）Regarding the ownership of the items，Do you understand this rule?
    Table of Contents agent Understand the context（backend/toc-agent of ``context``）：Model verification，Even blocks that don't meet the rules are still given as candidates.
    ``ocr_lines``：Text lines detected in the image scan ``{bbox, text}``（``toc_scan_lines``），If you give them, read them as is, without focusing on the text layer.
    No text None."""
    spans = None
    if ocr_lines is not None:
        spans = []
        for line in ocr_lines:
            x0, y0, x1, y1 = (float(value) for value in line["bbox"])
            text = str(line.get("text") or "")
            if text.strip() and x1 > x0 and y1 > y0:
                # Font size and baseline are determined based on the measurement in the specified box（Use the same font size as the text layer）；The estimated value was not provided when the time was entered
                size = float(line.get("size") or (y1 - y0) * 1.1)
                baseline = float(line.get("baseline") or y1 - (y1 - y0) * 0.1)
                spans.append(_Span(text, x0, y0, x1, y1, round(size, 2), (), round(baseline, 2)))
        if not spans:
            return None
    parsed_block = _parse_block(pdf_page, block_bbox, spans)
    if parsed_block is None:
        return None
    lines, parsed, result = parsed_block
    reason = _reject_reason(result)
    if result.entries:
        _assign_levels(result.entries)
    per_line: dict[int, list[tuple[str, _Span, int]]] = {}
    for entry_index, entry in enumerate(result.entries):
        for line_index, role, span in entry.fragments:
            per_line.setdefault(line_index, []).append((role, span, entry_index))
    fragments: list[dict] = []
    entry_fragments: list[list[str]] = [[] for _ in result.entries]
    for line_index, line in enumerate(lines):
        taken = per_line.get(line_index, [])
        if parsed[line_index].header:
            pieces = [("header", span, -1) for span in _merge_words(line.spans)]
        else:
            loose = _leftovers(line, [span for _role, span, _entry in taken])
            pieces = taken + [("leader" if _is_leader_text(span.text) else "other", span, -1) for span in loose]
        for role, span, entry_index in sorted(pieces, key=lambda item: item[1].x0):
            fragment = _fragment(span, role, line_index + 1)
            fragment["id"] = f"f{len(fragments) + 1}"
            fragments.append(fragment)
            if entry_index >= 0:
                entry_fragments[entry_index].append(fragment["id"])
    # If a title is associated with a specific line, it should be associated with that line（The following words are in the same line）
    by_id = {fragment["id"]: fragment for fragment in fragments}
    line_entry = {}
    for entry_index, ids in enumerate(entry_fragments):
        for fragment_id in ids:
            line_entry.setdefault(by_id[fragment_id]["line"], entry_index)
    for fragment in fragments:
        if fragment["role"] == "leader" and fragment["line"] in line_entry:
            entry_fragments[line_entry[fragment["line"]]].append(fragment["id"])
    order = {fragment["id"]: index for index, fragment in enumerate(fragments)}
    entries = [{"fragments": sorted(ids, key=order.get), "level": entry.level} for entry, ids in zip(result.entries, entry_fragments)]
    return {"region": [round(float(value), 2) for value in block_bbox],
            "page_size": [round(float(pdf_page.rect.width), 2), round(float(pdf_page.rect.height), 2)],
            "accepted": not reason, "reason": reason, "fragments": fragments, "entries": entries,
            "column_cut": column_cut(spans if spans is not None else _spans_in(pdf_page, block_bbox), block_bbox),
            "box_source": "ocr_lines" if ocr_lines is not None else "text_layer"}


def _line_box(line: _Line) -> list[float]:
    return [min(s.x0 for s in line.spans), min(s.y0 for s in line.spans), max(s.x1 for s in line.spans), max(s.y1 for s in line.spans)]


def _inside(point: tuple[float, float], box: list[float], pad: float = 1.0) -> bool:
    return box[0] - pad <= point[0] <= box[2] + pad and box[1] - pad <= point[1] <= box[3] + pad


def _absorbable(block: dict) -> bool:
    """Able to process and organize files into a directory：Regular text block（OCR Combine several bullet points or list items into a single paragraph）. The title, images, tables, and headers remain unchanged."""
    roles = {str(block.get(key) or "").lower() for key in ("structure_role", "layout_role", "sub_type")}
    return str(block.get("type") or "text") == "text" and roles <= ABSORBABLE_ROLES


def adjacent_toc_lines(pdf_page, block_bbox: list[float], result: TocPageSplit,
                       others: list[dict]) -> tuple[list[float], list[dict]]:
    """The directory block is closely aligned above and belowOCR Unframed navigation bar：Reply（Expanded box，A complete and coherent paragraph of text）。If there's no change, return to the original state.

    One row：Exit directory block（Or the previous row and the row that came after it）No more than 2.5 Clear and readable page numbers, with a font size that is easy to read，The page numbers are on the right-hand side（Or, there might be a line at the front），
    Or align it with a specific page number on the left or right side of this section；
    When pressing on another block, the one being pressed should be the main text, and each line should be aligned（Otherwise, this entire section will not move，And continue until it's finished）."""
    bbox = [float(value) for value in block_bbox]
    page_boxes = [entry.page_box for entry in result.entries if entry.page_box]
    if len(page_boxes) < MIN_ENTRIES:
        return bbox, []

    def median(values: list[float]) -> float:
        values = sorted(values)
        return values[len(values) // 2]

    rights, lefts = [box[2] for box in page_boxes], [box[0] for box in page_boxes]
    line_height = max(median([box[3] - box[1] for box in page_boxes]), 4.0)
    page_height = float(pdf_page.rect.height)
    page_column_from = bbox[0] + (bbox[2] - bbox[0]) * PAGE_COLUMN_FRACTION
    spans = _spans_in(pdf_page, [bbox[0] - ADJACENT_X_MARGIN, 0.0, bbox[2] + ADJACENT_X_MARGIN, page_height])
    lines = [line for line in _visual_lines(spans) if not bbox[1] <= line.y <= bbox[3]]
    others = [other for other in others if other.get("bbox")]

    def covers(other: dict, line: _Line) -> bool:
        box = [float(v) for v in other["bbox"]]
        return any(_inside(((span.x0 + span.x1) / 2, (span.y0 + span.y1) / 2), box) for span in line.spans)

    def covering(line: _Line) -> list[dict]:
        return [other for other in others if covers(other, line)]

    accepted: list[_Line] = []
    absorbed: list[dict] = []
    for upward in (True, False):
        ordered = sorted((line for line in lines if (line.y < bbox[1]) == upward), key=lambda line: line.y, reverse=upward)
        edge = bbox[1] if upward else bbox[3]
        taken: list[tuple[_Line, list[dict]]] = []
        for line in ordered:
            box = _line_box(line)
            if (edge - box[3] if upward else box[1] - edge) > ADJACENT_GAP_LINES * line_height:
                break
            cover = covering(line)
            if any(not _absorbable(other) for other in cover):
                break
            parsed = _parse_line(line, page_column_from, page_height)
            page = parsed.page_span
            aligned = (any(abs(page.x1 - value) <= PAGE_ALIGN for value in rights)
                       or any(abs(page.x0 - value) <= PAGE_ALIGN for value in lefts)) if page is not None else False
            # The page numbers must be reliable：Align the page numbers within the block，Alternatively, there could be a line on the right-hand side, slightly ahead（strong）
            letters = sum(char.isalpha() for span in parsed.words for char in span.text)
            if parsed.header or page is None or parsed.page_strength != "strong" and not aligned or letters < 3:
                break
            taken.append((line, cover))
            edge = box[1] if upward else box[3]
        # The main text block should be aligned to the left for every line；There was a line that didn't come in，And that's all for this section
        taken_ids = {id(line) for line, _cover in taken}
        for index, (_line, cover) in enumerate(taken):
            whole = all(id(other_line) in taken_ids for other in cover for other_line in lines if covers(other, other_line))
            if not whole:
                taken = taken[:index]
                break
        for line, cover in taken:
            accepted.append(line)
            absorbed.extend(other for other in cover if all(other is not seen for seen in absorbed))
    if not accepted:
        return bbox, []
    boxes = [_line_box(line) for line in accepted]
    grown = [min([bbox[0]] + [box[0] for box in boxes]), min([bbox[1]] + [box[1] for box in boxes]),
             max([bbox[2]] + [box[2] for box in boxes]), max([bbox[3]] + [box[3] for box in boxes])]
    return grown, absorbed


def _number_level(number: str) -> int:
    """"1""A""IV"Level 1"，"1.2""4-2""A-3"Level 2"，Press down to indicate the number of separators."""
    return len(re.findall(r"[.\-–]", number.rstrip("."))) + 1


def _assign_levels(entries: list[TocEntry]) -> None:
    """Set the level based on the starting point：The number of separators within the chapter number（"1"Level 1"1.2""4-2"Level 2"）. If there's no chapter number, start from the first column：
    - On the leftmost chapter number column or to the left of it：Level 1（Conclusions, appendices, and indexes are typically listed alongside chapter headings）；
    - And align with the corresponding chapter number in the next column：That particular level；
    - Align with the same column as a heading of the same level：The titles in the first-level chapter's heading row are the titles of its sub-sections（One level down）；The second-level and lower headings are listed in the same level
      （"Exercises" and "Summaries" that are not numbered，Display numbered sub-sections side by side）；Even if there are numbered entries at the next level, they are still considered to be one level lower；
    - They don't match：Indentation one level to the right, then another level further to the right.
    When this page does not contain items with a chapter number，Arrange the items in a single-level list, starting from the leftmost point."""
    numbered = [entry for entry in entries if entry.number and entry.number_x0 is not None]
    if not numbered:
        columns: list[float] = []
        for x0 in sorted(entry.bbox[0] for entry in entries):
            if not columns or x0 - columns[-1] > 8:
                columns.append(x0)
        for entry in entries:
            entry.level = 1 + max(index for index, column in enumerate(columns) if entry.bbox[0] >= column - 0.01)
        return
    for entry in numbered:
        entry.level = _number_level(entry.number)
    levels = sorted({entry.level for entry in numbered})
    number_columns = {level: min(e.number_x0 for e in numbered if e.level == level) for level in levels}
    title_columns = {level: min(e.bbox[0] for e in numbered if e.level == level) for level in levels}
    number_column = min(number_columns.values())
    chapter_title_column = min(e.bbox[0] for e in numbered)
    for entry in entries:
        if entry.number:
            continue
        x0 = entry.bbox[0]
        same_number = [level for level, column in number_columns.items() if abs(x0 - column) <= 4]
        same_title = [level for level, column in title_columns.items() if abs(x0 - column) <= 4]
        if x0 <= number_column + 4:
            entry.level = 1
        elif same_number:
            entry.level = min(same_number)
        elif same_title:
            level = max(same_title)
            entry.level = level + 1 if level == 1 or (level + 1) in number_columns else level
        else:
            entry.level = 2 + (1 if x0 - chapter_title_column > 8 else 0)


def _entry_block(parent: dict, entry: TocEntry, block_id: str, right_edge: float) -> dict:
    """A directory：Extract from the title（When there's a chapter number, refer to it by its chapter number）Start，Extend to the page number column. The chapter number should be placed within the text of this line, along with the rest of the text——
    Erase the entire text within the content stream，The chapter number and title are often found together in the same paragraph，Simply highlighting the title will also erase the chapter number."""
    block = copy.deepcopy({key: value for key, value in parent.items() if key not in ("lines", "segments", "content", "text")})
    x0, y0, x1, y1 = entry.bbox
    text = entry.title
    if entry.number and entry.number_x0 is not None:
        x0 = min(x0, entry.number_x0)
        text = f"{entry.number} {entry.title}"
    box = [x0, y0, max(x1, right_edge), y1]
    line_boxes = [[x0, top, box[2], bottom] for _l, top, _r, bottom in entry.line_boxes] or [list(box)]
    block.update(
        block_id=block_id,
        bbox=box,
        text=text,
        sub_type="table_of_contents",
        layout_role="toc",
        semantic_role="unknown",
        structure_role=ENTRY_STRUCTURE_ROLE,
        block_class="body",
        geometry={"bbox": list(box)},
        # The frame comes from PDF The actual location of the text layer；Multiple lines of title, one box per line（When translating, place the translated line at the bottom of the original line，Align with page numbers）
        lines=[{"bbox": list(line), "bbox_precision": "provider_layout",
                "spans": [{"type": "text", "raw_type": "toc_entry", "text": text if index == 0 else "", "bbox": list(line),
                           "score": None, "bbox_precision": "line"}]} for index, line in enumerate(line_boxes)],
        segments=[{"type": "text", "raw_type": "toc_entry", "text": text, "bbox": list(box), "score": None,
                   "bbox_precision": "line"}],
        content={"kind": "text", "text": text, "line_texts": [text]},
    )
    block["tags"] = ["table_of_contents", "toc", "toc_entry"]
    metadata = dict(block.get("metadata") or {})
    metadata.update(
        toc_entry_number=entry.number,
        toc_entry_page_label=entry.page_label,
        toc_entry_level=entry.level,
        toc_entry_source_font_size=round(entry.font_size, 2),
        toc_entry_line_count=entry.line_count,
        # Page numbers within the bounding box in the original image（Page numbers are not included in the item；When erasing, the original text and the title will be erased together if they are in the same drawing command；The small page number blocks that follow should be redrawn in their original positions using this box）
        toc_entry_page_bbox=[round(value, 2) for value in entry.page_box] if entry.page_box else None,
        # In-place replacement（2026-11-28）：Highlight each line of the title only（Erase these characters, and write the translation on the original line），The chapter number and labels should remain in their original positions on the original image
        toc_entry_title=entry.title_only,
        toc_entry_title_lines=[dict(line) for line in entry.title_lines],
        toc_entry_number_bbox=entry.number_box,
        toc_entry_label=entry.label,
        toc_entry_label_bbox=entry.label_box,
        toc_split_parent_block_id=str(parent.get("block_id") or ""),
        # The frame for the directory that was removed beforehand：Understand the context（R2）Re-read the text layer within this box，The same as what I read when removing the item
        toc_split_parent_bbox=[round(float(value), 2) for value in parent.get("bbox") or []] or None,
        structure_role=ENTRY_STRUCTURE_ROLE,
        layout_role="toc",
        semantic_role="unknown",
    )
    block["metadata"] = metadata
    return block


def _page_label_block(parent: dict, entry: TocEntry, block_id: str) -> dict | None:
    """The page numbers are in small increments：The box indicates the position of the page number on the original image，Both the text and the fixed translation are part of the page number itself（Do not send model requests）.
    policy Copy the original directory structure verbatim（Service providers will not reprint the entire catalog if it's not ordered，The page numbers are not reprinted）."""
    if not entry.page_label or not entry.page_box:
        return None
    block = copy.deepcopy({key: value for key, value in parent.items() if key not in ("lines", "segments", "content", "text")})
    box = [round(float(value), 2) for value in entry.page_box]
    label = entry.page_label
    block.update(
        block_id=block_id,
        bbox=box,
        text=label,
        sub_type="table_of_contents",
        layout_role="toc",
        semantic_role="unknown",
        structure_role=PAGE_LABEL_STRUCTURE_ROLE,
        block_class="body",
        geometry={"bbox": list(box)},
        lines=[{"bbox": list(box), "bbox_precision": "provider_layout",
                "spans": [{"type": "text", "raw_type": PAGE_LABEL_STRUCTURE_ROLE, "text": label, "bbox": list(box),
                           "score": None, "bbox_precision": "line"}]}],
        segments=[{"type": "text", "raw_type": PAGE_LABEL_STRUCTURE_ROLE, "text": label, "bbox": list(box), "score": None,
                   "bbox_precision": "line"}],
        content={"kind": "text", "text": label, "line_texts": [label]},
    )
    block["tags"] = ["table_of_contents", "toc", PAGE_LABEL_STRUCTURE_ROLE]
    metadata = dict(block.get("metadata") or {})
    for key in [key for key in metadata if key.startswith("toc_entry_")]:
        metadata.pop(key)
    metadata.update(
        toc_page_label=label,
        toc_page_label_source_font_size=round(entry.page_font_size or entry.font_size, 2),
        toc_split_parent_block_id=str(parent.get("block_id") or ""),
        # "Fixed pagination" refers to the actual page numbers themselves：Neither of the translation engines sent a request（translation Package workflow/fixed_translations.py）
        fixed_translation=label,
        fixed_translation_source=PAGE_LABEL_FIXED_TRANSLATION_SOURCE,
        structure_role=PAGE_LABEL_STRUCTURE_ROLE,
        layout_role="toc",
        semantic_role="unknown",
    )
    block["metadata"] = metadata
    return block


def split_toc_blocks_with_text_layer(document: dict, pdf) -> int:
    """Break down each page's table of contents into smaller, item-based sections, based on the text hierarchy，I disassembled a few pieces. The coordinates are already set PDF The dot."""
    split = 0
    for page_index, page in enumerate(document.get("pages") or []):
        if page_index >= len(pdf):
            break
        blocks = page.get("blocks") or []
        if not any(_is_toc_block(block) for block in blocks):
            continue
        # First, read each directory block：OCR The directory lines that are missing from the block are added（The missing rows are not within any block，Several adjacent paragraphs, each enclosed in a separate box）
        results: dict[int, TocPageSplit] = {}
        regions: dict[int, list[float]] = {}
        absorbed_ids: set[int] = set()
        for block in blocks:
            if not _is_toc_block(block):
                continue
            result = split_toc_page(pdf[page_index], block.get("bbox") or [0, 0, 0, 0])
            if result is None:
                continue
            others = [other for other in blocks if other is not block and id(other) not in absorbed_ids]
            grown, absorbed = adjacent_toc_lines(pdf[page_index], block.get("bbox") or [0, 0, 0, 0], result, others)
            if grown != [float(value) for value in block.get("bbox") or [0, 0, 0, 0]]:
                bigger = split_toc_page(pdf[page_index], grown)
                # Once the frame expands, the previously read items will no longer be missing any（The position of the page number column changes with the frame，It might damage the original line）；
                # Initially, I couldn't identify the page numbers, but now that I can, it's correct（80c3ad The page numbers for Chapter 2 are outside the original frame）
                after = {(entry.number, entry.title): entry.page_label for entry in bigger.entries} if bigger else {}
                if (bigger is not None and len(bigger.entries) > len(result.entries)
                        and all((entry.number, entry.title) in after
                                and entry.page_label in ("", after[(entry.number, entry.title)])
                                for entry in result.entries)):
                    result = bigger
                    regions[id(block)] = list(grown)
                    absorbed_ids.update(id(other) for other in absorbed)
            results[id(block)] = result
        rebuilt: list[dict] = []
        page_split = 0
        for block in blocks:
            if id(block) in absorbed_ids:
                continue
            if not _is_toc_block(block):
                rebuilt.append(block)
                continue
            result = results.get(id(block))
            if result is None:
                rebuilt.append(block)
                continue
            right_edge = (result.page_column_x0 - TITLE_RIGHT_GAP) if result.page_column_x0 else float(block["bbox"][2])
            region = regions.get(id(block))
            for entry in result.entries:
                entry_block = _entry_block(block, entry, str(block.get("block_id") or ""), right_edge)
                if region is not None:
                    # And also, we need to check for any leaks outside the block：Re-read（Understand the context）Read the boxes in the order they appear, from top to bottom
                    entry_block["metadata"]["toc_split_parent_bbox"] = [round(value, 2) for value in region]
                rebuilt.append(entry_block)
                label_block = _page_label_block(block, entry, str(block.get("block_id") or ""))
                if label_block is not None:
                    rebuilt.append(label_block)
            page_split += 1
        if not page_split:
            continue
        rebuilt = _drop_crowded_page_labels(rebuilt)
        page["blocks"] = rebuilt
        _renumber_page_blocks(document, page_index, rebuilt)
        split += page_split
    return split


def _group_region(blocks: list[dict]) -> list[float] | None:
    """The original directory block for a set of items that have already been unpacked：If it's listed in the item, then use it（2026-11-28 Start），Previously, this was a box created by combining the item and page number fields."""
    for block in blocks:
        bbox = (block.get("metadata") or {}).get("toc_split_parent_bbox")
        if isinstance(bbox, list) and len(bbox) == 4:
            return [float(value) for value in bbox]
    boxes = [[float(v) for v in block.get("bbox") or []] for block in blocks]
    boxes = [box for box in boxes if len(box) == 4]
    if not boxes:
        return None
    return [min(b[0] for b in boxes) - 2, min(b[1] for b in boxes) - 2, max(b[2] for b in boxes) + 2, max(b[3] for b in boxes) + 2]


# Text layer：More than half the words in the directory area are unreadable（Drawing mode 3，Scanned documents on OCR Layer）That's it invisible；No words at all none
TEXT_LAYER_INVISIBLE_SHARE = 0.5


def text_layer_kind(pdf_page, region: list[float]) -> str:
    x0, y0, x1, y1 = (float(value) for value in region)
    visible = invisible = 0
    for span in pdf_page.get_texttrace():
        sx0, sy0, sx1, sy1 = span.get("bbox") or (0, 0, 0, 0)
        cx, cy = (sx0 + sx1) / 2, (sy0 + sy1) / 2
        if not (x0 - 2 <= cx <= x1 + 2 and y0 - 2 <= cy <= y1 + 2):
            continue
        count = sum(1 for char in span.get("chars") or () if chr(char[0]).strip()) if span.get("chars") else 0
        if span.get("type") == 3 or float(span.get("opacity", 1.0) or 0.0) == 0.0:
            invisible += count
        else:
            visible += count
    if not visible and not invisible:
        return "none"
    return "invisible" if invisible >= (visible + invisible) * TEXT_LAYER_INVISIBLE_SHARE else "visible"


def context_drafts(document: dict, pdf, *, scan_lines=None) -> tuple[list[dict], list[dict]]:
    """Draft rules for each category（Understand the context，``page_draft``）：Re-read according to the original directory structure, after being split into individual items，If the rule is not recognized, or if it's a complete sentence, provide a candidate.
    Scanned copy（No text layer, or the text layer is not visible）Use ``scan_lines(pdf_page, region) -> (Row, Reasons)`` Text lines detected in the image
    （``toc_scan_lines.scan_line_detector``，rapidocr）The excerpt；If none of the following apply: no installation, unable to detect, or failure to function, skip this section and record the reason.
    Reply（Draft list，Skipped block ``{page_index, parent_block_id, reason}``）. Draft with ``page_index``,``parent_block_id``,``text_layer``。"""
    drafts: list[dict] = []
    skipped: list[dict] = []
    for page_index, page in enumerate(document.get("pages") or []):
        if page_index >= len(pdf):
            break
        groups: dict[str, list[dict]] = {}
        whole: list[dict] = []
        for block in page.get("blocks") or []:
            role = str(block.get("structure_role") or "")
            if role in SPLIT_STRUCTURE_ROLES:
                parent_id = str((block.get("metadata") or {}).get("toc_split_parent_block_id") or "")
                groups.setdefault(parent_id, []).append(block)
            elif _is_toc_block(block):
                whole.append(block)
        targets = [(parent_id, _group_region(blocks), True) for parent_id, blocks in groups.items()]
        targets += [(str(block.get("block_id") or ""), [float(v) for v in block.get("bbox") or [0, 0, 0, 0]], False)
                    for block in whole]
        for parent_id, region, split in targets:
            if region is None:
                continue
            kind = text_layer_kind(pdf[page_index], region)
            if kind == "visible":
                draft = page_draft(pdf[page_index], region)
                reason = "no_text"
            elif scan_lines is None:
                draft, reason = None, "scan_lines_off"
            else:
                lines, reason = scan_lines(pdf[page_index], region)
                draft = page_draft(pdf[page_index], region, ocr_lines=lines) if lines else None
                reason = reason or "no_lines"
            if draft is None:
                skipped.append({"page_index": page_index, "parent_block_id": parent_id, "text_layer": kind, "reason": reason})
                continue
            if split and kind == "visible" and not draft["accepted"]:
                skipped.append({"page_index": page_index, "parent_block_id": parent_id, "text_layer": kind,
                                "reason": "reread_mismatch"})
                continue  # The words don't match when I read them again/when I break them down（The dimensions were estimated previously）：Leave it alone
            draft.update(page_index=page_index, parent_block_id=parent_id, text_layer=kind)
            drafts.append(draft)
    return drafts, skipped


def _span_of(fragment: dict) -> _Span:
    x0, y0, x1, y1 = (float(value) for value in fragment["bbox"])
    return _Span(str(fragment.get("text") or ""), x0, y0, x1, y1, float(fragment.get("size") or 0.0), (),
                 float(fragment.get("baseline") or y1), str(fragment.get("font") or ""), 0)


def _entry_from_draft(entry: dict, fragments: dict[str, dict]) -> TocEntry | None:
    """A revised context statement → Item（Use the same fields as when deleting an item）. The words in the title, separated by lines；Chapter number, label, and page number: use the first paragraph for each."""
    parts = [fragments[fragment_id] for fragment_id in entry.get("fragments") or [] if fragment_id in fragments]
    titles = [part for part in parts if part.get("role") == "title"]
    if not titles:
        return None
    first = {role: next((part for part in parts if part.get("role") == role), None) for role in ("number", "label", "page")}
    number, label, page = first["number"], first["label"], first["page"]
    by_line: dict[int, list[_Span]] = {}
    for part in titles:
        by_line.setdefault(int(part.get("line") or 0), []).append(_span_of(part))
    title_lines = [_title_line(spans) for _line, spans in sorted(by_line.items())]
    named = ([label] if label is not None else []) + titles
    line_boxes: dict[int, list[float]] = {}
    for part in named:
        span = _span_of(part)
        box = line_boxes.setdefault(int(part.get("line") or 0), [span.x0, span.y0, span.x1, span.y1])
        box[:] = [min(box[0], span.x0), min(box[1], span.y0), max(box[2], span.x1), max(box[3], span.y1)]
    spans = [_span_of(part) for part in named]
    title_only = _clean(" ".join(line["text"] for line in title_lines))
    label_text = _clean(str(label.get("text") or "")) if label is not None else ""
    sizes = sorted(span.size for span in spans)
    lines = {int(part.get("line") or 0) for part in parts if part.get("role") in ("number", "label", "title")}
    return TocEntry(
        title=_clean(f"{label_text} {title_only}"),
        number=_clean(str(number.get("text") or "")) if number is not None else "",
        page_label=_clean(str(page.get("text") or "")) if page is not None else "",
        level=int(entry.get("level") or 1),
        bbox=[min(s.x0 for s in spans), min(s.y0 for s in spans), max(s.x1 for s in spans), max(s.y1 for s in spans)],
        font_size=sizes[len(sizes) // 2],
        line_count=max(1, len(lines)),
        number_x0=float(number["bbox"][0]) if number is not None else None,
        line_boxes=[box for _line, box in sorted(line_boxes.items())],
        page_box=[float(v) for v in page["bbox"]] if page is not None else None,
        page_font_size=float(page.get("size") or 0.0) if page is not None else None,
        number_box=[round(float(v), 2) for v in number["bbox"]] if number is not None else None,
        label=label_text,
        label_box=[round(float(v), 2) for v in label["bbox"]] if label is not None else None,
        title_only=title_only,
        title_lines=title_lines,
    )


# Write a response based on the context（2026-11-28）：Items that are not to be altered, pages that retain the original text in their entirety，policy Change to not flip（Translation: Not sending request，No erasing or drawing，Original words preserved）
CONTEXT_KEEP_TRANSLATE_REASON = "toc_context_keep"


def _keep_policy(block: dict) -> None:
    policy = dict(block.get("policy") or {})
    policy.update(translate=False, translate_reason=CONTEXT_KEEP_TRANSLATE_REASON)
    block["policy"] = policy


def _context_metadata(block: dict, *, source: str, keep: str, continues: bool, text_layer: str,
                      authors: list[dict] | None = None) -> None:
    metadata = block.setdefault("metadata", {})
    metadata.update(
        toc_entry_context_source=source,
        toc_entry_keep_original=bool(keep),
        toc_entry_keep_reason=keep,
        toc_entry_continues_prev_page=bool(continues),
        toc_entry_text_layer=text_layer,
        toc_entry_author_lines=list(authors or []),
    )
    if keep:
        _keep_policy(block)


def apply_toc_context(document: dict, pages: list[dict]) -> int:
    """Write the results of the context recognition back into the document，I have modified several directories.``pages`` Is a table of contents agent Record of results for each page（``PageOutcome.to_record``）：

    - ``effect = rebuild``：Rebuild the corresponding entries and page number blocks based on the modified draft according to the model（If a rule applies to an entire block of text, it should be applied to each individual element within that block），Full-page re-arranged block number；
    - ``effect = keep_page``：This section of the article retains the original text throughout the entire page（Do not turn, do not wipe, do not draw，The small, individual pages don't require a lot of effort to redraw）；The entire block of rules is not recognized；
    - The others remain unchanged."""
    changed = 0
    touched: set[int] = set()
    page_list = document.get("pages") or []
    for record in pages:
        effect = str(record.get("effect") or "none")
        draft = record.get("draft") or {}
        if effect not in ("rebuild", "keep_page"):
            continue
        page_index = int(draft.get("page_index", -1))
        parent_id = str(draft.get("parent_block_id") or "")
        if not 0 <= page_index < len(page_list):
            continue
        blocks = page_list[page_index].get("blocks") or []
        group = [index for index, block in enumerate(blocks)
                 if (str(block.get("structure_role") or "") in SPLIT_STRUCTURE_ROLES
                     and str((block.get("metadata") or {}).get("toc_split_parent_block_id") or "") == parent_id)
                 or (_is_toc_block(block) and str(block.get("block_id") or "") == parent_id)]
        if not group:
            continue
        split = str(blocks[group[0]].get("structure_role") or "") in SPLIT_STRUCTURE_ROLES
        text_layer = str(draft.get("text_layer") or "visible")
        status = str(record.get("status") or "rules")
        if effect == "keep_page":
            if not split:
                continue
            for index in group:
                if blocks[index].get("structure_role") == ENTRY_STRUCTURE_ROLE:
                    _context_metadata(blocks[index], source=status, keep=status, continues=False, text_layer=text_layer)
                else:
                    _keep_policy(blocks[index])
            changed += 1
            continue
        fragments = {str(fragment.get("id")): fragment for fragment in draft.get("fragments") or []}
        template = next((blocks[index] for index in group if blocks[index].get("structure_role") != PAGE_LABEL_STRUCTURE_ROLE),
                        blocks[group[0]])
        parent = copy.deepcopy(template)
        parent["block_id"] = parent_id
        parent["bbox"] = [float(v) for v in draft.get("region") or template.get("bbox") or [0, 0, 0, 0]]
        parent["metadata"] = {key: value for key, value in (template.get("metadata") or {}).items()
                              if not key.startswith(("toc_entry_", "toc_page_label", "toc_split_", "fixed_translation"))}
        built = [(entry, _entry_from_draft(entry, fragments)) for entry in draft.get("entries") or []]
        built = [(entry, toc_entry) for entry, toc_entry in built if toc_entry is not None]
        if not built:
            continue
        page_x0s = [toc_entry.page_box[0] for _entry, toc_entry in built if toc_entry.page_box]
        right_edge = (min(page_x0s) - TITLE_RIGHT_GAP) if page_x0s else float(parent["bbox"][2])
        rebuilt: list[dict] = []
        for entry, toc_entry in built:
            block = _entry_block(parent, toc_entry, parent_id, right_edge)
            authors = [_title_line([_span_of(fragments[f])]) for f in entry.get("fragments") or []
                       if f in fragments and fragments[f].get("role") == "author"]
            _context_metadata(block, source=status, keep=str(entry.get("keep") or ""),
                              continues=bool(entry.get("continues_prev_page")), text_layer=text_layer, authors=authors)
            rebuilt.append(block)
            label_block = _page_label_block(parent, toc_entry, parent_id)
            if label_block is not None:
                if entry.get("keep"):
                    _keep_policy(label_block)
                rebuilt.append(label_block)
        members = set(group)
        kept = [block for index, block in enumerate(blocks) if index not in members]
        first = group[0]
        page_list[page_index]["blocks"] = kept[:first] + rebuilt + kept[first:]
        touched.add(page_index)
        changed += 1
    for page_index in sorted(touched):
        blocks = _drop_crowded_page_labels(page_list[page_index]["blocks"])
        page_list[page_index]["blocks"] = blocks
        _renumber_page_blocks(document, page_index, blocks)
    return changed


def _overlap_area(a: list[float], b: list[float]) -> float:
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    return width * height if width > 0 and height > 0 else 0.0


def _drop_crowded_page_labels(blocks: list[dict]) -> list[dict]:
    """The smaller page blocks are pressing down on the other blocks（More than 20%）Just don't：Title line breaks, page numbers placed immediately after the last line of text，The page numbers should be placed within the item box，
    The typesetting engine reduces the size of the translated text to prevent text overflow. The page numbers remain in the original image（2026-11-25 This device 13 In this book 42 Location）."""
    kept: list[dict] = []
    for block in blocks:
        if block.get("structure_role") == PAGE_LABEL_STRUCTURE_ROLE:
            box = [float(value) for value in block["bbox"]]
            area = max((box[2] - box[0]) * (box[3] - box[1]), 1e-6)
            if any(other is not block and _overlap_area(box, [float(v) for v in other.get("bbox") or [0, 0, 0, 0]])
                   > LABEL_OVERLAP_SHARE * area for other in blocks):
                continue
        kept.append(block)
    return kept


def _renumber_page_blocks(document: dict, page_index: int, blocks: list[dict]) -> None:
    """The numbers in the brackets must correspond to the position of the block on that page（All the adapters are numbered in this way；Translate item number, rendering engine translation, all calculated by position）.
    After extracting the items, re-format the entire page，In the document, change the old block numbers that were previously written elsewhere to the new ones；Only the numbering of the removed directory blocks remains on the entries
    `toc_split_parent_block_id` Inside. Note down the page number and the corresponding item（`toc_page_label_entry_block_id`）."""
    renamed: dict[str, str] = {}
    last_entry_id = ""
    label_entries: list[tuple[dict, str]] = []
    for index, block in enumerate(blocks):
        new_id = f"p{page_index + 1:03d}-b{index:04d}"
        old_id = str(block.get("block_id") or "")
        role = block.get("structure_role")
        if role not in SPLIT_STRUCTURE_ROLES and old_id and old_id != new_id:
            renamed[old_id] = new_id
        block["block_id"] = new_id
        block["order"] = index
        block["reading_order"] = index
        if role == ENTRY_STRUCTURE_ROLE:
            last_entry_id = new_id
        elif role == PAGE_LABEL_STRUCTURE_ROLE:
            label_entries.append((block, last_entry_id))
    if renamed:
        _replace_ids(document, renamed)
    # After replacing the old number, please write it down：A new number may have the same name as an old number in another block，First, write what will be replaced
    for block, entry_id in label_entries:
        block["metadata"]["toc_page_label_entry_block_id"] = entry_id


def _replace_ids(value, renamed: dict[str, str]):
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, str) and item in renamed and key != "block_id":
                value[key] = renamed[item]
            else:
                _replace_ids(item, renamed)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            if isinstance(item, str) and item in renamed:
                value[index] = renamed[item]
            else:
                _replace_ids(item, renamed)


def _is_toc_block(block: dict) -> bool:
    if str(block.get("structure_role") or "").lower() in SPLIT_STRUCTURE_ROLES:
        return False
    return (
        str(block.get("structure_role") or "").lower() in TOC_ROLES
        or str(block.get("sub_type") or "").lower() in TOC_ROLES
        or str(block.get("layout_role") or "").lower() in TOC_ROLES
    )


__all__ = ["ENTRY_STRUCTURE_ROLE", "FRAGMENT_ROLES", "PAGE_LABEL_FIXED_TRANSLATION_SOURCE", "PAGE_LABEL_STRUCTURE_ROLE", "TocEntry",
           "TocPageSplit", "apply_toc_context", "context_drafts", "page_draft", "split_toc_blocks_with_text_layer", "split_toc_page",
           "text_layer_kind"]

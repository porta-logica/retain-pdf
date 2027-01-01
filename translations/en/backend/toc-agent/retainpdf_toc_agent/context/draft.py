"""Draft of the rules for a one-page table of contents：Each word（Excerpt）What is it, and where does it belong? The input and output are all part of it.

The draft was prepared by the assembly line（``retainpdf_pipeline/ocr/document_schema/toc_pages.py`` of ``page_draft``，Apply the same rules for each item, based on its textual content），
It's a regular one dict，Here, it's read as "data-type." The model can only modify the belonging of individual characters and items（``tools.py``），**Cannot be edited, cannot be moved**：
Please return the original text, frames, font size, and baseline of the excerpt，The assembly line reconstructs the elements, and the rendering process corrects and writes the text.

Roles in the fragment：

| Role | What is it? | Should it be turned over or not? |
|---|---|---|
| ``title`` | The words in the title | Flip，In-place replacement |
| ``number`` | Chapter number "1""2.3""A-3" | Original diagram |
| ``label`` | Tag column:Chapter 1""Annexure I""Part II" | Original diagram |
| ``leader`` | Dot and Line | Original diagram |
| ``page`` | Page number | Original diagram |
| ``author`` | Authors of the papers | Original diagram |
| ``header`` | Header and Footer: "xvi Contents" | Original diagram，Which river should I not return to? |
| ``other`` | Other（Individual words, column decorations） | Original diagram，Which river should I not return to? |
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from dataclasses import field
from typing import Any

ROLES = ("title", "number", "label", "leader", "page", "author", "header", "other")
# The words associated with these characters must be assigned to one and only one category；header / other Which river should I not return to?
ENTRY_ROLES = frozenset({"title", "number", "label", "leader", "page", "author"})
FREE_ROLES = frozenset({"header", "other"})

TEXT_LAYER_VISIBLE = "visible"
TEXT_LAYER_INVISIBLE = "invisible"  # Scanned documents on OCR Text layer：Words are pictures，The text layer is not visible

# Page number："12""12a""S2""A-3""1-7""5-35""57.1"，Or Roman numerals（The rules are the same as those for breaking down a production line）
_ARABIC_PAGE = r"(?:[A-Z]{1,2}-?)?\d{1,4}[a-z]?(?:[.\-–:]\d{1,4}){0,2}(?:[\-–]\d{1,4}(?::\d{1,4})?)?"
_ROMAN_PAGE = r"(?:[ivxlcdm]{1,7}|[IVXLCDM]{1,7})"
PAGE_RE = re.compile(rf"^(?:{_ARABIC_PAGE}|{_ROMAN_PAGE})$")
ARABIC_PAGE_RE = re.compile(rf"^{_ARABIC_PAGE}$")
# Chapter number："1""1.2""4-2""A-3""A.""IV.""§3"
NUMBER_RE = re.compile(r"^§?\s*(?:\d{1,3}(?:[.\-–]\d{1,3})*\.?|[A-Z](?:[.\-–]\d{1,3})*\.?|[IVXLCivxlc]{1,6}\.?)$")


@dataclass
class Fragment:
    id: str
    line: int  # Visual line number，From 1 Number（The rows that are stacked on top of each other in the screenshot）
    text: str
    role: str
    bbox: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    size: float = 0.0
    bold: bool = False
    italic: bool = False
    font: str = ""
    raw: dict[str, Any] = field(default_factory=dict, repr=False)  # Original version from the draft（Baseline, etc.），Please include when you reply

    @classmethod
    def from_dict(cls, data: dict) -> "Fragment":
        bbox = tuple(float(value) for value in (data.get("bbox") or (0, 0, 0, 0)))[:4]
        return cls(id=str(data.get("id") or ""), line=int(data.get("line") or 0), text=str(data.get("text") or ""),
                   role=str(data.get("role") or ""), bbox=bbox if len(bbox) == 4 else (0.0, 0.0, 0.0, 0.0),
                   size=float(data.get("size") or 0.0), bold=bool(data.get("bold")), italic=bool(data.get("italic")),
                   font=str(data.get("font") or ""), raw=dict(data))

    def to_dict(self) -> dict:
        return {**self.raw, "id": self.id, "line": self.line, "text": self.text, "role": self.role}


@dataclass
class DraftEntry:
    id: str
    fragments: list[str]
    level: int = 1
    keep: str = ""  # Reasons for not translating（Code name, name, author……）；Empty = Flip
    continues_prev_page: bool = False  # Continuing from the last, unfinished title on the previous page


@dataclass
class PageDraft:
    page_index: int
    fragments: list[Fragment]
    entries: list[DraftEntry]
    accepted: bool = True  # I acknowledge this rule（It has already been broken down into individual items）；False = The rules don't apply，Just a candidate
    reason: str = ""  # Reasons why the rules are not followed
    region: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    page_size: tuple[float, float] = (0.0, 0.0)
    text_layer: str = TEXT_LAYER_VISIBLE
    parent_block_id: str = ""
    not_toc: bool = False
    box_source: str = "text_layer"  # text_layer：Excerpts from the text layer；ocr_lines：Text lines detected in the image scan（Draw boxes and number them in the screenshot）
    column_cut: float | None = None  # Column lines for a two-column table of contents x（Recognizing the rules）；The items, starting from the left, are in the left column
    column_cut: float | None = None  # Column lines for a two-column table of contents x（Recognizing the rules）；The items, starting from the left, are in the left column

    @classmethod
    def from_dict(cls, data: dict) -> "PageDraft":
        fragments = [Fragment.from_dict(item) for item in data.get("fragments") or [] if isinstance(item, dict)]
        entries = []
        for index, item in enumerate(data.get("entries") or []):
            if not isinstance(item, dict):
                continue
            entries.append(DraftEntry(id=str(item.get("id") or f"e{index + 1}"),
                                      fragments=[str(value) for value in item.get("fragments") or []],
                                      level=int(item.get("level") or 1), keep=str(item.get("keep") or ""),
                                      continues_prev_page=bool(item.get("continues_prev_page"))))
        region = tuple(float(value) for value in (data.get("region") or (0, 0, 0, 0)))[:4]
        size = tuple(float(value) for value in (data.get("page_size") or (0, 0)))[:2]
        return cls(page_index=int(data.get("page_index") or 0), fragments=fragments, entries=entries,
                   accepted=bool(data.get("accepted", True)), reason=str(data.get("reason") or ""),
                   region=region if len(region) == 4 else (0.0, 0.0, 0.0, 0.0),
                   page_size=size if len(size) == 2 else (0.0, 0.0),
                   text_layer=str(data.get("text_layer") or TEXT_LAYER_VISIBLE),
                   parent_block_id=str(data.get("parent_block_id") or ""), not_toc=bool(data.get("not_toc")),
                   box_source=str(data.get("box_source") or "text_layer"),
                   column_cut=float(data["column_cut"]) if data.get("column_cut") is not None else None)

    def to_dict(self) -> dict:
        return {
            "page_index": self.page_index,
            "parent_block_id": self.parent_block_id,
            "region": list(self.region),
            "page_size": list(self.page_size),
            "accepted": self.accepted,
            "reason": self.reason,
            "text_layer": self.text_layer,
            "box_source": self.box_source,
            "column_cut": self.column_cut,
            "column_cut": self.column_cut,
            "not_toc": self.not_toc,
            "fragments": [fragment.to_dict() for fragment in self.fragments],
            "entries": [{"id": entry.id, "fragments": list(entry.fragments), "level": entry.level,
                         **({"keep": entry.keep} if entry.keep else {}),
                         **({"continues_prev_page": True} if entry.continues_prev_page else {})}
                        for entry in self.entries],
        }

    def copy(self) -> "PageDraft":
        return copy.deepcopy(self)

    # Search
    def by_id(self) -> dict[str, Fragment]:
        return {fragment.id: fragment for fragment in self.fragments}

    def order(self) -> dict[str, int]:
        return {fragment.id: index for index, fragment in enumerate(self.fragments)}

    def entry_of(self) -> dict[str, str]:
        """Excerpt → The corresponding entry（Take the first option from the two listed，The inspection report will be issued）."""
        found: dict[str, str] = {}
        for entry in self.entries:
            for fragment_id in entry.fragments:
                found.setdefault(fragment_id, entry.id)
        return found

    def entry(self, entry_id: str) -> DraftEntry | None:
        return next((entry for entry in self.entries if entry.id == entry_id), None)

    def role_text(self, entry: DraftEntry, role: str) -> str:
        by_id = self.by_id()
        return " ".join(by_id[f].text for f in entry.fragments if f in by_id and by_id[f].role == role).strip()

    def tidy(self) -> None:
        """The fragments within each item are arranged in the order they appear on the page；Remove empty entries. The order of the entries is not relevant here：It refers to the order of reading（The draft rules have been provided，The model can be used for ``move`` Modify），
        New items are placed in the designated location using the tool."""
        order = self.order()
        for entry in self.entries:
            entry.fragments = sorted(dict.fromkeys(f for f in entry.fragments if f in order), key=order.get)
        self.entries = [entry for entry in self.entries if entry.fragments]

    def insert_by_position(self, entry: "DraftEntry") -> None:
        """A new line inserted in the first segment is positioned closer to the front than the line that was previously in that position（If there isn't one, put it at the end）."""
        order = self.order()
        first = min((order[f] for f in entry.fragments if f in order), default=len(order))
        for index, other in enumerate(self.entries):
            if other.fragments and min(order.get(f, len(order)) for f in other.fragments) > first:
                self.entries.insert(index, entry)
                return
        self.entries.append(entry)

    def column_of(self, entry: "DraftEntry") -> int:
        """Which column is this in?（0 Left,1 Right）：The columns are arranged in columns，There is no centerline following the directory area."""
        by_id = self.by_id()
        start = by_id[entry.fragments[0]].bbox[0] if entry.fragments and entry.fragments[0] in by_id else self.region[0]
        cut = self.column_cut if self.column_cut is not None else (self.region[0] + self.region[2]) / 2
        return 0 if start < cut else 1

    def next_entry_id(self) -> str:
        numbers = [int(entry.id[1:]) for entry in self.entries if entry.id[1:].isdigit()]
        return f"e{max(numbers, default=0) + 1}"


def page_key(label: str) -> tuple[str, tuple[int, ...]] | None:
    """The "Compare Pages" button：（Prefixes for letters，The numbers）；Roman numerals are not the same."""
    label = str(label or "").strip()
    if not label or not ARABIC_PAGE_RE.match(label) or not re.search(r"\d", label):
        return None
    prefix = re.match(r"^[A-Z]*", label).group(0)
    return prefix, tuple(int(item) for item in re.findall(r"\d+", label))


def _descents(draft: PageDraft, entries: list[DraftEntry]) -> int:
    last: dict[str, tuple[int, ...]] = {}
    descents = 0
    for entry in entries:
        key = page_key(draft.role_text(entry, "page"))
        if key is None:
            continue
        prefix, numbers = key
        if prefix in last and numbers < last[prefix]:
            descents += 1
        last[prefix] = numbers
    return descents


def page_descents(draft: PageDraft) -> int:
    """In order（That's the order the model provides at the end），How many times did the page number go back?（Words with the same prefix）。 Double-column page（There are lines，Or, the entries can be taken from the table of contents
    There are at least two on the left and at least two on the right）Count each column individually, then add them up：The order of the two columns doesn't matter."""
    columns = [[entry for entry in draft.entries if draft.column_of(entry) == column] for column in (0, 1)]
    if draft.column_cut is not None or all(len(entries) >= 2 for entries in columns):
        return sum(_descents(draft, entries) for entries in columns)
    return _descents(draft, draft.entries)


__all__ = [
    "ENTRY_ROLES",
    "FREE_ROLES",
    "NUMBER_RE",
    "PAGE_RE",
    "ROLES",
    "TEXT_LAYER_INVISIBLE",
    "TEXT_LAYER_VISIBLE",
    "DraftEntry",
    "Fragment",
    "PageDraft",
    "page_descents",
    "page_key",
]

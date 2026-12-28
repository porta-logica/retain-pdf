"""Verification of the accuracy of the translated grid provided by the model：However, the grid, along with the reason for the return, was fed back into the model for revision，Don't rely solely on models.

- Original digital copy：Numbers in the translation（Including decimals）The same number of values, as in the original text；
- Superscripts and subscripts preserved as is：`<sup>a</sup>`,`<sub>2</sub>` Something that absolutely must be present and cannot be omitted or changed；
- This is unbelievable!：Besides saying keep of，The translation should include Chinese；Count as perfect matches with the original text keep；
- Same table, same translation：The same grid translation method as the original（Including the sections previously defined）.
"""
from __future__ import annotations

import re
from collections import Counter

from retainpdf_table_agent.cells import Cell
from retainpdf_table_agent.cells import plain

KEEP = "keep"
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_SCRIPT = re.compile(r"<(sup|sub)>(.*?)</\1>", re.DOTALL)
_CJK = re.compile(r"[✓-鿿]")


def numbers(text: str) -> Counter:
    return Counter(_NUMBER.findall(plain(text)))


def scripts(text: str) -> Counter:
    return Counter((tag, " ".join(body.split())) for tag, body in _SCRIPT.findall(text or ""))


def normalize_source(text: str) -> str:
    return " ".join((text or "").split()).casefold()


def check_cell(cell: Cell, value: object) -> tuple[str | None, str | None]:
    """Return (Translation or None Indicates keep, Reasons for errors or None)."""
    if value is None:
        return None, None
    if not isinstance(value, str):
        return None, "The translation should be a string（Or \"keep\"）"
    translated = value.strip()
    if not translated or translated.casefold() == KEEP or translated == cell.text:
        return None, None
    if numbers(translated) != numbers(cell.text):
        return None, f"The numbers and the original text do not match（Original text {sorted(numbers(cell.text).elements())}，Translation {sorted(numbers(translated).elements())}）"
    if scripts(translated) != scripts(cell.text):
        return None, "Superscripts and subscripts（<sup>/<sub> And the contents within）Preserve exactly as is"
    if not _CJK.search(plain(translated)):
        return None, "The translation does not contain Chinese；If you don't understand it, don't try to translate it \"keep\""
    return translated, None


def check_consistency(cells: dict[str, Cell], accepted: dict[str, str | None]) -> dict[str, str]:
    """Original text is the same, but the translation is different（All returned，Standardize the model）."""
    by_source: dict[str, set[str | None]] = {}
    for cell_id, translation in accepted.items():
        by_source.setdefault(normalize_source(cells[cell_id].text), set()).add(translation)
    errors: dict[str, str] = {}
    for cell_id, translation in accepted.items():
        variants = by_source[normalize_source(cells[cell_id].text)]
        if len(variants) > 1:
            shown = " / ".join(sorted(KEEP if value is None else value for value in variants))
            errors[cell_id] = f"The identical grid translation in the original text is inconsistent（{shown}），Standardize into one"
    return errors


__all__ = ["KEEP", "check_cell", "check_consistency", "normalize_source", "numbers", "scripts"]

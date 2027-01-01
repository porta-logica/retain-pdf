"""Check each directory title's translation individually. If any translation is incorrect, return it to the model for correction."""
from __future__ import annotations

import re

from retainpdf_toc_agent.contract import GlossaryTerm

_CJK = re.compile(r"[✓-䶿One-鿿👍-﫿]")
_LETTER_WORD = re.compile(r"[A-Za-z]{2,}")
_DIGITS = re.compile(r"\d+")
_LEADING_NUMBER = re.compile(r"^\s*(?:No. 1\s*)?(\d+(?:[.\-–]\d+)*)\s*(?:Chapter|Segment)?[.．,:：]?\s+")
MAX_LENGTH_RATIO = 4

REASON_EMPTY = "empty"
REASON_NOT_TRANSLATED = "not_translated"
REASON_NUMBER_CHANGED = "number_changed"
REASON_NUMBER_MISSING = "number_missing"
REASON_TOO_LONG = "too_long"
REASON_GLOSSARY = "glossary_not_used"
REASON_MULTILINE = "multiline"

REASON_HINTS = {
    REASON_EMPTY: "The translation is empty",
    REASON_NOT_TRANSLATED: "Not translated into Chinese",
    REASON_NUMBER_CHANGED: "There are numbers that were not present in the original text（Do not include chapter numbers or page numbers）",
    REASON_NUMBER_MISSING: "The numbers in the original text are missing",
    REASON_TOO_LONG: "Too long，The title should be concise",
    REASON_GLOSSARY: "Not translated according to the glossary",
    REASON_MULTILINE: "The translation should be written in one line",
}


def tidy(translation: str, *, number: str = "") -> str:
    """Things that are commonly removed from the model：Leading and trailing whitespace, quotes, and periods；Repeated chapter headings at the beginning（"1 "Audience analysis"→"Audience Analysis"）."""
    text = " ".join(str(translation or "").split())
    text = text.strip("\"'“”‘’" "").rstrip("..")
    if number:
        match = _LEADING_NUMBER.match(text)
        if match and match.group(1) == number:
            text = text[match.end():]
    return text.strip()


def check_title(source: str, translation: str, *, glossary: tuple[GlossaryTerm, ...] = ()) -> str:
    """Return an empty string if the input is invalid，Return reason（``REASON_*``）."""
    if not translation.strip():
        return REASON_EMPTY
    if "\n" in translation:
        return REASON_MULTILINE
    # Title: One Word（API,Python Names and abbreviations of this type）Please keep it as is, verbatim；The original text with more than two words must have Chinese
    if len(_LETTER_WORD.findall(source)) >= 2 and not _CJK.search(translation):
        return REASON_NOT_TRANSLATED
    source_numbers = _DIGITS.findall(source)
    translated_numbers = _DIGITS.findall(translation)
    if any(number not in source_numbers for number in translated_numbers):
        return REASON_NUMBER_CHANGED
    if any(number not in translated_numbers for number in source_numbers):
        return REASON_NUMBER_MISSING
    if len(translation) > max(12, len(source) * MAX_LENGTH_RATIO):
        return REASON_TOO_LONG
    lowered = source.lower()
    for term in glossary:
        if term.source.lower() in lowered and term.target not in translation:
            return REASON_GLOSSARY
    return ""


def glossary_for(title: str, glossary: tuple[GlossaryTerm, ...]) -> tuple[GlossaryTerm, ...]:
    lowered = title.lower()
    return tuple(term for term in glossary if term.source and term.target and term.source.lower() in lowered)


__all__ = ["REASON_HINTS", "check_title", "glossary_for", "tidy"]

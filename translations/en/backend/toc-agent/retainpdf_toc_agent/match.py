"""Main title corresponds to the heading in the table of contents：Original text is the same（Ignore case, spaces, and leading/trailing punctuation）Let's use the same translation name.

The main title often includes chapter numbers（"1 Analyzing the Audience""2.3 Choose the right word""4-2 Separation""Chapter 1: Operators"
"Appendix A Matlab Code"），The title of the menu item does not contain：Remove the chapter number at the beginning and then compare，The translation should still include chapter numbers before the translated text
（"1 "Translation Name", "No. "1Chapter "Translation Title", "Appendix"A "Translated Title"）. Unidentified（"Chapter 1"This chapter, which has been re-written and restructured."）Do not touch，Hand it over to a standard translator.

When comparing, do not consider case sensitivity, spaces, punctuation at the beginning and end, or accents（In the text layer, "ö"Break it down into "o"Add a single line break"："Schr ̈odinger"）.
"""
from __future__ import annotations

import re
import unicodedata

# Chapter number "1""2.3""4-2"（Some books use hyphenated numbering）
_NUMBER_PREFIX = re.compile(r"^(\d+(?:[.\-–]\d+)*)\.?\s+(\S.*)$")
_CHAPTER_PREFIX = re.compile(r"^chapter\s+(\d+)\s*[:.\-–—]?\s+(\S.*)$", re.IGNORECASE)
_APPENDIX_PREFIX = re.compile(r"^appendix\s+([A-Z]|\d+)\s*[:.\-–—]?\s+(\S.*)$", re.IGNORECASE)
_SPACE_BEFORE_MARK = re.compile(r"\s+(?=[\u0300-\u036f\u00a8\u00b4\u02c6-\u02dd])")
_SPACING_ACCENTS = str.maketrans({"\u00a8": "", "\u00b4": "", "\u02c6": "", "\u02c7": "", "\u02d8": "", "\u02d9": "", "\u02da": "", "\u02db": "", "\u02dc": "", "\u02dd": ""})
_EDGE_PUNCT = " \t.:：;；,，-–—·•\"'“”‘’()（）[]"


def title_key(text: str) -> str:
    text = _SPACE_BEFORE_MARK.sub("", str(text or "")).translate(_SPACING_ACCENTS)
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("’", "'").replace("‘", "'").replace("–", "-").replace("—", "-")
    return " ".join(text.split()).strip(_EDGE_PUNCT).casefold()


def split_number(text: str) -> tuple[str, str]:
    """"2.3 Choose the right word"→（"2.3"，"Choose the right word"）；If there's no chapter number, it means:（""，Original text）."""
    match = _NUMBER_PREFIX.match(" ".join(str(text or "").split()))
    return (match.group(1), match.group(2)) if match else ("", str(text or ""))


def title_variants(text: str) -> set[str]:
    """A comparison key：The entire sentence，Remove the chapter number, "Chapter 1:""Appendix A"Prefix"（When identifying the context, use it in comparison to both the list item and the main title）."""
    flat = " ".join(str(text or "").split())
    keys = {title_key(flat)}
    for pattern in (_NUMBER_PREFIX, _CHAPTER_PREFIX, _APPENDIX_PREFIX):
        match = pattern.match(flat)
        if match:
            keys.add(title_key(match.group(2)))
    keys.discard("")
    return keys


def heading_translation(text: str, translations_by_key: dict[str, str]) -> str | None:
    """Translated title of the main text：The entire sentence should be used as a complete sentence；Remove the chapter number，Specifically, it refers to "Chapter Number" "Translation Title""""
    whole = translations_by_key.get(title_key(text))
    if whole:
        return whole
    flat = " ".join(str(text or "").split())
    for pattern, compose in (
        (_NUMBER_PREFIX, lambda label, zh: f"{label} {zh}"),
        (_CHAPTER_PREFIX, lambda label, zh: f"No. 1{label}Chapter {zh}"),
        (_APPENDIX_PREFIX, lambda label, zh: f"Appendix{label.upper()} {zh}"),
    ):
        match = pattern.match(flat)
        translated = translations_by_key.get(title_key(match.group(2))) if match else None
        if translated:
            return compose(match.group(1), translated)
    return None


__all__ = ["heading_translation", "split_number", "title_key", "title_variants"]

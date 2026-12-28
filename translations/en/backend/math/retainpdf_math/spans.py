"""Find the formula within the text：`$...$` Within the industry,`$$...$$` Between lines（According to the un-escaped `$` Cut，The odd-numbered segments are defined by the formula）."""

from __future__ import annotations

import re

UNESCAPED_INLINE_DOLLAR_RE = re.compile(r"(?<!\\)\$")
# Inline code `…`：Inside `$` Means "literally"（`echo $HOME`,`s/a$/b/`），Not including formula boundaries
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")


def has_balanced_inline_math_delimiters(text: str) -> bool:
    """Un-escaped `$` In pairs（`\\$` The literal dollar sign ($)，Code within the same scope `$` Not included）.

    Translation: "`$` "Only this ruling applies"（2026-11-26，S02）：classic Quality verification（`quality.py`）、It is used for cache requests, suspicious translated text reading logs, etc.；
    agent The core only allows the use of standard libraries，`retainpdf_translation_agent.checks.dollars_balanced` It is a copy of the same rule，In the translation testing, consistency between the two sides is crucial."""
    return len(UNESCAPED_INLINE_DOLLAR_RE.findall(INLINE_CODE_RE.sub(" ", text or ""))) % 2 == 0


# `$$...$$` First, recognize：Press `$` The method of cutting and taking odd-numbered segments `$$` It will separate even and odd errors，The formula within the brackets is completely missing（math_safety The old way of writing is like this）.
_FORMULA_RE = re.compile(r"(?<!\\)\$\$(.+?)(?<!\\)\$\$|(?<!\\)\$(.+?)(?<!\\)\$", re.S)


def formula_spans(text: str) -> list[tuple[str, bool]]:
    """Each formula in the text：(TeX（Does not include `$`）, Is it a formula within the text?)，In the order they appear；Skip empty，The one who won `$` Not included."""
    spans = []
    for match in _FORMULA_RE.finditer(text or ""):
        display = match.group(1) is not None
        tex = match.group(1) if display else match.group(2)
        if tex.strip():
            spans.append((tex, display))
    return spans


def math_spans(text: str) -> list[str]:
    """Each formula in the text: TeX（Does not include `$`），In the order they appear."""
    return [tex for tex, _display in formula_spans(text)]


def compact_tex(tex: str) -> str:
    """Use this to compare two formulas and see if they are the same：Remove all whitespace."""
    return re.sub(r"\s+", "", tex or "")


__all__ = [
    "INLINE_CODE_RE",
    "UNESCAPED_INLINE_DOLLAR_RE",
    "compact_tex",
    "formula_spans",
    "has_balanced_inline_math_delimiters",
    "math_spans",
]

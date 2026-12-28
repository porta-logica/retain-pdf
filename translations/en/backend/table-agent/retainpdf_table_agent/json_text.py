"""Extract from the model's response JSON Text of the object（Standard Library）.

Literal translation base ``retainpdf_translation.llm.shared.response_parsing.extract_json_text`` And
``structured_output.escape_latex_backslashes``：The core only allows the use of standard libraries，Cannot import Base；The behavior should be consistent with that of the grassroots，
The test of the cable bundle: Comparing the results of inputting data on both sides with the same batch（``tests/test_engine_wiring.py``）。The base has been modified，This is also being updated.
"""
from __future__ import annotations

import json
import re

_JSON_QUOTE_TRANSLATION = str.maketrans(
    {
        "“": '"',
        "”": '"',
        "„": '"',
        "‟": '"',
        "‘": '"',
        "’": '"',
        "‚": '"',
        "‛": '"',
        "：": ":",
    }
)
_JSON_KEY_PREFIX_RE = re.compile(r'^\s*"translations"\s*:', re.DOTALL)
_UNICODE_ESCAPE_HEX_RE = re.compile(r"[0-9a-fA-F]{4}")
_SHORT_JSON_ESCAPES = frozenset("bfnrt")


def escape_latex_backslashes(text: str) -> str:
    r"""Prevent model from leaking sensitive information LaTeX Backslash completed ``\\``，Pass it on ``json.loads``.

    The model is often used in JSON Write directly in the string ``$\beta$``,``$\rho$``.JSON The only legal escape is
    ``\" \\ \/ \b \f \n \r \t \uXXXX``，And ``\beta`` ``\frac`` ``\nu`` ``\rho``
    ``\theta`` Just right ``\b \f \n \r \t`` Introduction，Will be silently interpreted as the backspace key / Go to the next page / New line /
    Enter / Tab character；``\alpha`` For example, if a rule is directly invalid, it will cause parsing to fail. Determine the rule（Go from left to right, and reverse each backslash，
    Paired ``\\`` Skip to the main content，Will not be subjected to secondary processing）：

    - ``\"`` ``\\`` ``\/``：Legal escape，Preserved as is；
    - ``\u`` Followed by 4 Hexadecimal representation：Legal unicode Escape，Preserved as is；
    - ``\b \f \n \r \t`` Next**Not**Lowercase ASCII Letter：Treat as a true transit, preserve
      （``\n- Item``,``\nNote``,``\t1`` Still, use line breaks / Creating a table）；
    - ``\b \f \n \r \t`` Followed immediately by a lowercase letter：As LaTeX Command（``\beta`` ``\frac``
      ``\nu`` ``\rho`` ``\theta``），Complete the literal backslash；
    - The rest（``\alpha`` ``\{`` ``\,`` ``\underline`` Waiting for illegal re-interpretation）：Complete the literal backslash.

    Known cost：New line / Connect directly to the lowercase English word after creating the table（As ``"\nthe"``）Will be considered LaTeX，
    Obtain the literal meaning ``\nthe`` Instead of using line breaks —— Guidance primarily in Chinese is acceptable.
    """
    if "\\" not in text:
        return text
    out: list[str] = []
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if char != "\\":
            out.append(char)
            index += 1
            continue
        nxt = text[index + 1] if index + 1 < length else ""
        if nxt in {'"', "\\", "/"}:
            out.append(text[index : index + 2])
            index += 2
            continue
        if nxt == "u" and _UNICODE_ESCAPE_HEX_RE.fullmatch(text[index + 2 : index + 6]):
            out.append(text[index : index + 6])
            index += 6
            continue
        if nxt and nxt in _SHORT_JSON_ESCAPES:
            after = text[index + 2] if index + 2 < length else ""
            if not ("a" <= after <= "z"):
                out.append(text[index : index + 2])
                index += 2
                continue
        out.append("\\\\")
        index += 1
    return "".join(out)


def extract_json_text(content: str) -> str:
    text = (content or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    # First, try it as is：Legal JSON The string might already contain double quotes and full-width colons（"Vue’s""“Effects”"Note:："），
    # "Replacing everything will ruin everything." JSON Fix——Style guides, terminology previews, and member analyses have all suffered significant failures due to this.
    # Cannot be parsed as-is，I only used quotation marks for "model" / The full-width colon is written JSON Replace "structure".
    verbatim = _verbatim_json_object(text)
    if verbatim is not None:
        return verbatim
    text = _normalize_loose_json_text(text)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("Model response does not contain a JSON object.")
    return text[start : end + 1]


def _verbatim_json_object(text: str) -> str | None:
    """Outer layer ``{...}`` Able to parse as is（Contains supplement LaTeX After the backslash）Return it，Otherwise None."""
    # Forgot the outermost curly braces, so... "translations": The initial response needs to start with adding the curly braces first，You cannot treat any one item as a whole.
    if _JSON_KEY_PREFIX_RE.match((text or "").strip().translate(_JSON_QUOTE_TRANSLATION)):
        return None
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end < start:
        return None
    candidate = text[start : end + 1]
    for attempt in (candidate, escape_latex_backslashes(candidate)):
        try:
            json.loads(attempt)
        except (ValueError, TypeError):
            continue
        return candidate
    return None


def _normalize_loose_json_text(text: str) -> str:
    normalized = (text or "").strip().translate(_JSON_QUOTE_TRANSLATION).strip()
    if _JSON_KEY_PREFIX_RE.match(normalized):
        normalized = "{" + normalized + "}"
    return normalized


__all__ = ["extract_json_text"]

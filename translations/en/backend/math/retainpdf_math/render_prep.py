"""Rewriting individual formulas before passing them to the renderer——Here's how to modify it during rendering:，The formula rendering check during the translation phase is also modified in this way，The only way to truly hand over is to inspect
The appearance of the renderer（Real-life examples：Model writing `R_e/\\AA`，MathJax I don't agree `\\AA`，However, before rendering, it had been modified to: `Å`，PDF That's great!；Do not rewrite it first
It will wrongly accuse the model）.

Originally was render/layout/inline_content/core/inline_math.py Inside sanitize_direct_typst_inline_math Embedded functions，
Moved as is，The behavior remains the same.
"""

from __future__ import annotations

import re

from retainpdf_math.normalize import normalize_formula_for_latex_math
from retainpdf_math.source_repair import balance_left_right
from retainpdf_math.source_repair import collapse_doubled_command_backslashes
from retainpdf_math.source_repair import separate_double_scripts


# The symbol ℰ.mitex 0.2.7 Within the text group, put the `\AA` / `\aa` / `\r{A}` / `\mathring{A}` Translated
# Typst Code `circle(A)` / `circle[A];` / `mathring[A];` However, I don't seek validation，The text is printed on the page
# "circle(A)"；In mathematical models `\AA` Make it italic 𝐴̊，`\aa` It also turned out to be a major success 𝐴̊.Unicode of Å / å
# Output in both modes, preserving the original source code，Therefore, we should rewrite everything using the characters themselves. Control words should be followed by `{}` Eat them all at once；
# The following spaces should be preserved（LaTeX It will swallow it，However, in the translation, `1 \AA thick` Apparently, what's desired is a space）.
_ANGSTROM_COMMAND_RE = re.compile(r"\\(AA|aa)(?![A-Za-z])(?:\{\})?")
_RING_ACCENT_RE = re.compile(r"\\r(?:\s*\{\s*([Aa])\s*\}|\s+([Aa])(?![A-Za-z]))")
# `\mathring{A}` Only modify within the text group：Mathematical model mitex Rendering is correct，Moreover, it is often referred to as "the collection" A of
# "Internal" - this type of mathematical notation，It's not E.
_MATHRING_A_RE = re.compile(r"\\mathring(?:\s*\{\s*([Aa])\s*\}|\s+([Aa])(?![A-Za-z]))")
_LATEX_TEXT_GROUP_RE = re.compile(r"\\(?:text|textrm|textup|textnormal|textit|textbf|textsf|texttt)\s*\{")
_ANGSTROM_BY_LETTER = {"A": "Å", "a": "å"}


def _ring_letter(match: re.Match[str]) -> str:
    return _ANGSTROM_BY_LETTER[match.group(1) or match.group(2)]


def _replace_angstrom_commands(text: str) -> str:
    text = _ANGSTROM_COMMAND_RE.sub(lambda match: _ANGSTROM_BY_LETTER[match.group(1)[0]], text)
    return _RING_ACCENT_RE.sub(_ring_letter, text)


def _replace_in_latex_text_groups(expr: str, replacer) -> str:
    chunks: list[str] = []
    index = 0
    while True:
        match = _LATEX_TEXT_GROUP_RE.search(expr, index)
        if match is None:
            chunks.append(expr[index:])
            return "".join(chunks)
        body_start = match.end()
        cursor = body_start
        depth = 1
        while cursor < len(expr):
            char = expr[cursor]
            if char == "\\":
                cursor += 2
                continue
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    break
            cursor += 1
        if depth != 0:
            chunks.append(expr[index:])
            return "".join(chunks)
        chunks.append(expr[index:body_start])
        chunks.append(replacer(expr[body_start:cursor]))
        index = cursor


def normalize_angstrom_in_math(expr: str) -> str:
    if "\\" not in (expr or ""):
        return expr
    expr = _replace_in_latex_text_groups(expr, lambda body: _MATHRING_A_RE.sub(_ring_letter, body))
    return _replace_angstrom_commands(expr)


def normalize_angstrom_in_text(text: str) -> str:
    # Outside the formula `\AA` cmarker Print the backslash exactly as it is. Here, only recognize `\AA` / `\aa`：Essays `\r`
    # It could be something else（Path, escape fragments），No.
    if "\\" not in (text or ""):
        return text
    return _ANGSTROM_COMMAND_RE.sub(lambda match: _ANGSTROM_BY_LETTER[match.group(1)[0]], text)


def prepare_formula_for_render(expr: str, *, display: bool) -> tuple[str, bool]:
    """A formula（Does not include `$`）→ (Rewritten content, Is it still a formula?).Some variations will directly become plain text（® 、Table cell names）。"""
    if expr in {"^®", "^{®}", r"^\circled{R}", r"^\textcircled{R}"}:
        return "®", False
    spreadsheet_cell = re.fullmatch(r"\\([A-Za-z]{1,3})\\([0-9]{1,7})", expr)
    if spreadsheet_cell:
        return f"{spreadsheet_cell.group(1)}{spreadsheet_cell.group(2)}", False
    # The following repairs were made to: OCR / Model output，Not mitex Skill gap，So, we'll keep it.
    # Article 1: Previously, it was unconditional，The matrix/cases Newline character `\\` Also, merge these，I made it myself
    # `unknown command: \b`——The constraints and reasons are all source_repair Inside.
    expr = collapse_doubled_command_backslashes(expr)
    expr = separate_double_scripts(expr)
    expr = balance_left_right(expr)
    expr = re.sub(r"\\langlen\b", r"\\langle n", expr)
    expr = re.sub(r"\\angle(?=[A-Za-z])", r"\\angle ", expr)
    # Do not rewrite prefix scripts (e.g. ⟨^{N} → ⟨{}^{N}).
    # That regex treated LaTeX "\ " (backslash-space) as a delimiter and
    # corrupted temperatures like -78\ ^{\circ}\mathrm{C} into -78\{}^{\circ}...
    # Prefix-script form is owned by translation (protect / match-then-translate);
    # rendering only does light mitex-compatible delimiter/symbol cleanup.
    expr = re.sub(r"\\circled\s*\{\s*\\times\s*\}", r"\\otimes", expr)
    expr = re.sub(r"\\circled\s*\{\s*\\parallel\s*\}", r"\\circ", expr)
    expr = re.sub(r"\\circled\s*\{\s*([^{}]+?)\s*\}", r"\1", expr)
    expr = normalize_angstrom_in_math(expr)
    if display:
        expr = normalize_formula_for_latex_math(expr)
    return expr, True


__all__ = [
    "normalize_angstrom_in_math",
    "normalize_angstrom_in_text",
    "prepare_formula_for_render",
]

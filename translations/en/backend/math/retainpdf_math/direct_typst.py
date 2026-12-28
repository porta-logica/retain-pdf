"""direct_typst The translation adheres to a strict, mechanical format.

direct_typst The model directly outputs the result `$...$` inline LaTeX(Rendering is performed by mitex Analysis).
The model reliably performs semantic tasks(Identify formulas, translate, and fix OCR Damage),However, there are occasional violations of the mechanical format
Rules:`$...$` Adjacent to and directly following the main text `$..$$..$`、Double slash commands. These rules apply to `$`
Under the condition of a defined boundary, text operations must be deterministic,Ensured uniformity in translation by this module(Before validation, cache it
Front),Instead of relying on prompts to make the model self-regulate.

`$` Scan Semantic Alignment Rendering Layer tokenizer(render/layout/text_tokens.py),
For neatness and rendering during translation passthrough The determination of span boundaries is consistent. The rendering layer's existing layout chains
(surround_inline_math_with_spaces Waiting)Stay still,As a fallback mechanism for idempotent operations on old cached entries.
This module only relies on retainpdf_math Myself:Translation and rendering are obtained from here,The two cannot coexist import.
(It turned out to be a conveyor belt services/pipeline_shared/direct_typst_math.py,When translating, move the formula package forward.)
"""

from __future__ import annotations

import re
import unicodedata

from retainpdf_math.registry import mitex_rewrite_database
from retainpdf_math.source_repair import (
    collapse_doubled_command_backslashes,
)

MAX_INLINE_MATH_CHARS = 1200

_LEFT_NO_SPACE = set("([{\"'“‘（[““")
_RIGHT_NO_SPACE = set(".,;:!?)]}，.！？；：,（）[ ] " " 『 』")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")


def _is_cjk_char(char: str) -> bool:
    if not char:
        return False
    code = ord(char)
    return 0x3400 <= code <= 0x4DBF or 0x4E00 <= code <= 0x9FFF or 0x3000 <= code <= 0x303F or 0xFF00 <= code <= 0xFFEF


def is_fullwidth_punctuation(char: str) -> bool:
    """Full-width / Chinese punctuation（，。、；：？！（）" "…）。 They have inherent visual spacing，There should not be any spaces added between formulas and their corresponding symbols：
    "， $x$"There's a clear gap here."（31 This book contains: 319 Like this）."""
    if not char or len(char) != 1:
        return False
    code = ord(char)
    if not (0x3000 <= code <= 0x303F or 0xFF00 <= code <= 0xFFEF):
        return False
    return unicodedata.category(char).startswith("P")


def _is_escaped(text: str, index: int) -> bool:
    backslashes = 0
    cursor = index - 1
    while cursor >= 0 and text[cursor] == "\\":
        backslashes += 1
        cursor -= 1
    return backslashes % 2 == 1


def has_balanced_unescaped_dollars(text: str) -> bool:
    source = text or ""
    count = sum(
        1
        for index, char in enumerate(source)
        if char == "$" and not _is_escaped(source, index)
    )
    return count % 2 == 0


_LATEX_MARKER_RE = re.compile(r"\\[A-Za-z]{2,}|\^\{|_\{")


def close_trailing_inline_math(text: str) -> str:
    """The last inline formula is not closed（Single `$` The number of them is odd, and the last one is `$` From the end, it's clear that it's... LaTeX）：Add an ending here `$`.

    OCR The output sometimes gets cut off in the middle of the last formula，Closing remarks `$` It was lost（2026-11-02 GLM Give one page Goldstone The chart section，
    67 One `$`）。 If not, this section should start from that `$` Let's get started with the main content，The entire paragraph LaTeX Exactly as printed on the page. Followed by Chinese, line breaks, and "too long"，
    Or, it's not clear LaTeX（Price `$5`）None of them moved.
    """
    source = str(text or "")
    singles = [
        index
        for index, char in enumerate(source)
        if char == "$"
        and not _is_escaped(source, index)
        and source[index - 1 : index] != "$"
        and source[index + 1 : index + 2] != "$"
    ]
    if len(singles) % 2 == 0:
        return source
    tail = source[singles[-1] + 1 :]
    if (
        not tail.strip()
        or len(tail) > MAX_INLINE_MATH_CHARS
        or "\n" in tail
        or any(_is_cjk_char(char) for char in tail)
        or not _LATEX_MARKER_RE.search(tail)
    ):
        return source
    return source.rstrip() + "$"


def _match_display_math(text: str, index: int) -> int:
    if not text.startswith("$$", index) or _is_escaped(text, index):
        return index
    cursor = index + 2
    while cursor + 1 < len(text):
        if text[cursor] == "\\":
            cursor += 2
            continue
        if text.startswith("$$", cursor):
            return cursor + 2
        cursor += 1
    return index


def _match_inline_math(text: str, index: int) -> int:
    if (
        text[index] != "$"
        or text.startswith("$$", index)
        or _is_escaped(text, index)
        or index + 1 >= len(text)
    ):
        return index
    cursor = index + 1
    while cursor < len(text):
        if cursor - index > MAX_INLINE_MATH_CHARS:
            return index
        char = text[cursor]
        if char == "\n":
            return index
        if char == "\\":
            cursor += 2
            continue
        if char == "$":
            body = text[index + 1 : cursor].strip()
            return cursor + 1 if body else index
        cursor += 1
    return index


def _scan_math_spans(text: str) -> list[tuple[int, int, bool]]:
    spans: list[tuple[int, int, bool]] = []
    index = 0
    while index < len(text):
        if text[index] == "$":
            end = _match_display_math(text, index)
            if end > index:
                spans.append((index, end, True))
                index = end
                continue
            end = _match_inline_math(text, index)
            if end > index:
                spans.append((index, end, False))
                index = end
                continue
        index += 1
    return spans


def _collapse_newlines_inside_inline_math(text: str) -> str:
    # Align rendering layers normalize_direct_typst_inline_math_whitespace:inline Mathematics
    # Internal line breaks will cause the scanner to reject the recognition of that span,It must be folded flat before scanning.
    chunks: list[str] = []
    index = 0
    in_inline_math = False
    while index < len(text):
        char = text[index]
        next_char = text[index + 1] if index + 1 < len(text) else ""
        if char == "$" and not _is_escaped(text, index):
            if next_char == "$":
                chunks.append("$$")
                index += 2
                continue
            in_inline_math = not in_inline_math
            chunks.append(char)
            index += 1
            continue
        if in_inline_math and char in "\r\n":
            if not chunks or chunks[-1] != " ":
                chunks.append(" ")
            index += 1
            while index < len(text) and text[index] in "\r\n\t ":
                index += 1
            continue
        chunks.append(char)
        index += 1
    return "".join(chunks)


def _normalize_math_body(value: str, *, display: bool) -> str:
    marker = "$$" if display else "$"
    body = value[len(marker) : len(value) - len(marker)]
    body = collapse_doubled_command_backslashes(body)
    return f"{marker}{body}{marker}"


def normalize_direct_typst_translation(text: str) -> str:
    source = str(text or "")
    if not source or "$" not in source:
        return source
    if not has_balanced_unescaped_dollars(source):
        # Imbalance in delimiters indicates structural damage,Hand over math_delimiter_unbalanced Verification and
        # LLM Repair and process the original text,Do not perform corrections on incomplete input.
        return source
    source = _collapse_newlines_inside_inline_math(source)
    spans = _scan_math_spans(source)
    if not spans:
        return source
    chunks: list[str] = []
    last_end = 0
    prev_span_end = -1
    for start, end, display in spans:
        before = source[last_end:start]
        # Do not leave spaces between full-width punctuation and formulas："， $x$"→"，$x$"，"$x$ 。」→"$x$。」。
        if last_end > 0 and before[:1] in (" ", "\t") and is_fullwidth_punctuation(before.lstrip(" \t")[:1]):
            before = before.lstrip(" \t")
        stripped = before.rstrip(" \t")
        if stripped != before and is_fullwidth_punctuation(stripped[-1:]):
            before = stripped
        chunks.append(before)
        expr = _normalize_math_body(source[start:end], display=display)
        prev_char = before[-1:] if before else (source[start - 1] if start > 0 else "")
        next_char = source[end] if end < len(source) else ""
        # Only repair instances that are clearly in violation:Adjacent to the Chinese text,Or, two formulas can be directly adjacent to each other
        # ($a$$b$).ASCII Adjacent properties——The translation may contain literal renderings $ Variable(As $rem),
        # The scanner will scan `$rem ... $` Misinterpreted as a gap,Adding spaces will corrupt the literal text.
        prefix = " " if (
            _is_cjk_char(prev_char) and prev_char not in _LEFT_NO_SPACE and not is_fullwidth_punctuation(prev_char)
        ) or start == prev_span_end else ""
        suffix = " " if (
            _is_cjk_char(next_char) and next_char not in _RIGHT_NO_SPACE and not is_fullwidth_punctuation(next_char)
        ) else ""
        chunks.append(f"{prefix}{expr}{suffix}")
        last_end = end
        prev_span_end = end
    tail = source[last_end:]
    if tail[:1] in (" ", "\t") and is_fullwidth_punctuation(tail.lstrip(" \t")[:1]):
        tail = tail.lstrip(" \t")
    chunks.append(tail)
    return _MULTI_SPACE_RE.sub(" ", "".join(chunks))


# Unrenderable style → Tips for replacing models. The rules are in retainpdf_math of latex_commands.json，
# For each of the pipeline The status has been verified by the true compile gate；Before adding anything inside, first perform a thorough test of the gate——
# Rendering failure is more likely due to version incompatibility，Not due to insufficient coverage（0.2.6 Downgrade to the old version Typst Symbol Name，Previously misinterpreted as
# "mitex "Not supported"，Create a set of comprehensive downgrade rules）.
MITEX_REWRITE_DATABASE: tuple[tuple[str, str], ...] = mitex_rewrite_database()


def find_mitex_rewrites(text: str) -> list[tuple[str, str]]:
    source = str(text or "")
    if "\\" not in source:
        return []
    matched: list[tuple[str, str]] = []
    for command, preferred in MITEX_REWRITE_DATABASE:
        if re.search(re.escape(command) + r"(?![A-Za-z])", source):
            matched.append((command, preferred))
    return matched


__all__ = [
    "MITEX_REWRITE_DATABASE",
    "close_trailing_inline_math",
    "find_mitex_rewrites",
    "has_balanced_unescaped_dollars",
    "is_fullwidth_punctuation",
    "normalize_direct_typst_translation",
]

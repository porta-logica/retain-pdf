"""Formulas that can be evaluated without a renderer：Braces are mismatched, and the translation resulted in a loss LaTeX Command."""

from __future__ import annotations

import collections
import re

from retainpdf_math.registry import command_aliases
from retainpdf_math.registry import expected_to_drift
from retainpdf_math.spans import compact_tex
from retainpdf_math.spans import math_spans


LATEX_COMMAND_RE = re.compile(r"\\([A-Za-z]+)")

# What constitutes a loss, and which spellings are equivalent?——The rules are in latex_commands.json（registry.py），This is only for consumption.
# The first version had these two tables handwritten in this document，Therefore, the "do not replace" list in the prompt doesn't align with the instructions：`\pmb` In
# This is considered `\mathbf` Equivalent folding method，However, the prompt explicitly prohibits that replacement. Consistency in the registration form
# Currently, the gate is focused on these types of conflicts.
EXPECTED_TO_DRIFT = expected_to_drift()
COMMAND_ALIASES = command_aliases()


def _semantic_commands(text: str) -> collections.Counter:
    return collections.Counter(
        COMMAND_ALIASES.get(name, name)
        for name in LATEX_COMMAND_RE.findall(text or "")
        if name not in EXPECTED_TO_DRIFT
    )


def _braces_balanced(tex: str) -> bool:
    depth = 0
    index = 0
    while index < len(tex):
        char = tex[index]
        if char == "\\":
            index += 2  # \{ \} \\ All are escaped，Do not include parentheses
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth < 0:
                return False
        index += 1
    return depth == 0


def unbalanced_brace_math_spans(source_text: str, translated_text: str) -> list[str]:
    """In the translation, the curly braces are not paired, while in the original text, there are no similar formulas with the same notation.

    `$` Having pairs doesn't necessarily mean the formula can be rendered：Real-life examples `$\\rho_{s}(\\mathbf{r}}) = \\rho_{0}(\\mathbf{r})$` One more `}`，
    MathJax Parsing failed，PDF Here, you can only... LaTeX Present the text exactly as it is formatted. If the original text does not have corresponding elements, do not pair them（OCR Brought about）Not included，
    To prevent further damage from occurring, even after repeated attempts to fix it.
    """
    source_unbalanced = {compact_tex(span) for span in math_spans(source_text) if not _braces_balanced(span)}
    return [
        span
        for span in math_spans(translated_text)
        if not _braces_balanced(span) and compact_tex(span) not in source_unbalanced
    ]


def dropped_latex_commands(source_text: str, translated_text: str) -> dict[str, int]:
    """The original text contains elements that are missing in the translation LaTeX Command，Count based on the number of items lost.

    Why is this needed?：direct_typst In the model, the entire text with formulas is directly processed——It must
    Modify the formula（Original text OCR None `$...$` Delimiters，To be identified and encapsulated by the model），However, once you take action，
    It will also be convenient"Repair"Some items that were originally in good condition. Verified with a sample of actual products：Original text 998 One command，Translation
    Keep only 712 One，`\\mathsf` Replaced with `\\delta`,`\\mathbb` Replaced with `\\mathrm`,
    `\\cdot` Simply disappear.

    These losses are silent：The translated text reads smoothly，Also, formulas can be rendered，It's simply not the same as the original.
    You won't be able to see it without this check.

    Count only**Semantics**Instructions. The first version also includes the rewriting of "equivalence"，Consequently, the exaggeration was outrageous：A real-world task
    Report158 Includes formulas,79 `discard` command（50%）"，其中 140 Next `A ^ { \prime }` Written
    `A\'`——Referring to the same mathematical object. Using this number as a basis，It can lead to people fixing a problem that doesn't actually exist.
    Therefore, the equivalent expression must be either "enter" or EXPECTED_TO_DRIFT，Either advance, or retreat COMMAND_ALIASES Collapse.

    First, as warning Record, not error：First, gather data，Decide whether or not to upgrade to a hard error.
    """
    source = _semantic_commands(source_text)
    translated = _semantic_commands(translated_text)
    return {name: count for name, count in (source - translated).items() if count > 0}


__all__ = [
    "COMMAND_ALIASES",
    "EXPECTED_TO_DRIFT",
    "LATEX_COMMAND_RE",
    "dropped_latex_commands",
    "unbalanced_brace_math_spans",
]

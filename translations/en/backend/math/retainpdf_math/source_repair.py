"""OCR In the product, we need to LaTeX Repairing specific parts of the original text.

The difference between downgrading and rewriting：This is where the repair was done**The original text was already flawed**（OCR Correcting errors, splitting a command, or combining commands），
This is not "rendering engine incompatibility, so I'm changing the syntax." The latter belongs to the registration table（retainpdf_math of latex_commands.json）.

This distinction is not about being overly meticulous. Each downgrade and rewrite represents a silent loss of fidelity，Furthermore, it's often a case of version incompatibility
Misdiagnosis；OCR Restoration aims to return to the original meaning. The two concepts are often confused，When cleaning up, all matching pairs will be deleted together，Or, alternatively,
Let's leave them both behind.
"""

from __future__ import annotations

import re


# `\\` In these environments, is**Newline character**，Not being OCR Rewrote the backslash.
_ROW_SEPARATOR_CONTEXT_RE = re.compile(r"\\(?:begin|substack|atop|matrix|cases|array)\b")

# A command name must consist of at least two letters. A single letter is not sufficient（`\\b`,`\\c`）In mathematics, it's not really a command，
# And `\begin{cases} a \\b & ...` in `b` "恰恰" is a variable.
_DOUBLED_COMMAND_RE = re.compile(r"\\{2,}(?=[A-Za-z]{2,})")


def collapse_doubled_command_backslashes(expr: str) -> str:
    """Take OCR Write heavily `\\\\mu` Restore to `\\mu`——But don't use the newline character when换行符 `\\\\`.

    This rule was originally unconditional `\\\\{2,}(?=[A-Za-z]) → \\\\`,Therefore, I created the crash myself:

        \\begin{cases} a & x>0 \\\\b & x<0 \\end{cases}
                              ^^^ Newline character + Variable b
        → \\begin{cases} a & x>0 \\b & x<0 \\end{cases}
        → error: plugin errored with: error: unknown command: \\b

    Actual test pmatrix / bmatrix / cases / aligned / substack Complete,The entire matrix has been downgraded
    After the line separator**Without spaces**This will trigger,The matrix test cases in the coverage testing also include spaces,Unable to measure.

    This is similar to what the upstream does `\\` And `E` Caused by opening `unknown command: \\E` It's the same fault,Just the direction
    Conversely——That was when someone else opened it,This is a merger between ourselves.

    Therefore, add two constraints:Avoid using expressions when encountering newline characters,And only recognize command names with two or more letters.
    """
    text = str(expr or "")
    if _ROW_SEPARATOR_CONTEXT_RE.search(text):
        return text
    return _DOUBLED_COMMAND_RE.sub(r"\\", text)


# Commands for changing the base：`\\sum\\limits_a^b` The subscripts and superscripts are still `\sum` of
_SCRIPT_KEEPING_COMMANDS = {"limits", "nolimits", "displaylimits"}


def _script_argument_end(text: str, start: int) -> int:
    """`_` / `^` Where does the last parameter end?：`{…}` The entire set,`\\Command`、or a single character（Skip leading spaces）."""
    i = start
    while i < len(text) and text[i] == " ":
        i += 1
    if i >= len(text):
        return i
    if text[i] == "{":
        depth = 0
        while i < len(text):
            if text[i] == "\\":
                i += 2
                continue
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    return i + 1
            i += 1
        return i
    if text[i] == "\\":
        j = i + 1
        while j < len(text) and text[j].isalpha():
            j += 1
        return max(j, i + 2)
    return i + 1


def separate_double_scripts(expr: str) -> str:
    """Using the same base with two consecutive subscripts（`\\mathbf{F}_1_*`）Or two superscripts（`x^2^3`）：Add a missing number in the middle `{}`.

    OCR Treat superscripts as subscripts, or flatten both the upper and lower superscripts，This will result in text like this LaTeX；MathJax The entire formula is giving an error
    （"Double subscripts: use braces to clarify"），When rendering, revert to the original source code and print it out as is. Add the following: `{}` Arrange in a row later
    F₁ And then, there's another index *，Looks the same as the original，The meaning hasn't changed.`x_1^2_3` This applies to both subscripts, superscripts, and combinations of the two.
    """
    text = str(expr or "")
    if "_" not in text and "^" not in text:
        return text
    out: list[str] = []
    seen: set[str] = set()  # The existing subscripts and superscripts
    i = 0
    while i < len(text):
        char = text[i]
        if char in "_^":
            if char in seen:
                out.append("{}")
                seen = set()
            end = _script_argument_end(text, i + 1)
            out.append(text[i:end])
            seen.add(char)
            i = end
            continue
        if char == " ":
            out.append(char)
            i += 1
            continue
        if char == "\\":
            j = i + 1
            while j < len(text) and text[j].isalpha():
                j += 1
            j = max(j, i + 2)
            if text[i + 1 : j] not in _SCRIPT_KEEPING_COMMANDS:
                seen = set()
            out.append(text[i:j])
            i = j
            continue
        if char == "{":
            end = _script_argument_end(text, i)
            out.append(text[i:end])
            seen = set()
            i = end
            continue
        out.append(char)
        seen = set()
        i += 1
    return "".join(out)


_LEFT_RIGHT_RE = re.compile(r"\\(left|right)(?![A-Za-z])")


def balance_left_right(expr: str) -> str:
    """`\\left` And `\\right` Not possible：Extra `\\left` Append at the end `\\right.`，Extra `\\right` Add an introduction at the beginning `\\left.`.

    OCR Often, the vertical line in the middle is written as `\\left|`：`\\left\\langle \\Phi_i \\left| \\Phi_j \\right\\rangle`，MathJax The entire formula is giving an error
    （"Extra \\left or missing \\right"），When rendering, the source code is printed exactly as it is.`\\right.`,`\\left.` It's not something you draw to create a fixed boundary，
    After adding, arrange in a row ⟨Φi|Φj⟩，Exactly the same as the original.`\\middle|` Not included.
    """
    text = str(expr or "")
    if "\\left" not in text and "\\right" not in text:
        return text
    open_count = 0
    missing_left = 0
    for match in _LEFT_RIGHT_RE.finditer(text):
        if match.group(1) == "left":
            open_count += 1
        elif open_count:
            open_count -= 1
        else:
            missing_left += 1
    if not open_count and not missing_left:
        return text
    return "\\left. " * missing_left + text + " \\right." * open_count


__all__ = ["balance_left_right", "collapse_doubled_command_backslashes", "separate_double_scripts"]

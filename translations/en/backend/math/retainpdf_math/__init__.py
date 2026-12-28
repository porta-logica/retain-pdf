"""RetainPDF Formula handling：LaTeX Command registration table, checks that can be performed without a renderer, and a query to determine if the layout engine can render.

- registry      LaTeX Command Registration Form（latex_commands.json）：Which commands are supported by the renderer, which are equivalent, and which are subject to modification by the model?
- spans         Find the formula within the text（`$...$` / `$$...$$`）
- checks        Braces paired correctly, did the translation lose any? LaTeX Command
- direct_typst  direct_typst Translation `$...$` The mechanical format is neat and well-organized`$` What should be the replacement for commands that cannot be executed in pairs or rendered?
- render_check  Pass the same set of data to the typesetting engine MathJax Test render（Permanent Node Child process；Automatically skip if unavailable）
"""

from retainpdf_math.checks import dropped_latex_commands
from retainpdf_math.checks import unbalanced_brace_math_spans
from retainpdf_math.render_check import RenderResult
from retainpdf_math.render_check import unrenderable_formulas
from retainpdf_math.spans import has_balanced_inline_math_delimiters
from retainpdf_math.spans import math_spans

__all__ = [
    "RenderResult",
    "dropped_latex_commands",
    "has_balanced_inline_math_delimiters",
    "math_spans",
    "unbalanced_brace_math_spans",
    "unrenderable_formulas",
]

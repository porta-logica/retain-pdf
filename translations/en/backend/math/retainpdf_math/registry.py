"""LaTeX Command Registration Form：The only authoritative source for "how to handle a specific command."

Why do we need this file?：These rules were originally scattered across eight different locations——Rendering phase rewrite（inline_math）,
It is markdown The second copy of the layer（block_renderer）,display Path Normalizer
（latex_normalizer）、Replacement table for prompts（direct_typst）What constitutes a loss?
（math_safety）、A list that has been verified through true compilation（Coverage testing）、The whitelist from the two prompts, and
The frontend is completely independent MathJax Supported groups.

Three real bug None of the errors are due to a mistake in a particular table，Instead, the table shows**Between**Contradiction：

- `\\pmb` Folded when counting `\\mathbf`，However, the prompt explicitly prohibits this replacement. Both "what constitutes"
  The definition of "damage" is the opposite.
- `\\textsuperscript` The prompt requires the model to generate，mitex However, it does not support，It wasn't listed in the inventory either.
- Rendering phase `\\\\` The merging rules will make... `\\begin{cases} a \\\\b \\end{cases}` Collapse，And covering
  The matrix use case for the list is exactly with spaces，Unable to measure.

Therefore, the rules are concentrated in: latex_commands.json，The following focuses solely on derivation and querying，Three sluice gates
（backend/pipeline/devtools/tests/rendering/test_latex_command_registry.py + Frontend same name test）Keep it steady; don't let it deviate.
Now, it's included with formula checking and pre-rendering rewrite together in the formula package retainpdf_math Inside.

The status for all three columns is:**Actual test**The result，Not a statement：

- mitex_native —— Nude `$...$` Hand over cmarker+mitex Can it be compiled?
- pipeline —— Complete the entire production process（Including our washing machine）Can it be compiled?
- mathjax —— node The same configuration as the one I have MathJax Can it be rendered?

There is a reason why the two lines are separated：`\\circled` It is not natively supported, but the washing machine converts it into a special character，Therefore, the page is not
Broken. Just looking at one line can lead to the conclusion that "this cleaning rule is dead code."——Back then, it was all about "mitex Vintage
"Version Name" is misread as "mitex "Not supported"，We have now implemented a set of downgrade rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path


REGISTRY_PATH = Path(__file__).with_name("latex_commands.json")


@dataclass(frozen=True)
class LatexCommand:
    name: str
    sample: str
    mitex_native: str
    pipeline: str
    mathjax: str
    handled_by: str | None
    equivalent_to: str | None
    never_degrade: bool
    drift_expected: bool
    rewrite_hint: str | None
    note: str
    fold_probe: list[str] | None = None

    @property
    def renders(self) -> bool:
        """The entire process can be rendered——The column that determines whether the page is broken or not."""
        return self.pipeline == "supported"


@lru_cache(maxsize=1)
def latex_commands() -> tuple[LatexCommand, ...]:
    data = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    return tuple(LatexCommand(**entry) for entry in data["commands"])


@lru_cache(maxsize=1)
def command_by_name() -> dict[str, LatexCommand]:
    return {command.name: command for command in latex_commands()}


@lru_cache(maxsize=1)
def expected_to_drift() -> frozenset[str]:
    """The disappearance of these commands is expected，Any attempts to mask the loss will only obscure the true signal."""
    return frozenset(c.name for c in latex_commands() if c.drift_expected)


@lru_cache(maxsize=1)
def command_aliases() -> dict[str, str]:
    """Old method → Modern spellings. Only accept pixel-by-pixel identical matches，The sluice gate is physically closed and sealed."""
    return {c.name: c.equivalent_to for c in latex_commands() if c.equivalent_to}


@lru_cache(maxsize=1)
def mitex_rewrite_database() -> tuple[tuple[str, str], ...]:
    """Unrenderable style → Tips for the Model，It replaces it at the semantic level.

    Regular expressions are not suitable for rewriting complex formulas, and this will inevitably lead to errors，However, "detecting whether a command has been used before" is reliable，Therefore, we are only conducting tests here.

    Caught in the washing machine（handled_by Not empty）**Also,**Note: The "兜底规则" refers to a narrow regular expression:`\\circled{R}`
    Can save，`\\circled{\\mathbf{R}}` Simply nesting a single set of curly braces won't fix it，The actual test still results in a full-page compilation failure.
    The most reliable path is to replace the model at the semantic level，The filter is simply the second line of defense when the dishwasher isn't working properly.
    """
    return tuple(
        (f"\\{c.name}", c.rewrite_hint)
        for c in latex_commands()
        if c.rewrite_hint and (not c.renders or c.handled_by)
    )


def unsupported_commands() -> tuple[LatexCommand, ...]:
    return tuple(c for c in latex_commands() if not c.renders)


def supported_commands() -> tuple[LatexCommand, ...]:
    return tuple(c for c in latex_commands() if c.renders)


def engine_disagreements() -> tuple[LatexCommand, ...]:
    """The backend rendering can produce results, but the frontend rendering cannot（Or, conversely）The command.

    Here are the differences between the two engine sets**List**，Not realizing it until I stepped on it.
    """
    return tuple(
        c for c in latex_commands()
        if (c.pipeline == "supported") != (c.mathjax == "supported")
    )


__all__ = [
    "LatexCommand",
    "REGISTRY_PATH",
    "command_aliases",
    "command_by_name",
    "engine_disagreements",
    "expected_to_drift",
    "latex_commands",
    "mitex_rewrite_database",
    "supported_commands",
    "unsupported_commands",
]

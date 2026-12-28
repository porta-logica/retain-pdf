"""render_prep：Rewriting individual formulas before passing them to the renderer（Original inline_math Embedded functions，No change in behavior）."""

import pytest

from retainpdf_math.render_prep import normalize_angstrom_in_text
from retainpdf_math.render_prep import prepare_formula_for_render


@pytest.mark.parametrize(
    ("tex", "display", "expected"),
    [
        (r"R_e/\AA=1.25", False, ("R_e/Å=1.25", True)),
        (r"\text{1 \AA}", False, (r"\text{1 Å}", True)),
        (r"\text{\mathring{A}}", False, (r"\text{Å}", True)),
        (r"\mathring{A}", False, (r"\mathring{A}", True)),  # In mathematical models, it is often the case that "A "Internal"，No change
        (r"\circled{R}", False, ("R", True)),
        (r"\circled{\times}", False, (r"\otimes", True)),
        (r"^®", False, ("®", False)),
        (r"\A\12", False, ("A12", False)),  # Table cell names
        (r"\langlen|", False, (r"\langle n|", True)),
        (r"\angleABC", False, (r"\angle ABC", True)),
        # OCR Level up the top and bottom signs：The same base with two different indices / Two superscripts，MathJax The entire formula is giving an error，Add a zero-value entry
        (r"\mathbf{F}_1_* = -\mathbf{g}(\mathbf{x}_l^{1*})", False, (r"\mathbf{F}_1{}_* = -\mathbf{g}(\mathbf{x}_l^{1*})", True)),
        (r"x^2^3", False, (r"x^2{}^3", True)),
        (r"x_{a}_{b}", False, (r"x_{a}{}_{b}", True)),
        (r"x_1^2_3", False, (r"x_1^2{}_3", True)),
    ],
)
def test_formula_rewrites(tex, display, expected):
    assert prepare_formula_for_render(tex, display=display) == expected


def test_matrix_line_breaks_survive():
    prepared, still_math = prepare_formula_for_render(r"\begin{cases} a \\ b \end{cases}", display=True)
    assert still_math and r"\\" in prepared


def test_angstrom_in_prose_only_touches_the_command():
    assert normalize_angstrom_in_text(r"1 \AA thick, path \r\n") == r"1 Å thick, path \r\n"


@pytest.mark.parametrize(
    "tex",
    [
        r"x_1^2",
        r"\sum_{i=1}^{n} a_i b_i",
        r"\sum\limits_{i}^{n} x",
        r"\mathbf{F}_1^* - \mathbf{F}_2^*",
        r"{x_a}_b",
        r"e^{x^2}",
        r"\begin{cases} a_1 & b_2 \\ c_3 & d_4 \end{cases}",
    ],
)
def test_single_scripts_are_left_alone(tex):
    assert prepare_formula_for_render(tex, display=False) == (tex, True)


# ---- 2026-11-02：Several formulas for reproducing source code exactly as it appears after rendering ----

from retainpdf_math.direct_typst import close_trailing_inline_math
from retainpdf_math.normalize import normalize_formula_for_latex_math
from retainpdf_math.source_repair import balance_left_right


def test_array_is_kept_for_matrices():
    # Deleted array Only remaining `&`,`\\`：MathJax Report Misplaced &，mitex In a row（A digital copy of the 1st 24 Matrix of the page）
    tex = r"\mathbf {A} = \left( \begin{array}{c c} 3 & 2 i \\ - 2 i & 0 \end{array} \right)"
    assert r"\begin{array}{c c}" in normalize_formula_for_latex_math(tex)
    rendered, still_math = prepare_formula_for_render(tex, display=True)
    assert still_math and r"\begin{array}{c c}" in rendered and r"\end{array}" in rendered


@pytest.mark.parametrize(
    ("tex", "expected"),
    [
        # OCR Change the vertical line in the middle to \left|：One more \left
        (r"S_{ij}\equiv \left\langle \Phi_{i}\left| \Phi_{j}\right\rangle.", r"S_{ij}\equiv \left\langle \Phi_{i}\left| \Phi_{j}\right\rangle. \right."),
        (r"x \right) + 1", r"\left. x \right) + 1"),
        (r"\left( a \right) \leftarrow \rightarrow", r"\left( a \right) \leftarrow \rightarrow"),  # The arrow is not a delimiter
        (r"\left\langle a \middle| b \right\rangle", r"\left\langle a \middle| b \right\rangle"),
    ],
)
def test_unpaired_left_right_get_an_invisible_partner(tex, expected):
    assert balance_left_right(tex) == expected


def test_render_prep_balances_left_right():
    rendered, _ = prepare_formula_for_render(r"\left\langle a \left| b \right\rangle", display=False)
    assert rendered.count(r"\left") == rendered.count(r"\right")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # GLM Cut off the final formula `$`（One page Goldstone Chart）
        (r"4 $s$ $(-)^{3+2} \sum_{abc}$ 5 $r$ $(-)^{3+3} \sum_{abcrst} \frac{a}{b}", r"4 $s$ $(-)^{3+2} \sum_{abc}$ 5 $r$ $(-)^{3+3} \sum_{abcrst} \frac{a}{b}$"),
        (r"The price is $5 US Dollar", r"The price is $5 US Dollar"),  # I can't tell LaTeX
        (r"price $5 each", r"price $5 each"),
        (r"$a$ And $\frac{1}{2} Subsequently", r"$a$ And $\frac{1}{2} Subsequently"),  # The following text is in Chinese：I don't know where the formula ends
        ("$x$ and $\\frac{1}{2}\nnext line", "$x$ and $\\frac{1}{2}\nnext line"),
        (r"$x$ and $y$", r"$x$ and $y$"),
        (r"$$\frac{a}{b}$$ then $\alpha_{1}", r"$$\frac{a}{b}$$ then $\alpha_{1}$"),
        (r"cost \$5 and $x^{2}", r"cost \$5 and $x^{2}$"),
    ],
)
def test_a_trailing_formula_missing_its_closing_dollar_is_closed(text, expected):
    assert close_trailing_inline_math(text) == expected

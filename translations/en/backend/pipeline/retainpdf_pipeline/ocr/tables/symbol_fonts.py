"""Character Encoding Mismatch Table：The characters extracted from the text and the characters written on the page have different fonts.

Elsevier / RSC Commonly used formatting Advent Symbol fonts,Universal / MathematicalPi The font is not properly formatted ToUnicode，Within the text layer `×` It is a control character `\\x04`,`°` Yes `1`,
`Δ` Yes `D`……（In the test set table d3cs00837a That review includes: 900 Consequently, several of the grids do not align）。 Each of the following items is 2026-11-12
I have rendered the glyph and checked it against the image. The font name is based on the font name after removing the prefix（`ABCDEF+`）Name matching after；Only accept fonts that have been verified，The other fonts are not affected.
"""
from __future__ import annotations

SYMBOL_FONTS: dict[str, dict[str, str]] = {
    # Elsevier / RSC of Advent Font（d3cs00837a That review article）
    "AdvP4C4E74": {"\x02": "−", "\x03": "·", "\x04": "×", "0": "′", "h": "⟨", "i": "⟩"},
    "AdvPi1": {"4": ">", "D": "Δ", "b": "β", "m": "μ", "p": "π", "s": "σ"},
    "AdvPi2": {"F": "Φ", "l": "λ", "p": "π", "t": "τ"},
    "AdvEls-ent4": {"o": "<"},
    "AdvEls-ent5": {"1": "°", "p": "∝"},
    "AdvEls-ent6": {"Q": "="},
    "AdvEls-ent7": {"B": "∼", "E": "≈"},
    # Universal / MathematicalPi Font（tests/fixtures/pdfs/2.pdf）
    "MathematicalPi-Six": {"/": "∠"},
    "Universal-GreekwithMathP": {";": "∼", "D": "Δ", "[": "≡", "d": "δ", "k": "κ", "Þ": "≠"},
    "Universal-NewswithCommPi": {"8": "′", "9": "″"},
}


def base_font_name(font: str) -> str:
    name = font or ""
    if len(name) > 7 and name[6] == "+" and name[:6].isalpha() and name[:6].isupper():
        return name[7:]
    return name


def fix_symbol_char(font: str, char: str) -> str:
    """What does this character actually look like when rendered on the page in this font?；Returned exactly as it appears in the对照表."""
    table = SYMBOL_FONTS.get(base_font_name(font))
    return table.get(char, char) if table else char

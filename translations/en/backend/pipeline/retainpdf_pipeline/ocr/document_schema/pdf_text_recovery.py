"""Recover corrupted OCR text from a matching embedded PDF text layer."""
from __future__ import annotations

from difflib import SequenceMatcher
import re
import unicodedata


_GREEK = dict(zip(
    'αβγδεζηθικλμνξοπρστυφχψω',
    ('alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi '
     'omicron pi rho sigma tau upsilon phi chi psi omega').split(),
))
_SYMBOLS = {'∈': r'\in ', '≤': r'\le ', '≥': r'\ge ', '∞': r'\infty ', '×': r'\times ', '⋅': r'\cdot '}


def _math_char(char: str) -> bool:
    return 0x1D400 <= ord(char) <= 0x1D7FF or char in _GREEK or char in _SYMBOLS


def _tex(text: str) -> str:
    return ''.join(('\\' + _GREEK[c] + ' ') if c in _GREEK else _SYMBOLS.get(c, c)
                   for c in unicodedata.normalize('NFKC', text))


def _line_text(line: dict) -> str:
    chunks, math = [], []
    baseline = size = 0.0

    def flush() -> None:
        if math:
            chunks.append('$' + ''.join(math).strip() + '$')
            math.clear()

    for span in line['spans']:
        text = span['text']
        # Mathematical spans can include punctuation, digits and subscripts.
        is_math = any(_math_char(c) for c in text)
        continuation = bool(math) and bool(re.fullmatch(r'[\d\s(),.\[\]+=−\-]+|[A-Z]{1,3}', text)) and bool(text.strip())
        if is_math or continuation:
            lowered = (math and span['size'] < size * 0.85
                       and span['origin'][1] > baseline + size * 0.1)
            raised = (math and span['size'] < size * 0.85
                      and span['origin'][1] < baseline - size * 0.1)
            if lowered or raised:
                math.append(('_{' if lowered else '^{') + _tex(text) + '}')
            else:
                math.append(_tex(text))
                if is_math:
                    baseline, size = span['origin'][1], span['size']
        else:
            flush()
            chunks.append(text)
    flush()
    return ''.join(chunks).strip()


def _standalone_damage(original: str) -> list[bool]:
    """After removing the whitespace, does each character represent "the replacement character at the independent symbol position"?

    When a character is surrounded by letters on both sides, it is considered a "bad character" in the middle of a word（``photore\ufffdsistors``），Deleting it is correct；
    The spaces, Chinese characters, punctuation, or the presence of characters at the beginning or end of a line，It was originally a standalone symbol（Variables, Greek letters）.
    """
    flags = []
    for index, char in enumerate(original):
        if char.isspace():
            continue
        if char != '\ufffd':
            flags.append(False)
            continue
        left, right = index - 1, index + 1
        while left >= 0 and original[left] == '\ufffd':
            left -= 1
        while right < len(original) and original[right] == '\ufffd':
            right += 1
        in_word = (left >= 0 and right < len(original)
                   and original[left].isascii() and original[left].isalpha()
                   and original[right].isascii() and original[right].isalpha())
        flags.append(not in_word)
    return flags


def _damage_is_filled(original: str, damaged: str, embedded: str) -> bool:
    """Replacement characters for symbols in independent positions，The characters in the text match the actual characters.

    The symbol in the text layer originally didn't exist（The variables are drawn as lines, and the fonts have no mapping）Time，The similarity is still very high：
    "Define" \ufffd For the "training images" against "setting" "For training images." Switching to the other side then is equivalent to deleting the symbol，Not recovered（2026-11-25，External PR #160 Point out）.
    If there are extra "bad" characters in the middle of the word, delete them and proceed with the restoration as usual.``damaged``,``embedded`` This is the way to remove whitespace，``original`` Yes OCR Original text.
    """
    standalone = _standalone_damage(original)
    matcher = SequenceMatcher(None, damaged, embedded, autojunk=False)
    for tag, a0, a1, b0, b1 in matcher.get_opcodes():
        dropped = tag == 'delete' or (tag == 'replace' and b1 == b0)
        if dropped and any(standalone[a0:a1]):
            return False
    return True


def recover_corrupted_pdf_text(document: dict, pdf) -> int:
    """Repair only replacement-character blocks with a close text-layer match.

    Image-only pages and unrelated text-layer regions keep the provider text.
    Coordinates must already have been converted to PDF points.
    """
    import fitz

    repaired = 0
    for page_index, page in enumerate(document.get('pages', [])):
        if page_index >= len(pdf):
            break
        for block in page.get('blocks', []):
            original = block.get('text', '')
            if '\ufffd' not in original:
                continue
            region = fitz.Rect(block['bbox']) + (-1, -1, 1, 1)
            embedded = pdf[page_index].get_text('dict', clip=region)
            lines = [line for b in embedded['blocks'] for line in b.get('lines', [])]
            plain = ' '.join(''.join(s['text'] for s in line['spans']) for line in lines)
            compact = lambda value: ''.join(value.split())
            # A short formula may lose most of its symbols; require all of its
            # remaining punctuation/operators to match the embedded expression.
            original_compact = compact(original)
            known = original_compact.replace('\ufffd', '')
            damaged_pattern = '.+?'.join(re.escape(part) for part in re.split('\ufffd+', original_compact))
            formula_match = len(known) >= 8 and re.fullmatch(damaged_pattern, compact(plain)) is not None
            if not formula_match and '=' in known and original_compact.count('\ufffd') > len(original_compact) / 2:
                # OCR may drop a terminal subscript as well as replace symbols.
                formula_match = len(known) >= 8 and re.fullmatch(
                    damaged_pattern + r'[A-Za-z0-9]{0,3}',
                    unicodedata.normalize('NFKC', compact(plain)),
                ) is not None
            close_text = (
                SequenceMatcher(None, original_compact, compact(plain), autojunk=False).ratio() >= 0.8
                and _damage_is_filled(original, original_compact, compact(plain))
            )
            if not plain or '\ufffd' in plain or not (close_text or formula_match):
                continue
            restored_lines = [_line_text(line) for line in lines]
            _replace_block_text(block, lines, restored_lines)
            block.setdefault('metadata', {})['pdf_text_recovered'] = True
            repaired += 1
    return repaired


def _inside(bbox, container) -> list:
    """The row boundaries in the text layer are defined by"Place the box outside the block 1pt"Take，The validation requirement field must be within the block field：Retrieve the block."""
    if not isinstance(container, list) or len(container) != 4:
        return list(bbox)
    x0, y0, x1, y1 = (float(v) for v in bbox)
    cx0, cy0, cx1, cy1 = (float(v) for v in container)
    x0, x1 = min(max(x0, cx0), cx1), min(max(x1, cx0), cx1)
    y0, y1 = min(max(y0, cy0), cy1), min(max(y1, cy0), cy1)
    return [x0, y0, x1, y1]


def _replace_block_text(block: dict, lines: list, restored_lines: list[str]) -> None:
    """Restore the text to all the places where text was previously present on the block：text,content（The translation reads: content.text，Validation requires it to be text Same）,
    lines,segments. Previously, only modified text And lines：content.text It's still gibberish，The translation will still be obtained, but it will be garbled，Verification check"Two different"The entire task failed
    （2026-11-22，A book 583 Page number: 480 One page photore\\ufffdsistors）."""
    container = (block.get('geometry') or {}).get('bbox') or block.get('bbox')
    text = ' '.join(restored_lines)
    raw_type = next((str(segment.get('raw_type') or '') for segment in block.get('segments') or []
                     if isinstance(segment, dict) and segment.get('raw_type')), '') or 'text'
    block['text'] = text
    block['lines'] = [dict(bbox=_inside(line['bbox'], container), spans=[dict(
        type='text', raw_type=raw_type, text=line_text, bbox=_inside(line['bbox'], container), score=1.0)])
        for line, line_text in zip(lines, restored_lines)]
    block['segments'] = [dict(type='text', raw_type=raw_type, text=line_text, bbox=_inside(line['bbox'], container),
                              score=1.0, bbox_precision='line')
                         for line, line_text in zip(lines, restored_lines) if line_text.strip()]
    content = block.get('content')
    if isinstance(content, dict):
        content['text'] = text
        line_texts = [line_text for line_text in restored_lines if line_text.strip()]
        if line_texts:
            content['line_texts'] = line_texts
        else:
            content.pop('line_texts', None)

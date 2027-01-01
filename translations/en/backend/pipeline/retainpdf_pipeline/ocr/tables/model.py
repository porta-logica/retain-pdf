"""Table Model table.v1：The structure of the table, the position of each cell, the original text, the content type, and"Should it be turned over or not?"Suggested rules.

The structure is derived from OCR of HTML，The position of the grid and the source text are as specified in the original text PDF Text layer. Reasons and confidence levels for mismatched labels in the text layer，Not fabricated.
The first version only handles tables with text layers（`source_kind=text_layer`，Initial assessment of Rijy 81%）；Convert text to curves, image table: see the diagram，Do it later.
"""
from __future__ import annotations

import re
from typing import Any

import fitz

from .assemble import RowMapping, _column_of as _column_of_word, _tokens, assign_cells, column_bounds, map_rows
from .html_grid import HtmlGrid, drop_caption_rows, parse_html_grid
from .text_layer import TextLine, table_text_lines

TABLE_MODEL_VERSION = "table.v1"
MIN_WORDS_FOR_TEXT_LAYER = 3
# Determining if a line has been broken：The previous line stated that the proportion of text within this column must be greater than the value specified in the previous line，I finally filled up the notebook
WRAP_FILL_RATIO = 0.7

_NUMBER = r"[-+±−–—~∼≈<>≤≥]?\s*\d+(?:[.,]\d+)?(?:\s*(?:%|°C|K|eV|nm|ms|μs|ns|s|h|min|wt%|mol%|equiv|×\s*10\S*))?"
_NUMERIC_LIKE = re.compile(rf"^(?:{_NUMBER}|[-–—−/]+|n\.?d\.?|N/A|\s|[()\[\]/,;:±×x*†‡§]|<sup>[^<]*</sup>|<sub>[^<]*</sub>)+$", re.IGNORECASE)
_CHEMICAL = re.compile(r"^(?:[A-Z][a-z]?\d*|<sub>\d+</sub>|[()\[\]·+\-])+$")
_ABBREVIATION = re.compile(r"^(?:<sup>[^<]*</sup>)?[A-Za-z0-9\-]{1,6}(?:<sup>[^<]*</sup>)?$")
_WORD = re.compile(r"[A-Za-z]{2,}")


def _plain(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)


def content_kind(text: str) -> str:
    stripped = text.strip()
    if not stripped:
        return "empty"
    if _NUMERIC_LIKE.match(stripped):
        return "numeric"
    plain = _plain(stripped)
    if _CHEMICAL.match(stripped) and any(char.isdigit() for char in plain) and " " not in plain:
        return "chemical"
    if _ABBREVIATION.match(stripped) and not any(len(word) >= 4 and word.islower() for word in _WORD.findall(plain)):
        return "code"  # Sample number, abbreviation, short code
    return "text"


def suggested_action(kind: str) -> str:
    """Rules should be prioritized first：Numbers, chemical formulas, serial numbers, and empty spaces must not be altered；The rest is left to the model to decide（Here, we will first mark translate）."""
    return "translate" if kind == "text" else "keep"


def _roles(cells: list[dict], n_rows: int, header_rows: int | None = None) -> None:
    """Header：From the 1 Rows that start at the top and do not have any numerical cells except the first column（Maximum 3 Row）；Category label：The first column below the header.

    ``header_rows`` If I give it, I'll give it（Table agent When defining the structure, check the number of rows in the header row）."""
    by_row: dict[int, list[dict]] = {}
    for cell in cells:
        by_row.setdefault(cell["row"], []).append(cell)
    if header_rows is None:
        header_rows = 0
        for row_index in range(min(3, n_rows)):
            row = by_row.get(row_index, [])
            if any(cell["content_kind"] == "numeric" and cell["col"] > 0 for cell in row):
                break
            header_rows += 1
        if header_rows == n_rows:
            header_rows = min(1, n_rows)
    for cell in cells:
        if not cell["text"].strip():
            cell["role"] = "empty"
        elif cell["row"] < header_rows:
            cell["role"] = "header"
        elif cell["col"] == 0:
            cell["role"] = "stub"
        else:
            cell["role"] = "data"


def block_bbox(block: dict) -> Any:
    return block.get("bbox") or (block.get("geometry") or {}).get("bbox")


def empty_table_model(block: dict) -> dict[str, Any]:
    return {
        "model_version": TABLE_MODEL_VERSION,
        "block_id": block.get("block_id"),
        "page_index": block.get("page_index"),
        "bbox": block_bbox(block),
        "source_kind": "unknown",
        "structure_source": "ocr_html",
        "n_rows": 0,
        "n_cols": 0,
        "cells": [],
        "skipped_lines": [],
        "confidence": 0.0,
        "issues": [],
    }


def build_table_model(block: dict, page: fitz.Page) -> dict[str, Any]:
    """A table（document.v1 of table block + Original text PDF That page）→ table.v1."""
    bbox = block_bbox(block)
    model = empty_table_model(block)
    grid = parse_html_grid(_block_html(block))
    for text in drop_caption_rows(grid):
        model["issues"].append("dropped_caption_row")
        model["structure_source"] = "ocr_html+rules"
    model["n_rows"], model["n_cols"] = grid.n_rows, grid.n_cols
    if not grid.cells:
        model["issues"].append("ocr_html_missing")
        return model
    lines = table_text_lines(page, bbox)
    if sum(len(line.words) for line in lines) < MIN_WORDS_FOR_TEXT_LAYER:
        model["source_kind"] = "no_text_layer"
        model["issues"].append("no_text_layer")
        return model
    model["source_kind"] = "text_layer"
    mapping = map_rows(grid, lines)
    return assemble_table_model(model, grid, lines, mapping)


def assemble_table_model(
    model: dict[str, Any],
    grid: HtmlGrid,
    lines: list[TextLine],
    mapping: RowMapping,
    *,
    header_rows: int | None = None,
    wrapped_rows: frozenset[int] = frozenset(),
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Grid + Text layer rows + How many lines of text does each table row occupy? → Original text, role, confidence level,issues（Written ``model``）.

    Create table models and tables agent Once the structure is defined, rebuild it（``ocr/tables/structure.py``）Everyone, please come this way.``header_rows``,``wrapped_rows``
    This refers to the process of determining the structure based on the diagram：In the header, which lines are used for line breaks within the cells?（No longer labeled ``row_swallows_rows``）.``details`` If applicable, please fill in the blanks
    ``suspect_rows``（It appears that several lines of text have been consumed）.
    """
    bounds = column_bounds(grid, lines, mapping)
    if bounds is None:
        model["issues"].append("columns_not_found")
        return model
    words_of = assign_cells(grid, lines, mapping, bounds)
    cells: list[dict] = []
    for cell in grid.cells:
        words = words_of[(cell.row, cell.col)]
        text = " ".join(word.text for word in words)
        kind = content_kind(text)
        cells.append(
            {
                "id": f"r{cell.row}c{cell.col}",
                "row": cell.row,
                "col": cell.col,
                "rowspan": cell.rowspan,
                "colspan": cell.colspan,
                "text": text,
                "ocr_text": cell.ocr_text,
                "bbox": [
                    min(word.x0 for word in words),
                    min(word.y0 for word in words),
                    max(word.x1 for word in words),
                    max(word.y1 for word in words),
                ]
                if words
                else None,
                "font_size": round(max(word.size for word in words), 2) if words else None,
                "content_kind": kind,
                "suggested_action": suggested_action(kind),
            }
        )
    _roles(cells, grid.n_rows, header_rows)
    model["cells"] = cells
    model["skipped_lines"] = [lines[index].text for index in mapping.skipped_lines]
    row_score = mapping.matched_rows / grid.n_rows if grid.n_rows else 0.0
    agreement = [
        _similarity_text(cell["text"], cell["ocr_text"]) for cell in cells if cell["text"] or cell["ocr_text"]
    ]
    cell_score = sum(agreement) / len(agreement) if agreement else 0.0
    model["confidence"] = round(min(row_score, cell_score), 3)
    if row_score < 0.8:
        model["issues"].append("rows_poorly_matched")
    # The structure might be flawed, or the rules might not apply，Highlight the relevant sections for the next reviewer to make a judgment
    for column in range(grid.n_cols):
        if all(not cell["text"].strip() for cell in cells if cell["col"] == column and cell["colspan"] == 1):
            model["issues"].append("empty_column")
            break
    if any(len(lines[index].words) >= 2 for index in mapping.skipped_lines):
        model["issues"].append("unassigned_text_lines")
    if any(not indexes for indexes in mapping.row_lines):
        model["issues"].append("row_without_text")
    # A single row of tables consumes several rows"Each column has text"The text：Most likely OCR Combine several lines into one（Missing）
    def _filled_columns(line_index: int) -> int:
        return len({_column_of_word(word, bounds) for word in lines[line_index].words})

    extents = _column_extents(lines, mapping, bounds)
    suspect_rows: list[int] = []
    for row_index, indexes in enumerate(mapping.row_lines):
        if row_index in wrapped_rows:
            continue
        full = [index for index in indexes if _filled_columns(index) >= max(2, (grid.n_cols + 1) // 2)]
        if len(full) >= 2 and not _wrapped_prose_row(lines, indexes, bounds, extents):
            suspect_rows.append(row_index)
            if details is None:
                break
    if suspect_rows:
        model["issues"].append("row_swallows_rows")
    if details is not None:
        details["suspect_rows"] = suspect_rows
    return model


def _column_extents(lines, mapping, bounds) -> list[tuple[float, float] | None]:
    """The actual left and right range occupied by each line of text（Words used in all rows of the table，Words in this column）."""
    extents: list[tuple[float, float] | None] = [None] * len(bounds)
    for indexes in mapping.row_lines:
        for index in indexes:
            for word in lines[index].words:
                column = _column_of_word(word, bounds)
                old = extents[column]
                extents[column] = (word.x0, word.x1) if old is None else (min(old[0], word.x0), max(old[1], word.x1))
    return extents


def _wrapped_prose_row(lines, indexes: list[int], bounds, extents) -> bool:
    """Are the several lines of text in a single table row all from the same set of cells that have been wrapped?（说明文字 table），Not instead OCR Combine several rows of a table into a single row.

    The next line of the 折行 (folding line) should continue the previous sentence：Most of the lines contain text，This line starts with lowercase letters，Furthermore, the preceding row in the same column was written almost to the rightmost edge of that column
    （Filled with potential）。 The next line, which was missed, is a new data entry，The beginning consists of capital letters, numbers, and codes（"B-02","265.9"），The previous line is also too long.
    No case-sensitive text（Chinese (Simplified)）Unable to determine，Continue as before（2026-11-22，Sample Return Table 2 The explanatory text in each three-by-five grid was incorrectly interpreted）.
    """
    if len(indexes) < 2:
        return False
    for previous, current in zip(indexes, indexes[1:]):
        segments: dict[int, list] = {}
        for word in lines[current].words:
            segments.setdefault(_column_of_word(word, bounds), []).append(word)
        before: dict[int, float] = {}
        for word in lines[previous].words:
            column = _column_of_word(word, bounds)
            before[column] = max(before.get(column, float("-inf")), word.x1)
        continued = 0
        for column, words in segments.items():
            first = min(words, key=lambda word: word.x0).text.lstrip("([\"'“‘")
            extent = extents[column]
            if not first[:1].islower() or column not in before or extent is None:
                continue
            width = extent[1] - extent[0]
            if width > 0 and before[column] >= extent[0] + WRAP_FILL_RATIO * width:
                continued += 1
        if continued * 2 < len(segments):
            return False
    return True


def _similarity_text(left: str, right: str) -> float:
    a, b = _tokens(left), _tokens(right)
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return sum((a & b).values()) / max(sum(a.values()), sum(b.values()))


def _block_html(block: dict) -> str:
    text = str(block.get("text", "") or "")
    if "<table" in text or "<tr" in text:
        return text
    parts = []
    for segment in block.get("segments") or []:
        piece = str(segment.get("text", "") or "")
        parts.append(f"$ {piece} $" if segment.get("type") == "inline_formula" else piece)
    return "".join(parts)

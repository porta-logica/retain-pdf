"""Table agent Define structure（Translation of table G4）Using the table model on the left side：Initial draft of the structure, rebuild based on the revised structure table.v1.

The initial draft is the one that the table model itself uses：OCR Grid（After removing the header and footer rows）The starting row and column, and the number of rows each table occupies within a text layer, for each cell.
Table agent（Core package ``retainpdf_table_agent.structure``）Only revise this draft；Please proceed with the original text as is, extracting the relevant information based on its position within the text
（``assemble_table_model``），Not from the model.

First draft（Hand over agent Dictionary，agent Return the modified version as is ``rebuild``）::

    {"n_rows": 3, "n_cols": 2,
     "cells": [{"row": 0, "col": 0, "rowspan": 1, "colspan": 1, "ocr_text": "Entry"}, ...],
     "row_lines": [[0], [1, 2], [3]],      # Which lines of text are occupied by each table row?（Subscript notation lines）
     "caption_lines": [], "skipped_lines": [],
     "header_rows": None, "wrapped_rows": []}
"""
from __future__ import annotations

from collections import Counter
from typing import Any

import fitz

from .assemble import RowMapping, _similarity, _tokens, map_rows
from .html_grid import GridCell, HtmlGrid, drop_caption_rows, parse_html_grid
from .model import MIN_WORDS_FOR_TEXT_LAYER, _block_html, assemble_table_model, block_bbox, empty_table_model
from .text_layer import table_text_lines

STRUCTURE_SOURCE = "ocr_html+agent"


class TableStructure:
    """Initial draft of a table structure and reconstruction（For text layers within the same page and the same frame, only one instance should be selected）."""

    def __init__(self, block: dict, page: fitz.Page) -> None:
        self.block = block
        self.bbox = block_bbox(block)
        self.grid = parse_html_grid(_block_html(block))
        self.dropped_caption_rows = drop_caption_rows(self.grid)
        self.lines = table_text_lines(page, self.bbox) if self.grid.cells else []
        self.mapping = map_rows(self.grid, self.lines) if self.lines else None

    @property
    def usable(self) -> bool:
        """OCR The grid/frame contains text layers：The initial draft is ready for revision（This version, without text layers or grids, is unedited）."""
        return bool(self.grid.cells) and sum(len(line.words) for line in self.lines) >= MIN_WORDS_FOR_TEXT_LAYER

    def line_texts(self) -> list[str]:
        return [line.text for line in self.lines]

    def draft(self) -> dict[str, Any]:
        assert self.mapping is not None
        return {
            "n_rows": self.grid.n_rows,
            "n_cols": self.grid.n_cols,
            "cells": [
                {"row": cell.row, "col": cell.col, "rowspan": cell.rowspan, "colspan": cell.colspan, "ocr_text": cell.ocr_text}
                for cell in self.grid.cells
            ],
            "row_lines": [list(indexes) for indexes in self.mapping.row_lines],
            "caption_lines": [],
            "skipped_lines": list(self.mapping.skipped_lines),
            "header_rows": None,
            "wrapped_rows": [],
        }

    def rebuild(self, draft: dict[str, Any]) -> dict[str, Any]:
        """Based on the initial draft（agent Revised）Reconstruction table.v1：Original text, role,issues Recalculate according to the rules of the table model.

        Extra fields：``caption_lines``（Move the text rows from the table）,``suspect_rows``（It appears that several lines of text have been consumed）.
        The rows in the table caption are within the box，Table cell（``bbox``）Received the form itself，To avoid errors in the translation PDF Cover them up.
        """
        n_rows, n_cols = int(draft["n_rows"]), int(draft["n_cols"])
        grid = HtmlGrid(
            cells=[
                GridCell(row=int(cell["row"]), col=int(cell["col"]), rowspan=int(cell["rowspan"]),
                         colspan=int(cell["colspan"]), ocr_text=str(cell.get("ocr_text") or ""))
                for cell in draft["cells"]
            ],
            n_rows=n_rows,
            n_cols=n_cols,
        )
        row_lines = [[int(index) for index in indexes] for indexes in draft["row_lines"]]
        if len(row_lines) != n_rows:
            raise ValueError("row_lines The rows are not aligned")
        line_tokens = [_tokens(line.text) for line in self.lines]
        matched = 0
        for row, indexes in zip(grid.rows(), row_lines):
            ocr = sum((_tokens(cell.ocr_text) for cell in row), Counter())
            if indexes and _similarity(ocr, sum((line_tokens[index] for index in indexes), Counter())) >= 0.5:
                matched += 1
        mapping = RowMapping(row_lines=row_lines, skipped_lines=sorted(int(i) for i in draft.get("skipped_lines") or []),
                             matched_rows=matched)
        model = empty_table_model(self.block)
        model["structure_source"] = STRUCTURE_SOURCE
        if self.dropped_caption_rows:
            model["issues"].append("dropped_caption_row")
        model["source_kind"] = "text_layer"
        model["n_rows"], model["n_cols"] = n_rows, n_cols
        caption_lines = sorted(int(index) for index in draft.get("caption_lines") or [])
        model["caption_lines"] = [self.lines[index].text for index in caption_lines]
        model["bbox"] = self._body_bbox(row_lines, caption_lines)
        details: dict[str, Any] = {}
        assemble_table_model(
            model, grid, self.lines, mapping,
            header_rows=draft.get("header_rows"),
            wrapped_rows=frozenset(int(row) for row in draft.get("wrapped_rows") or []),
            details=details,
        )
        model["suspect_rows"] = details.get("suspect_rows", [])
        return model

    def _body_bbox(self, row_lines: list[list[int]], caption_lines: list[int]) -> Any:
        """After removing the rows specified in the "Title and Note" column from the table,，The top and bottom edges of the frame receive input from both the frame itself and the table body（Cannot move left or right）."""
        if not caption_lines or not self.bbox:
            return self.bbox
        used = [index for indexes in row_lines for index in indexes]
        if not used:
            return self.bbox
        x0, y0, x1, y1 = (float(value) for value in self.bbox)
        top = min(self.lines[index].y0 for index in used)
        bottom = max(self.lines[index].y1 for index in used)
        above = [self.lines[index].y1 for index in caption_lines if self.lines[index].y1 <= top + 0.5]
        below = [self.lines[index].y0 for index in caption_lines if self.lines[index].y0 >= bottom - 0.5]
        if above:
            y0 = max(y0, (max(above) + top) / 2)
        if below:
            y1 = min(y1, (min(below) + bottom) / 2)
        return [x0, y0, x1, y1]


def table_structure(block: dict, page: fitz.Page) -> TableStructure | None:
    """Can you add a table? agent Draft of revised structure；None OCR Grid-based table, without text layers None."""
    structure = TableStructure(block, page)
    return structure if structure.usable else None


__all__ = ["STRUCTURE_SOURCE", "TableStructure", "table_structure"]

"""Table Model（table.v1）The grid → The text, divided into segments, to be given to the model.

Read-only table.v1 The fields，Code that doesn't rely on the pipeline（The table model is built using a pipeline，The translation package only contains a dictionary）.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from dataclasses import field

# Specify the maximum number of cells that can be translated by the model in a single pass. Divide long tables into rows for processing，Include a header for each section（Translate the header row，Please refer to the translated headings in the following sections）.
MAX_CANDIDATES_PER_CHUNK = 80

ROLE_LETTER = {"header": "H", "stub": "S", "data": "D", "empty": "-"}
_TAG = re.compile(r"<[^>]+>")


def plain(text: str) -> str:
    return " ".join(_TAG.sub("", text or "").split())


@dataclass(frozen=True)
class Cell:
    cell_id: str
    row: int
    col: int
    rowspan: int
    colspan: int
    text: str
    role: str
    kind: str
    candidate: bool  # Suggestions for rules（content_kind=text）；The digits, chemical formulas, and numbering must be determined first, not changed later

    @property
    def flag(self) -> str:
        return "?" if self.candidate else "="


def table_cells(model: dict) -> list[Cell]:
    cells: list[Cell] = []
    for raw in model.get("cells") or []:
        text = str(raw.get("text") or "").strip()
        cells.append(
            Cell(
                cell_id=str(raw.get("id") or f"r{raw.get('row')}c{raw.get('col')}"),
                row=int(raw.get("row") or 0),
                col=int(raw.get("col") or 0),
                rowspan=int(raw.get("rowspan") or 1),
                colspan=int(raw.get("colspan") or 1),
                text=text,
                role=str(raw.get("role") or ("empty" if not text else "data")),
                kind=str(raw.get("content_kind") or ("empty" if not text else "text")),
                candidate=bool(text) and str(raw.get("suggested_action") or "") == "translate",
            )
        )
    cells.sort(key=lambda cell: (cell.row, cell.col))
    return cells


@dataclass
class Chunk:
    """The excerpt given to the model：The squares to be filled（candidates）+ Only the grid for the model（context，May include pre-translated versions）."""

    rows: tuple[int, int]
    candidates: list[Cell] = field(default_factory=list)
    context: list[Cell] = field(default_factory=list)


def plan_chunks(cells: list[Cell], *, max_candidates: int = MAX_CANDIDATES_PER_CHUNK) -> list[Chunk]:
    header_rows = sorted({cell.row for cell in cells if cell.role == "header"})
    header = [cell for cell in cells if cell.row in header_rows]
    body_rows = sorted({cell.row for cell in cells} - set(header_rows))
    total = sum(cell.candidate for cell in cells)
    if total <= max_candidates or not body_rows:
        return [Chunk(rows=(min((c.row for c in cells), default=0), max((c.row for c in cells), default=0)),
                      candidates=[c for c in cells if c.candidate], context=[c for c in cells if not c.candidate])]
    by_row: dict[int, list[Cell]] = {}
    for cell in cells:
        by_row.setdefault(cell.row, []).append(cell)
    chunks: list[Chunk] = []
    current: list[int] = []
    budget = max_candidates - sum(cell.candidate for cell in header)
    count = 0
    for row in body_rows:
        row_candidates = sum(cell.candidate for cell in by_row[row])
        if current and count + row_candidates > budget:
            chunks.append(_chunk(current, by_row, header, first=not chunks))
            current, count, budget = [], 0, max_candidates
        current.append(row)
        count += row_candidates
    if current:
        chunks.append(_chunk(current, by_row, header, first=not chunks))
    return chunks


def _chunk(rows: list[int], by_row: dict[int, list[Cell]], header: list[Cell], *, first: bool) -> Chunk:
    body = [cell for row in rows for cell in by_row[row]]
    chunk = Chunk(rows=(rows[0], rows[-1]))
    for cell in (header if first else []) + body:
        (chunk.candidates if cell.candidate else chunk.context).append(cell)
    if not first:
        chunk.context = header + chunk.context  # The following paragraph：The header is only for context（Translation of the first paragraph as specified）
    return chunk


def render_chunk(chunk: Chunk, *, n_rows: int, n_cols: int, decided: dict[str, str]) -> str:
    """One cell per row：`r2c0 S ? toluene`.`?` It's up to you to decide（Flip or keep），`=` The rules are set in stone – no changes（The reason for the reversal should be explained）；
    With `→` This is the translation that has already been finalized，This is for reference only."""
    lines = [f"Table {n_rows} Row × {n_cols} List；This section is the 1st {chunk.rows[0]}–{chunk.rows[1]} Okay."]
    for cell in sorted(chunk.candidates + chunk.context, key=lambda cell: (cell.row, cell.col)):
        if not cell.text:
            continue
        span = ""
        if cell.rowspan > 1 or cell.colspan > 1:
            span = f" (Across{cell.rowspan}Row{cell.colspan}List)"
        line = f"{cell.cell_id} {ROLE_LETTER.get(cell.role, 'D')} {cell.flag}{span} {cell.text}"
        if cell.cell_id in decided:
            line += f"  → {decided[cell.cell_id]}"
        lines.append(line)
    return "\n".join(lines)


__all__ = ["Cell", "Chunk", "MAX_CANDIDATES_PER_CHUNK", "plain", "plan_chunks", "render_chunk", "table_cells"]

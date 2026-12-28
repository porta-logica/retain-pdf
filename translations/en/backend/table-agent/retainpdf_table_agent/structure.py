"""Define structure（Table agent G4 The first half）：The table model indicates that the structure of the table is not trustworthy，Provide the model with screenshots of the original table and the current structure，It can only be modified using structural tools.

A table with a limited loop（``STRUCTURE_MAX_ROUNDS`` Wheel，One request per round）。 The model returns one result per round JSON Action：

- ``edit``：A set of structural changes（Tools are listed below ``TOOLS``），Implement each line of code；After each operation is completed, the calling party should rebuild the table according to the new structure（Please use the original grid as is, based on its position
  From PDF Text extraction），Re-examine the text layer——Not a single word can be missing from the text（Each character must be placed within a specific cell，Or, alternatively, a table of removed headings and labels）.
  Undo changes made when a form was not submitted or when characters were missing，Return the model even if the reason is invalid；Complete all tasks before running the rule check（Table model issues）Is it over?
- ``give_up``：Cannot be repaired，Keep the original table.

The rules have been checked, and not a single word has been missed，It's finally fixed（``fixed``），The repaired structure is handed over to the folding-and-repeating cycle；It's still okay even though we've reached the limit，Keep the entire original table as is，
No partially damaged structures are allowed. The model must only contain complete, functional structures（Row spacing, grid spacing, which rows contain the headings and labels, and how many rows are headings），I can't write in the grid.

The core does not interact with files, and does not recognize any specific model：Screenshot, Reconstruct based on the input from the caller（``contract.StructureSource``），The model call is the same ``chat_fn``，
``purpose="table_structure"``。This version only fixes the text layer,OCR Provided the grid table（``FIXABLE_ISSUES``）；No text layer（To identify the characters, you need to look at the image）,
OCR Skip the table as usual if there is no grid.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from dataclasses import field
from typing import Any, Callable

from retainpdf_table_agent.contract import ChatResult
from retainpdf_table_agent.contract import StructureSource
from retainpdf_table_agent.json_text import extract_json_text
from retainpdf_table_agent.prompts import load_prompt

STRUCTURE_PROMPT = "table_structure_system.txt"
STRUCTURE_PROMPT_VERSION = "table_structure.v1"
STRUCTURE_PURPOSE = "table_structure"
STRUCTURE_MAX_ROUNDS = 3
RESPONSE_FORMAT = {"type": "json_object"}

# This version is fixable：There's a text layer,OCR Provided the grid，The problem is simply that the rows, columns, and spacing are incorrect.
FIXABLE_ISSUES = frozenset({"row_swallows_rows", "columns_not_found"})
# Even after completion, there are still things missing（And agent.BLOCKING_ISSUES Same，Write it down so we don't forget import）
_BLOCKING = frozenset({"ocr_html_missing", "no_text_layer", "columns_not_found", "row_swallows_rows"})

STRUCTURE_FIXED = "fixed"
STRUCTURE_KEPT = "kept"

REASON_NOT_FIXABLE = "not_fixable"
REASON_GAVE_UP = "model_gave_up"
REASON_ROUNDS = "rounds_exhausted"
REASON_NO_SCREENSHOT = "no_screenshot"

TOOLS = (
    "move_to_caption",
    "split_row",
    "confirm_rows",
    "set_span",
    "delete_cell",
    "delete_column",
    "merge_cells",
    "set_header_rows",
)
MAX_EDITS_PER_ROUND = 60
CELL_PREVIEW_CHARS = 60


# ---- Draft Structure（Dictionary provided by the caller ↔ Grid arranged in rows） ----


@dataclass
class _Cell:
    rowspan: int
    colspan: int
    ocr_text: str = ""


@dataclass
class _Row:
    cells: list[_Cell]
    lines: list[int]
    wrapped: bool = False


@dataclass
class _Draft:
    """And HTML Arrange the cells in rows，The column width is calculated based on the content（Adjusted the span，The cells in the next row move accordingly）."""

    rows: list[_Row]
    caption_lines: list[int]
    skipped_lines: list[int]
    header_rows: int | None

    @classmethod
    def load(cls, raw: dict[str, Any]) -> "_Draft":
        n_rows = int(raw.get("n_rows") or 0)
        by_row: dict[int, list[dict]] = {}
        for cell in raw.get("cells") or []:
            by_row.setdefault(int(cell["row"]), []).append(cell)
        row_lines = list(raw.get("row_lines") or [])
        wrapped = {int(row) for row in raw.get("wrapped_rows") or []}
        rows = []
        for index in range(n_rows):
            cells = sorted(by_row.get(index, []), key=lambda cell: int(cell["col"]))
            rows.append(
                _Row(
                    cells=[_Cell(int(c.get("rowspan") or 1), int(c.get("colspan") or 1), str(c.get("ocr_text") or "")) for c in cells],
                    lines=[int(line) for line in (row_lines[index] if index < len(row_lines) else [])],
                    wrapped=index in wrapped,
                )
            )
        header = raw.get("header_rows")
        return cls(
            rows=rows,
            caption_lines=sorted(int(line) for line in raw.get("caption_lines") or []),
            skipped_lines=sorted(int(line) for line in raw.get("skipped_lines") or []),
            header_rows=None if header is None else int(header),
        )

    def layout(self) -> tuple[list[tuple[int, int, _Cell]], int, int]:
        """For each cell（First line, Starting column, Grid）、Number of rows, Number of columns：Take a photo HTML Rules for filling in the table."""
        occupied: set[tuple[int, int]] = set()
        placed: list[tuple[int, int, _Cell]] = []
        n_rows = len(self.rows)
        for row_index, row in enumerate(self.rows):
            column = 0
            for cell in row.cells:
                while (row_index, column) in occupied:
                    column += 1
                placed.append((row_index, column, cell))
                for dr in range(min(cell.rowspan, n_rows - row_index)):
                    for dc in range(cell.colspan):
                        occupied.add((row_index + dr, column + dc))
                column += cell.colspan
        n_cols = max((column for _, column in occupied), default=-1) + 1
        return placed, n_rows, n_cols

    def snapshot(self) -> tuple:
        """Revert a change：Note the current appearance of each row and each cell（No exchange of objects，After reverting to a grid found by its number, it can still be used）."""
        rows = [(row, list(row.cells), list(row.lines), row.wrapped) for row in self.rows]
        cells = [(cell, cell.rowspan, cell.colspan) for row in self.rows for cell in row.cells]
        return list(self.rows), rows, cells, list(self.caption_lines), self.header_rows

    def restore(self, snapshot: tuple) -> None:
        rows_list, rows, cells, caption_lines, header_rows = snapshot
        self.rows = list(rows_list)
        for row, row_cells, lines, wrapped in rows:
            row.cells, row.lines, row.wrapped = list(row_cells), list(lines), wrapped
        for cell, rowspan, colspan in cells:
            cell.rowspan, cell.colspan = rowspan, colspan
        self.caption_lines, self.header_rows = list(caption_lines), header_rows

    def export(self) -> dict[str, Any]:
        placed, n_rows, n_cols = self.layout()
        return {
            "n_rows": n_rows,
            "n_cols": n_cols,
            "cells": [
                {"row": row, "col": col, "rowspan": min(cell.rowspan, n_rows - row), "colspan": cell.colspan,
                 "ocr_text": cell.ocr_text}
                for row, col, cell in placed
            ],
            "row_lines": [list(row.lines) for row in self.rows],
            "caption_lines": list(self.caption_lines),
            "skipped_lines": list(self.skipped_lines),
            "header_rows": self.header_rows,
            "wrapped_rows": [index for index, row in enumerate(self.rows) if row.wrapped],
        }


# ---- Results ----


@dataclass
class StructureResult:
    status: str
    reason: str = ""
    issues_before: list[str] = field(default_factory=list)
    issues_after: list[str] = field(default_factory=list)
    rounds: int = 0
    edits: list[dict[str, Any]] = field(default_factory=list)  # Accepted changes（As per the format specified in the model）
    rejected: int = 0
    shape_before: tuple[int, int] = (0, 0)
    shape_after: tuple[int, int] = (0, 0)
    model: dict[str, Any] | None = None  # Repaired table.v1（Caller's storage，No progress as_dict）

    def as_dict(self) -> dict[str, Any]:
        return {
            "prompt_version": STRUCTURE_PROMPT_VERSION,
            "status": self.status,
            "reason": self.reason,
            "issues_before": list(self.issues_before),
            "issues_after": list(self.issues_after),
            "rounds": self.rounds,
            "edits": list(self.edits),
            "rejected": self.rejected,
            "shape_before": list(self.shape_before),
            "shape_after": list(self.shape_after),
        }


def needs_structure_fix(model: dict) -> bool:
    """The table model indicates that the structure is not trustworthy，And, importantly, this version is modifiable（There's a text layer,OCR Provided the grid）."""
    blocking = _BLOCKING.intersection(model.get("issues") or [])
    return bool(blocking) and blocking <= FIXABLE_ISSUES


def structure_fingerprint(source: StructureSource) -> str:
    """Use the cache key in：The same initial draft, the same layer of text, and the same version of the prompt，The results of the repair can be reused."""
    payload = [STRUCTURE_PROMPT_VERSION, source.lines, source.draft]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


# ---- Loop ----

ChatFn = Callable[..., Any]


def fix_structure(
    model: dict,
    *,
    source: StructureSource,
    chat_fn: ChatFn,
    caption: str = "",
    footnotes: str = "",
    max_rounds: int = STRUCTURE_MAX_ROUNDS,
) -> StructureResult:
    """Repair the structure of a table. Repair complete ``result.model`` This is the new one table.v1；If the original table cannot be repaired, it will not function（``status == "kept"``）.

    Model request failed（Network,Key Failed）The anomalies are also discarded，Determined by the caller.
    """
    issues_before = sorted(_BLOCKING.intersection(model.get("issues") or []))
    result = StructureResult(
        status=STRUCTURE_KEPT,
        issues_before=issues_before,
        shape_before=(int(model.get("n_rows") or 0), int(model.get("n_cols") or 0)),
    )
    if not needs_structure_fix(model):
        result.reason = f"{REASON_NOT_FIXABLE}:{','.join(issues_before)}"
        return result
    image = source.screenshot()
    if image is None:
        result.reason = REASON_NO_SCREENSHOT
        return result
    session = _Session(source)
    first = session.view()
    intro = []
    if caption:
        intro.append(f"Title：{caption}")
    if footnotes:
        intro.append(f"Note:：{footnotes}")
    intro.append(first)
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": load_prompt(STRUCTURE_PROMPT)},
        {"role": "user", "content": [image, {"type": "text", "text": "\n\n".join(intro)}]},
    ]
    for _ in range(max_rounds):
        result.rounds += 1
        reply = _coerce(chat_fn(messages, purpose=STRUCTURE_PURPOSE, response_format=RESPONSE_FORMAT))
        messages.append({"role": "assistant", "content": reply})
        action = _parse(reply)
        kind = str(action.get("action") or "") if action else ""
        if kind == "give_up":
            result.reason = REASON_GAVE_UP
            break
        if kind != "edit" or not isinstance(action.get("edits"), list):
            messages.append({"role": "user", "content": "Respond to only one JSON Object：action Yes edit（With edits List）Or give_up."})
            continue
        feedback = session.apply_round(action["edits"][:MAX_EDITS_PER_ROUND])
        result.edits.extend(feedback.accepted)
        result.rejected += len(feedback.rejected)
        passed = session.passes()
        # Said done、This round of changes may be rejected：Not finished yet，Show it the reason（It didn't change what it wanted to change，The rules may not always be correct）
        finished = action.get("done") is True and not feedback.rejected
        if passed and (finished or result.rounds >= max_rounds):
            break
        messages.append({"role": "user", "content": feedback.render(passed=passed, view=session.view())})
    if session.passes() and result.reason != REASON_GAVE_UP:
        result.status = STRUCTURE_FIXED
        result.model = session.model
    elif not result.reason:
        result.reason = REASON_ROUNDS
    result.issues_after = sorted(_BLOCKING.intersection(session.model.get("issues") or []))
    result.shape_after = (int(session.model.get("n_rows") or 0), int(session.model.get("n_cols") or 0))
    return result


@dataclass
class _RoundFeedback:
    accepted: list[dict[str, Any]] = field(default_factory=list)
    rejected: list[tuple[dict[str, Any], str]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    def render(self, *, passed: bool, view: str) -> str:
        lines = [f"Accept {len(self.accepted)} Several changes."]
        if self.rejected:
            lines.append("Changes reverted（Withdrawn，The structural survey was not performed, so it's considered incomplete）：")
            lines += [f"- {json.dumps(edit, ensure_ascii=False)}：{reason}" for edit, reason in self.rejected]
        if passed:
            lines.append("All rules have been checked and passed, and no characters are missing. If the structure is correct, I will return {\"action\": \"edit\", \"edits\": [], \"done\": true}；Continue to make any necessary changes.")
        else:
            lines.append("Uncompleted checks：")
            lines += [f"- {problem}" for problem in self.problems]
        lines.append("")
        lines.append(view)
        return "\n".join(lines)


class _Session:
    """The structure of the table, and the current reconstruction table.v1，And a series of changes."""

    def __init__(self, source: StructureSource) -> None:
        self.source = source
        self.lines = list(source.lines)
        self.draft = _Draft.load(source.draft)
        self.model = source.rebuild(self.draft.export())
        self.lost = self._lost_tokens(self.draft, self.model)

    # Verification

    def _lost_tokens(self, draft: _Draft, model: dict) -> Counter | None:
        """The text within the cells of a table row，Are there any that have fallen into any grid?（It's impossible to verify if the documents are missing if we can't find them in the list，Return None）."""
        if "columns_not_found" in (model.get("issues") or []) or not model.get("cells"):
            return None
        expected: Counter = Counter()
        for row in draft.rows:
            for index in row.lines:
                expected.update(self.lines[index].split())
        placed: Counter = Counter()
        for cell in model.get("cells") or []:
            placed.update(str(cell.get("text") or "").split())
        return (expected - placed) + (placed - expected)

    def problems(self) -> list[str]:
        problems = []
        issues = set(self.model.get("issues") or [])
        if "columns_not_found" in issues:
            problems.append(
                f"columns_not_found：Press {int(self.model.get('n_cols') or 0)} Cannot split the text layer（Most likely OCR Please double-check the columns"
                "Or, the range might be incorrect, causing some cells in a row to have a different number of entries than cells in other rows）"
            )
        if "row_swallows_rows" in issues:
            rows = ",".join(str(row) for row in self.model.get("suspect_rows") or []) or "?"
            problems.append(f"row_swallows_rows：No. 1 {rows} There are several rows in each line, and each column contains text（Several lines have been merged into one line，Or, you can fold the lines within the box）")
        if self.lost:
            sample = " ".join(sorted(self.lost.elements())[:12])
            problems.append(f"There are {sum(self.lost.values())} Not a single character has fallen into any cell：{sample}")
        return problems

    def passes(self) -> bool:
        return (
            bool(self.model.get("cells"))
            and not _BLOCKING.intersection(self.model.get("issues") or [])
            and self.lost is not None
            and not self.lost
        )

    # Changes

    def apply_round(self, edits: list[Any]) -> _RoundFeedback:
        feedback = _RoundFeedback()
        placed, n_rows, n_cols = self.draft.layout()
        refs = _Refs(
            rows=list(self.draft.rows),
            cells={f"r{row}c{col}": cell for row, col, cell in placed},
            columns={column: [cell for row, col, cell in placed if col <= column < col + cell.colspan] for column in range(n_cols)},
            suspect_rows=[self.draft.rows[row] for row in self.model.get("suspect_rows") or [] if 0 <= row < n_rows],
        )
        for edit in edits:
            if not isinstance(edit, dict):
                feedback.rejected.append(({"edit": edit}, "Each change is an object：{\"tool\": …}"))
                continue
            snapshot = self.draft.snapshot()
            columns_before = self.draft.layout()[2]
            error = self._apply(edit, refs)
            if error is None and self.draft.layout()[2] > columns_before:
                # Tools without columns：OCR This version cannot be modified for tables with fewer than a specified number of columns；If the span is too large, revert the changes that increase the column width
                error = f"After modifying the count, {columns_before} Become {self.draft.layout()[2]}；The list can only be deleted（Several key columns），Cannot be added"
            if error is None:
                try:
                    model = self.source.rebuild(self.draft.export())
                except Exception as exc:  # noqa: BLE001 - The caller cannot re-establish the connection，The modification is not valid
                    error = f"The revised structure is invalid（{type(exc).__name__}）"
                else:
                    lost = self._lost_tokens(self.draft, model)
                    if lost is not None and sum(lost.values()) > sum((self.lost or Counter()).values()):
                        missing = " ".join(sorted((lost - (self.lost or Counter())).elements())[:12])
                        error = f"Once I've finished writing, I make sure every letter goes into the correct cell（{missing}），Most likely, it's because you accidentally deleted the wrong cell, or the range is incorrect"
                    else:
                        self.model, self.lost = model, lost
            if error is not None:
                self.draft.restore(snapshot)
                feedback.rejected.append((edit, error))
            else:
                feedback.accepted.append(edit)
        feedback.problems = self.problems()
        return feedback

    def _apply(self, edit: dict[str, Any], refs: "_Refs") -> str | None:
        tool = str(edit.get("tool") or "")
        handler = {
            "move_to_caption": self._move_to_caption,
            "split_row": self._split_row,
            "confirm_rows": self._confirm_rows,
            "set_span": self._set_span,
            "delete_cell": self._delete_cell,
            "delete_column": self._delete_column,
            "merge_cells": self._merge_cells,
            "set_header_rows": self._set_header_rows,
        }.get(tool)
        if handler is None:
            return f"This tool is not available；Only {', '.join(TOOLS)}"
        try:
            return handler(edit, refs)
        except (TypeError, ValueError, KeyError) as exc:
            return f"Incorrect parameters（{exc}）"

    def _row_index(self, row: _Row) -> int:
        for index, candidate in enumerate(self.draft.rows):
            if candidate is row:
                return index
        raise ValueError("This line is no longer present")

    def _move_to_caption(self, edit: dict, refs: "_Refs") -> str | None:
        lines = sorted({int(line) for line in edit.get("lines") or []})
        if not lines:
            return "lines Cannot be empty"
        owner: dict[int, _Row] = {index: row for row in self.draft.rows for index in row.lines}
        for line in lines:
            if line not in owner:
                return f"L{line} Not in the rows of the table"
        remaining = sorted(index for index in owner if index not in lines)
        if not remaining:
            return "You can't simply delete all the text from the table"
        for line in lines:
            if remaining[0] < line < remaining[-1]:
                return f"L{line} In the middle of the table；You can only move the top or bottom few rows that are connected"
        for line in lines:
            owner[line].lines.remove(line)
        self.draft.caption_lines = sorted(set(self.draft.caption_lines) | set(lines))
        # Deleted rows：Only delete the cells that are completely empty, without any cells above or below them being affected，Things to keep, even though they can't be deleted（Reconstruct timestamp row_without_text，No obstruction）
        placed, n_rows, _ = self.draft.layout()
        for row in [row for row in self.draft.rows if not row.lines]:
            index = self._row_index(row)
            covered = any(r < index < r + c.rowspan for r, _, c in placed)
            if not covered and all(cell.rowspan == 1 for cell in row.cells):
                self.draft.rows.remove(row)
        return None

    def _split_row(self, edit: dict, refs: "_Refs") -> str | None:
        row = refs.row(edit.get("row"))
        at = sorted({int(line) for line in edit.get("at_lines") or []})
        current = sorted(row.lines)
        if not at:
            return "at_lines Cannot be empty"
        # The changes made in a previous iteration might have already moved the first few lines of this section（The numbering is based on the structure used at the beginning of this round）：Cut from the first line of text，When I haven't written
        at = [line for line in at if line != current[0]]
        for line in at:
            if line not in current:
                return f"L{line} Not in this line（This line is currently: {_line_span(current)}）"
        if not at:
            return f"From the first line of text in this row L{current[0]} Cannot create a new line"
        segments: list[list[int]] = []
        for line in current:
            if line in at or not segments:
                segments.append([])
            segments[-1].append(line)
        extra = len(segments) - 1
        index = self._row_index(row)
        placed, _, n_cols = self.draft.layout()
        spanning = [cell for r, _, cell in placed if r < index < r + cell.rowspan or (r == index and cell.rowspan > 1)]
        for cell in spanning:
            cell.rowspan += extra  # Go past this row and continue to cross several more rows
        # The newly created line：Each cell within a column that is not occupied by a cell in a different row（Don't copy the cell spanning across multiple columns，To merge, use a different model merge_cells）
        free = max(0, n_cols - sum(cell.colspan for cell in spanning))
        new_rows = [_Row(cells=[_Cell(1, 1) for _ in range(free)], lines=segment) for segment in segments[1:]]
        row.lines = segments[0]
        row.wrapped = False
        self.draft.rows[index + 1:index + 1] = new_rows
        return None

    def _confirm_rows(self, edit: dict, refs: "_Refs") -> str | None:
        rows = [refs.row(value) for value in edit.get("rows") or []]
        if not rows:
            return "rows Cannot be empty"
        for value, row in zip(edit.get("rows") or [], rows):
            if row not in refs.suspect_rows:
                return f"No. 1 {value} The rules of the game are not clearly stated，No confirmation required"
        for row in rows:
            row.wrapped = True
        return None

    def _set_span(self, edit: dict, refs: "_Refs") -> str | None:
        cell = refs.cell(edit.get("cell"))
        rowspan = int(cell.rowspan if edit.get("rowspan") is None else edit["rowspan"])
        colspan = int(cell.colspan if edit.get("colspan") is None else edit["colspan"])
        if rowspan < 1 or colspan < 1:
            return "rowspan,colspan At least 1"
        _, n_rows, n_cols = self.draft.layout()
        if rowspan > n_rows or colspan > max(n_cols, 1) + 1:
            return "The span is larger than the entire table"
        cell.rowspan, cell.colspan = rowspan, colspan
        return None

    def _delete_cell(self, edit: dict, refs: "_Refs") -> str | None:
        cell = refs.cell(edit.get("cell"))
        for row in self.draft.rows:
            if any(candidate is cell for candidate in row.cells):
                row.cells = [candidate for candidate in row.cells if candidate is not cell]
                return None
        return "This cell is no longer available"

    def _delete_column(self, edit: dict, refs: "_Refs") -> str | None:
        column = int(edit.get("col"))
        if column not in refs.columns:
            return f"There is no item number {column} List"
        if len(refs.columns) <= 1:
            return "Only one train remains"
        for cell in refs.columns[column]:
            if cell.colspan > 1:
                cell.colspan -= 1
                continue
            for row in self.draft.rows:
                row.cells = [candidate for candidate in row.cells if candidate is not cell]
        return None

    def _merge_cells(self, edit: dict, refs: "_Refs") -> str | None:
        cells = [refs.cell(value) for value in edit.get("cells") or []]
        if len({id(cell) for cell in cells}) < 2:
            return "At least, use two different cells"
        placed, n_rows, _ = self.draft.layout()
        where = {id(cell): (row, col) for row, col, cell in placed}
        boxes = []
        for cell in cells:
            if id(cell) not in where:
                return "The grid is no longer there"
            row, col = where[id(cell)]
            boxes.append((row, col, row + min(cell.rowspan, n_rows - row), col + cell.colspan))
        top, left = min(b[0] for b in boxes), min(b[1] for b in boxes)
        bottom, right = max(b[2] for b in boxes), max(b[3] for b in boxes)
        area = sum((b[2] - b[0]) * (b[3] - b[1]) for b in boxes)
        if area != (bottom - top) * (right - left):
            return "These individual squares cannot be arranged to form a rectangle（There are missing cells or other cells in the middle）"
        keep = cells[boxes.index(min(boxes))]
        for cell in cells:
            if cell is keep:
                continue
            for row in self.draft.rows:
                row.cells = [candidate for candidate in row.cells if candidate is not cell]
        keep.rowspan, keep.colspan = bottom - top, right - left
        return None

    def _set_header_rows(self, edit: dict, refs: "_Refs") -> str | None:
        rows = int(edit.get("rows"))
        if not 0 <= rows < len(self.draft.rows):
            return f"The number of rows in the header row must be 0 To {len(self.draft.rows) - 1} Between"
        self.draft.header_rows = rows
        return None

    # The structure for the model

    def view(self) -> str:
        placed, n_rows, n_cols = self.draft.layout()
        texts = {(cell["row"], cell["col"]): str(cell.get("text") or "") for cell in self.model.get("cells") or []}
        has_text = bool(self.model.get("cells"))
        header = self.draft.header_rows
        header_note = f"Header {header} Row（You have selected）" if header is not None else f"Header {_header_count(self.model)} Row（Guess the rule）"
        out = [f"The current structure：{n_rows} Row × {n_cols} List；{header_note}."]
        problems = self.problems()
        if problems:
            out.append("The rules check failed：")
            out += [f"- {problem}" for problem in problems]
        caption = set(self.draft.caption_lines)
        skipped = set(self.draft.skipped_lines)
        out.append("")
        out.append("Text layer（Each row of text, from top to bottom, within the table frame）：")
        for index, text in enumerate(self.lines):
            mark = " [Off-site：Title and Notes]" if index in caption else " [Off-site：Didn't align with any line]" if index in skipped else ""
            out.append(f"L{index}{mark} {text}")
        out.append("")
        out.append("Rows and cells in the table（r Line number c Line number，From 0 Number；[2Row],[3List] It refers to the span）：")
        suspect = set(self.model.get("suspect_rows") or [])
        by_row: dict[int, list[tuple[int, _Cell]]] = {}
        for row, col, cell in placed:
            by_row.setdefault(row, []).append((col, cell))
        for row_index, row in enumerate(self.draft.rows):
            notes = []
            if row_index in suspect:
                notes.append("Rules：I may have swallowed several lines")
            if row.wrapped:
                notes.append("Confirmed that the text is wrapped within the box")
            note = f"  （{'；'.join(notes)}）" if notes else ""
            out.append(f"No. 1 {row_index} Row ← {_line_span(row.lines)}{note}")
            parts = []
            for col, cell in by_row.get(row_index, []):
                span = ""
                if cell.rowspan > 1:
                    span += f"[{min(cell.rowspan, n_rows - row_index)}Row]"
                if cell.colspan > 1:
                    span += f"[{cell.colspan}List]"
                text = texts.get((row_index, col), "") if has_text else f"OCR: {cell.ocr_text}"
                parts.append(f"r{row_index}c{col}{span} {_preview(text) or '（Empty）'}")
            out.append("  " + " | ".join(parts) if parts else "  （This row does not have its own cell）")
        return "\n".join(out)


@dataclass
class _Refs:
    """The model's assigned number in the first round（Row number, grid number, column number）Find the structure that was given to it at the beginning of this round，The changes I made earlier didn't have any effect."""

    rows: list[_Row]
    cells: dict[str, _Cell]
    columns: dict[int, list[_Cell]]
    suspect_rows: list[_Row]

    def row(self, value: Any) -> _Row:
        index = int(value)
        if not 0 <= index < len(self.rows):
            raise ValueError(f"There is no item number {value} Row")
        return self.rows[index]

    def cell(self, value: Any) -> _Cell:
        key = str(value or "")
        if key not in self.cells:
            raise ValueError(f"No grid {key}")
        return self.cells[key]


def _header_count(model: dict) -> int:
    return len({cell["row"] for cell in model.get("cells") or [] if cell.get("role") == "header"})


def _line_span(lines: list[int]) -> str:
    if not lines:
        return "（No text）"
    lines = sorted(lines)
    if lines == list(range(lines[0], lines[-1] + 1)):
        return f"L{lines[0]}" if len(lines) == 1 else f"L{lines[0]}–L{lines[-1]}"
    return ",".join(f"L{line}" for line in lines)


def _preview(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= CELL_PREVIEW_CHARS else text[: CELL_PREVIEW_CHARS - 1] + "…"


def _coerce(value: Any) -> str:
    if isinstance(value, ChatResult):
        return value.content
    if isinstance(value, tuple) and value:
        return str(value[0] or "")
    return str(value or "")


def _parse(reply: str) -> dict[str, Any] | None:
    try:
        value = json.loads(extract_json_text(reply))
    except (ValueError, TypeError):
        return None
    return value if isinstance(value, dict) else None


__all__ = [
    "FIXABLE_ISSUES",
    "STRUCTURE_FIXED",
    "STRUCTURE_KEPT",
    "STRUCTURE_MAX_ROUNDS",
    "STRUCTURE_PROMPT_VERSION",
    "StructureResult",
    "fix_structure",
    "needs_structure_fix",
    "structure_fingerprint",
]

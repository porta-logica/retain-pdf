"""The repaired watch → Full translation（HTML Table，Copy data from the same row and column in the original table），For use with the floating box and copy functionality on the reading page."""
from __future__ import annotations

import html
import re

from retainpdf_table_agent.agent import TableResult
from retainpdf_table_agent.cells import table_cells

_ALLOWED_TAG = re.compile(r"(</?(?:sup|sub)>)")


def _cell_html(text: str) -> str:
    # The grid text only contains: <sup>/<sub> It is a marker，Translate the remaining text literally
    return "".join(part if _ALLOWED_TAG.fullmatch(part) else html.escape(part, quote=False) for part in _ALLOWED_TAG.split(text))


def translated_table_html(model: dict, result: TableResult) -> str:
    translations = result.translations()
    rows: dict[int, list[str]] = {}
    for cell in table_cells(model):
        text = translations.get(cell.cell_id) or cell.text
        tag = "th" if cell.role == "header" else "td"
        attrs = ""
        if cell.rowspan > 1:
            attrs += f' rowspan="{cell.rowspan}"'
        if cell.colspan > 1:
            attrs += f' colspan="{cell.colspan}"'
        rows.setdefault(cell.row, []).append(f"<{tag}{attrs}>{_cell_html(text)}</{tag}>")
    body = "".join(f"<tr>{''.join(cells)}</tr>" for _, cells in sorted(rows.items()))
    return f"<table>{body}</table>"


__all__ = ["translated_table_html"]

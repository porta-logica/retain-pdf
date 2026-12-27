"""The source of this question is structured as follows:（Use only standard libraries，2026-11-26）：`session/prompt` of `_meta.retainpdf.selection`.

Implementation and Backend `POST /ai/ask-conversations/{id}/messages` of `selection` Same（docs/api/16-AI/02-Main dialogue and memory.md）：
`{document_id, job_id, translation_version, pane, page, item_ids, selected_text, section, source_text, translated_text, prefix, suffix}`，
Only `page` Required.

- The tools for reading are based on the old writing style `_meta.retainpdf.anchor`（`page`,`item_id`,`selection`,`source_text`,`translated_text`）：
  There are `selection` None `anchor` Change the time `anchor` Put it in（`with_anchor`），The `reading` section doesn't need to be changed.
- The front-end knows how to use it agent Recognize `selection` In the future, you can omit the readable citation from the beginning of the problem；Currently, the code displays the source in a single line of text placed before the question（`selection_text`），
  The model can still clearly see the selected word. The problem already includes the relevant code from the front-end（`TEXT_MARKERS`,`（RetainPDF Task …）`）I will no longer write.
"""
from __future__ import annotations

from typing import Any

# The words in the "source" section at the front（frontend/packages/reader/src/ask/ask-context.ts of anchorPreamble）
PREAMBLE_MARKERS = ("The passage I chose：", "The original text in this section：", "The translation of this section：", "（RetainPDF Task ")
MAX_QUOTE_CHARS = 4_000


def selection_from_meta(meta: Any) -> dict[str, Any] | None:
    """`_meta.retainpdf.selection`；Page numbers are incorrect（No, it is not a positive integer）When there is none."""
    retainpdf = meta.get("retainpdf") if isinstance(meta, dict) else None
    selection = retainpdf.get("selection") if isinstance(retainpdf, dict) else None
    if not isinstance(selection, dict):
        return None
    page = selection.get("page")
    if not isinstance(page, int) or isinstance(page, bool) or page < 1:
        return None
    return selection


def _text(selection: dict[str, Any], key: str) -> str:
    value = selection.get(key)
    return value.strip() if isinstance(value, str) else ""


def _item_ids(selection: dict[str, Any]) -> list[str]:
    items = selection.get("item_ids")
    return [item for item in items if isinstance(item, str) and item.strip()] if isinstance(items, list) else []


def with_anchor(meta: Any) -> Any:
    """There are `selection` None `anchor` A supplementary copy `anchor`（Identify the best reading tool）；The same as before."""
    selection = selection_from_meta(meta)
    if selection is None or isinstance(meta["retainpdf"].get("anchor"), dict):
        return meta
    items = _item_ids(selection)
    anchor = {
        "page": selection["page"],
        "item_id": items[0] if items else None,
        "selection": _text(selection, "selected_text"),
        "source_text": _text(selection, "source_text"),
        "translated_text": _text(selection, "translated_text"),
    }
    return {**meta, "retainpdf": {**meta["retainpdf"], "anchor": anchor}}


def has_preamble(texts: list[str]) -> bool:
    return any(marker in (text or "") for text in texts for marker in PREAMBLE_MARKERS)


def _clip(text: str) -> str:
    return text if len(text) <= MAX_QUOTE_CHARS else text[:MAX_QUOTE_CHARS] + "…"


def selection_text(selection: dict[str, Any]) -> str:
    """Source written as a paragraph of text（Ideally, the source should be included at the beginning of the problem statement）."""
    pane = {"source": "Original text", "translated": "Translation"}.get(_text(selection, "pane"), "")
    section = _text(selection, "section")
    where = f"No. 1 {selection['page']} Page" + (f"{section}" if section else "") + (f"（{pane}Column）" if pane else "")
    lines = [f"[Source of this question]（RetainPDF）】{where}"]
    for key, label in (("selected_text", "Selected word"), ("source_text", "The original text in this section"), ("translated_text", "The translation of this section")):
        value = _text(selection, key)
        if value:
            lines += ["", f"{label}：", _clip(value)]
    items = _item_ids(selection)
    if items:
        lines += ["", f"（Block {','.join(items[:10])}）"]
    return "\n".join(lines)


__all__ = ["has_preamble", "selection_from_meta", "selection_text", "with_anchor"]

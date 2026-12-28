"""Table agent（Translation of table T3，Just read the text）：A table with a limited loop，The model returns one result per round JSON Action，Code execution.

Do not rely on any specific vendor's native tool calls，Therefore openai,openai_responses,anthropic All can be used；Request to use the shared translation
``request_chat_content``（Provided by the caller ``chat_fn`` Decision，Injecting false data in the test）.

Action：
- ``lookup_terms``：Check the existing translations in this book（Glossary, Text, Tables in the Front）；
- ``submit``：Translate the following text line by line. Code validation for each line（Numbers, superscripts, subscripts, wow, same translation），Accepted and acknowledged，However, the reason for the return is unclear.

A table can have at most ``MAX_ROUNDS`` Wheel；We've reached the maximum capacity, but haven't yet determined the next available slot，Preserve the entire table as is（The reason should be written in the result），Not a half-turn.
Long tables, divided into rows（Each section with a heading），A loop, one iteration at a time；Terminology is shared between different sections and between different tables.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from dataclasses import field
from typing import Any, Callable

from retainpdf_table_agent.json_text import extract_json_text
from retainpdf_table_agent.prompts import load_prompt
from retainpdf_table_agent.contract import ChatResult

from retainpdf_table_agent.cells import Cell
from retainpdf_table_agent.cells import Chunk
from retainpdf_table_agent.cells import plain
from retainpdf_table_agent.cells import plan_chunks
from retainpdf_table_agent.cells import render_chunk
from retainpdf_table_agent.cells import table_cells
from retainpdf_table_agent.memory import TableTermMemory
from retainpdf_table_agent.validate import check_cell
from retainpdf_table_agent.validate import check_consistency
from retainpdf_table_agent.validate import normalize_source

SYSTEM_PROMPT = "table_translate_system.txt"
PROMPT_VERSION = "table_translate.v1"
MAX_ROUNDS = 6
MAX_LOOKUP_TERMS = 20
RESPONSE_FORMAT = {"type": "json_object"}

STATUS_TRANSLATED = "translated"
STATUS_KEPT = "kept"
STATUS_SKIPPED = "skipped"

REASON_NO_CANDIDATES = "no_cells_to_translate"
REASON_NO_TEXT_LAYER = "no_text_layer"
REASON_MODEL_ISSUES = "structure_unreliable"
REASON_ROUNDS = "rounds_exhausted"
REASON_REQUEST_FAILED = "request_failed"
REASON_MODEL_KEPT_ALL = "model_kept_all"

# The table model's structure is unreliable when highlighting these issues（Most likely OCR Parallel, leakage, and serial），Let's not turn it over，Wait for the image（T2）To be decided later.
BLOCKING_ISSUES = frozenset({"ocr_html_missing", "no_text_layer", "columns_not_found", "row_swallows_rows"})

ChatFn = Callable[..., Any]


@dataclass
class TableContext:
    caption: str = ""
    footnotes: str = ""
    mentions: list[str] = field(default_factory=list)  # The sentence in the main text that refers to this table

    def render(self) -> str:
        parts = []
        if self.caption:
            parts.append(f"Title：{self.caption}")
        if self.footnotes:
            parts.append(f"Note:：{self.footnotes}")
        for mention in self.mentions[:3]:
            parts.append(f"The main text mentions:：{mention}")
        return "\n".join(parts)


@dataclass
class TableResult:
    block_id: str
    status: str
    reason: str = ""
    cells: dict[str, dict[str, Any]] = field(default_factory=dict)
    rounds: int = 0
    chunks: int = 0
    feedback_rounds: int = 0
    cache_key: str = ""
    structure: dict[str, Any] | None = None  # Define structure（G4）Records；This does not apply to tables that do not follow a fixed structure

    def translations(self) -> dict[str, str]:
        return {cell_id: entry["translation"] for cell_id, entry in self.cells.items() if entry.get("translation")}

    def as_dict(self) -> dict[str, Any]:
        value = {
            "block_id": self.block_id,
            "status": self.status,
            "reason": self.reason,
            "rounds": self.rounds,
            "chunks": self.chunks,
            "feedback_rounds": self.feedback_rounds,
            "cache_key": self.cache_key,
            "cells": self.cells,
        }
        if self.structure is not None:
            value["structure"] = self.structure
        return value

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "TableResult":
        return cls(
            block_id=str(value.get("block_id") or ""),
            status=str(value.get("status") or STATUS_KEPT),
            reason=str(value.get("reason") or ""),
            cells=dict(value.get("cells") or {}),
            rounds=int(value.get("rounds") or 0),
            chunks=int(value.get("chunks") or 0),
            feedback_rounds=int(value.get("feedback_rounds") or 0),
            cache_key=str(value.get("cache_key") or ""),
            structure=dict(value["structure"]) if isinstance(value.get("structure"), dict) else None,
        )


def _coerce(value: Any) -> str:
    if isinstance(value, ChatResult):
        return value.content
    if isinstance(value, tuple) and value:
        return str(value[0] or "")
    return str(value or "")


def cache_key(model: dict, context: TableContext, *, engine: str, structure: str = "") -> str:
    """The same table（Engine, prompt version, grid, and table headings are all the same）The previous result can be used directly.

    ``structure``：First, define the table structure，To: ``structure_fingerprint``（Structured prompt version + First draft + Text layer）；
    The table with undefined structure is not allowed，The key and the previous text are identical."""
    cells = [(cell.cell_id, cell.text, cell.role, cell.flag) for cell in table_cells(model)]
    payload = [PROMPT_VERSION, engine, cells, context.caption, context.footnotes, context.mentions[:3]]
    if structure:
        payload.append(structure)
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode("utf-8")).hexdigest()


def translate_table(
    model: dict,
    *,
    chat_fn: ChatFn,
    memory: TableTermMemory,
    context: TableContext | None = None,
    max_rounds: int = MAX_ROUNDS,
) -> TableResult:
    """Flip over the table.``chat_fn(messages, *, purpose, response_format)`` Return model response（``ChatResult`` / String）.

    Model request failed（Network,Key Failed）The anomalies are also discarded，The decision to stop or continue the entire task is made by the caller.
    """
    context = context or TableContext()
    block_id = str(model.get("block_id") or "")
    result = TableResult(block_id=block_id, status=STATUS_SKIPPED)
    blocking = sorted(BLOCKING_ISSUES.intersection(model.get("issues") or []))
    if blocking:
        result.reason = REASON_NO_TEXT_LAYER if "no_text_layer" in blocking else f"{REASON_MODEL_ISSUES}:{','.join(blocking)}"
        return result
    cells = table_cells(model)
    by_id = {cell.cell_id: cell for cell in cells}
    for cell in cells:
        if cell.text:
            result.cells[cell.cell_id] = {"source": cell.text, "translation": None, "decided_by": "rule"}
    if not any(cell.candidate for cell in cells):
        result.reason = REASON_NO_CANDIDATES
        return result
    decided: dict[str, str | None] = {}
    chunks = plan_chunks(cells)
    result.chunks = len(chunks)
    for chunk in chunks:
        outcome = _run_chunk(
            chunk,
            by_id=by_id,
            model=model,
            context=context,
            memory=memory,
            chat_fn=chat_fn,
            decided=decided,
            max_rounds=max_rounds,
            result=result,
        )
        if outcome is not None:
            result.status = STATUS_KEPT
            result.reason = outcome
            for entry in result.cells.values():
                entry["translation"] = None
            return result
    for cell_id, translation in decided.items():
        result.cells[cell_id]["translation"] = translation
        result.cells[cell_id]["decided_by"] = "model"
    if not any(decided.values()):
        result.status = STATUS_KEPT
        result.reason = REASON_MODEL_KEPT_ALL
        return result
    result.status = STATUS_TRANSLATED
    for cell_id, translation in decided.items():
        if translation:
            memory.add(by_id[cell_id].text, translation)
    return result


def _run_chunk(
    chunk: Chunk,
    *,
    by_id: dict[str, Cell],
    model: dict,
    context: TableContext,
    memory: TableTermMemory,
    chat_fn: ChatFn,
    decided: dict[str, str | None],
    max_rounds: int,
    result: TableResult,
) -> str | None:
    """Run a stretch；Success None（The translation should be written here ``decided``），Reason for failure."""
    pending = {cell.cell_id for cell in chunk.candidates if cell.cell_id not in decided}
    # The segmentation has already been defined for the same text，Use directly（Same table, same translation）
    by_source = {normalize_source(by_id[cell_id].text): value for cell_id, value in decided.items()}
    for cell_id in list(pending):
        source = normalize_source(by_id[cell_id].text)
        if source in by_source:
            decided[cell_id] = by_source[source]
            pending.discard(cell_id)
    if not pending:
        return None
    known_text = " ".join(cell.text for cell in chunk.candidates)
    known = memory.matching(plain(known_text))
    user = [render_chunk(chunk, n_rows=int(model.get("n_rows") or 0), n_cols=int(model.get("n_cols") or 0),
                         decided={k: v for k, v in decided.items() if v})]
    rendered_context = context.render()
    if rendered_context:
        user.insert(0, rendered_context)
    if known:
        user.append("Known Translations：\n" + "\n".join(f"{term.source} → {term.target}" for term in known))
    messages: list[dict[str, str]] = [
        {"role": "system", "content": load_prompt(SYSTEM_PROMPT)},
        {"role": "user", "content": "\n\n".join(user)},
    ]
    accepted: dict[str, str | None] = {}
    for _ in range(max_rounds):
        result.rounds += 1
        reply = _coerce(chat_fn(messages, purpose="table_translate", response_format=RESPONSE_FORMAT))
        messages.append({"role": "assistant", "content": reply})
        action = _parse(reply)
        kind = str(action.get("action") or "") if action else ""
        if kind == "lookup_terms":
            terms = [str(term) for term in (action.get("terms") or []) if str(term).strip()][:MAX_LOOKUP_TERMS]
            found = memory.lookup(terms)
            lines = [f"{term} → {target}" if target else f"{term} → （There is no information about this in the book yet）" for term, target in found.items()]
            messages.append({"role": "user", "content": "The translation found：\n" + ("\n".join(lines) or "（None）")})
            continue
        if kind != "submit":
            messages.append({"role": "user", "content": "Respond to only one JSON Object，action Yes lookup_terms Or submit."})
            continue
        submitted = action.get("cells") if isinstance(action.get("cells"), dict) else {}
        errors: dict[str, str] = {}
        for cell_id, value in submitted.items():
            cell = by_id.get(str(cell_id))
            if cell is None:
                errors[str(cell_id)] = "There is no cell here"
                continue
            if cell.cell_id not in pending and cell.candidate:
                continue  # 已 accepted，Ignore duplicate entries
            if not cell.candidate and (value is None or str(value).strip().casefold() in ("", "keep")):
                continue
            translation, error = check_cell(cell, value)
            if error:
                errors[cell.cell_id] = error
            else:
                accepted[cell.cell_id] = translation
                pending.discard(cell.cell_id)
        merged = {**{k: v for k, v in decided.items()}, **accepted}
        for cell_id, error in check_consistency(by_id, merged).items():
            if cell_id in accepted:
                accepted.pop(cell_id)
                pending.add(cell_id)
                errors[cell_id] = error
        for source, target in (action.get("terms") or {}).items() if isinstance(action.get("terms"), dict) else []:
            memory.add(str(source), str(target))
        if not pending:
            decided.update(accepted)
            return None
        result.feedback_rounds += 1
        lines = [f"{cell_id}：{error}" for cell_id, error in sorted(errors.items())]
        missing = sorted(pending - set(errors))
        if missing:
            lines.append("The empty cells that haven't been filled yet：" + ",".join(missing))
        messages.append({"role": "user", "content": "These cells need to be swapped（The remaining ones have been accepted）：\n" + "\n".join(lines)})
    return REASON_ROUNDS


def _parse(reply: str) -> dict[str, Any] | None:
    try:
        value = json.loads(extract_json_text(reply))
    except (ValueError, TypeError):
        return None
    return value if isinstance(value, dict) else None


__all__ = [
    "BLOCKING_ISSUES",
    "MAX_ROUNDS",
    "PROMPT_VERSION",
    "STATUS_KEPT",
    "STATUS_SKIPPED",
    "STATUS_TRANSLATED",
    "TableContext",
    "TableResult",
    "cache_key",
    "translate_table",
]

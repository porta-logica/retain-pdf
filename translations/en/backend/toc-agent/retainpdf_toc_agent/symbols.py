"""Symbol Table agent（2026-11-29 User-defined）：A book's symbol table explains how to complete a single pass through it，Check each item individually，As a fixed translation, handed over to the translation engine；The translation also serves as the terminology used in the book.

Table of Contents agent The same approach, the same switch（``translation.toc = agent``）：Translate the beginning and domain recognition simultaneously，The results are presented as "the finalized translation."
（The block for symbol table entries no longer makes requests），Translate the original text: "说明原文" → "Translation: When translating the terms in this book into the main text, if any terms are not translated, they will not be given a translation."，Standard translation.

One round：Unspecified instructions（The same instructions should only be asked once）Including symbols and units（For reference only）Send to the model，Model Return ``{"translations": [{"k", "zh"}]}``；
Each line of code is checked individually（``validate.check_title``：It is in Chinese, with no missing or extra characters, relatively short, and follows the glossary），If the application is rejected, the reason for rejection will be returned, and the applicant will be required to resubmit，Maximum ``MAX_ROUNDS`` Wheels.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from dataclasses import field
from typing import Any

from retainpdf_toc_agent.agent import MAX_ROUNDS
from retainpdf_toc_agent.agent import RESPONSE_FORMAT
from retainpdf_toc_agent.agent import ChatFn
from retainpdf_toc_agent.agent import _add_usage
from retainpdf_toc_agent.agent import _parse
from retainpdf_toc_agent.contract import ChatResult
from retainpdf_toc_agent.contract import GlossaryTerm
from retainpdf_toc_agent.contract import SymbolEntry
from retainpdf_toc_agent.match import title_key
from retainpdf_toc_agent.prompts import load_prompt
from retainpdf_toc_agent.validate import REASON_HINTS
from retainpdf_toc_agent.validate import check_title
from retainpdf_toc_agent.validate import glossary_for
from retainpdf_toc_agent.validate import tidy

SYMBOL_SYSTEM_PROMPT = "symbol_translate_system.txt"
SYMBOL_PROMPT_VERSION = "symbol_translate.v1"
MAX_DESCRIPTIONS_PER_REQUEST = 80
SYMBOL_PURPOSE = "symbol_translate"

STATUS_TRANSLATED = "translated"
STATUS_PARTIAL = "partial"
STATUS_EMPTY = "no_entries"
STATUS_FAILED = "request_failed"


@dataclass
class SymbolResult:
    status: str
    fixed_translations: dict[str, str] = field(default_factory=dict)  # Item block number → Translation of the instructions
    terms: dict[str, str] = field(default_factory=dict)  # Explain the original text → Translation:
    rejected: dict[str, str] = field(default_factory=dict)
    requests: int = 0
    rounds: int = 0
    usage: dict[str, int] = field(default_factory=dict)
    error: str = ""

    def to_record(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "prompt_version": SYMBOL_PROMPT_VERSION,
            "fixed_translations": dict(self.fixed_translations),
            "terms": dict(self.terms),
            "rejected": dict(self.rejected),
            "requests": self.requests,
            "rounds": self.rounds,
            "usage": dict(self.usage),
            **({"error": self.error} if self.error else {}),
        }


@dataclass
class _Description:
    key: str
    source: str
    symbol: str
    unit: str
    glossary: tuple[GlossaryTerm, ...]


def _unique(entries: list[SymbolEntry], glossary: tuple[GlossaryTerm, ...]) -> list[_Description]:
    seen: dict[str, _Description] = {}
    for entry in entries:
        key = title_key(entry.description)
        if key and key not in seen:
            source = " ".join(entry.description.split())
            seen[key] = _Description(key, source, entry.symbol, entry.unit, glossary_for(source, glossary))
    return list(seen.values())


def _translate_chunk(chunk: list[_Description], *, chat_fn: ChatFn, context: str, result: SymbolResult) -> None:
    terms = sorted({(term.source, term.target) for item in chunk for term in item.glossary})
    payload = {
        "entries": [{"k": index, "symbol": item.symbol, "description": item.source, "unit": item.unit}
                    for index, item in enumerate(chunk)],
        "glossary": [{"source": source, "target": target} for source, target in terms],
    }
    user = json.dumps(payload, ensure_ascii=False)
    if context:
        user = f"{context}\n\n{user}"
    messages: list[dict[str, str]] = [
        {"role": "system", "content": load_prompt(SYMBOL_SYSTEM_PROMPT)},
        {"role": "user", "content": user},
    ]
    pending = set(range(len(chunk)))
    reasons: dict[int, str] = {}
    for _ in range(MAX_ROUNDS):
        result.rounds += 1
        result.requests += 1
        reply = chat_fn(messages, purpose=SYMBOL_PURPOSE, response_format=RESPONSE_FORMAT)
        content = reply.content if isinstance(reply, ChatResult) else str(reply or "")
        _add_usage(result.usage, reply.usage if isinstance(reply, ChatResult) else None)
        answers = _parse(content)
        reasons = {}
        for index in sorted(pending):
            item = chunk[index]
            translated = tidy(answers.get(index, ""))
            reason = check_title(item.source, translated, glossary=item.glossary)
            if reason:
                reasons[index] = reason
                continue
            result.terms[item.source] = translated
            pending.discard(index)
        if not pending:
            return
        retry = [{"k": index, "description": chunk[index].source, "problem": REASON_HINTS[reasons[index]]} for index in sorted(pending)]
        messages = [
            *messages,
            {"role": "assistant", "content": content},
            {"role": "user", "content": "These items failed inspection，I only need to focus on these few points：\n" + json.dumps(retry, ensure_ascii=False)},
        ]
    for index in pending:
        result.rejected[chunk[index].source] = reasons.get(index, "")


def translate_symbols(
    entries: list[SymbolEntry],
    *,
    chat_fn: ChatFn,
    glossary: list[GlossaryTerm] | tuple[GlossaryTerm, ...] = (),
    context: str = "",
) -> SymbolResult:
    """Instructions for the symbol table，Return the translated phrases and terminology. If the request fails, do not throw an exception：The result is ``request_failed``，Orders that have already been placed will still be fulfilled."""
    if not entries:
        return SymbolResult(status=STATUS_EMPTY)
    descriptions = _unique(entries, tuple(glossary))
    result = SymbolResult(status=STATUS_TRANSLATED)
    try:
        for start in range(0, len(descriptions), MAX_DESCRIPTIONS_PER_REQUEST):
            _translate_chunk(descriptions[start : start + MAX_DESCRIPTIONS_PER_REQUEST], chat_fn=chat_fn, context=context, result=result)
    except Exception as error:  # noqa: BLE001 - Failure is simply reverting to standard translation，Not just excerpts from the book
        result.status = STATUS_FAILED
        result.error = f"{type(error).__name__}: {error}"[:500]
    by_key = {title_key(source): translated for source, translated in result.terms.items()}
    for entry in entries:
        translated = by_key.get(title_key(entry.description))
        if translated:
            result.fixed_translations[entry.id] = translated
    if result.status == STATUS_TRANSLATED and result.rejected:
        result.status = STATUS_PARTIAL
    return result


__all__ = ["MAX_DESCRIPTIONS_PER_REQUEST", "SYMBOL_PROMPT_VERSION", "SymbolResult", "translate_symbols"]

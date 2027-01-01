"""Table of Contents agent The handover format between the caller and the callee（Add only, do not modify）.

``chat_fn(messages, *, purpose, response_format)`` Provided by the caller：Actual use in cable bundles
``retainpdf_toc_agent_engine.llm.toc_chat_fn``，In the test, I inject a fake one. It returns ``ChatResult``（Or, return the string directly）.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ChatResult:
    """One model response：The main content and the amount used this time（If I can't get it, then None）."""

    content: str
    usage: dict[str, Any] | None = None


@dataclass(frozen=True)
class TocEntry:
    """On the table of contents page:（When normalizing, the extracted item blocks are separated by text layer，Observe the assembly line ``ocr/document_schema/toc_pages.py``）."""

    id: str
    title: str
    number: str = ""  # Chapter number "1""2.3"，If there is nothing, then it is empty
    level: int = 1


@dataclass(frozen=True)
class Heading:
    """A title block within the main text."""

    id: str
    text: str


@dataclass(frozen=True)
class SymbolEntry:
    """An entry in the symbol table（When normalizing, the extracted item blocks are separated by text layer，Observe the assembly line ``ocr/document_schema/symbol_pages.py``，2026-11-29）.
    The only thing to translate is the description；The symbols and units are only for reference in the model."""

    id: str
    description: str
    symbol: str = ""
    unit: str = ""


@dataclass(frozen=True)
class GlossaryTerm:
    source: str
    target: str


__all__ = ["ChatResult", "GlossaryTerm", "Heading", "SymbolEntry", "TocEntry"]

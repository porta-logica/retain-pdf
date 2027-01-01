"""From document.v1 Extract the directory item and the main title，Running directory agent，The result is saved to the translation output directory.

- Item：When normalizing, the blocks extracted by splitting based on the text layer（``structure_role = toc_entry``，Assembly line ``ocr/document_schema/toc_pages.py``），
  And this part also needs to be turned over（policy.translate）. Remove chapter numbers from the title（Chapter number is in ``metadata.toc_entry_number``）.
- Title：``structure_role`` Yes ``heading`` / ``document_title``（GLM-OCR Chapter Title）And the blocks to be flipped.``skip_titles`` To be true（The task is to avoid changing the title）Please do not set the title in advance.
- Do not use formulas（This is a purely text-based translation，I might lose the formulas），Hand it over to a standard translator.
- Cache ``toc-agent.v1.json``：Input（Items, titles, glossary, models, prompt versions）Just use the results from the previous time directly，Do not send further requests，
  The translation must be fixed and unchanging. The translation should not be modified or refined checkpoint Fingerprints（2026-11-26 Start，See ``retainpdf_translation/workflow/checkpoint/identity.py``）.

Symbol Table（2026-11-29，``symbol_fixed_translations``）：The individual entries extracted during normalization（``structure_role = symbol_entry``，
Assembly line ``ocr/document_schema/symbol_pages.py``）Instructions: Read through the entire document once，As a standard translation；Metadata within the item block: ``fixed_translation_term_source``
Let the translation platform translate "说明" → "Translated Title": When the terms in this book are used in the main text. Cache ``symbol-agent.v1.json``，Separate the cache from the directory（Not null and void）.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Iterable

from retainpdf_base.io import save_json_atomic

from retainpdf_toc_agent import PROMPT_VERSION
from retainpdf_toc_agent import GlossaryTerm
from retainpdf_toc_agent import Heading
from retainpdf_toc_agent import SYMBOL_PROMPT_VERSION
from retainpdf_toc_agent import SymbolEntry
from retainpdf_toc_agent import TocEntry
from retainpdf_toc_agent import translate_symbols
from retainpdf_toc_agent import translate_toc

RESULT_FILE_NAME = "toc-agent.v1.json"
SCHEMA = "toc_agent_result_v1"
TOC_ENTRY_ROLE = "toc_entry"
# Main Title：GLM-OCR Often, chapter titles are marked as document_title（The title is also，The book title does not match the entry in the table of contents，Will not be misidentified）
HEADING_ROLES = frozenset({"heading", "document_title"})
_FORMULA_MARKERS = ("$", "\\(", "\\[")


def _block_text(block: dict) -> str:
    content = block.get("content") if isinstance(block.get("content"), dict) else {}
    return " ".join(str(content.get("text") or block.get("text") or "").split())


def _translatable(block: dict) -> bool:
    policy = block.get("policy") if isinstance(block.get("policy"), dict) else {}
    text = _block_text(block)
    return bool(policy.get("translate", True)) and bool(text) and not any(marker in text for marker in _FORMULA_MARKERS)


def collect(document: dict, *, skip_titles: bool = False) -> tuple[list[TocEntry], list[Heading]]:
    entries: list[TocEntry] = []
    headings: list[Heading] = []
    for page in document.get("pages") or []:
        for block in page.get("blocks") or []:
            if not isinstance(block, dict) or not _translatable(block):
                continue
            role = str(block.get("structure_role") or "")
            block_id = str(block.get("block_id") or "")
            text = _block_text(block)
            if role == TOC_ENTRY_ROLE:
                metadata = block.get("metadata") if isinstance(block.get("metadata"), dict) else {}
                number = str(metadata.get("toc_entry_number") or "").strip()
                title = text[len(number):].strip() if number and text.startswith(number) else text
                if title:
                    entries.append(TocEntry(id=block_id, title=title, number=number, level=int(metadata.get("toc_entry_level") or 1)))
            elif role in HEADING_ROLES and not skip_titles:
                headings.append(Heading(id=block_id, text=text))
    return entries, headings


def _input_digest(entries, headings, glossary, model_identity: dict) -> str:
    payload = {
        "prompt_version": PROMPT_VERSION,
        "model": model_identity,
        "entries": [[e.id, e.number, e.level, e.title] for e in entries],
        "headings": [[h.id, h.text] for h in headings],
        "glossary": [[t.source, t.target] for t in glossary],
    }
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _read_cached(path: Path, digest: str) -> dict | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict) or payload.get("input_sha256") != digest:
        return None
    # Failure to cache "finalized" requests：Try again next time
    return payload if payload.get("status") != "request_failed" else None


def _write(path: Path, payload: dict) -> None:
    save_json_atomic(path, payload)


def glossary_terms(entries: Iterable[Any]) -> list[GlossaryTerm]:
    terms = []
    for entry in entries or []:
        source = str(getattr(entry, "source", "") or (entry.get("source") if isinstance(entry, dict) else "") or "").strip()
        target = str(getattr(entry, "target", "") or (entry.get("target") if isinstance(entry, dict) else "") or "").strip()
        if source and target:
            terms.append(GlossaryTerm(source=source, target=target))
    return terms


def toc_fixed_translations(
    document: dict,
    *,
    output_dir: Path,
    chat_fn: Callable[..., Any],
    model_identity: dict,
    glossary_entries: Iterable[Any] = (),
    skip_titles: bool = False,
) -> dict[str, str]:
    """Return {Brackets: Final Translation}If there is no corresponding directory entry, do not make a request, and do not create a file，Returns an empty result."""
    entries, headings = collect(document, skip_titles=skip_titles)
    if not entries:
        return {}
    glossary = glossary_terms(glossary_entries)
    digest = _input_digest(entries, headings, glossary, model_identity)
    path = Path(output_dir) / RESULT_FILE_NAME
    cached = _read_cached(path, digest)
    if cached is not None:
        print(f"toc agent: reuse {len(cached.get('fixed_translations') or {})} fixed translations", flush=True)
        return dict(cached.get("fixed_translations") or {})
    result = translate_toc(entries, headings, chat_fn=chat_fn, glossary=glossary)
    record = {"schema": SCHEMA, "input_sha256": digest, "entries": len(entries), **result.to_record()}
    _write(path, record)
    print(
        f"toc agent: status={result.status} entries={len(entries)} titles={len(result.titles)} "
        f"rejected={len(result.rejected)} headings={result.matched_headings} requests={result.requests}",
        flush=True,
    )
    return dict(result.fixed_translations)


SYMBOL_RESULT_FILE_NAME = "symbol-agent.v1.json"
SYMBOL_SCHEMA = "symbol_agent_result_v1"
SYMBOL_ENTRY_ROLE = "symbol_entry"


def collect_symbols(document: dict) -> list[SymbolEntry]:
    """The symbol table entries to be reversed：Extracted item blocks，This section needs to be translated（In the instructions, I've indicated which formulas should not be flipped）. Group name（Greek,Subscript）It's also inside."""
    entries: list[SymbolEntry] = []
    for page in document.get("pages") or []:
        for block in page.get("blocks") or []:
            if not isinstance(block, dict) or str(block.get("structure_role") or "") != SYMBOL_ENTRY_ROLE or not _translatable(block):
                continue
            metadata = block.get("metadata") if isinstance(block.get("metadata"), dict) else {}
            description = " ".join(str(metadata.get("symbol_entry_description") or _block_text(block)).split())
            if description:
                entries.append(SymbolEntry(id=str(block.get("block_id") or ""), description=description,
                                           symbol=str(metadata.get("symbol_entry_symbol") or ""),
                                           unit=str(metadata.get("symbol_entry_unit") or "")))
    return entries


def symbol_fixed_translations(
    document: dict,
    *,
    output_dir: Path,
    chat_fn: Callable[..., Any],
    model_identity: dict,
    glossary_entries: Iterable[Any] = (),
) -> dict[str, str]:
    """Return {Symbol table entry block number: Translation of the instructions}. If there is no symbol table, do not make requests, and do not write files，Returns an empty result."""
    entries = collect_symbols(document)
    if not entries:
        return {}
    glossary = glossary_terms(glossary_entries)
    payload = {
        "prompt_version": SYMBOL_PROMPT_VERSION,
        "model": model_identity,
        "entries": [[e.id, e.symbol, e.description, e.unit] for e in entries],
        "glossary": [[t.source, t.target] for t in glossary],
    }
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    path = Path(output_dir) / SYMBOL_RESULT_FILE_NAME
    cached = _read_cached(path, digest)
    if cached is not None:
        print(f"symbol agent: reuse {len(cached.get('fixed_translations') or {})} fixed translations", flush=True)
        return dict(cached.get("fixed_translations") or {})
    result = translate_symbols(entries, chat_fn=chat_fn, glossary=glossary)
    _write(path, {"schema": SYMBOL_SCHEMA, "input_sha256": digest, "entries": len(entries), **result.to_record()})
    print(
        f"symbol agent: status={result.status} entries={len(entries)} descriptions={len(result.terms)} "
        f"rejected={len(result.rejected)} requests={result.requests}",
        flush=True,
    )
    return dict(result.fixed_translations)


__all__ = [
    "RESULT_FILE_NAME",
    "SYMBOL_RESULT_FILE_NAME",
    "collect",
    "collect_symbols",
    "glossary_terms",
    "symbol_fixed_translations",
    "toc_fixed_translations",
]

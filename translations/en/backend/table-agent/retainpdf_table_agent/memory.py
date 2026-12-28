"""A glossary of table terms from a book：Glossary, translation conventions established in the main text, and translation conventions established in the preceding tables，The backward lookup in the table was successful.

Just remember the short ones（≤ 6 One word）——The phrase "整句的格子不当术语" is not a standard term. The source is unclear：Glossary > Main text（Translation of job-memory）> Table，
Later, less sophisticated translations cannot erase the impact of more advanced ones.
"""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass

MAX_TERM_WORDS = 6
MAX_TERMS_IN_PROMPT = 40

ORIGIN_GLOSSARY = "glossary"
ORIGIN_BODY = "body"
ORIGIN_TABLE = "table"
_RANK = {ORIGIN_TABLE: 1, ORIGIN_BODY: 2, ORIGIN_GLOSSARY: 3}


@dataclass(frozen=True)
class Term:
    source: str
    target: str
    origin: str


def _key(text: str) -> str:
    return " ".join(text.split()).casefold()


class TableTermMemory:
    def __init__(self) -> None:
        self._terms: dict[str, Term] = {}
        self._lock = threading.Lock()

    def add(self, source: str, target: str, *, origin: str = ORIGIN_TABLE) -> None:
        source, target = " ".join(str(source or "").split()), str(target or "").strip()
        if not source or not target or len(source.split()) > MAX_TERM_WORDS or source == target:
            return
        with self._lock:
            existing = self._terms.get(_key(source))
            if existing is not None and _RANK.get(existing.origin, 0) > _RANK.get(origin, 0):
                return
            self._terms[_key(source)] = Term(source, target, origin)

    def add_glossary(self, entries: list[tuple[str, str]]) -> None:
        for source, target in entries:
            self.add(source, target, origin=ORIGIN_GLOSSARY)

    def add_body_terms(self, entries: list[tuple[str, str]]) -> None:
        for source, target in entries:
            self.add(source, target, origin=ORIGIN_BODY)

    def lookup(self, terms: list[str]) -> dict[str, str | None]:
        with self._lock:
            return {term: (self._terms[_key(term)].target if _key(term) in self._terms else None) for term in terms}

    def matching(self, text: str, *, limit: int = MAX_TERMS_IN_PROMPT) -> list[Term]:
        """Known translations that appear in this text（Exact word matching，Case-insensitive），Prioritize the longer ones."""
        haystack = " ".join(text.split()).casefold()
        with self._lock:
            terms = sorted(self._terms.values(), key=lambda term: -len(term.source))
        found: list[Term] = []
        for term in terms:
            pattern = r"(?<!\w)" + re.escape(_key(term.source)) + r"(?!\w)"
            if re.search(pattern, haystack):
                found.append(term)
                if len(found) >= limit:
                    break
        return found

    def snapshot(self) -> list[Term]:
        with self._lock:
            return sorted(self._terms.values(), key=lambda term: term.source.casefold())

    def __len__(self) -> int:
        return len(self._terms)


__all__ = ["ORIGIN_BODY", "ORIGIN_GLOSSARY", "ORIGIN_TABLE", "TableTermMemory", "Term"]

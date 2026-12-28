"""Table agent Prompt cues（2026-11-25 Bring over the prompts from the translation package's prompt directory，Not a single word has been changed）."""
from __future__ import annotations

from functools import lru_cache
from importlib import resources


@lru_cache(maxsize=None)
def load_prompt(name: str) -> str:
    """And the translation base ``load_prompt`` Same：Read the file, and remove leading and trailing whitespace."""
    return resources.files(__name__).joinpath(name).read_text(encoding="utf-8").strip()


__all__ = ["load_prompt"]

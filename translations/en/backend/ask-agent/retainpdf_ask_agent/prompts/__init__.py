"""The reading page includes a built-in question feature agent The prompt."""
from __future__ import annotations

from functools import lru_cache
from importlib import resources


@lru_cache(maxsize=None)
def load_prompt(name: str) -> str:
    """Read the file, remove leading and trailing whitespace（And the translation base ``load_prompt`` Same）."""
    return resources.files(__name__).joinpath(name).read_text(encoding="utf-8").strip()


__all__ = ["load_prompt"]

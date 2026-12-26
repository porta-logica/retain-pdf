"""Shared Cache for All Tasks（Contents of the output directory `_*` Table of Contents）Expires based on the modification time.

The translation unit has its own cache（retainpdf_translation/llm/shared/cache.py，Default 90 Sky）；agent Request caching, domain context caching,
GLM-OCR Fragmented caching before anything existed，Increase only, not decrease（2026-11-02 Found during organization/cleanup），Use this. Each directory and process should be cleaned at most once，
Skip if an error occurs——This is about cache hygiene，It does not affect correctness. Reading the cache does not update the modification time，Therefore, the deadline is determined by "how long ago it was written."
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

_DONE: set[str] = set()
_LOCK = threading.Lock()


def ttl_seconds(env_var: str, default_days: float) -> float:
    """Number of days in the environment variable（Write 0 Turn off），If no value is specified or if an incorrect value is entered, use the default."""
    raw = str(os.environ.get(env_var, "") or "").strip()
    try:
        days = float(raw) if raw else float(default_days)
    except ValueError:
        days = float(default_days)
    return days * 86400.0


def prune_expired_once(root: Path, *, ttl: float, label: str) -> int:
    """Delete `root` The last modification time is earlier than `ttl` Files from a few seconds ago（Do not use symbolic links），I deleted a few. Only one process should be executed in the same directory."""
    key = str(root)
    with _LOCK:
        if key in _DONE:
            return 0
        _DONE.add(key)
    if ttl <= 0:
        return 0
    removed = 0
    try:
        if not root.is_dir():
            return 0
        cutoff = time.time() - ttl
        for path in root.rglob("*"):
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                if path.stat().st_mtime < cutoff:
                    path.unlink()
                    removed += 1
            except OSError:
                continue
    except OSError:
        return removed
    if removed:
        print(f"{label} pruned: {removed} expired entries", flush=True)
    return removed


def _reset_for_tests() -> None:
    with _LOCK:
        _DONE.clear()


__all__ = ["prune_expired_once", "ttl_seconds"]

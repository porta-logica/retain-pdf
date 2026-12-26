"""JSON Use the "drop disk" and "atomic write" features.

In the warehouse, "first write temporary files, then" ``os.replace`` "Put on" Python The only thing that matters is this（2026-11-26，State Management Z5）：
`atomic_write`（Any writing style）、`atomic_write_text`、`atomic_write_bytes`、`save_json_atomic`，And only change the name
`replace_file`. If you need assistance with atomic writing, please contact us here，Don't write it yourself anymore.

- Temporary files and the target should be in the same directory（Same file system，``os.replace`` are the atoms），Name ``.<Target Name>.<Random>.tmp``，
  Multiple processes writing to the same target should not interfere with each other；Delete temporary files when a failure occurs.
- Default ``durable=True``：Rename fsync File，After the name change fsync Table of Contents（Skip platform where the table of contents cannot be opened）。
- Windows Antivirus software and indexing tools may briefly occupy target files，``os.replace`` Throw ``PermissionError``（winerror 5、32、33）。
  Only in Windows Press Up to retry with exponential decay，10 Secondly, the total is approximately 2 Second；Other platforms do not retry，If you fail the first time, give up.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import time
from typing import IO, Any, Callable

# Only in Windows Attempt again；In the test, change to: True Simulation.
_IS_WINDOWS = os.name == "nt"
# ERROR_ACCESS_DENIED、ERROR_SHARING_VIOLATION、ERROR_LOCK_VIOLATION：Another process briefly held the file.
_WINDOWS_TRANSIENT_WINERRORS = frozenset({5, 32, 33})
REPLACE_RETRY_ATTEMPTS = 10
# No. 1 n Wait before the second retry base * 2**n：0.002 + 0.004 + … + 1.024 ≈ 2.05 Seconds.
REPLACE_RETRY_BASE_SECONDS = 0.002
_sleep: Callable[[float], None] = time.sleep


def _json_dump_kwargs(*, compact: bool, indent: int | None) -> dict[str, Any]:
    if compact:
        return {"ensure_ascii": False, "separators": (",", ":")}
    return {"ensure_ascii": False, "indent": indent}


def _is_transient_windows_lock(error: OSError) -> bool:
    if not _IS_WINDOWS:
        return False
    return isinstance(error, PermissionError) or getattr(error, "winerror", None) in _WINDOWS_TRANSIENT_WINERRORS


def replace_file(source: Path | str, target: Path | str) -> None:
    """``os.replace(source, target)``；Windows If the target is temporarily occupied, back off and retry（See module description）。"""
    for attempt in range(REPLACE_RETRY_ATTEMPTS + 1):
        try:
            os.replace(source, target)
            return
        except OSError as error:
            if attempt >= REPLACE_RETRY_ATTEMPTS or not _is_transient_windows_lock(error):
                raise
            _sleep(REPLACE_RETRY_BASE_SECONDS * (2**attempt))


def fsync_parent_dir(path: Path | str) -> None:
    """After the name change fsync Table of Contents，The new name was also present after the power outage. The table of contents could not be opened（Windows）Let's skip this."""
    try:
        dir_fd = os.open(Path(path).parent, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(dir_fd)
    except OSError:
        pass
    finally:
        os.close(dir_fd)


def atomic_write(
    path: Path | str,
    write: Callable[[IO[Any]], object],
    *,
    binary: bool = False,
    durable: bool = True,
) -> None:
    """``write(handle)`` Temporary files written to the same directory，Write it first, then put it on ``path``。No matter which side you read from, you will always see the complete, either old or new, version."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temporary: Path | None = Path(tmp_name)
    try:
        handle: IO[Any] = os.fdopen(fd, "wb") if binary else os.fdopen(fd, "w", encoding="utf-8")
        with handle:
            write(handle)
            handle.flush()
            if durable:
                os.fsync(handle.fileno())
        replace_file(temporary, path)
        temporary = None
        if durable:
            fsync_parent_dir(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def atomic_write_text(path: Path | str, text: str, *, durable: bool = True) -> None:
    atomic_write(path, lambda handle: handle.write(text), durable=durable)


def atomic_write_bytes(path: Path | str, data: bytes, *, durable: bool = True) -> None:
    atomic_write(path, lambda handle: handle.write(data), binary=True, durable=durable)


def save_json(path: Path, payload: Any, *, compact: bool = False) -> None:
    """Write JSON without building a giant intermediate string.

    ``path.write_text(json.dumps(...))`` doubles peak memory (object graph +
    full serialized text). For ~100MB+ document.v1 payloads that triggers
    MemoryError on Windows desktop Python. Stream with ``json.dump`` instead.

    compact=True skips pretty-printing; use it for large machine-consumed
    documents (document.v1.json, provider payloads) where indent=2 inflates
    the file by 30-50% and slows every downstream parse.

    This is not written by an atom：If you crash while writing, you'll end up with an incomplete file. Others will read it, or they might continue working from it, assuming it's complete（Standardize documents, breakpoints, and page files……）
    Use `save_json_atomic`。
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, **_json_dump_kwargs(compact=compact, indent=2))


def save_json_atomic(
    path: Path | str,
    payload: Any,
    *,
    compact: bool = False,
    indent: int | None = 2,
    durable: bool = True,
) -> None:
    """Atomically replace a JSON artifact after fully writing it beside the target.

    Normalized document files are consumed concurrently by the API and AI
    service. Writing them in place exposes readers to truncated JSON when a
    worker is interrupted. A same-directory temporary file keeps ``os.replace``
    on the same filesystem and therefore atomic. And `save_json` Same, use a functional style，Do not concatenate the entire string first.
    """
    dump_kwargs = _json_dump_kwargs(compact=compact, indent=indent)
    atomic_write(path, lambda handle: json.dump(payload, handle, **dump_kwargs), durable=durable)


def load_json(path: Path) -> Any:
    """Read JSON without ``read_text`` + ``json.loads`` (same memory concern)."""
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)

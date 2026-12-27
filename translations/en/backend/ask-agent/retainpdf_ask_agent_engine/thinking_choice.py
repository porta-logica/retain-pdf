"""Remember the thinking mode the user selected last time in the question window（2026-11-27 User sets "Remember last selection"）. Regarding the wiring side（The core relies solely on standard libraries，The atomic writing requires a base package
``save_json_atomic``："Rename temporary files" - only one implementation allowed across the entire repository）；Core principles ``remember_thinking`` Call it back.

The backend ACP Bridge comes with agent At that time ``RETAIN_ASK_THINKING_FILE``（``<Data Catalog>/ask/thinking-levels.json``）；Organize the files by model
（Agreement, address, model name）Record：``{"version": 1, "levels": {"<Connect>": "<Gear value>"}}``. If the path is not provided, it will not be recorded.
I've never chosen one, or even remembered which one it was，Based on the depth of thought set in the settings（Connect the wires ``thinking_options``）.
Several agent The process writes simultaneously，The final result: Win（Atom wrote，Won't break）。If I can't read or write, I'll just pretend I don't，This doesn't affect the question.
"""
from __future__ import annotations

import json
from pathlib import Path

from retainpdf_base.io import save_json_atomic

MAX_ENTRIES = 200


def connection_key(*, protocol: str, base_url: str, model: str) -> str:
    """Keys for model connection：Agreement, Address（Remove the ending /）Model name."""
    return "|".join([protocol.strip().lower() or "openai", base_url.strip().rstrip("/"), model.strip()])


def _read(path: Path) -> dict[str, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    levels = data.get("levels") if isinstance(data, dict) else None
    if not isinstance(levels, dict):
        return {}
    return {str(key): value for key, value in levels.items() if isinstance(value, str)}


def load(path: str, key: str) -> str:
    """Notes on gear positions；An empty string is not considered null."""
    if not path:
        return ""
    return _read(Path(path)).get(key, "")


def save(path: str, key: str, value: str) -> bool:
    """Make a note of this range；It turned out to be a return True."""
    if not path:
        return False
    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        levels = _read(target)
        levels.pop(key, None)
        levels[key] = value
        # Only keep the most recent ones（The dictionary is organized according to the order in which the words were inserted，Just finished writing it at the end）
        levels = dict(list(levels.items())[-MAX_ENTRIES:])
        save_json_atomic(target, {"version": 1, "levels": levels}, indent=1, durable=False)
        return True
    except OSError:
        return False


__all__ = ["connection_key", "load", "save"]

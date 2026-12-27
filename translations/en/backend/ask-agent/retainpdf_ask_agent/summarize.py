"""`python -m retainpdf_ask_agent summarize`：Summarize a conversation into a single, concise statement（2026-11-26 Phase 2）.

Two uses（`kind`）：
- `compaction`：The main conversation is too long，"Previous summary" + The following messages "have been condensed into a new summary"，Alternative `seq <= covers_to_seq` The news；
- `side`：Secondary conversation ended，Consolidate the back-and-forth of the side conversation into a single concluding card that returns to the main dialogue.

Backend（Book bag `ask_compactions.rs`）Executing this sub-command，The model configuration, API keys, and other sensitive information are also provided through environment variables（`RETAIN_ASK_MODEL` Waiting），
stdin One JSON：`{"kind", "previous_summary", "messages": [{"seq", "role", "text", "document_title", "page"}], "max_chars"}`，
stdout One line JSON：`{"summary", "usage"}`；Error stdout Write `{"error": Reasons}`、Exit code 1.

Use only standard libraries（Core Package Rules）；Model invocation is initiated by the caller（`stream_fn`，And `server.py` The same interface）.
"""
from __future__ import annotations

import threading
from importlib import resources
from typing import Any, Callable, Iterable

KINDS = ("compaction", "side")
DEFAULT_MAX_CHARS = 2000
MAX_MAX_CHARS = 8000
# What is the maximum number of words that can be given to the model in a conversation?：Cut off from the front（The backend is already designed to trigger based on thresholds，Normal operation will not exceed）
MAX_INPUT_CHARS = 120_000

StreamFn = Callable[..., Iterable[tuple[str, Any]]]


class SummarizeError(ValueError):
    """If the input is incorrect, the model returns nothing."""


def _prompt(name: str) -> str:
    return resources.files("retainpdf_ask_agent.prompts").joinpath(name).read_text(encoding="utf-8").strip()


def _where(message: dict[str, Any]) -> str:
    title = str(message.get("document_title") or "").strip()
    page = message.get("page")
    if title and page:
        return f"（《{title}》No {page} Page）"
    if title:
        return f"（《{title}》）"
    if page:
        return f"（No. 1 {page} Page）"
    return ""


def transcript(previous_summary: str | None, messages: list[dict[str, Any]]) -> str:
    """The text that is given to the model：Previous summary（If there is）+ Each message individually，Please cite all sources. Exceeded the limit `MAX_INPUT_CHARS` From the earliest available information."""
    speaker = {"user": "User", "assistant": "AI", "side_summary": "（Conclusion of the side conversation）"}
    lines = [f"{speaker.get(str(m.get('role')), str(m.get('role')))}{_where(m)}：{str(m.get('text') or '').strip()}" for m in messages]
    head = f"[Previous summary]\n{previous_summary.strip()}\n\n[Subsequent conversation]" if previous_summary and previous_summary.strip() else "[Conversation]"
    body = "\n\n".join(line for line in lines if line.strip())
    if len(body) > MAX_INPUT_CHARS:
        body = "……（Earlier parts omitted）\n\n" + body[-MAX_INPUT_CHARS:]
    return f"{head}\n{body}"


def summarize(request: dict[str, Any], stream_fn: StreamFn) -> dict[str, Any]:
    """Replay a segment of a conversation on demand，Return `{"summary", "usage"}`."""
    kind = str(request.get("kind") or "")
    if kind not in KINDS:
        raise SummarizeError(f"kind must be one of {', '.join(KINDS)}")
    messages = request.get("messages")
    if not isinstance(messages, list) or not messages:
        raise SummarizeError("messages must be a non-empty list")
    max_chars = request.get("max_chars") or DEFAULT_MAX_CHARS
    if not isinstance(max_chars, int) or not (100 <= max_chars <= MAX_MAX_CHARS):
        raise SummarizeError(f"max_chars must be between 100 and {MAX_MAX_CHARS}")
    previous = request.get("previous_summary")
    system = _prompt("summarize_compaction.txt" if kind == "compaction" else "summarize_side.txt").replace("{max_chars}", str(max_chars))
    chat = [
        {"role": "system", "content": system},
        {"role": "user", "content": [{"type": "text", "text": transcript(previous if isinstance(previous, str) else None, messages)}]},
    ]
    text: list[str] = []
    usage: dict[str, Any] = {}
    for kind_, value in stream_fn(chat, threading.Event()):
        if kind_ == "text":
            text.append(str(value))
        elif kind_ == "usage" and isinstance(value, dict):
            usage.update(value)
    summary = "".join(text).strip()
    if not summary:
        raise SummarizeError("the model returned an empty summary")
    # The model sometimes produces excessively long outputs：Truncate by character count，Don't allow a summary to be infinitely long
    if len(summary) > max_chars * 2:
        summary = summary[: max_chars * 2].rstrip() + "……"
    return {"summary": summary, "usage": usage}


__all__ = ["KINDS", "SummarizeError", "summarize", "transcript"]

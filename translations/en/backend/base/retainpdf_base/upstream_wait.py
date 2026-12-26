"""Service provider throttling and waiting（upstream_wait）：Request due to upstream throttling（429）、Overload（529）、Currently not available（503）While waiting to withdraw，
Please update the progress with "Awaiting"，Wait until it's finished, then say "I'm ready now."

What to say, and how to connect：
- Same stage（user_stage）The first request to start waiting is sent ``stage_progress``（payload ``upstream_wait`` Waiting for information，
  ``upstream_wait_transition="started"``）；Other requests are also awaiting a response, and will be sent again if no response is received，Update only the waiting information.
- At this stage, all pending requests have been completed，Post a message ``upstream_wait=null``、``upstream_wait_transition="ended"``。
- Both of these are identical copies of the most recent progress update from this stage（Stage, Sub-stage, Progress number, Stage description remains unchanged），Change only message。
- Also include other progress events during the waiting period ``upstream_wait``。
No events writer（Unit tests, direct calling from the command line）Do nothing.

The caller only needs to replace the original ``sleep(Seconds)`` Include ``upstream_wait_scope(...)``；Whether to retry and for how long remains the decision of the caller.
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime
from datetime import timedelta
from datetime import timezone
from typing import Any
from typing import Iterator
from urllib.parse import urlsplit

from .events import get_process_pipeline_event_writer


# The following are considered "service provider throttling" methods: / "Busy"：429 Rate limiting,529 Overload（Anthropic overloaded）、503 Currently unavailable.
# The rest 5xx、Timeout, unable to connect, revert to previous attempt，However, there is no waiting period.
UPSTREAM_WAIT_STATUSES = frozenset({429, 503, 529})
_REASONS = {429: "rate_limited", 529: "overloaded", 503: "unavailable"}

# Translation service provider：Press base_url Domain name registration（And backend/packages/retainpdf-config/src/providers.rs The list is consistent），I can't recognize it custom。
_MODEL_VENDOR_HOSTS = (
    ("api.deepseek.com", "deepseek"),
    ("dashscope.aliyuncs.com", "qwen"),
    ("dashscope-intl.aliyuncs.com", "qwen"),
    ("api.openai.com", "openai"),
    ("api.anthropic.com", "anthropic"),
    ("open.bigmodel.cn", "zhipu"),
    ("opencode.ai", "opencode"),
)
_CODE_MAX_CHARS = 64


def wait_reason(http_status: int | None) -> str | None:
    """``rate_limited`` / ``overloaded`` / ``unavailable``；These status codes are not the ones being returned None（No more waiting）。"""
    try:
        return _REASONS.get(int(http_status)) if http_status is not None else None
    except (TypeError, ValueError):
        return None


def vendor_for_base_url(base_url: str) -> str:
    """Translation service provider id（deepseek、qwen、openai、anthropic、zhipu、opencode），I can't recognize it ``custom``。"""
    try:
        host = (urlsplit(str(base_url or "").strip()).hostname or "").lower()
    except ValueError:
        return "custom"
    for known, vendor in _MODEL_VENDOR_HOSTS:
        if host == known or host.endswith("." + known):
            return vendor
    return "custom"


def error_code_from_body(text: str) -> str:
    """Error codes in the upstream error message（``error.code`` / ``error.type`` / Top layer ``code``），It does not return an empty string. It only returns a short string，No body text."""
    try:
        data = json.loads(text or "")
    except (TypeError, ValueError):
        return ""
    candidates: list[Any] = []
    if isinstance(data, dict):
        error = data.get("error")
        if isinstance(error, dict):
            candidates += [error.get("code"), error.get("type")]
        candidates += [data.get("code"), data.get("type") if data.get("type") != "error" else None]
    for value in candidates:
        if isinstance(value, (str, int)) and not isinstance(value, bool):
            code = str(value).strip()
            if code and len(code) <= _CODE_MAX_CHARS:
                return code
    return ""


def error_code_from_response(response: Any) -> str:
    if response is None:
        return ""
    try:
        text = response.text
    except Exception:  # noqa: BLE001 - If the main content cannot be read, an error code will not be returned
        return ""
    return error_code_from_body(text if isinstance(text, str) else "")


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def build_wait_info(
    *,
    provider: str,
    http_status: int,
    wait_s: float,
    attempt: int | None = None,
    max_attempts: int | None = None,
    code: str = "",
    wait_source: str = "",
    now: datetime | None = None,
) -> dict[str, Any]:
    started = now or datetime.now(timezone.utc)
    wait_s = max(0.0, float(wait_s))
    return {
        "provider": str(provider or "custom"),
        "http_status": int(http_status),
        "reason": wait_reason(http_status),
        "code": str(code or "") or None,
        "retry_after_s": round(wait_s, 3),
        "wait_source": str(wait_source or "") or None,
        "attempt": int(attempt) if attempt is not None else None,
        "max_attempts": int(max_attempts) if max_attempts is not None else None,
        "started_at": _iso(started),
        "until": _iso(started + timedelta(seconds=wait_s)),
    }


def _start_message(info: dict[str, Any]) -> str:
    return (
        f"Service provider throttling，Loading...（{info['provider']} HTTP {info['http_status']}，"
        f"Appointment {info['retry_after_s']:.0f} Retry after 1 second）"
    )


def begin_upstream_wait(*, user_stage: str, info: dict[str, Any]) -> bool:
    """Report "Waiting for start". Return True Marked it down（Next, we need to adjust ``end_upstream_wait``）。"""
    writer = get_process_pipeline_event_writer()
    if writer is None or wait_reason(info.get("http_status")) is None:
        return False
    try:
        writer.begin_upstream_wait(user_stage=user_stage, info=info, message=_start_message(info))
    except Exception as exc:  # noqa: BLE001 - A failed connection request should not affect the original request
        print(f"upstream wait report failed: {type(exc).__name__}: {exc}", flush=True)
        return False
    return True


def end_upstream_wait(*, user_stage: str) -> None:
    writer = get_process_pipeline_event_writer()
    if writer is None:
        return
    try:
        writer.end_upstream_wait(user_stage=user_stage, message="Service provider rate limiting is complete，Continue request")
    except Exception as exc:  # noqa: BLE001
        print(f"upstream wait report failed: {type(exc).__name__}: {exc}", flush=True)


@contextmanager
def upstream_wait_scope(
    *,
    provider: str,
    http_status: int | None,
    wait_s: float,
    attempt: int | None = None,
    max_attempts: int | None = None,
    code: str = "",
    wait_source: str = "",
    user_stage: str = "translation",
) -> Iterator[None]:
    """Wrap a "wait and see" strategy in one instance：When the "rate limiting" status code is received, report "starting"，When leaving（Includes errors and interruptions）Report Complete；Other status codes do nothing."""
    reported = False
    if wait_reason(http_status) is not None:
        info = build_wait_info(
            provider=provider,
            http_status=int(http_status),
            wait_s=wait_s,
            attempt=attempt,
            max_attempts=max_attempts,
            code=code,
            wait_source=wait_source,
        )
        reported = begin_upstream_wait(user_stage=user_stage, info=info)
    try:
        yield
    finally:
        if reported:
            end_upstream_wait(user_stage=user_stage)


__all__ = [
    "UPSTREAM_WAIT_STATUSES",
    "begin_upstream_wait",
    "build_wait_info",
    "end_upstream_wait",
    "error_code_from_body",
    "error_code_from_response",
    "upstream_wait_scope",
    "vendor_for_base_url",
    "wait_reason",
]

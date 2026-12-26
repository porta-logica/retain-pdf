"""上游 information for failed tasks：Which service provider?（Error code directory number）、HTTP Status, error codes specific to the service provider.

Failed to structure（``structured failure json``）in ``upstream: {provider, http_status, code}`` Calculate from here，Take it to the front
Error Code Directory（``GET /api/v1/providers/error-codes``，Data is ``backend/packages/retainpdf-providers/error-codes``）Search for the item.
Use only standard libraries，Identify anomalies based on attribute names（No import requests），Both the translation package and the pipeline can be used.

How to include upstream information in the case of an anomaly?（Find in order，The outer layer should be applied first ``__cause__``）：

- ``upstream_provider`` / ``upstream_http_status`` / ``upstream_code``：The location where the error occurred is clearly marked（The translation request layer should be written with the service provider based on the interface address；
  GLM-OCR The "Request Rejected" status and business code）。 This is for internal use only，Don't read the failed examples.
- ``status_code`` / ``provider_code``：OCR of ``RetainNetworkError``、``GlmOcrQuotaExhausted`` They were already there.
- ``response`` / ``last_response``：requests the response，Read ``status_code``、Request URL（Find a translation service provider）And the response body（Read error code）。
- ``upstream_error``：Another anomaly（For example, the most common upstream error encountered when translating "not a single block has been translated."），If you can't find any of the above, then look at it.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlparse

# A directory of error codes for each service provider hosts（feat/provider-error-codes of error-codes/llm/*.json）. Subdomains also count（``*.dashscope.aliyuncs.com``）。
LLM_VENDOR_HOSTS: dict[str, tuple[str, ...]] = {
    "openai": ("api.openai.com",),
    "anthropic": ("api.anthropic.com",),
    "deepseek": ("api.deepseek.com",),
    "zhipu": ("open.bigmodel.cn", "api.z.ai"),
    "qwen": ("dashscope.aliyuncs.com", "dashscope-intl.aliyuncs.com"),
    "opencode": ("opencode.ai",),
}
CUSTOM_VENDOR = "custom"
OCR_VENDORS = frozenset({"paddle", "mineru", "glm_ocr"})

_CHAIN_LIMIT = 8


def llm_vendor_for_url(url: str) -> str:
    """Translation API address → Service Provider Number；The address is unrecognizable ``custom``，Returns an empty string when the address is empty."""
    text = str(url or "").strip()
    if not text:
        return ""
    host = (urlparse(text if "://" in text else f"https://{text}").hostname or "").strip().lower()
    if not host:
        return ""
    for vendor, hosts in LLM_VENDOR_HOSTS.items():
        if any(host == item or host.endswith("." + item) for item in hosts):
            return vendor
    return CUSTOM_VENDOR


def _code_text(value: Any) -> str:
    if value is None or isinstance(value, bool) or isinstance(value, (dict, list)):
        return ""
    text = str(value).strip()
    # Paddle、MinerU of code=0 It is success
    return "" if text in {"", "0"} else text


def provider_error_code(body: Any) -> str:
    """Response body（Parsed JSON）Error codes specific to the service provider；Returns an empty string if no time is provided.

    - ``error`` It is an object：Anthropic ``error.details.error_code`` → ``error.code``（OpenAI、ZhiPu Business CodeDashScope Compatibility mode）
      → ``error.type``（OpenAI None code Time,Anthropic）。
    - Otherwise, the top layer：``code``（DashScope Original,GLM-OCR、Paddle Asynchronous interfaces,MinerU）→ ``errorCode``（Paddle Synchronous Interface）→ ``error_code``。
    """
    if not isinstance(body, dict):
        return ""
    error = body.get("error")
    if isinstance(error, dict):
        details = error.get("details")
        if isinstance(details, dict):
            code = _code_text(details.get("error_code"))
            if code:
                return code
        for key in ("code", "type"):
            code = _code_text(error.get(key))
            if code:
                return code
    for key in ("code", "errorCode", "error_code"):
        code = _code_text(body.get(key))
        if code:
            return code
    return ""


def _response_body(response: Any) -> Any:
    try:
        return response.json()
    except Exception:  # noqa: BLE001 - Unable to decipher JSON Just treat it as if there were no error codes
        return None


def _response_url(response: Any) -> str:
    url = getattr(response, "url", "") or ""
    if not url:
        request = getattr(response, "request", None)
        url = getattr(request, "url", "") or ""
    return str(url or "")


def _int_status(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        status = int(value)
    except (TypeError, ValueError):
        return None
    return status if 100 <= status <= 599 else None


def _exception_chain(exc: BaseException) -> list[BaseException]:
    chain: list[BaseException] = []
    pending: list[BaseException] = [exc]
    while pending and len(chain) < _CHAIN_LIMIT:
        current = pending.pop(0)
        if any(current is seen for seen in chain):
            continue
        chain.append(current)
        # Only proceed in the direction of the clearly established connection（``raise ... from err``、``upstream_error``）Find；Subtle ``__context__`` This might be related to handling other errors
        # Also included，He's wearing both hats, acting like a saint and a sinner.
        for linked in (current.__cause__, getattr(current, "upstream_error", None)):
            if isinstance(linked, BaseException):
                pending.append(linked)
    return chain


def tag_upstream(
    error: BaseException,
    *,
    provider: str = "",
    http_status: Any = None,
    code: Any = None,
) -> BaseException:
    """On the exception, specify the upstream information（Only fill in what hasn't been written），Return it exactly as it is，Convenient ``raise tag_upstream(...)``。

    It is written ``upstream_*`` Attributes，Don't read the failed classifications，Therefore, it will not affect the classification results."""
    if provider and not getattr(error, "upstream_provider", ""):
        error.upstream_provider = str(provider).strip()  # type: ignore[attr-defined]
    status = _int_status(http_status)
    if status is not None and getattr(error, "upstream_http_status", None) is None:
        error.upstream_http_status = status  # type: ignore[attr-defined]
    code_text = _code_text(code)
    if code_text and not getattr(error, "upstream_code", ""):
        error.upstream_code = code_text  # type: ignore[attr-defined]
    return error


def upstream_info(exc: BaseException, *, context_provider: str = "") -> dict[str, Any] | None:
    """Upstream information that can be read from the exception ``{provider, http_status, code}``；HTTP Return if both status and error codes are unreadable None。

    The service providers should arrange themselves in this order:："Exception explicitly stated" ``upstream_provider`` → ``context_provider``（OCR worker Pass current OCR Service Provider：
    GLM-OCR The address is also that of ZhiPu，Cannot be identified by address zhipu）→ Identify the request URL based on the response（Translation service provider）→ Has an address, but cannot recognize it ``custom``。
    """
    provider = ""
    url_vendor = ""
    http_status: int | None = None
    code = ""
    for item in _exception_chain(exc):
        provider = provider or str(getattr(item, "upstream_provider", "") or "").strip()
        if http_status is None:
            http_status = _int_status(getattr(item, "upstream_http_status", None))
        code = code or _code_text(getattr(item, "upstream_code", None))
        if http_status is None:
            http_status = _int_status(getattr(item, "status_code", None))
        code = code or _code_text(getattr(item, "provider_code", None))
        for attr in ("response", "last_response"):
            response = getattr(item, attr, None)
            if response is None:
                continue
            if http_status is None:
                http_status = _int_status(getattr(response, "status_code", None))
            code = code or provider_error_code(_response_body(response))
            url_vendor = url_vendor or llm_vendor_for_url(_response_url(response))
    if http_status is None and not code:
        return None
    return {
        "provider": provider or str(context_provider or "").strip() or url_vendor or None,
        "http_status": http_status,
        "code": code or None,
    }


def response_body_code(text: str) -> str:
    """Within a piece of text ``response_body=`` The one that comes after JSON Error code（When the translation request layer encounters an error, the response body should be written into text）。"""
    marker = "response_body="
    start = str(text or "").find(marker)
    if start == -1:
        return ""
    rest = text[start + len(marker) :].lstrip()
    if not rest.startswith("{"):
        return ""
    try:
        body, _end = json.JSONDecoder().raw_decode(rest)
    except ValueError:
        return ""
    return provider_error_code(body)


__all__ = [
    "CUSTOM_VENDOR",
    "LLM_VENDOR_HOSTS",
    "OCR_VENDORS",
    "llm_vendor_for_url",
    "provider_error_code",
    "response_body_code",
    "tag_upstream",
    "upstream_info",
]

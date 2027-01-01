"""Zhi Pu GLM-OCR Interface：`POST /paas/v4/layout_parsing`，Model `glm-ocr`.

Synchronous Interface：Request one copy PDF（≤100 Page,≤50MB），Once it's finished parsing, return the entire result directly（Page by page `layout_details`、The entire document `md_results`）.
No task ID required, no polling needed. Experience（External CLI，2026-10-16）：
- `file` Use base64 It must be carried `data:application/pdf;base64,` Prefix，Otherwise 400（code 1214）.
- 3 Road concurrency × 100 Must eat 429，Serial addition and subtraction are possible.
- 4xx（401 key No, that's not right400 Incorrect parameters）Retrying didn't work，Direct failure；429,5xx、Network error: Retry（`request_with_retry`，Recognize `Retry-After`）.
- 429 First, examine the business code within the response body `error.code`（2026-11-23，issue #164）：Zhipu's 429 It's not just about limiting flow，`1113` The reason is either insufficient balance or missing resource package，
  Previously, when encountering traffic congestion, we would take evasive action 5 Next（Appointment 114 Second）Just enrolled inrate limited」。`FAIL_FAST_CODES` The code（Balance, package, and usage limits，
  Press https://docs.z.ai/api-reference/api-code The code table）Stop on the first try，Report the reasons in ChineseHTTP Status and Business Code；`1302` Request frequency limits,
  `1305` Busy service and lack of business codes 429 As before, retreat and try again，Error message when the process fails HTTP Status and business code.
"""

from __future__ import annotations

import base64
import os

import fitz
import requests

from retainpdf_base.upstream import provider_error_code
from retainpdf_base.upstream import tag_upstream
from retainpdf_pipeline.ocr import provider_failures
from retainpdf_pipeline.ocr.retry import RetainNetworkError
from retainpdf_pipeline.ocr.retry import direct_session
from retainpdf_pipeline.ocr.retry import request_with_retry

GLM_OCR_API_URL = "https://open.bigmodel.cn/api/paas/v4/layout_parsing"
GLM_OCR_MODEL = "glm-ocr"
GLM_OCR_API_URL_ENV = "RETAIN_GLM_OCR_API_URL"
GLM_OCR_TIMEOUT_ENV = "RETAIN_GLM_OCR_TIMEOUT_SECONDS"
GLM_OCR_MAX_PAGES_PER_REQUEST = 100
# How long to wait for a single-threaded request?：Based on the number of pages in this section（10 Approximately one page 12 Second，2026-10-31 Actual test），10 Maximum pages 3 minutes. Previously, it was always 900 Second，
# Add 5 Retry again，It takes more than an hour for an error to occur when the server doesn't respond，The interface is stuck on 0 Page（2026-11-02，620 The page of the book）.
TIMEOUT_BASE_SECONDS = 60
TIMEOUT_PER_PAGE_SECONDS = 12
DEFAULT_TIMEOUT_SECONDS = 900
# 429 Please wait a little longer：Server-side rate limiting is calculated per minute，0.5 The default retry mechanism, which starts immediately, will exhaust the available retries within a few seconds.
RETRY_ATTEMPTS = 5
RETRY_BACKOFF_SECONDS = 15.0

_SESSION = direct_session(pool_connections=4, pool_maxsize=4)

_QUOTA_HINT = "Please check the current ZhiPu API Key Balance or resource package for the corresponding account"
_WINDOW_LIMIT = "GLM-OCR Exceeds the current time-slot's usage limit，Please try again after checking the reset time as indicated on the server，Or check the current ZhiPu API Key Balance or package associated with the corresponding account"
# The "Zhipu Business Code" retry function is ineffective（https://docs.z.ai/api-reference/api-code，2026-11-23 Search）：All of them HTTP 429 Return，
# But not“Try again later”It can be good. Recoverable 1302（Request frequency limit）,1305（The service is very busy）Not here，As before, retreat and try again.
FAIL_FAST_CODES: dict[str, str] = {
    "1113": "GLM-OCR Insufficient credit limit，" + _QUOTA_HINT,
    "1308": _WINDOW_LIMIT,
    "1309": "GLM-OCR The Zhihu subscription package has expired，Please renew or use a different account with a remaining balance API Key",
    "1310": _WINDOW_LIMIT,
    "1311": "Current ZhiPu API Key The package does not include GLM-OCR，Please use an alternative method that can be called GLM-OCR The ZhiPu platform API Key",
    "1313": "Your ZhiPu account has been restricted due to violation of reasonable usage rules，Please contact ZhiPu Recovery for assistance before attempting again",
    "1314": "GLM-OCR The ZhiPu enterprise package I was using has expired，Please contact the company administrator",
    "1315": "Current ZhiPu API Key This is only for corporate programming packages，Please use an alternative method that can be called GLM-OCR The ZhiPu platform API Key",
    **{str(code): _WINDOW_LIMIT for code in range(1316, 1322)},
}


class GlmOcrRequestRejected(RuntimeError):
    """The server explicitly refuses（4xx，429 Exclusion；429 Insufficient balance in the account `GlmOcrQuotaExhausted`）：key、Issues with parameters and files，Retrying didn't work.

    With `status_code`,`provider_code`（2026-11-23 Start，fix/ocr-provider-codes）：Identify failure based on status code，401/403 Return
    `auth_failed`（There were no characters in the text before 401 Client Error，"Unable to identify a clear root cause"），400 Return `upstream_bad_request`，
    summary Instructions for Business Code and ZhiPu（`ocr/provider_failures.py` of `glm_rejection`）."""

    def __init__(self, message: str, *, status_code: int | None = None, provider_code: str = "") -> None:
        super().__init__(message)
        self.status_code = status_code
        self.provider_code = provider_code


class GlmOcrQuotaExhausted(GlmOcrRequestRejected):
    """Issues related to remaining balance, resource packs, packages, and usage limits（Zhi Pu 429 + `FAIL_FAST_CODES`）：Attempting to recharge, renew, or restore the credit limit after a failed transaction will also result in failure.
    Class name with QuotaExhausted，Failure in structured learning attributed to Cheng `upstream_quota_exhausted`（billing，Not retryable）."""


class GlmOcrRateLimited(RuntimeError):
    """429 Even after using up the "try again" feature, the connection is still limited（Business Code 1302,1305 Or, there may not be a business code）."""

    def __init__(self, message: str, *, status_code: int | None = None, provider_code: str = "") -> None:
        super().__init__(message)
        self.status_code = status_code
        self.provider_code = provider_code


class GlmOcrServerError(RuntimeError):
    """Retry again after the server-side connection is exhausted 5xx：It's likely that a specific page in this document caused the error（2026-11-04 How do I send a very large image that spans an entire page? 500），
    Opening it up and reshipping might work（`glm_ocr_driver._page_by_page_chunk`）. Timeout and inability to connect are not considered this type."""


def api_url() -> str:
    return str(os.environ.get(GLM_OCR_API_URL_ENV, "") or "").strip() or GLM_OCR_API_URL


def timeout_seconds(pages: int | None = None) -> int:
    """Maximum wait time for a single request：`RETAIN_GLM_OCR_TIMEOUT_SECONDS` Use it if you write something，Otherwise, calculate based on the number of pages；When the number of pages is unknown 900 Seconds."""
    raw = str(os.environ.get(GLM_OCR_TIMEOUT_ENV, "") or "").strip()
    try:
        value = int(raw) if raw else 0
    except ValueError:
        value = 0
    if value > 0:
        return value
    if pages and pages > 0:
        return TIMEOUT_BASE_SECONDS + TIMEOUT_PER_PAGE_SECONDS * pages
    return DEFAULT_TIMEOUT_SECONDS


def pdf_page_count(pdf_bytes: bytes) -> int | None:
    try:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as document:
            return document.page_count
    except Exception:  # noqa: BLE001 - If you cannot determine the number of pages, use the default timeout setting，Send the request to the server to process it PDF
        return None


def pdf_data_uri(pdf_bytes: bytes) -> str:
    return "data:application/pdf;base64," + base64.b64encode(pdf_bytes).decode("ascii")


def _error_code(response: requests.Response | None) -> str:
    """The "zhupu" business code within the response body（String；If the value is not found, the field is left blank）.BigModel Document writing `error.code`，Z.ai of layout-parsing Write the top layer `code`，I recognize both."""
    if response is None:
        return ""
    try:
        body = response.json()
    except ValueError:
        return ""
    return provider_error_code(body)


def _error_message(response: requests.Response | None) -> str:
    """Explanation of ZhiPu in the response body（`error.message` Or, the top layer `message`）."""
    if response is None:
        return ""
    try:
        body = response.json()
    except ValueError:
        return ""
    if not isinstance(body, dict):
        return ""
    error = body.get("error")
    source = error if isinstance(error, dict) else body
    return str(source.get("message", "") or "").strip()[:200]


def _gives_up(response: requests.Response) -> bool:
    """429,5xx The intention was to retry；Business code explanation: Retrying did not work（Insufficient balance）It stopped the first time."""
    return _error_code(response) in FAIL_FAST_CODES


def _failure_suffix(status: int | str | None, response: requests.Response | None) -> str:
    """The error message at the end（HTTP Status，Business code and server-side documentation）."""
    detail = _error_detail(response)
    return f"（HTTP {status or '?'}{'，' + detail if detail else ''}）"


def _error_detail(response: requests.Response | None) -> str:
    """Error messages from the server side: code,message（Does not include key），Explain to the user why their application was rejected."""
    if response is None:
        return ""
    try:
        body = response.json()
    except ValueError:
        return ""
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict):
        return f"code={error.get('code', '')} message={str(error.get('message', ''))[:200]}"
    return ""


def _with_upstream(error: Exception, status: int | str | None, response: requests.Response | None) -> BaseException:
    """Add upstream information to the failure report（HTTP Status, Business Code），Failure in structured ``upstream`` Read them.

    Write ``upstream_*`` Attributes，Do not change the category；Categorized reading ``status_code`` Decide on your own whether or not to write about the mistake（"Request Denied"，5xx Do not write）."""
    body = None
    if response is not None:
        try:
            body = response.json()
        except ValueError:
            body = None
    return tag_upstream(error, provider="glm_ocr", http_status=status, code=provider_error_code(body))


def parse_pdf(pdf_bytes: bytes, *, api_key: str, session: requests.Session | None = None) -> dict:
    """Submit a copy PDF，Return to original results（dict）.`api_key` Only include the request header."""
    if not api_key:
        raise GlmOcrRequestRejected("GLM-OCR Missing API key（Zhi Pu bigmodel of key）")
    try:
        response = request_with_retry(
            session or _SESSION,
            "post",
            api_url(),
            timeout=timeout_seconds(pdf_page_count(pdf_bytes)),
            attempts=RETRY_ATTEMPTS,
            backoff_seconds=RETRY_BACKOFF_SECONDS,
            label="GLM-OCR",
            upstream_provider="glm_ocr",
            give_up=_gives_up,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": GLM_OCR_MODEL, "file": pdf_data_uri(pdf_bytes)},
        )
    except requests.HTTPError as err:
        status = err.response.status_code if err.response is not None else ""
        code = _error_code(err.response)
        if code in FAIL_FAST_CODES:
            raise GlmOcrQuotaExhausted(
                FAIL_FAST_CODES[code] + _failure_suffix(status, err.response),
                status_code=status or None,
                provider_code=code,
            ) from None
        rejected = GlmOcrRequestRejected(
            f"GLM-OCR The request was denied status={status} {_error_detail(err.response)}".strip(),
            status_code=status or None,
            provider_code=code,
        )
        failure = provider_failures.glm_rejection(status or None, code, _error_message(err.response))
        if failure is not None:
            failure.apply(rejected)
        raise _with_upstream(rejected, status, err.response) from None
    except RetainNetworkError as err:
        suffix = _failure_suffix(err.status_code, err.last_response) if err.status_code else ""
        if err.status_code == 429:
            raise GlmOcrRateLimited(
                f"GLM-OCR Request rate limited，Failed after retrying{suffix}：{err}",
                status_code=429,
                provider_code=_error_code(err.last_response),
            ) from None
        if (err.status_code or 0) >= 500:
            raise _with_upstream(
                GlmOcrServerError(f"GLM-OCR Request failed{suffix}：{err}"), err.status_code, err.last_response
            ) from None
        raise _with_upstream(
            RuntimeError(f"GLM-OCR Request failed{suffix}：{err}"), err.status_code, err.last_response
        ) from None
    try:
        payload = response.json()
    except ValueError:
        raise RuntimeError(f"GLM-OCR What was returned is not JSON（status={response.status_code}）") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("layout_details"), list):
        raise RuntimeError(f"GLM-OCR There is nothing back layout_details（{_error_detail(response) or 'status=' + str(response.status_code)}）")
    return payload


__all__ = [
    "GLM_OCR_API_URL",
    "GLM_OCR_MAX_PAGES_PER_REQUEST",
    "GLM_OCR_MODEL",
    "FAIL_FAST_CODES",
    "GlmOcrQuotaExhausted",
    "GlmOcrRateLimited",
    "GlmOcrRequestRejected",
    "api_url",
    "parse_pdf",
    "pdf_data_uri",
]

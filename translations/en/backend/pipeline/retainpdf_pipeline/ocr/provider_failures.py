"""OCR Service provider's business code → Task failure code（2026-11-23，Branch fix/ocr-provider-codes）.

Python This road（OCR Along with translation, split uploadingGLM-OCR）When throwing an exception, specify the relevant business code in the exception message，Failed to structure
（``foundation/shared/structured_errors.py``）Read these properties：

- ``retain_failure_code``：Error code（``ocr_file_rejected``,``ocr_provider_failed``,``upstream_bad_request``,
  ``upstream_rate_limited``,``auth_failed``,``upstream_quota_exhausted``）；
- ``failure_summary``：A one-sentence explanation for users，Include the service provider's name, business code, and the service provider's exact words；
- ``failure_suggestion``：Recommendation；
- ``failure_retryable``：Is it possible to retry exactly as before?（If not specified, use the default value for the failure code）.

And Rust That road（``backend/packages/retainpdf-core/src/job_failure_ocr_provider.rs``，Press OCR Categorizing diagnoses）For the same error code，
Both sides need to make changes together. Source of the code table:：``backend/packages/retainpdf-providers/error-codes/ocr/{paddle,mineru}.json``.
"""

from __future__ import annotations

from dataclasses import dataclass


FILE_SUGGESTION = "OCR The service provider rejected this document，Trying again exactly as before didn't work：Replace the file，Or, alternatively, PDF Compression, splitting（Specify page range）Then, upload it"
BAD_REQUEST_SUGGESTION = "OCR The service provider rejected the parameters for this request，Trying again exactly as before didn't work；Please upgrade to the latest version，Please provide feedback if you still encounter issues"
PROVIDER_FAILED_SUGGESTION = "OCR The service provider was unable to successfully process this request，Retry later；If it appears repeatedly, consider using an alternative OCR"
BUSY_SUGGESTION = "OCR The service provider is currently at full capacity or has implemented rate limits，Try again later"
PARSE_FAILED_SUGGESTION = "Retry once；If the attempt fails, please use an alternative method OCR，Or, check PDF Is it damaged?"


@dataclass(frozen=True)
class OcrFailure:
    failure_code: str
    summary: str
    suggestion: str
    retryable: bool

    def apply(self, error: BaseException) -> BaseException:
        """Write the categorization to the exception，Return it exactly as it is，Convenient ``raise failure.apply(...)``."""
        error.retain_failure_code = self.failure_code  # type: ignore[attr-defined]
        error.failure_summary = self.summary  # type: ignore[attr-defined]
        error.failure_suggestion = self.suggestion  # type: ignore[attr-defined]
        error.failure_retryable = self.retryable  # type: ignore[attr-defined]
        return error


@dataclass(frozen=True)
class _Rule:
    failure_code: str
    what: str
    retryable: bool
    suggestion: str


def _file(what: str) -> _Rule:
    return _Rule("ocr_file_rejected", f"Rejected this document：{what}", False, FILE_SUGGESTION)


def _bad_request(what: str = "Request parameters rejected", suggestion: str = BAD_REQUEST_SUGGESTION) -> _Rule:
    return _Rule("upstream_bad_request", what, False, suggestion)


def _provider_failed(what: str, suggestion: str = PROVIDER_FAILED_SUGGESTION, *, retryable: bool = True) -> _Rule:
    return _Rule("ocr_provider_failed", what, retryable, suggestion)


_BUSY = _Rule("upstream_rate_limited", "The queue is full or the request is too frequent", True, BUSY_SUGGESTION)

# PaddleOCR Official Asynchronous Interface（code / msg / traceId；Old style errorCode / errorMsg / logId）
PADDLE_RULES: dict[str, _Rule] = {
    "10001": _file("The file is empty"),
    "10002": _bad_request("Unable to recognize the submitted file address"),
    "10003": _file("The file is too large"),
    "10004": _file("Format not supported"),
    "10005": _file("Unable to read file content（May be damaged）"),
    "10006": _file("Number of pages exceeds the limit"),
    "10007": _bad_request(),
    "10008": _bad_request(),
    "10009": _bad_request(),
    "10010": _BUSY,
    "11001": _bad_request("Could not find this OCR Task", "OCR Task ID is invalid or has been deleted：Resubmit task"),
    "11002": _provider_failed("Task has expired", "OCR Task has expired：Just resubmit（Retrying will start from the beginning）"),
    "11003": _provider_failed("Failed to parse this file", PARSE_FAILED_SUGGESTION),
    "12002": _BUSY,
}

# MinerU Standard API（code / msg / trace_id，HTTP 200）
MINERU_RULES: dict[str, _Rule] = {
    "A0202": _Rule("auth_failed", "Authentication failed：Token Incorrect", False, "Check MinerU Token Is this correct?（With or without? Bearer Prefix），Or, replace it with a new one Token"),
    "A0211": _Rule("auth_failed", "Authentication failed：Token Expired", False, "MinerU Token Expired，To MinerU Website has been regenerated Token"),
    "-500": _bad_request(),
    "-10001": _provider_failed("Service temporarily unavailable"),
    "-10002": _bad_request(),
    "-60001": _provider_failed("Upload link generation failed"),
    "-60002": _file("The format is not supported or the file type is not recognized"),
    "-60003": _file("Unable to read file content（May be damaged）"),
    "-60004": _file("The file is empty"),
    "-60005": _file("The file is too large"),
    "-60006": _file("Number of pages exceeds the limit"),
    "-60007": _provider_failed("Service temporarily unavailable"),
    "-60008": _provider_failed("File read timeout"),
    "-60009": _BUSY,
    "-60010": _provider_failed("Failed to parse this file", PARSE_FAILED_SUGGESTION),
    "-60011": _provider_failed("Did not obtain the necessary documents", "The file may not have been uploaded completely：Retry once；If the attempt still fails, please check your network connection and try again"),
    "-60012": _bad_request("Could not find this OCR Task", "OCR Task ID is invalid or has been deleted：Resubmit task"),
    "-60013": _Rule("auth_failed", "Access Denied：Permission denied", False, "Only accessible to those who have submitted it MinerU Task：Check MinerU Token Is it consistent with what was submitted?"),
    "-60014": _bad_request("This operation is not allowed"),
    "-60015": _Rule("ocr_file_rejected", "The conversion of this file failed", False, FILE_SUGGESTION),
    "-60016": _provider_failed("Export failed"),
    "-60017": _provider_failed(
        "I have tried parsing this file multiple times, but it has failed each time，The maximum number of retries has been reached",
        "The service provider has exhausted all attempts to resubmit the document，Wait for its model to be upgraded；First, switch to another option OCR",
        retryable=False,
    ),
    "-60018": _Rule("upstream_quota_exhausted", "Daily allocation has been exhausted", False, "MinerU Daily quota for analysis，Recovered the next day：Try again tomorrow，Or, switch to a different one Token、Switch to another OCR"),
    "-60019": _Rule("upstream_quota_exhausted", "Daily allocation has been exhausted", False, "MinerU Daily quota for analysis，Recovered the next day：Try again tomorrow，Or, switch to a different one Token、Switch to another OCR"),
    "-60020": _provider_failed("File split failed"),
    "-60021": _provider_failed("Failed to read page number", "Retry later；If the attempt still fails, please check PDF Is it damaged?，Or, use an alternative OCR"),
    "-60022": _provider_failed("Failed to read file"),
}

# MinerU Official recommendation: Try again later（Rust Polling retryable_query The same）：Retries on query failure，Report after use.
MINERU_RETRYABLE_CODES = frozenset(
    {"-10001", "-60001", "-60007", "-60008", "-60009", "-60010", "-60016", "-60020", "-60021", "-60022"}
)

_LABELS = {"paddle": "PaddleOCR", "mineru": "MinerU", "glm_ocr": "GLM-OCR"}


def _code_text(code: object) -> str:
    text = str(code if code is not None else "").strip()
    return "" if text in {"", "0"} else text


def _summary(provider: str, what: str, code: str, message: str) -> str:
    summary = f"{_LABELS.get(provider, provider)} {what}"
    if code:
        summary += f"（{code}）"
    message = str(message or "").strip()
    if message:
        summary += f"：{message[:120]}"
    return summary


def describe(provider: str, code: object, message: str = "") -> OcrFailure | None:
    """``provider``（paddle / mineru）Business code ``code`` Corresponding classification；The table does not contain "when to return" None（Assigning to the standard categories based on status codes）."""
    code_text = _code_text(code)
    rules = {"paddle": PADDLE_RULES, "mineru": MINERU_RULES}.get(provider, {})
    rule = rules.get(code_text)
    if rule is None:
        return None
    return OcrFailure(
        failure_code=rule.failure_code,
        summary=_summary(provider, rule.what, code_text, message),
        suggestion=rule.suggestion,
        retryable=rule.retryable,
    )


def task_failed(provider: str, message: str, *, code: object = None) -> OcrFailure:
    """Check status state=failed（Paddle 11003,MinerU Task failed）：The service provider failed to parse this document，summary The original words spoken by the service provider."""
    return OcrFailure(
        failure_code="ocr_provider_failed",
        summary=_summary(provider, "Failed to parse this file", _code_text(code), message),
        suggestion=PARSE_FAILED_SUGGESTION,
        retryable=True,
    )


# GLM-OCR（ZhiPu Universal Code Table，error.code）：401/403 Yes Key The problem，400 It's either a problem with the parameters or the content（2026-11-23）
GLM_AUTH_HINTS: dict[str, str] = {
    "1000": "Check ZhiPu API Key Is the entry correct, has it been deleted or disabled?",
    "1001": "The "Zhu Pu" field is not filled in API Key：Add it in the settings",
    "1003": "Zhipu Authentication Token Expired：Re-generate API Key",
    "1005": "Zhubu account requires secondary verification：First, log in to the ZhiPu control panel to complete the secondary authentication",
    "1220": "Current ZhiPu API Key No permission to access GLM-OCR：Switch to authorized Key",
}
GLM_DEFAULT_AUTH_HINT = "Check ZhiPu API Key Is it effective? Does it work? GLM-OCR permissions"
GLM_CONTENT_FILTER_CODE = "1301"


def glm_rejection(status: int | None, code: object, message: str = "") -> OcrFailure | None:
    """GLM-OCR Do not retry 4xx：401/403 → Authentication failed（Recommended: Follow ZhiPu's guidelines Key Say），400 → Request denied（1301 The explanation is about content review）.
    Other states None（Classify according to status codes, as before）."""
    code_text = _code_text(code)
    if status in {401, 403}:
        return OcrFailure(
            failure_code="auth_failed",
            summary=_summary("glm_ocr", "Authentication failed", code_text, message),
            suggestion=GLM_AUTH_HINTS.get(code_text, GLM_DEFAULT_AUTH_HINT),
            retryable=False,
        )
    if status == 400:
        if code_text == GLM_CONTENT_FILTER_CODE:
            return OcrFailure(
                failure_code="upstream_bad_request",
                summary=_summary("glm_ocr", "The content review system blocked this file", code_text, message),
                suggestion="Zhipu's content security audit found sensitive content in the document and rejected processing：Switch to another OCR，Alternatively, you can remove the relevant pages and try again",
                retryable=False,
            )
        return OcrFailure(
            failure_code="upstream_bad_request",
            summary=_summary("glm_ocr", "Request denied", code_text, message),
            suggestion=BAD_REQUEST_SUGGESTION,
            retryable=False,
        )
    return None


def server_error(provider: str, status: int | None) -> OcrFailure:
    """Retry again after the server-side connection is exhausted 5xx."""
    status_text = f"HTTP {status}" if status else ""
    summary = f"{_LABELS.get(provider, provider)} Service temporarily unavailable"
    if status_text:
        summary += f"（{status_text}）"
    return OcrFailure(
        failure_code="ocr_provider_failed",
        summary=summary + "，Try again later",
        suggestion=PROVIDER_FAILED_SUGGESTION,
        retryable=True,
    )


__all__ = [
    "MINERU_RETRYABLE_CODES",
    "MINERU_RULES",
    "OcrFailure",
    "PADDLE_RULES",
    "describe",
    "glm_rejection",
    "server_error",
    "task_failed",
]

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any
from typing import Callable

import requests

from retainpdf_base.local_env import get_secret
from retainpdf_base.upstream import tag_upstream
from retainpdf_pipeline.ocr import provider_failures
from retainpdf_pipeline.ocr.retry import RetainNetworkError
from retainpdf_pipeline.ocr.retry import RetainRateLimitError
from retainpdf_pipeline.ocr.retry import direct_session
from retainpdf_pipeline.ocr.retry import request_with_retry
from retainpdf_pipeline.ocr.retry import stepped_poll_interval
from retainpdf_pipeline.ocr.ocr_provider.provider_config import normalize_paddle_model_name


PADDLE_BASE_URL = "https://paddleocr.aistudio-app.com"
PADDLE_TOKEN_ENV = "RETAIN_PADDLE_API_TOKEN"
PADDLE_ENV_FILE = "paddle.env"
PADDLE_RETRY_ATTEMPTS_ENV = "RETAIN_PADDLE_RETRY_ATTEMPTS"
PADDLE_RETRY_BACKOFF_ENV = "RETAIN_PADDLE_RETRY_BACKOFF_SECONDS"
PADDLE_MAX_INPUT_IMAGES = 999
_SESSION: requests.Session | None = None


class PaddleNetworkError(RetainNetworkError):
    pass


class PaddleRateLimitError(RetainRateLimitError, PaddleNetworkError):
    pass


# Official Asynchronous Interface：Daily parsing page quota has been exhausted（HTTP 403）. Not Token Incorrect，Replace Key It might not always be the case.
PADDLE_DAILY_QUOTA_CODE = 12001
# Official Asynchronous Interface：Task parsing failed（GET Return HTTP 200,code=11003，The reason is data.errorMsg，data.state=failed）.
PADDLE_TASK_FAILED_CODE = 11003
# Official Asynchronous Interface：The task submission queue is full. The server explicitly rejects and does not create any tasks，Re-subscription after canceling will not result in duplicate charges.
PADDLE_QUEUE_FULL_CODE = 10010


class PaddleRequestRejected(requests.HTTPError):
    """Paddle Clearly and unequivocally refused the request：Do not retry 4xx，Or HTTP 200 But the contents of the bag were code Not 0.

    The error message only contains the status code, business code, and the original wording from the service provider traceId，Without request address（The signature address should not be logged）.
    Still `requests.HTTPError`，Originally, it was supposed to be HTTPError The connection should remain the same."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        provider_code: str = "",
        response: Any = None,
        request: Any = None,
    ) -> None:
        super().__init__(message, response=response, request=request)
        self.status_code = status_code
        self.provider_code = provider_code


class PaddleQuotaExhausted(PaddleRequestRejected):
    """Daily page quota used up（12001）. Class names should be QuotaExhausted，Reasons for failure in structured learning `upstream_quota_exhausted`（Not retryable），
    No longer HTTP 403 Reported as "authentication failed.""""

    failure_summary = "PaddleOCR Today's page count budget has been exhausted（12001）"
    failure_suggestion = "PaddleOCR Each account has a daily quota for parsing pages，Recovered the next day：Try again tomorrow，Or, switch to a different one Token、Switch to another OCR."


def _error_fields(payload: Any) -> tuple[int, str, str]:
    """From Paddle The return package contains the following: (Business Code, Instructions, traceId)。 The official asynchronous interface is: code/msg/traceId，
    The synchronous interface and the old method are: errorCode/errorMsg/logId，Recognize both. When the business code cannot be read, it is 0."""
    if not isinstance(payload, dict):
        return 0, "", ""
    code = 0
    for key in ("errorCode", "code"):
        try:
            value = int(payload.get(key) or 0)
        except (TypeError, ValueError):
            value = 0
        if value:
            code = value
            break
    message = str(payload.get("errorMsg") or payload.get("msg") or payload.get("message") or "").strip()
    trace_id = str(payload.get("logId") or payload.get("traceId") or "").strip()
    return code, message[:200], trace_id


class PaddleTaskFailed(RuntimeError):
    """PaddleOCR Failed to parse this file（Check status state=failed，Or return package code=11003）。Return ``ocr_provider_failed``（Retryable），
    summary The original words of the service provider（data.errorMsg）."""


def task_failed_error(text: str, error_msg: str, *, code: object = None) -> PaddleTaskFailed:
    error = PaddleTaskFailed(text)
    provider_failures.task_failed("paddle", error_msg or "unknown error", code=code).apply(error)
    if code:
        tag_upstream(error, provider="paddle", code=code)
    return error


def _rejected_error(
    summary: str,
    *,
    code: int,
    message: str,
    trace_id: str,
    status_code: int | None = None,
    response: Any = None,
    request: Any = None,
) -> PaddleRequestRejected:
    error_class = PaddleQuotaExhausted if code == PADDLE_DAILY_QUOTA_CODE else PaddleRequestRejected
    text = f"{summary} code={code or ''} msg={message} logId={trace_id}"
    if error_class is PaddleQuotaExhausted:
        text = f"PaddleOCR Today's page count budget has been exhausted：{text}"
    error = error_class(
        text,
        status_code=status_code,
        provider_code=str(code) if code else "",
        response=response,
        request=request,
    )
    # Business codes that are present in the codebook（File change, incorrect parameters, queue full, expired……）Specify the error code and the original message summary（fix/ocr-provider-codes）
    failure = provider_failures.describe("paddle", code, message) if error_class is PaddleRequestRejected else None
    if failure is not None:
        failure.apply(error)
    return error


def get_paddle_token(*, explicit_value: str = "") -> str:
    return get_secret(
        explicit_value=explicit_value,
        env_var=PADDLE_TOKEN_ENV,
        env_file_name=PADDLE_ENV_FILE,
    )


def normalize_model_name(model: str) -> str:
    return normalize_paddle_model_name(model)


def build_headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"bearer {token.strip()}",
        "Accept": "application/json",
    }


def _retry_attempts() -> int:
    raw = os.environ.get(PADDLE_RETRY_ATTEMPTS_ENV, "").strip()
    try:
        value = int(raw) if raw else 3
    except ValueError:
        value = 3
    return max(1, value)


def _retry_backoff_seconds() -> float:
    raw = os.environ.get(PADDLE_RETRY_BACKOFF_ENV, "").strip()
    try:
        value = float(raw) if raw else 0.5
    except ValueError:
        value = 0.5
    return max(0.1, value)


def _build_session() -> requests.Session:
    return direct_session(pool_connections=8, pool_maxsize=8)


def _get_session() -> requests.Session:
    global _SESSION
    if _SESSION is None:
        _SESSION = _build_session()
    return _SESSION


def _request_with_retry(method: str, url: str, *, timeout: int, **kwargs: Any) -> requests.Response:
    try:
        return request_with_retry(
            _get_session(),
            method,
            url,
            timeout=timeout,
            attempts=_retry_attempts(),
            backoff_seconds=_retry_backoff_seconds(),
            label="Paddle OCR",
            upstream_provider="paddle",
            **kwargs,
        )
    except RetainRateLimitError as err:
        raise PaddleRateLimitError(str(err)) from err
    except RetainNetworkError as err:
        network_error = PaddleNetworkError(str(err), status_code=err.status_code, last_response=err.last_response)
        if (err.status_code or 0) >= 500:
            # Retry again after the server-side connection is exhausted 5xx（When submitting 500 = The server has rejected the request）："PaddleOCR Service temporarily unavailable，"Try again later"，Retryable
            provider_failures.server_error("paddle", err.status_code).apply(network_error)
        raise network_error from err
    except requests.HTTPError as err:
        # Do not retry 4xx：Please bring the service provider's business code and instructions with you（403 It could be Token Incorrect，It could also be 12001 Daily credit limit has been exhausted）
        response = err.response
        try:
            payload = response.json() if response is not None else None
        except Exception:  # noqa: BLE001 - The body is not... JSON Only keep the status code
            payload = None
        code, message, trace_id = _error_fields(payload)
        if not code:
            raise
        raise _rejected_error(
            str(err),
            code=code,
            message=message,
            trace_id=trace_id,
            status_code=getattr(response, "status_code", None),
            response=response,
            request=err.request,
        ) from None


def build_optional_payload(model: str) -> dict[str, Any]:
    normalized = normalize_model_name(model).lower()
    if "pp-structurev3" in normalized:
        return {
            "max_num_input_imgs": PADDLE_MAX_INPUT_IMAGES,
            "markdownIgnoreLabels": [
                "header",
                "header_image",
                "footer",
                "footer_image",
                "number",
                "footnote",
                "aside_text",
            ],
            "useChartRecognition": False,
            "useRegionDetection": True,
            "useDocOrientationClassify": False,
            "useDocUnwarping": False,
            "useTextlineOrientation": False,
            "useSealRecognition": True,
            "useFormulaRecognition": True,
            "useTableRecognition": True,
            "layoutThreshold": 0.5,
            "layoutNms": True,
            "layoutUnclipRatio": 1,
            "textDetLimitType": "min",
            "textDetLimitSideLen": 64,
            "textDetThresh": 0.3,
            "textDetBoxThresh": 0.6,
            "textDetUnclipRatio": 1.5,
            "textRecScoreThresh": 0,
            "sealDetLimitType": "min",
            "sealDetLimitSideLen": 736,
            "sealDetThresh": 0.2,
            "sealDetBoxThresh": 0.6,
            "sealDetUnclipRatio": 0.5,
            "sealRecScoreThresh": 0,
            "useTableOrientationClassify": True,
            "useOcrResultsWithTableCells": True,
            "useE2eWiredTableRecModel": False,
            "useE2eWirelessTableRecModel": False,
            "useWiredTableCellsTransToHtml": False,
            "useWirelessTableCellsTransToHtml": False,
            "parseLanguage": "default",
            "visualize": False,
        }
    return {
        "max_num_input_imgs": PADDLE_MAX_INPUT_IMAGES,
        "mergeLayoutBlocks": False,
        "markdownIgnoreLabels": [
            "header",
            "header_image",
            "footer",
            "footer_image",
            "number",
            "footnote",
            "aside_text",
        ],
        "useDocOrientationClassify": False,
        "useDocUnwarping": False,
        "useLayoutDetection": True,
        "useChartRecognition": False,
        "useSealRecognition": True,
        "useOcrForImageBlock": False,
        "mergeTables": True,
        "relevelTitles": True,
        "layoutShapeMode": "auto",
        "promptLabel": "ocr",
        "repetitionPenalty": 1,
        "temperature": 0,
        "topP": 1,
        "minPixels": 147384,
        "maxPixels": 2822400,
        "layoutNms": True,
        "restructurePages": True,
        "visualize": False,
    }


def _check_envelope(payload: dict[str, Any], *, stage: str) -> dict[str, Any]:
    code, message, trace_id = _error_fields(payload)
    if code:
        # The type and business code come from fix/failure-fallback-classes（12001 Daily credit limit），The upstream ID comes from feat/failure-upstream
        raise tag_upstream(
            _rejected_error(f"Paddle {stage} failed:", code=code, message=message, trace_id=trace_id),
            provider="paddle",
            code=code,
        )
    return payload


def _queue_full_retry_seconds(attempt: int) -> float:
    """When the queue is full n How long should I wait before submitting the second round of application?（Default 10s,20s；And Rust Clients also fall into the category of those who avoid risk 20 Increase the duration by adding the number of presses）."""
    return _retry_backoff_seconds() * 20 * attempt


def _submit_with_queue_retry(send: Callable[[], requests.Response]) -> tuple[str, str]:
    """Submit request, read task number. Queue is full（10010）Retreat and then re-engage，The number of times ``RETAIN_PADDLE_RETRY_ATTEMPTS``；
    HTTP 500 已经 ``request_with_retry`` I have tried it multiple times. When I run out of attempts, I am rejected and must return the last error message exactly as it was
    （Error code ``upstream_rate_limited``"PaddleOCR The queue is full or the request is too frequent（10010）"，Retryable）."""
    attempts = _retry_attempts()
    attempt = 1
    while True:
        try:
            envelope = _check_envelope(send().json(), stage="submit")
        except PaddleRequestRejected as err:
            if err.provider_code != str(PADDLE_QUEUE_FULL_CODE) or attempt >= attempts:
                raise
            wait = _queue_full_retry_seconds(attempt)
            print(f"Paddle OCR submit queue full, retry {attempt}/{attempts}; sleep={wait:.1f}s", flush=True)
            time.sleep(wait)
            attempt += 1
            continue
        data = dict(envelope.get("data") or {})
        job_id = str(data.get("jobId", "") or "").strip()
        if not job_id:
            raise RuntimeError("Paddle submit returned empty jobId")
        return job_id, str(envelope.get("logId", "") or envelope.get("traceId", "") or "").strip()


def submit_local_file(
    *,
    token: str,
    file_path: Path,
    model: str,
    optional_payload: dict[str, Any],
    page_ranges: str = "",
    base_url: str = "",
) -> tuple[str, str]:
    resolved_base = (base_url or PADDLE_BASE_URL).strip().rstrip("/")
    file_bytes = file_path.read_bytes()
    form_data = {
        "model": model,
        "optionalPayload": json.dumps(optional_payload, ensure_ascii=False),
    }
    if page_ranges.strip():
        form_data["pageRanges"] = page_ranges.strip()
    return _submit_with_queue_retry(
        lambda: _request_with_retry(
            "post",
            f"{resolved_base}/api/v2/ocr/jobs",
            headers=build_headers(token),
            data=form_data,
            files={"file": (file_path.name, file_bytes)},
            timeout=120,
        )
    )


def submit_remote_url(
    *,
    token: str,
    source_url: str,
    model: str,
    optional_payload: dict[str, Any],
    page_ranges: str = "",
    base_url: str = "",
) -> tuple[str, str]:
    resolved_base = (base_url or PADDLE_BASE_URL).strip().rstrip("/")
    body = {
        "fileUrl": source_url,
        "model": model,
        "optionalPayload": optional_payload,
    }
    if page_ranges.strip():
        body["pageRanges"] = page_ranges.strip()
    return _submit_with_queue_retry(
        lambda: _request_with_retry(
            "post",
            f"{resolved_base}/api/v2/ocr/jobs",
            headers={**build_headers(token), "Content-Type": "application/json"},
            json=body,
            timeout=120,
        )
    )


def query_job(*, token: str, job_id: str, base_url: str = "") -> dict[str, Any]:
    """Check task status. The official returns when the task fails HTTP 200,code=11003（The reason is data.errorMsg）：Don't treat it as a request that will be denied，
    Go back to the previous state data And ensure ``state=failed``,``errorMsg`` Has a value，How the caller should handle task failures（Uploading in sections will re-assign this section）."""
    resolved_base = (base_url or PADDLE_BASE_URL).strip().rstrip("/")
    response = _request_with_retry(
        "get",
        f"{resolved_base}/api/v2/ocr/jobs/{job_id}",
        headers=build_headers(token),
        timeout=120,
    )
    payload = response.json()
    code, message, _trace_id = _error_fields(payload)
    if code == PADDLE_TASK_FAILED_CODE:
        data = dict((payload.get("data") if isinstance(payload, dict) else None) or {})
        data["state"] = "failed"
        data["errorMsg"] = str(data.get("errorMsg") or message or "").strip()
        data["errorCode"] = code
        return data
    envelope = _check_envelope(payload, stage="poll")
    return dict(envelope.get("data") or {})


def _merge_data_info(
    current: dict[str, Any],
    incoming: dict[str, Any],
    *,
    chunk_layout_count: int,
    total_layout_count: int,
) -> dict[str, Any]:
    """Merge per-line Paddle metadata without dropping later page records.

    The official endpoint emits JSONL chunks.  Depending on the model/version,
    ``dataInfo.pages`` is either chunk-local or a repeated complete snapshot.
    Scalars are therefore filled non-destructively, while page lists are
    appended only until the advertised total is reached.
    """

    merged = dict(current)
    incoming_pages = incoming.get("pages")
    for key, value in incoming.items():
        if key == "pages":
            continue
        if key not in merged or merged.get(key) in (None, "", [], {}):
            merged[key] = value

    if not isinstance(incoming_pages, list):
        return merged

    current_pages = merged.get("pages")
    pages = list(current_pages) if isinstance(current_pages, list) else []
    expected_values = [
        value
        for value in (current.get("numPages"), incoming.get("numPages"))
        if isinstance(value, (int, float)) and value >= 0
    ]
    expected = max((int(value) for value in expected_values), default=0)
    if expected:
        merged["numPages"] = expected

    if not pages:
        pages = list(incoming_pages)
    elif total_layout_count and len(incoming_pages) == total_layout_count:
        # Cumulative snapshot: replace prior chunk-local metadata.
        pages = list(incoming_pages)
    elif chunk_layout_count and len(incoming_pages) == chunk_layout_count:
        # Chunk-local metadata: append even when page dictionaries are equal;
        # equal-sized PDF pages commonly have identical metadata.
        pages.extend(incoming_pages)
    elif expected and len(incoming_pages) >= expected:
        # A complete snapshot is more authoritative than prior chunk-local
        # fragments and must not be appended repeatedly.
        pages = list(incoming_pages[:expected])
    elif len(incoming_pages) > len(pages) and incoming_pages[: len(pages)] == pages:
        # Cumulative metadata can arrive ahead of its matching layout chunk.
        pages = list(incoming_pages)
    elif not expected or len(pages) < expected:
        remaining = expected - len(pages) if expected else len(incoming_pages)
        pages.extend(incoming_pages[:remaining])

    merged["pages"] = pages[:expected] if expected else pages
    return merged


def download_jsonl_result(*, jsonl_url: str) -> dict[str, Any]:
    response = _request_with_retry("get", jsonl_url, timeout=300)
    layout_results: list[Any] = []
    data_info: dict[str, Any] = {}
    provider_result_extras: list[dict[str, Any]] = []
    provider_envelope_extras: list[dict[str, Any]] = []
    provider_data_info_records: list[dict[str, Any]] = []
    line_count = 0
    data_info_line_count = 0
    for raw_line in response.text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        line_count += 1
        payload = json.loads(line)
        result = dict(payload.get("result") or {})
        envelope_extras = {key: value for key, value in payload.items() if key != "result"}
        result_extras = {
            key: value
            for key, value in result.items()
            if key not in {"layoutParsingResults", "dataInfo"}
        }
        provider_envelope_extras.append(envelope_extras)
        provider_result_extras.append(result_extras)
        items = result.get("layoutParsingResults") or []
        chunk_layout_count = len(items) if isinstance(items, list) else 0
        if isinstance(items, list):
            layout_results.extend(items)
        if isinstance(result.get("dataInfo"), dict):
            data_info_line_count += 1
            incoming_data_info = dict(result.get("dataInfo") or {})
            provider_data_info_records.append(incoming_data_info)
            data_info = _merge_data_info(
                data_info,
                incoming_data_info,
                chunk_layout_count=chunk_layout_count,
                total_layout_count=len(layout_results),
            )
    data_info_pages = data_info.get("pages")
    data_info_page_count = len(data_info_pages) if isinstance(data_info_pages, list) else 0
    if layout_results and data_info_page_count == len(layout_results):
        data_info["numPages"] = len(layout_results)
    return {
        "layoutParsingResults": layout_results,
        "dataInfo": data_info,
        # Preserve new/unknown JSONL fields at the raw transport boundary so a
        # future adapter can consume them without another OCR request.
        "providerResultExtras": provider_result_extras,
        "providerEnvelopeExtras": provider_envelope_extras,
        "providerDataInfoRecords": provider_data_info_records,
        "_meta": {
            "source": "paddle_jsonl",
            "lineCount": line_count,
            "layoutPageCount": len(layout_results),
            "dataInfoLineCount": data_info_line_count,
            "dataInfoPageCount": data_info_page_count,
            "dataInfoComplete": data_info_page_count == len(layout_results),
            "dataInfoConflictKeys": sorted(
                key
                for key in {
                    key
                    for record in provider_data_info_records
                    for key in record
                    if key != "pages"
                }
                if len(
                    {
                        json.dumps(record.get(key), ensure_ascii=False, sort_keys=True)
                        for record in provider_data_info_records
                        if key in record
                    }
                )
                > 1
            ),
        },
    }


def poll_until_done(
    *,
    token: str,
    job_id: str,
    poll_interval: int,
    poll_timeout: int,
    base_url: str = "",
    progress_callback: Callable[[str, dict[str, Any]], None] | None = None,
) -> tuple[dict[str, Any], str]:
    started = time.time()
    while True:
        payload = query_job(token=token, job_id=job_id, base_url=base_url)
        state = str(payload.get("state", "") or "").strip()
        print(f"paddle task {job_id}: state={state}", flush=True)
        if progress_callback is not None:
            progress_callback(state, payload)
        if state == "done":
            result_url = dict(payload.get("resultUrl") or {})
            jsonl_url = str(result_url.get("jsonUrl", "") or "").strip()
            if not jsonl_url:
                raise RuntimeError("Paddle task finished but resultUrl.jsonUrl is missing")
            return payload, jsonl_url
        if state == "failed":
            error_msg = str(payload.get("errorMsg", "") or "").strip()
            raise task_failed_error(
                f"Paddle task failed: {error_msg or 'unknown error'}", error_msg, code=payload.get("errorCode")
            )
        elapsed = time.time() - started
        if elapsed > poll_timeout:
            raise TimeoutError(f"Timed out waiting for Paddle task {job_id}")
        time.sleep(stepped_poll_interval(elapsed, poll_interval))

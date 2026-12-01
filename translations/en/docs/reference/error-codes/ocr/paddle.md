> English translation of [docs/reference/error-codes/ocr/paddle.md](../../../../../../docs/reference/error-codes/ocr/paddle.md). The Chinese original is authoritative.



- [`backend/packages/retainpdf-core/src/job_failure_fallback.rs`](../../../../../../backend/packages/retainpdf-core/src/job_failure_fallback.rs)
- [`backend/packages/retainpdf-core/src/job_failure_ocr_provider.rs`](../../../../../../backend/packages/retainpdf-core/src/job_failure_ocr_provider.rs)
- [`backend/packages/retainpdf-core/src/job_failure_structured.rs`](../../../../../../backend/packages/retainpdf-core/src/job_failure_structured.rs)
- [`backend/packages/retainpdf-data/src/ocr_provider/paddle/client.rs`](../../../../../../backend/packages/retainpdf-data/src/ocr_provider/paddle/client.rs)
- [`backend/packages/retainpdf-data/src/ocr_provider/paddle/errors.rs`](../../../../../../backend/packages/retainpdf-data/src/ocr_provider/paddle/errors.rs)
- [`backend/packages/retainpdf-runner/src/job_runner/ocr_flow/dispatch_journal.rs`](../../../../../../backend/packages/retainpdf-runner/src/job_runner/ocr_flow/dispatch_journal.rs)
- [`backend/pipeline/retainpdf_pipeline/foundation/shared/structured_errors.py`](../../../../../../backend/pipeline/retainpdf_pipeline/foundation/shared/structured_errors.py)
- [`backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_api.py`](../../../../../../backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_api.py)
- [`backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_chunked.py`](../../../../../../backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/paddle_chunked.py)
- [`backend/pipeline/retainpdf_pipeline/ocr/provider_failures.py`](../../../../../../backend/pipeline/retainpdf_pipeline/ocr/provider_failures.py)

## Notes

- Field Name Discrepancies: The official asynchronous API documentation uses "code/msg/traceId," not "errorCode/errorMsg/logId."  The Rust `models.rs` and `errors.rs` files recognize both using `serde` aliases.  The Python `paddle_api.py` file also recognizes both since November 23, 2026 (previously, `_check_envelope` only read `errorCode`, and HTTP 200 + `code` would be incorrectly interpreted as a success).
- 429 Meaning Discrepancy:  The synchronous API quota page states that 429 = quota exceeded for the day (not retryable). In the asynchronous API, exceeding the quota is 12001 (HTTP 403), and 429 corresponds to 12002 (request frequency too high, retryable). The repository's `errors.rs` file consistently maps 429 to "QueueFull" (retryable), which is incorrect for the synchronous API.
- 12001 (HTTP 403):  As of November 23, 2026, the Rust `errors.rs` file maps business codes to "QuotaExceeded" or "PaddleQuotaExhausted" (both meaning quota exceeded), instead of mapping HTTP 403 to "PermissionDenied" (authentication failure). Codes 12002, 10001-10009, and 11002 still do not have specific mappings and are only mapped based on the HTTP status code (400 -> InvalidRequest).
- 11001: In the repository, 11001 is only considered a normal state when probing (testing connectivity using a non-existent job ID). It is not mapped to "TaskNotFound" in the polling path (only errorCode=404 is mapped to "TaskNotFound").
- 10010: The official documentation does not specify an HTTP status code for this error.  The message used in the repository's tests is: "{code:10010,msg:'Task submission queue is full, please try again later'}".
- Repository-Specific Mappings: The repository has additional mappings for 404/408/409 (TaskNotFound/RemoteReadTimeout/OperationNotAllowed), which are not listed in the official documentation. These are defensive fallbacks implemented in the repository and are not included in the official documentation.
- Inconsistent Quota Numbers (English vs. Chinese): The Chinese quota page (September 8, 2026) states 20,000 pages per user per model per day, with a recommended limit of ≤1000 pages per file (exceeding this limit will only process the first 1000 pages). The English page (February 10, 2026) still states 3000 pages/day and 100 pages. The Chinese version is the correct one.  It is unclear whether this quota applies to asynchronous task interfaces.
- Asynchronous API Limits: The asynchronous API allows a maximum of 1000 pages per PDF request, with a maximum file size of 200MB for file links and 50MB for local uploads. The official documentation does not list a complete list of supported file types.
- Retriability of 11003: The official documentation does not specify whether 11003 is retryable. It is marked as `true` here because the repository's `paddle_chunked.py` file retries failed shards, and the official documentation only states that failures will not result in partial success.
- PaddleX GitHub:  The general serving documentation for PaddleX on GitHub is no longer separately maintained. Instead, the same description found on the AI Studio page is used (failed errorCode equals HTTP status code). This is consistent with the AsyncParse.md file in the repository.

## Sources

- [Asynchronous API Usage Guide (AI Studio PaddleOCR, updated February 4, 2026)](https://ai.baidu.com/ai-doc/AISTUDIO/fml7mozw5) (captured November 23, 2026)
- [Asynchronous API Usage Guide (English version, updated February 4, 2026)](https://ai.baidu.com/ai-doc/AISTUDIO/Mml7n69e7) (captured November 23, 2026)
- [API Quota Rules and Error Code Explanation (Chinese version, updated September 8, 2026)](https://ai.baidu.com/ai-doc/AISTUDIO/Xmjclapam) (captured November 23, 2026)
- [API Quota Rules and Error Code Description (English version, updated February 10, 2026, numbers may be outdated)](https://ai.baidu.com/ai-doc/AISTUDIO/pmjcld5qm) (captured November 23, 2026)
- [PaddleOCR-VL-1.5_API_en (synchronous layout-parsing API description)](https://ai.baidu.com/ai-doc/AISTUDIO/Vmkz2nz1p) (captured November 23, 2026)

## Issues

- [#47](https://github.com/wxyhgk/retain-pdf/issues/47): Failed after 4 minutes, PaddleOCR server instability, user only sees "unclear root cause."
- [#84](https://github.com/wxyhgk/retain-pdf/issues/84): Same as above, waiting for server recovery.
- [#50](https://github.com/wxyhgk/retain-pdf/issues/50): 300-page limit warning (page limit,已改 - already changed).
- [#141](https://github.com/wxyhgk/retain-pdf/issues/141): OCR cannot be performed for files over 200 pages (chunked upload available since v2026.11.22).
- [#154](https://github.com/wxyhgk/retain-pdf/issues/154): Same as #141.
- [#148](https://github.com/wxyhgk/retain-pdf/issues/148): Long queueing time during peak hours (investigating alternative OCR options).

## Related Documentation

- [`docs/reference/ocr/PaddleOCR/错误码.md`](../../../../docs/reference/ocr/PaddleOCR/错误码.md)
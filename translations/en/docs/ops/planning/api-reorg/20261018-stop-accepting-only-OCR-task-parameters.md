> English translation of [docs/ops/planning/api-reorg/20261018-去掉只认OCR任务参数.md](../../../../../../docs/ops/planning/api-reorg/20261018-去掉只认OCR任务参数.md). The Chinese original is authoritative.

# Removing the "Only OCR Tasks" Parameter

> Date: 2026-10-18
> Branch: `refactor/drop-ocr-only-scope`
> Reason: As mentioned in [the note about removing the old address](20261018-remove-old-URLs.md), after removing the `/ocr/jobs` endpoint, this parameter is always false.

## Decision

On 2026-10-18, it was decided to remove the parameter. The request and response formats of the API will remain unchanged, and existing client-side event cursors will continue to function.

## Changes Made

- **Task Cancellation:** The `cancel_job` and `cancel_submission` functions have had the `ocr_only` parameter removed. Cancelling OCR tasks already works based on the task type (immediately marked as "cancelled" in the queue, and then handled by the runner), regardless of the specific route used, so the behavior remains the same.
- **Reading Tasks and Events:** The `job_detail_view`, `job_events_view`, `read_events`, and `load_supported_job_snapshot` functions have had the parameter removed and now all use `load_supported_job`.
- **Downloads:** The `JobScope` has been removed, along with `JobDownloads::open(job_id, JobFile, Disposition)`.  Generating a download for the same file simultaneously will only create one instance. This is because the key used in memory no longer includes the "job" segment, preventing it from being written to disk, thus avoiding compatibility issues.
- **Base Packages:** The functions `load_ocr_job_or_404` and `load_ocr_job_with_supported_layout` are no longer used and have been removed.
- **Runner Comments:** The original comment `cancel_job(ocr_only = true)` has been changed to "Cancel the OCR task".
- **Additionally:** The `Disposition::Unnamed` option (without `Content-Disposition`) in the download mechanism was only used by the removed old address and has also been removed. Only `Inline` and `Attachment` remain. Tests that used `Disposition::Unnamed` have been updated to use `Inline` instead. These tests focus on generation and caching, and are not related to the filename.

## Cursors

Cursors are base64-encoded JSON strings. These strings contain an `ocr_only` field, and the decoding process must not encounter missing or extra fields. To prevent older cursors from becoming invalid:

- The `ocr_only` field is retained in the encoded string, but the value of this field in outgoing cursors is always `false`, ensuring no changes in the byte stream compared to the previous implementation.
- Cursors with `ocr_only: true` are rejected during decoding. Only the removed `/ocr/jobs/:id/events` endpoint ever generated such cursors.

A new test has been added: it manually constructs a cursor in the old format, and the new code must generate a cursor that is identical to it and can also be successfully decoded.

If it becomes necessary to remove the `ocr_only` field from the encoding, a cursor version upgrade (to `version: 3`) will be required, along with invalidating older versions. This is not necessary at this time.
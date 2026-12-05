> English translation of [docs/ops/planning/frontend-migration/20261101-进度页去掉翻译覆盖.md](../../../../../../docs/ops/planning/frontend-migration/20261101-进度页去掉翻译覆盖.md). The Chinese original is authoritative.

# "Progress" Page: Removed "Translation Coverage" Feature

2026-11-01. User: "Remove the 'Translation Coverage' section from the 'Progress' area."

## Changes Made

- The "Translation Coverage" bar (a bar showing coverage per page, only appearing when not fully translated) at the bottom of the "Progress" page has been removed. The associated component `TranslationCoveragePanel`, along with its specific `coverageCells`, `coverageHeadline`, and `coverage.css` files, have been deleted.
- For books with only partially translated pages, the progress is still visible: the HUD progress ring displays "2/10", and the page number displayed by the OCR station also shows "2/10" (as corrected after the implementation of parallel OCR on the "Progress" page, see [Progress Page: Parallel OCR](20261101-Parallel%20OCR%20on%20the%20Progress%20Page.md)).

## No Changes Made

- The "History" tab and its task records remain unchanged (the component file has been renamed from `TranslationCoveragePanel.tsx` to `JobHistoryPanel.tsx`).
- The translation coverage API (GET /documents/:id/translation-coverage) remains active: it is used by the HUD for model information, page numbers, OCR reuse, and task records.
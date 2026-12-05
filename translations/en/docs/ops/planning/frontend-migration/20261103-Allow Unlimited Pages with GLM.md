> English translation of [docs/ops/planning/frontend-migration/20261103-GLM不限页数.md](../../../../../../docs/ops/planning/frontend-migration/20261103-GLM不限页数.md). The Chinese original is authoritative.

# No Page Limit When Using GLM-OCR

2026-11-03. User: GLM-OCR can handle documents of any length. Please remove the 999-page limit for GLM.

## Previously

When uploading from the homepage, the frontend always blocked PDF files with more than 999 pages (`FRONT_MAX_PAGE_COUNT`), regardless of the OCR engine selected in the settings. The backend only checked the page limit based on the OCR engine:
- PaddleOCR: 999 pages (`RUST_API_PADDLE_MAX_PAGES`)
- MinerU: 600 pages (`RUST_API_MINERU_MAX_PAGES`)
- GLM-OCR: No limit (its driver splits documents into pieces of ≤100 pages for recognition, `glm_ocr_driver.py`)
- The upload itself had no page limit (`RUST_API_UPLOAD_MAX_PAGES` defaults to 0).

## Now

- Each OCR engine definition now includes a `maxPages` value (`platform/config/providers.ts`): PaddleOCR (999), MinerU (600), GLM-OCR (0 = no limit). This is also documented in the user interface. The `FRONT_MAX_PAGE_COUNT` setting has been removed.
- The page limit for uploads (single and multiple files) is now determined dynamically based on the selected OCR engine during file selection. If the limit is exceeded, a message will indicate the limit, followed by a note stating: "GLM-OCR has no page limit. You can switch to GLM-OCR in the settings."
- If, after uploading, the OCR engine is changed to PaddleOCR or MinerU, the backend will still reject the task (as per the original limit).

## Unchanged

- The frontend file size limit of 50MB (`FRONT_MAX_BYTES`) remains unchanged.
- The backend upload limit remains 512MB, with a GLM limit of ≤50MB per piece. Scanned books with hundreds of pages often exceed 50MB, but whether to remove this limit for GLM is a separate discussion.
> English translation of [docs/ops/planning/ocr-normalization/20261031-GLM-OCR适配器.md](../../../../../../docs/ops/planning/ocr-normalization/20261031-GLM-OCR适配器.md). The Chinese original is authoritative.

# GLM-OCR Adapter

2026-10-31. User: "The next step is to integrate the glm_ocr API. A benefit of this integration is that we can use a single API key, as glm5.3-flash can also be used together."

## Integration Steps (Each step in a separate branch)

1. **Adapter** (This branch): GLM-OCR raw results → `document.v1`, offline.
2. **Calling Layer**: Submit pages in chunks via `POST /paas/v4/layout_parsing` (maximum of 100 pages, ≤50MB, base64 data must include the `data:application/pdf;base64,` prefix). Report progress for each chunk, write checkpoints. Handle 429/5xx errors by backing off, and 4xx errors by failing immediately. Crop images based on bounding boxes from the original PDF and store them in the `_images` directory. The optimal chunk size and whether 2-way concurrency is possible need to be tested. (Experience from external CLI: 3-way concurrency × 100 pages often results in 429 errors).
3. **Rust Integration**: Add `glm_ocr` to the `OcrProviderKind`, declare capabilities, provide credentials, and perform probing. Reuse the translation key if OCR credentials are not provided, but translation is still required.
4. **Frontend**: Set page options and pass relevant information to the frontend session.

## Adapter Decisions

- We reviewed two sets of real-world results (a 34-page paper and the first 100 pages of a 533-page textbook): `layout_details` provides information for each page and block, including bounding box coordinates (model pixels, `data_info.pages` provides width and height), `label`, `native_label`, and `content`. The `native_label` is the official label from PaddleOCR-VL, and the block content format is the same as Paddle.
- Therefore, we will not implement a separate block parser. Instead, each page will be formatted to match Paddle's `parsing_res_list`. We will leverage Paddle's page and block parsing (classification, figure captions, column signals, and line completion). The source of each block will be changed back to GLM (`provider=glm_ocr`, `raw_path=/layout_details/<page>/<array_index>`).
- GLM consistently outputs well-formatted markdown. When we request from Paddle, the blocks contain plain text (as seen in the `document.v1` of real Paddle tasks). Without cleaning, the translation engine may receive `## Abstract` or `<div align="center">`. Cleaning will remove `<div>` tags, the `#` from title-like blocks, and attributes from table tags. Inline formulas `$$…$$` will remain unchanged.
- Blocks will be ordered according to GLM's `index` (reading order). The array order may not be consistent.
- No group numbers are included: No service provider continuation prompts will be generated. Cross-page continuations will be handled by the translation engine.
- Image blocks have no content: The text will be left blank, and the block will be associated with an image in the image table (key: `imgs/img_in_<label>_box_<x1>_<y1>_<x2>_<y2>.jpg`). Paddle uses the bounding box information in the filename to associate it with the block. The actual image will be filled in by the calling layer (`_images`). If an image has not been cropped, it will be marked as "image not ready."
- The calling layer will combine multiple requests into a single result of the same format, and `_meta.chunks` will record the page range for each request.

## Verification

- Two sets of real-world results were processed locally using the complete normalization pipeline (adapter → scaling to the original PDF → line completion → validation) and passed successfully: 34 pages with 193 blocks, and 100 pages with 1429 blocks. The page size was scaled to the original size (595×842, 252×323 points). After cleaning, no blocks still contained `#`, `<div>`, or table attributes. The flipping behavior matches the block type (paragraphs, titles, and figure captions are flipped; references and formulas are not flipped). Real-world results are not committed to the repository.
- Add `glm_ocr_english_paper` as a snapshot guard and include synthetic examples. New unit tests will ensure that the formatting is cleaned, the source is always GLM, the blocks are ordered by index, and images are linked to locally cropped files.
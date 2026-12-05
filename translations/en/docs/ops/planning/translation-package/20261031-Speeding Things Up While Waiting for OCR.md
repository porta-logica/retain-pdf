> English translation of [docs/ops/planning/translation-package/20261031-OCR等待期间提速.md](../../../../../../docs/ops/planning/translation-package/20261031-OCR等待期间提速.md). The Chinese original is authoritative.

# Speeding Up OCR During Wait Time

Following the "Accelerated General Translation" initiative, four sub-agents were investigated. Users specified "do as I say." Here are two of them:
1. Perform domain identification during the OCR process.
2. Check more frequently as OCR nears completion.
The third suggestion, "Pre-prepare rendering," was tested but ultimately not implemented (see the end of this document).

## Domain Identification During OCR

Chapter 12 (page 41) of the Jensen document states: OCR takes approximately 37 seconds to complete, and then there is a further 6.6 seconds of waiting (8.6 seconds before adjusting the temperature) for domain identification to begin.
Domain identification only reads the text layer of the first two pages of the source PDF (using `llm/domain_context.extract_pdf_preview_text`) and does not rely on OCR. The results are stored in a shared cache (`_domain_context_cache/`) for each task, using the format (model, preview text).

- Rust (`job_runner/domain_prewarm.rs`): After creating the OCR sub-task, `run_job_with_ocr` launches `python -m retainpdf_pipeline.translate.entrypoints.domain_prewarm`, using the specification `specs/domain-prewarm.spec.json` (the source PDF is uploaded as a file, and the same file is copied into the task directory; the model parameters and translation specification are sourced from the same location and are tested). This only runs in academic mode (domain identification is only performed for scientific documents), uses Python requests (the Rust model executor does not launch), and only for tasks with a translation key; only the translation key is injected. After OCR completes, it waits a maximum of 30 seconds before entering the translation phase. This is purely for caching: it does not change the task status or write to the event stream; failures, timeouts, and inability to start are only logged, and the translation phase proceeds normally. When a task is canceled, `kill_on_drop` is used.
- Python (`retainpdf_pipeline/translate/entrypoints/domain_prewarm.py`): Reads the specification, establishes a connection, and calls `infer_domain_context(output_dir=None)`, writing only to the shared cache. If the scanned document does not have a text layer, nothing is done.

Verification: In a paid end-to-end test, the pre-warmed data was written to the shared cache in 5.8 seconds, and subsequent translation phase logs showed "domain-infer: shared cache hit," indicating that the request was not sent again.

## Check More Frequently as OCR Nears Completion

The Paddle polling process checks every 5 seconds based on the configuration: At :00, it sees 40/41, but at :06, it finally sees "done," resulting in an average wait time of 2.5 seconds. Once 90% of the pages have been extracted, it checks once per second, and otherwise follows the configuration (`ocr_flow/polling.rs::near_done_poll_interval`); this results in only a few extra checks. MinerU was not modified.

## Pre-preparing Rendering: Verification and Non-Implementation

A sub-agent suggested pre-calculating text layers and background/foreground color sampling after determining "which blocks need to be translated" (rendering phase takes approximately 2.3 seconds). Offline testing using Chapter 12 of the Jensen document revealed: Without translated text, blocks are not marked for background sampling, and the entire fingerprint does not match. When placeholder translated text is added to the blocks to be translated, the bounding box coordinates still change – the bounding box is calculated based on the layout of the translated text, and changes in the length of the translated text cause the bounding box to change. Since the pre-calculated results would not match the rendering phase, this approach was not implemented.
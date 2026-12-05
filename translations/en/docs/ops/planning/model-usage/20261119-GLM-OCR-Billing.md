> English translation of [docs/ops/planning/model-usage/20261119-GLM-OCR计费.md](../../../../../../docs/ops/planning/model-usage/20261119-GLM-OCR计费.md). The Chinese original is authoritative.

# GLM-OCR: Tracking Usage and Estimating Costs

2026-11-19. Following up on [Usage Cost Estimation](20261119-Usage-Cost-Estimates.md).

## Background

A user inquired about tracking the cost of GLM-OCR. Upon investigation:
- Zhipu's layout parsing API returns `usage` data (prompt/completion/total tokens) with each response. The OCR driver has been incrementally accumulating this data and writing it to `ocr/glm_ocr_result.json`, but it hasn't been integrated into the model usage ledger, so it's not visible in the summaries.
- The OCR process already has access to the ledger path (`RETAIN_USAGE_LEDGER`, which is set for each worker by jobsd).
- Zhipu GLM-OCR is not listed in `models.dev`. The official documentation page (docs.bigmodel.cn/GLM-OCR) states "API input and output have the same price, only 0.2 yuan per million tokens"; however, the pricing page is dynamically generated and cannot be scraped. The user said they are "working on it."

## Implementation

- **Accounting:**  `glm_ocr_driver.py` now calls `record_model_usage` for each actual request for a page (including retries for full pages after errors, and half-pages). The `usage` data for each page is already included in the request. The label is `ocr glm-ocr pages <start>-<end>`, and the protocol is `glm_ocr`.  Pages from shared caches are not counted: no request, no charge. The ledger module has been moved from the translation package to the base `retainpdf_base.usage_ledger` (the OCR driver should not depend on the translation package), and the original location of the translation package is used for forwarding.
- **Stage:** The `usage_stage` is recognized as `ocr` based on the `ocr` prefix. In the summary, it's labeled "OCR Recognition" and belongs to the "preparation" group. The check "Do not re-calculate the old diagnosis if there are translation-related lines in the ledger" excludes `ocr`: because OCR is performed before translation, its presence doesn't necessarily mean that translation is being tracked individually.
- **Pricing:** The service includes `pricing` along with `LOCAL_PRICES` (prices that we've added since they're not available in `models.dev`, with the source and verification date clearly indicated). The conversion rate is 1 USD = 7.16 CNY (consistent with the rate used to convert domestic prices to USD in `models.dev`).  The prices are read during execution and are not written into the historical price data. If `models.dev` later includes the same model, its pricing will take precedence. Currently, only `zhipuai / glm-ocr` is available.

## Not Implemented

- **No Retroactive Adjustments:** Usage data from previous tasks in `glm_ocr_result.json` includes data from pages retrieved from the shared cache (for which the task did not pay).  Adjusting this retroactively would result in inflated usage figures. Therefore, accounting only starts from this point forward.
- **PaddleOCR, MinerU:** These are not token-based, do not return usage information, and are therefore not tracked.
- **Hardcoded Exchange Rate:** The exchange rate is hardcoded in the code. It will be updated if the RMB price changes significantly or the exchange rate fluctuates considerably.

## Verification

- **OCR Driver:** The OCR driver records a separate line for each page (in groups of 3) with the stage, model, domain, protocol, and task ID. If a request is interrupted and restarted, only the retried portion is recorded. If other tasks process the same original document using the shared cache, no lines are recorded.
- **Ledger Stage:** The ledger stage `ocr glm-ocr pages 1-10` is correctly categorized as `ocr`.
- **Pricing:** The internal snapshot can provide a price for `open.bigmodel.cn/glm-ocr` (based on the domain and `zhipuai`), which is approximately 0.16 CNY for 800,000 tokens.  The historical data that is synchronized does not include these additional prices, and they are added during reading. If `models.dev` includes the model, its pricing will take precedence.
- **Summary:** The OCR row in the summary displays "OCR Recognition," is categorized as "pre-translation preparation," and shows usage costs. Tasks that only use OCR still have the old translation diagnostics applied.
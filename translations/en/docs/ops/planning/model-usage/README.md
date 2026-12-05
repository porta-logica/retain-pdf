> English translation of [docs/ops/planning/model-usage/README.md](../../../../../../docs/ops/planning/model-usage/README.md). The Chinese original is authoritative.

# Model Usage (Starting November 2026)

This document records the methods for tracking, summarizing, and estimating the costs of model usage. Interface specifications can be found at [Model Usage](../../../api/11-Usage/01-Model%20Usage.md).

| Date       | File                                 | Description                                                                                                                                                              |
|------------|--------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 2026-11-19 | [Usage Cost Estimation](20261119-Usage-Cost-Estimates.md) | Uses models.dev as the pricing source, synchronizes daily, only appends price history, and summarizes costs in US dollars based on the daily price. |
| 2026-11-19 | [GLM-OCR Billing](20261119-GLM-OCR-Billing.md)        | Records actual GLM-OCR requests (stage ocr) in the ledger. Prices not available in models.dev are supplemented on the server-side (0.2 yuan per million tokens). |
| 2026-11-19 | [Model Price Estimation](20261119-Estimate-Costs-for-Model-Switch.md) | Checks the unit price and estimates the cost based on the most recent translation of a document or the average cost per page of a book. Price estimation is performed on the backend, and the exchange rate is fixed at 7.16. |
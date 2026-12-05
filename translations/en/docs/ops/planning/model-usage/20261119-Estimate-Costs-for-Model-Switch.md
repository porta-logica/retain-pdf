> English translation of [docs/ops/planning/model-usage/20261119-换模型估价.md](../../../../../../docs/ops/planning/model-usage/20261119-换模型估价.md). The Chinese original is authoritative.

# Pre-Model Change Estimation: Checking Unit Prices, Historical Data, or Average Library Values

2026-11-19. Following [Volume Estimation and Cost Calculation](20261119-Usage-Cost-Estimates.md) and [GLM-OCR Pricing](20261119-GLM-OCR-Billing.md).

## Motivation

The frontend team needs to implement a feature where users can "store multiple keys, switch models during re-translation, and view an estimated cost before switching." The backend needs to provide the pricing information. The frontend team initially considered using the token count from the previous translation and multiplying it by the unit price of the new model.
We asked the user two questions:
- Where should the estimation be calculated: The user chose **backend calculation**.  Caching calculations, tiered pricing, and the rules for DeepSeek during peak and off-peak times are all handled in one place on the backend, making it less prone to errors if implemented on the frontend.
- Exchange rate: The user chose **a fixed value**. We will hardcode the exchange rate as 1 USD = 7.16 CNY, consistent with the pricing used on models.dev for the domestic site, rather than integrating a separate exchange rate source.

The other half of the feature (handling credentials and connection information, preventing incorrect addresses and credentials during connection changes) is in the `feat/credential-connection` branch.

## What was done

- `POST /api/v1/usage/prices`:  Retrieves unit prices for each million tokens based on (endpoint address, model) in batches, including tiered pricing and the `peak_multiplier` (for DeepSeek 2).
- `GET /api/v1/documents/{id}/usage/estimate`:  Recalculates the usage for each item in the most recent translation of this book (the last task in the translation section) using the new model.
  Translation (including pre-processing, excluding OCR) and proofreading are calculated separately. The lower bound is based on the cache hit rate from the previous translation, and the upper bound is based on a scenario where the cache misses completely and the system is experiencing peak load. If the book has not been translated before, the library average is returned.
- `GET /api/v1/usage/estimate`: For each book in the library that has page numbers and translation records, the most recent translation is used. These are combined and averaged based on the number of pages, multiplied by the `pages` value.
  Tiered pricing is determined based on the average size of each request.
- The `pricing` component includes volume calculations, unit prices, and estimated costs, along with `usd_cny` conversion. The `token-usage.v1` contract has been updated with the new endpoints and types.

## Trade-offs

- "Most recent translation" instead of all tasks:  If a book has been retried or re-translated with a new model, including all tasks would result in a calculation that is two or three times higher than the actual cost.
- Library average weighted by page count (total pages are used in the denominator), not an average of each book's average:  Thin books have a relatively high fixed cost per page (e.g., scanning, terminology pre-processing), and averaging the averages would overestimate the cost.
- The number of pages uses the book's `page_count` attribute. Tasks that only translate a portion of the pages (selected pages) will result in a higher average cost per page. This is a minor issue and will be addressed later.

## Validation

- Unit tests for task packages: Checks unit prices (based on domain, official pricing as a fallback, returns null if not found, consistent with contract fields); estimates based on historical data (uses the most recent translation, excludes OCR, uses upper and lower bound algorithms, returns a value even if the price is not found); library average (books without page numbers or translation records are excluded, scales the number of requests and tokens based on pages, returns `none` for an empty library).
- API tests:  Tests the 400 and 404 error codes for the three routes, as well as scenarios with an empty library and books that have not been translated.
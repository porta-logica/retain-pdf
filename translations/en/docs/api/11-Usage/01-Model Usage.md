> English translation of [docs/api/11-用量/01-模型用量.md](../../../../../docs/api/11-用量/01-模型用量.md). The Chinese original is authoritative.

## Model Usage

This section summarizes the token usage for models, with each API returning the same structure. The contract for this structure is defined in [`token-usage.v1`](../../../../../contracts/token-usage.v1.schema.json) (the frontend imports this from `@retainpdf/contracts/token-usage`).

| API Endpoint                                  | Authorized Users | Scope                                                                                                                                                                                                                                                                                                                                                                                                                           |
| --------------------------------------------- | ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /api/v1/jobs/{job_id}/reports/usage`    | signed           | Usage data for a specific job, including its original edits and re-renders.  Does not include usage from other jobs on the same book.  Re-introduced on 2026-11-20.                                                                                                                                                                                                                                                                     |
| `GET /api/v1/documents/{document_id}/usage`   | signed           | Total usage for all jobs associated with a specific book, plus usage from the AI assistant for that book.  The AI assistant feature was removed on 2026-11-03, so this endpoint only contains data from before that date.  This is maintained for compatibility purposes.                                                                                                                                                               |
| `GET /api/v1/usage`                          | signed           | Total usage for all existing jobs, including usage from the AI assistant (which was removed on 2026-11-03 and only contains pre-removal data; new installations will not have this data).  Usage from deleted books is not included.                                                                                                                                                                                            |
| `POST /api/v1/usage/prices`                   | signed           | Batch pricing lookup based on API endpoint and model (available since 2026-11-19). See "Price Lookup" for details.                                                                                                                                                                                                                                                                                                                      |
| `GET /api/v1/documents/{document_id}/usage/estimate` | signed           | Estimated cost to re-translate a book using a different model (available since 2026-11-19). See "Cost Estimation" for details.                                                                                                                                                                                                                                                                                                                       |
| `GET /api/v1/usage/estimate`                  | signed           | Estimated cost to translate a book from the library, based on the average cost per page (available since 2026-11-19). See "Cost Estimation" for details.                                                                                                                                                                                                                                                                                                                       |

These endpoints do not support pagination or query parameters. The `GET /jobs/{job_id}/reports/usage` endpoint for individual jobs was removed on 2026-11-14 (as there were no consumers) and re-introduced on 2026-11-20.  The cumulative usage from the progress page is treated as a single usage event.  Books that have been edited multiple times will appear to have significantly higher usage. See [Re-introducing Job Usage](../../ops/planning/api-reorg/20261120-restore-usage-for-individual-tasks.md) for more details.

If a job does not exist, a `404` error is returned.  Virtual jobs created by merging documents return an empty usage summary.  Jobs with an outdated directory format return a `409` error.  If a job exists in the directory but has no associated usage records, the API will still return usage data.

## Response

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "scope": "all",
    "totals": {
      "requests": 120, "requests_without_usage": 2,
      "input_tokens": 830000, "output_tokens": 210000, "total_tokens": 1040000,
      "cache_hit_tokens": 400000, "cache_reported_input_tokens": 790000,
      "cache_write_tokens": 0, "reasoning_tokens": 12000,
      "estimated_cost_usd": 0.4312, "priced_requests": 117, "list_priced_requests": 0, "unpriced_requests": 3
    },
    "by_stage": [{ "stage": "translation", "label": "translation", "group": "translation", "requests": 100, "...": "same as totals" }],
    "by_model": [{ "model": "deepseek-flash", "host": "api.deepseek.com", "price_provider": "deepseek", "price_basis": "host", "requests": 100, "...": "same as totals" }],
    "by_month": [{ "month": "2026-10", "requests": 120, "...": "same as totals" }],
    "jobs_counted": 8,
    "jobs_estimated_from_reports": 1,
    "first_at": "2026-09-30T23:59:00Z",
    "last_at": "2026-10-22T08:00:00Z",
    "pricing": { "source": "https://models.dev/api.json", "synced_at": "2026-11-19T08:00:00Z", "snapshot_date": null, "currency": "USD", "usd_cny": 7.16 }
  }
}
```

*   `scope`: `job` / `document` / `all` (`job` was removed from the contract for the per-job task endpoint on 2026-11-14 and re-introduced on 2026-11-20).
*   Each group (`totals`, `by_stage`, `by_model`, `by_month`) represents the same set of metrics:
    *   `requests_without_usage`: The number of requests for which the service provider did not report usage. The token count for these requests is not included.
    *   `cache_hit_tokens` and `cache_write_tokens` are included in `input_tokens`, while `reasoning_tokens` are included in `output_tokens`.
    *   Cache hit rate = `cache_hit_tokens / cache_reported_input_tokens`.  A denominator of 0 indicates that the cache information is not available (the service provider did not report cache usage).
*   `by_stage` is sorted in descending order by `total_tokens`. `group` is `translation` / `preparation` / `refine` / `assistant` / `other`, and the UI groups the data accordingly.  `label` is the Chinese name.
    *   The `assistant` group (stage `assistant_ask`) only includes data from the AI assistant logs prior to 2026-11-03.  New installations will not have this data, and the value is preserved for compatibility purposes.
    *   Starting on 2026-11-19, the `ocr` group (Optical Character Recognition, part of the `preparation` group) was added. This includes usage for GLM-OCR requests, see [GLM-OCR](../03-OCR/06-GLM-OCR.md#用量和花费2026-11-19) for more details.
*   `by_month` is sorted chronologically by month, with `month` in the format `YYYY-MM` (UTC).
*   `jobs_estimated_from_reports`:  Usage for older jobs that do not have detailed records is estimated from translation diagnostics and refinement reports, and only includes input and output tokens (no cache or reasoning details).  The UI can indicate that these jobs are "estimated from reports".
*   `first_at` and `last_at`: The earliest and most recent timestamps for usage data.  If no usage data is available, these values are `null`.
*   Cost (available since 2026-11-19, and not subject to change): Each group now includes `estimated_cost_usd`, `priced_requests`, `list_priced_requests`, and `unpriced_requests`.  Each item in `by_model` now includes `price_provider` and `price_basis`, and the overall response includes `pricing`. See "Cost Estimation" for more details.

## Cost Estimation

The cost is an **estimate** and should be displayed on the UI as "approximately $0.43".

*   **Where does the pricing come from?** [models.dev](https://models.dev) (github.com/anomalyco/models.dev, MIT), a community-maintained list of prices from various providers.
    *   The server synchronizes with this data daily (starts 30 seconds after startup, checks every hour, and pulls data if it hasn't been updated in over 20 hours).  The data is stored in the file `<data_root>/pricing/model-prices.v1.json`: new price entries are appended, not overwriting existing ones.
    *   Each usage record is priced based on the price in effect on the day it was used.  Prices do not retroactively apply to older records; usage records created before the first synchronization are priced based on the earliest available prices.
    *   If a synchronization has not occurred (e.g., first startup, network outage), the system uses a snapshot of the prices included in the application. This snapshot only contains prices from official providers.  The `pricing.synced_at` field will be `null`, and the `snapshot_date` will contain the date of the snapshot.
    *   Setting the `RETAINPDF_MODEL_PRICES_URL` environment variable to an empty string disables synchronization.  The synchronization process only uses a GET request without any account information.
*   **How is the pricing determined?**
    *   For each usage record, the API domain and model are recorded.  The API domain is mapped to a specific service provider in the `models.dev` list, and the price for the corresponding model is retrieved. This is indicated by `price_basis = "host"`.
    *   If there is no match (e.g., a proxy or self-hosted gateway) or the service provider does not offer the specified model, the price is estimated based on the official list price for that model: `price_basis = "official_list"`.  These requests are counted in `list_priced_requests`.
    *   If the model cannot be found, it is considered unpriced, and these requests are counted in `unpriced_requests`.  The cost for these requests is not included in the total (e.g., requests made via an IP address to a self-hosted model).
    *   `price_provider` is the service provider ID used by `models.dev` (e.g., `anthropic`, `alibaba-cn`, `deepseek`, `zhipuai`, etc.).
*   **How is the cost calculated?**
    *   Input tokens are divided into three categories: cached reads are priced according to the cache read price, cache writes are priced according to the cache write price, and all other input tokens are priced according to the input price. If the service provider does not provide a cache price, the input price is used.
    *   If a single request exceeds the tiered pricing threshold (e.g., 100,000 tokens for Haiku 5.5), the entire request is priced according to the price for that tier.
    *   DeepSeek offers different pricing for peak and off-peak hours: `models.dev` records the off-peak price.  During working hours (UTC 01-04 and 06-10), the price is doubled.  Chinese statutory holidays are treated as off-peak hours, but this cannot be determined programmatically, so requests are priced as if they occurred during working hours, potentially leading to overestimation of costs on holidays.
    *   Discounts, monthly subscriptions, and coupons are not applied.  Prices listed on domestic websites are converted to USD using the `models.dev` exchange rate.
    *   For models not listed on `models.dev`, the server uses its own pricing (verified against the official website and converted to USD using an exchange rate of 1 USD = 7.16 CNY; the `models.dev` listing is used after it includes the model):
        *   The input and output costs for GLM-OCR are 0.2 CNY per million tokens (verified on 2026-11-19).
    *   Amounts are rounded to 6 decimal places.

## Price Lookup

The `POST /api/v1/usage/prices` endpoint allows you to query for the price of a specific model. The request body should be a JSON object with an `items` array, containing up to 100 objects. Each object should have the following properties: `base_url`, `model`.

```json
{ "items": [{"base_url": "https://api.deepseek.com/v1", "model": "deepseek-flash"}, …] }
```

The response will be a JSON object with the following structure:

```json
{ "base_url": "https://api.deepseek.com/v1", "model": "deepseek-flash", "price_provider": "deepseek", "price_basis": "host",
  "price": { "input": 0.15, "output": 0.6, "cache_read": 0.003, "cache_write": null, "tiers": [], "peak_multiplier": 2.0 } }
```

*   The price is in USD per million tokens. The pricing rules are the same as those described in the "Cost Estimation" section. If a price cannot be found, the `price_provider`, `price_basis`, and `price` fields will be `null`.
*   `cache_read` and `cache_write` are `null` if the input price is used. `tiers` is an array containing the prices for different tiers of input token usage (e.g., for Haiku 5.5, requests exceeding 100,000 tokens are priced according to the higher tier). `peak_multiplier` is the multiplier for the most expensive time of day (2 for DeepSeek during peak hours, 1 for other providers).
*   `pricing.usd_cny`: This field represents the USD to CNY exchange rate (currently fixed at 7.16, consistent with the rate used by `models.dev` for converting domestic website prices to USD). This value is displayed as "approximately ¥x".
*   This value should be used in dropdown menus to display prices. The "Cost Estimation" endpoints should be used to calculate the estimated cost, and the frontend should not perform these calculations itself (as caching, tiering, and peak/off-peak hour rules are only implemented on the backend).

## Cost Estimation

These endpoints are used to estimate the cost of re-translating a book using a different model. Both endpoints return the same data structure, `UsageEstimateView`.

| Endpoint                                   | Query Parameters                                     | Reference                                                                                                                                                                                                                                                                                                                        |
| ------------------------------------------ | ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /documents/{document_id}/usage/estimate` | `base_url`, `model`                                  | The book's most recent translation (`basis = "book_history"`). If the book has not been translated before, the average cost per page from the library is used, multiplied by the number of pages in the book (`"library_average"`).                                                                                                                 |
| `GET /usage/estimate`                       | `base_url`, `model`, `pages` (1–100000)             | The average cost per page from the library, multiplied by the specified number of pages.  In multi-user mode, only usage from the current user's tasks is included.                                                                                                                                                                          |

```json
{ "basis": "book_history", "base_url": "https://api.deepseek.com/v1", "model": "deepseek-flash",
  "price_provider": "deepseek", "price_basis": "host", "pages": 212, "source_job_id": "20261118103126-246003",
  "sample_documents": 0, "sample_pages": 0,
  "translation": { "requests": 240, "input_tokens": 1830000, "output_tokens": 410000, "cache_hit_tokens": 600000,
                   "low_usd": 0.43, "high_usd": 1.04, "low_cny": 3.0788, "high_cny": 7.4464 },
  "refine": null,
  "pricing": { "...": "same as pricing in the usage summary" } }
```

*   **Most Recent Translation:** For a book that has been **successfully** translated, the endpoint uses the usage data from the latest completed translation task (`source_job_id`). This data is then re-calculated using the prices for the new model.  Tasks that have been canceled, failed, or are still running are not used as references (starting on 2026-11-19; previously, even tasks that were created and then immediately canceled were included, resulting in a row of "approximately ¥0.01").  If only a portion of the book was translated, the usage data is scaled up proportionally based on the ratio of the translated pages to the total number of pages.  If a book has not been translated at all, the library average is used.
*   **Translation:** The "translation" section includes pre-translation preparation steps (e.g., terminology scanning, initial read-through), but **does not include OCR**.  The cost of re-using OCR results is not included. The "refine" section (for post-editing) is separate and will be `null` in the reference data.
*   **Range:** The `low_*` values are calculated based on the cache hit rate in the reference data, while the `high_*` values assume no cache hits and use the peak pricing (double the price for DeepSeek during peak hours). The UI displays this as "approximately ¥3.1–7.4".
*   **Library Average:** For books in the library, the average is calculated based on the most recent successful translation for each book that is suitable as a reference (i.e., the book has been successfully translated, and a sufficient portion of the book has been translated).  The average is calculated based on the total number of pages and the number of pages actually translated.  If a book has not been translated at all, `basis` is set to `"none"`, and the `translation` and `refine` sections are `null`.
*   If the price for a model cannot be found, the endpoint still returns token usage data, but the four price fields will be `null`.
*   This is only an estimate: the model may change the output length and the number of retries required.
*   Error Handling: Invalid `base_url` (not http or https), empty `model`, invalid `pages` values, or unrecognized parameters will result in a `400` error.  A `404` error is returned if the book does not exist.

## Data Sources

*   Usage data for each job is stored in the `artifacts/token-usage.v1.jsonl` file.  The pipeline appends a new line for each model response.
*   Usage data for the AI assistant was stored in the `<data_root>/usage/assistant.v1.jsonl` file.  However, on 2026-11-03, this file and the writing process were removed along with the RetainPDF AI service.  The file no longer exists on new installations, and only data from before that date is available.
*   For older jobs that do not have detailed records, the data is extracted from `translation_diagnostics.json` and refinement reports (the `token_usage` field).

The usage data files are append-only text files.  If a line is corrupted (e.g., due to a power outage during writing), the line is skipped, and the entire summary is not failed.

Timestamps in the format `YYYY-MM` that have been manually modified or created by external tools are ignored for the total count and breakdown by stage, model, but are not included in `by_month`, and are also ignored for `first_at` and `last_at` (starting on 2026-10-22; previously, corrupted timestamps could cause a `500` error).

## Error Handling

*   `GET /documents/{document_id}/usage`: Returns a `404` error if the book does not exist. If the book exists but has no associated tasks, it returns a `200` response with all usage fields set to zero.
*   `GET /usage`: In multi-user mode, only usage data for the current user's tasks is included (excluding the AI assistant).

**Job usage summaries are now stored in the database** (starting on 2026-11-21, in `job_usage_cache` / `job_usage_rollups` for versions v34 and later). Previously, each request required reading the entire task directory.  This significantly improved the performance of the "Total Usage" dashboard (from several seconds to tens of seconds to approximately 60 milliseconds). The size and modification time of the data files (along with the hash of the price list) are checked before each request. If the data is unchanged, the cached data is used. If the data has changed (e.g., a task is still running, a refinement report has been added, or the price list has been updated), only the data for that specific task is re-calculated.  The response structure remains the same.  The calculated cost may differ by a small amount (less than 1) in the 6th decimal place due to the cumulative nature of the calculation.

The actual data (for local debug builds) shows a first request taking 6.2 seconds (to calculate and store the data), followed by approximately 60 milliseconds for subsequent requests.
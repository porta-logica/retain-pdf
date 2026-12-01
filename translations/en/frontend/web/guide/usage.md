> English translation of [frontend/web/guide/usage.md](../../../../../frontend/web/guide/usage.md). The Chinese original is authoritative.

# Usage and Costs

![Total Usage](../../../../../frontend/web/guide/images/usage/usage.jpg)

![Settings](../../../../../frontend/web/guide/icons/settings.svg) → ![Usage](../../../../../frontend/web/guide/icons/usage.svg) **Total Usage:** This section displays the total number of tokens used for all books, an estimated cost, and breaks it down by month, model, and stage.

The estimated cost is based on publicly available pricing from the service provider (using an exchange rate of 7.16 yuan per 1 USD). **The actual charges will be reflected in the service provider's invoice.**

| What you want to see | Where to find it |
|---|---|
| Cost for a single book | Book details "Overview" section, under **Cost**. |
| Usage for a specific task | Book details "Progress" section, under **Current Usage**. |
| Estimated cost before translation | When adding a PDF, look for the "Estimated" value below the file. |

<details>
<summary>Detailed Explanation</summary>

**Settings → Total Usage:** This section shows the total number of tokens used across all books and an estimated cost.

## What's on this page:

- The top section displays "Included in N tasks."
- A row of totals: Cost, Input, Output, Cache Hit (and Hit Rate), Thinking, and Total (with Request Count).
- **By Month:** Shows the usage for each month.
- **By Model:** Shows the usage for each model.
- **By Stage:** Shows the cost for each stage, such as translation, pre-processing, proofreading, and editing. Books with the "Translation Table" option enabled have their table usage tracked separately under "Table Translation."

Deleted books are not included in the calculations. When numbers are loading slowly, the last known value will be displayed with the message "Updating..."

## How Costs are Estimated:

- Based on publicly available pricing for each model from [models.dev](https://models.dev), multiplied by the actual number of tokens used.
- Converted to Chinese Yuan (CNY) using an exchange rate of 1 USD = 7.16 CNY. Hovering over the amount will display the precise value.
- Discounts, monthly subscriptions, and coupons are not included. **The actual charges will be reflected in the service provider's invoice.**
- Models with unavailable pricing are not included, and a notification will be displayed next to them.

## Cost for a Single Book:

- The "Overview" section of the [Book Details](book-detail.md#概览) page shows the cumulative cost for that book.
- The "Progress" page's "Current Usage" section shows the usage for the current task.
- When [adding a PDF](ingest.md), the estimated cost is displayed below the file.
- When [re-translating](book-detail.md#重新翻译) and selecting a model, the estimated price for each model is displayed next to it.

</details>
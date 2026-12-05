> English translation of [docs/api/03-OCR/06-GLM-OCR.md](../../../../../docs/api/03-OCR/06-GLM-OCR.md). The Chinese original is authoritative.

# GLM-OCR (Zhipu)

2026-10-31:  Set `ocr.provider` to `glm_ocr`. Zhipu's layout parsing model, `glm-ocr` (`POST https://open.bigmodel.cn/api/paas/v4/layout_parsing`), converts formulas to LaTeX and tables to HTML, at a cost of approximately 0.0008 RMB per page. It uses the same Zhipu API key as the translation model `glm-5.3-flash`.

## Submission

```json
{
  "workflow": "book",
  "source": { "upload_id": "…" },
  "ocr": { "provider": "glm_ocr", "page_ranges": "1-30" },
  "translation": {
    "model": "glm-5.3-flash",
    "base_url": "https://open.bigmodel.cn/api/paas/v4",
    "credential_ref": "cred_zhipu"
  }
}
```

- Only supports uploaded local files (`source.upload_id`).  Does not support `source.source_url` / `source.file_url` (`GET /api/v1/providers/ocr` shows `capabilities.supports_remote_url_submit` is `false`).
- `page_ranges` supports: Extracts the selected pages as the source document.  All subsequent page numbers are based on this extracted portion (like Paddle).
- Sub-PDFs are determined byte-by-byte (starting 2026-11-26): For the same upload and the same pages, retries and re-created tasks will have the same sha256 hash.  This allows for shared caching and recognition of breakpoints.
- Previously, each byte was different, causing page selection tasks to restart the entire process for each retry, resulting in full re-billing. Tasks with selected pages do not run translation in parallel with OCR (see "Parallel Translation").
- No client-configurable options are available.

## Obtaining the API Key (in order, stopping at the first match)

1. `ocr.credential_ref`:  Credentials of the `ocr_provider_token` type, with `provider` set to `glm_ocr`.
2. Inline `ocr.options.credential` in the request (imported as a managed credential during task creation, like other command-line providers).
3. Server environment variable `RETAIN_GLM_OCR_API_TOKEN`.
4. **Translation Key:** If none of the above are available, and the `translation.base_url` host is `open.bigmodel.cn`, use the translation key (`translation.credential_ref` or the inline `translation.api_key`).  Zhipu will not receive translation keys from other services.

For pure OCR tasks (`workflow: "ocr"`), the translation credentials are cleared during task creation. The first three methods should be used to provide the key for OCR.
If none are provided, the OCR stage will fail with the message: `GLM-OCR missing API key (Zhipu bigmodel key)`. Incorrect keys (401), invalid parameters (4xx) will result in immediate failure. Error messages include the server's code and message, but not the key. 5xx errors and network errors will trigger automatic retries.

For 429 errors, check the `error.code` in the response body (2026-11-23, issue #164; code table is available at [Zhipu Error Codes](https://docs.z.ai/api-reference/api-code)):

| Business Code | Meaning | Action | Failure Category |
|---|---|---|---|
| `1113` | Insufficient balance or no available resource packs | Stop immediately; do not retry. Report `GLM-OCR quota exceeded. Check the balance or resource packs for the Zhipu API key (HTTP 429, code=1113 message=…)`. | `upstream_quota_exhausted` (billing, not retryable) |
| `1308`, `1310`, `1316`–`1321` | Usage limit exceeded for the current period (5 hours, week, month) | Stop immediately. Report `GLM-OCR usage limit exceeded for the current period. Retry after the reset time specified by the server, or check the balance or package for the Zhipu API key (HTTP 429, code=…)`. | Same as above |
| `1309`, `1314` | Package or enterprise package expired | Stop immediately. Report "Package expired". | Same as above |
| `1311`, `1315` | This key cannot be used to call GLM-OCR | Stop immediately. Report "Please use a Zhipu API key that can call GLM-OCR". | Same as above |
| `1313` | Restricted due to violation of fair use policy | Stop immediately. Report "Contact Zhipu to restore access". | Same as above |
| `1302`, `1305`, No business code | Request frequency limit, service busy | Retry as usual (5 attempts, starting at 15 seconds, respecting `Retry-After`); If still rate limited after retries, report `GLM-OCR request rate limited. After 5 retries, it still failed (HTTP 429, code=1302 message=…)`. | `upstream_rate_limited` (retryable) |

Previously, all 429 errors were treated as rate limiting, with 5 retries (approximately 114 seconds), resulting in the message `GLM-OCR rate limited after 5 attempts`, which did not indicate an issue with billing.
For structured failures, the `provider_code` is the business code. Error messages for 5xx failures also include `(HTTP 500, code=… message=…)`.

For 4xx errors other than 429 (2026-11-23, branch `fix/ocr-provider-codes`): Stop immediately. Now, these errors are categorized by status code, with `summary` including the business code and Zhipu's explanation.
Previously, these errors were reported as "Task failed, but the root cause is not yet identified" (`python_unhandled_exception`). Both the business code (`error.code`) and the top-level `code` are recognized.

| HTTP | Business Code | Failure Category | `summary` Example | `suggestion` |
|---|---|---|---|---|
| 401 | `1000`, `1001`, `1003`, `1005` | `auth_failed` (not retryable) | `GLM-OCR authentication failed (1000): Authentication failed`. | Check the Zhipu API key.  If it is correct, ensure you have completed two-factor authentication. |
| 403 | `1220` | `auth_failed` | `GLM-OCR authentication failed (1220): …` | The Zhipu API key does not have permission to call GLM-OCR. Use a key with the necessary permissions. |
| 400 | `1210`, `1211`, `1213`, `1214`, `1261` etc. | `upstream_bad_request` (not retryable) | `GLM-OCR rejected the request (1214): …` | The request parameters were rejected. Upgrade to the latest version. If the issue persists, provide feedback. |
| 400 | `1301` | `upstream_bad_request` | `GLM-OCR content security intercepted this file (1301): …` | Zhipu's content security system rejected the file. Use a different OCR service or remove the problematic pages and try again. |

During retry waiting periods (429 rate limiting, 503), the task progress shows `upstream_wait` (`provider=glm_ocr`, `code` is the business code, e.g., `1302`). This indicator disappears once the waiting period is over.
See [Querying Task Details](../01-Jobs/02-Get%20Job%20Details.md#服务商限流等待 stage_snapshotupstream_wait) (starting 2026-11-23; Paddle and MinerU's Python requests also report this).

## Execution

Runs in the provider worker (Python): The source document is split into chunks of 10 pages and submitted serially (synchronous interface; takes approximately 12 seconds per 10 pages).
The progress of each chunk is reported (`stage=ocr_processing`, `substage=glm_ocr`, `progress_unit=page`). The raw results of each chunk are saved to disk.  For retried tasks, chunks that have already been processed are not requested again.
Images from GLM are not returned. Bounding boxes are cropped from the source document and saved to `md/images/page-<N>/imgs/…`. The complete markdown file is saved to `md/full.md`.

Server-configurable options (usually not modified):

| Environment Variable | Default | Description |
|---|---|---|
| `RETAIN_GLM_OCR_CHUNK_PAGES` | `10` | Number of pages per chunk, 1–100 |
| `RETAIN_GLM_OCR_WORKERS` | `1` | Number of concurrent chunks, 1–4 |
| `RETAIN_GLM_OCR_TIMEOUT_SECONDS` | Calculated based on the number of pages: 60 seconds plus 12 seconds per page (180 seconds for 10 pages) | Timeout for each chunk request; overrides the default if set. |
| `RETAIN_GLM_OCR_API_URL` | Official Zhipu URL | Used to change the API endpoint (for proxies or testing) |

## Parallel Translation (2026-10-31)

For entire book tasks (`workflow: "book"`) using `glm_ocr`, the OCR sub-task and the translation phase start **concurrently**: After each chunk of OCR processing is complete, the completed pages are announced (`ocr/stream/manifest.json`, `ocr/stream/document.v1.json`), and the translation process proceeds in rounds.  Line breaks and page breaks are determined before translation to avoid re-translation.

Impact on the interface (only adds, does not change):

- The parent task enters the `translating` stage while the OCR task is still running (`stage_detail` is "OCR is in progress, translation starts with OCR"). The OCR sub-task (`{parent task}-ocr`) still has its own records and progress.
- The translation phase now includes a `substage: "ocr_stream"` progress event: `progress_current` / `progress_total` represents the number of pages announced by OCR / the total number of pages in the book (Paddle's parallel processing may show previously processed pages as early as the first round, starting 2026-11-01). `payload.round` indicates the round number, and `payload.held_back_items` indicates the number of chunks that were temporarily held back in this round, waiting for the next page. After that, the usual `translation_batches` progress continues.
- If the OCR fails or is canceled, the translation also stops, and the parent task completes based on the outcome of the OCR (the same failure reporting as before).
- For translation engine agents and tasks with pre-processing enabled (`translation.preparation`): The translation phase still starts early, but waits for the OCR to complete before translating the entire document.
- Tasks with selected pages (`ocr.page_ranges` is not empty or `all`) do not run in parallel. OCR is performed first, followed by translation (starting 2026-11-26): When running in parallel, the translation receives the entire uploaded document, but the OCR generates pages based on the sub-PDFs, which can lead to errors in table, page number, and domain recognition. Setting `ocr.page_ranges` to "1-N" (where N is the total number of pages) also indicates a selection of specific pages.

## Output

| Path (in the task directory) | Content |
|---|---|
| `ocr/glm_ocr_result.json` | The complete, merged result of all chunks (`_meta.chunks` records the page range, request number, and usage for each chunk). |
| `ocr/glm_ocr_raw/chunk-<index>-<start>-<end>.json` | The raw result for each chunk; `chunks.json` records the sha256 hash of the source document and the number of pages per chunk. |
| `ocr/normalized/document.v1.json` | The normalized document (`source.provider` is `glm_ocr`). |
| `md/full.md`, `md/images/` | The complete markdown file and cropped images. |

Shared chunk cache (2026-11-02): The raw results for each chunk are also saved to the output directory (`OUTPUT_ROOT`, `data/jobs/` by default) under `_glm_ocr_chunk_cache/<source document sha256>/glm-ocr-p<chunk page number>/`, with the same filename as in the task directory.
If a task fails, times out, or is restarted, and a task is created for the same document, the chunks will first be retrieved from this cache. Processed chunks are not requested again and are not charged. The logs show `glm-ocr: … shared=<number of cached chunks>`. The original raw chunks are still present in the task directory.
If the number of pages, the model, or the chunk page number are different, the cache will not match. After a fix, the first run will re-request the cached chunks, and subsequent runs will consistently hit the cache.
Each page is approximately 9 KB; chunks older than one year will be deleted during the next GLM-OCR run (`RETAIN_GLM_OCR_CHUNK_CACHE_TTL_DAYS`, default is 365, `0` disables deletion, starting 2026-11-02).

## Usage and Cost (2026-11-19)

GLM-OCR is billed based on tokens (the official documentation states "input and output are priced the same at 0.2 RMB per million tokens"). Each chunk that was actually processed is recorded in the task's model usage log (`artifacts/token-usage.v1.jsonl`) with the following information: stage `ocr`, model `glm-ocr`, domain `open.bigmodel.cn`, protocol `glm_ocr`. The token usage is the value returned by Zhipu (`usage` for each page). Chunks that were served from the cache and not processed are not charged and are not logged.
The book and the total usage are displayed as "OCR recognition" (for a group with pre-processing). The cost is estimated in USD based on the above price and is shown in [Model Usage](../11-Usage/01-Model%20Usage.md#估算花费).  Usage for tasks before this point was not tracked, and the OCR portion is not included in the summary.

Implementation details are in the "Zhipu GLM-OCR" section of `backend/pipeline/retainpdf_pipeline/ocr/ocr_provider/README.md`.
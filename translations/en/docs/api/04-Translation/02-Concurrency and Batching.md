> English translation of [docs/api/04-翻译/02-并发与批次.md](../../../../../docs/api/04-翻译/02-并发与批次.md). The Chinese original is authoritative.

# Concurrency and Batching

The `workers` and `batch_size` parameters in a translation request do not simply mean "send N requests concurrently, with each request containing M items." The backend schedules tasks based on item type, risk, and provider status.

## Request Fields

```json
{
  "translation": {
    "workers": 100,
    "batch_size": 1
  }
}
```

## Actual Scheduling

During the translation phase, items to be translated are divided into several categories:

- `batched_fast`: Low-risk text that can be merged into batches.
- `single_fast`: Standard single-item requests.
- `single_slow`: Complex formulas, retranslations, or high-risk items.

The `workers` value is distributed among these categories based on the `translation_queue_split` setting (found in diagnostics). However, during execution, `batched_fast` and `single_fast` are combined into a single thread pool (the number of threads is the sum of the values for both), with longer text segments processed first (groups are counted as a whole), and longer segments are processed in page order. `single_slow` has its own dedicated pool with a limited number of workers. Shared queues (using `RETAIN_TRANSLATION_TRANSPORT=rust`) also use a single pool for all tasks, ordered by page.

## Adaptive Concurrency Adjustment

All queues share a concurrency limit (`adaptive_concurrency.current_limit`), starting from an initial limit (`initial_limit`, up to 32):

- 429: The limit is reduced to the smaller of "two less than the current number of running tasks" and "three-quarters of the original limit." The latter value is recorded as the target for recovery (`ceiling_limit`).
  Requests that receive a 429 error in the same batch (those that were sent before the limit was reached) are only counted once and are not subject to multiple reductions.
- 5xx, 408: The limit is reduced by half. Similarly, a 429 error is only applied once per batch. Timeouts and successful but slow requests also trigger a reduction.
- Success: When below the `ceiling_limit`, the limit is increased by 1 for every 2 consecutive successes. Once above the `ceiling_limit`, it is increased by 1 for every 12 consecutive successes, up to a maximum of `configured_limit`.

Previously, each 429 error resulted in a 50% reduction, and the limit was only increased by 1 for every 12 successes.  Anthropic's system has a concurrency limit in the thirties.  Starting with a limit of 32, multiple 429 errors reduced the limit to 8.  As a result, requests for a single book were only processed using 9-16 workers (changed on 2026-10-31, see `docs/ops/planning/translation-package/20261031-普通翻译提速.md`).

## Why Higher Concurrency Doesn't Always Lead to Linear Speedup

- The provider side has adaptive concurrency, meaning the actual number of in-flight HTTP requests may be lower than the `workers` value.
- 429, 5xx, and timeout errors trigger backoff and retry mechanisms. 429 errors first check the business code in the response body: issues like insufficient balance, quota, or budget (OpenAI `insufficient_quota`, Anthropic consumption limits, ZhiPu 1113, Qianwen overdue, OpenCode budget exhaustion, etc.) are not considered rate limiting.  The first occurrence of such an error stops the entire translation task and returns an error classified as `upstream_quota_exhausted` (not retryable), with an error message indicating the HTTP status code and the provider's code (see `backend/translation/README.md` "Concurrency and Failure Handling").
- If the model is unavailable or not enabled (including any 404 errors), or if the region is not supported, the entire translation task is stopped on the first occurrence and classified as either `upstream_model_unavailable` (the translation can resume after the model is enabled) or `upstream_region_unsupported` (previously classified as `auth_failed`; the translation can resume after changing networks or providers) on 2026-11-24. Content moderation failures do not trigger retries or stop the entire translation; only the problematic section is retained (as a dead letter). See [Failure Structures](../08-Debugging%20and%20Diagnostics/01-Failure%20Structure.md#翻译请求的模型不可用地区不支持内容审核).
- `single_slow` tasks have an independent worker limit, so complex items will not consume all available workers.
- Applying the results and flushing partial data are serialized operations in the main process.
- Tail retries may add work after the main batch has completed.

## Diagnostic Fields

In the translation diagnostics, pay close attention to:

- `configured_workers`
- `configured_batch_size`
- `effective_batch_size_translation`
- `translation_queue_split`
  - `batched_fast_batches`
  - `single_fast_batches`
  - `single_slow_batches`
  - `batched_fast_workers`
  - `single_fast_workers`
  - `single_slow_workers`
- `concurrency_observed.peak_inflight_translation_requests`
- `concurrency_observed.peak_inflight_all_llm_requests`
- `adaptive_concurrency.current_limit`
- `adaptive_concurrency.cut_count` (number of reductions) and `adaptive_concurrency.ceiling_limit` (the target recovery value after the last 429 error; 0 indicates that a 429 error has not been encountered)
- `result_apply.apply_elapsed_ms`
- `result_apply.max_result_drain_batch`
- `result_flush.flush_elapsed_ms`
- `result_flush.max_flush_pages`
- `tail_retry.tail_retry_items`
- `tail_retry.tail_retry_elapsed_ms`
- `request_counts.timeout_attempts`

## Frontend Rules

- The user interface can expose only the `workers` parameter for regular users.
- `batch_size` is more suitable as an advanced option.
- Do not promise in the UI that `workers=100` means 100 items per second.
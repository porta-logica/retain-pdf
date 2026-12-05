> English translation of [docs/ops/planning/translation-package/20261031-普通翻译提速.md](../../../../../../docs/ops/planning/translation-package/20261031-普通翻译提速.md). The Chinese original is authoritative.

# Speeding Up General Translation

2026-10-31, User: "Please speed up the translation process. The current translation speed is too slow. I'm referring to our traditional translation method." Only modify the scheduling of the legacy engine.

## Where the Time Is Spent

For Chapter 12 of Jensen (41 pages), using `claude-haiku-5-5`, with 50 workers and a batch size of 8, the total task time was 113 seconds: OCR took approximately 40 seconds, the translation step took 65 seconds, and rendering took 5 seconds.
Within the translation step: Domain recognition took approximately 8 seconds, and context review took approximately 5 seconds (serially). Chunk-based translation took 48 seconds.

The total time for 117 chunk-based translation requests was 525 seconds. With 32 lanes, it should have taken 17 seconds per request, but it only ran on an average of 11 lanes. There are three reasons for this:

1. **Adaptive concurrency repeatedly reduced the number of lanes and couldn't recover.** Initially, 32 lanes hit the Anthropic organization's concurrency limit (429: "Number of concurrent requests across all models has exceeded your organization's limit"). At the same time, 3-5 requests would receive a 429 error. Previously, each request would reduce the limit by half (32 -> 16 -> 8), and it would only increase by 1 every 12 successful requests. In the end, all four legacy tasks were stuck at 9-16 lanes.
2. **Two fast queues are divided into threads based on batch size.** The batch queue (8 low-risk content chunks per batch) had 19 batches, with each batch taking approximately 11 seconds, but only 8 threads were allocated. The single-chunk queue had 42 threads and could process 98 short requests in 10 seconds, but then it remained idle.
3. **Requests are sent based on page order:** The longest unit (context group, 12-17 seconds) is sent when it reaches the corresponding page. For example, one started at 31.7 seconds.

## Proposed Changes

- **Adaptive Concurrency (`artifacts/aggregator.py`):** When acquiring a slot, record the number of times the speed has been reduced. When a request fails and reports an error, compare it to the number of times the speed was reduced before the request was sent. If the request was sent before the speed reduction, it's considered the same instance of hitting the limit and the speed is not reduced further. The speed is reduced to "2 less than the number of lanes running when the limit is hit" and "three-quarters of the original number." The former is set as the target for increasing the speed. When the number of lanes is below the target, increase by 1 every 2 successful requests, and increase by 1 every 12 requests after reaching the target. `5xx` and `408` errors still reduce the speed by half, and timeouts and slow successful requests still reduce the speed. The diagnostics now include `adaptive_concurrency.cut_count` and `ceiling_limit`.
- **Thread Pool (`workflow/scheduling/pool_specs.py`):** For the Python implementation (the default, `RETAIN_TRANSLATION_TRANSPORT=legacy`), the two fast queues are combined into a single pool. The number of threads is the sum of both queues. Longer texts are sent first (context groups are counted as a single unit). The slow queue still has a separate limit on the number of lanes and is also sorted by length. The shared queue (Rust) still sends requests based on page order.

## Test Results

During the same time period, using an empty output directory for each run (to avoid translation and domain caching), and running them sequentially, for Chapter 12 of Jensen:

| | Translation Step | Chunk-Based Translation | Concurrency Limit (at the end) | 429 Errors |
|---|---|---|---|---|
| Old Code (main) | 49 seconds | 40.3 seconds | 12 | 6 |
| Only Modified Concurrency Limiting + Prioritized Long Texts (two pools) | 41 seconds | 32.0 seconds | 34 | 5 |
| Combined the Two Fast Queues into One Pool | 34 seconds | 23.6 seconds | 35 | 4 |

The translation quality remained the same: 272 chunks were translated, with 0 mismatched `$` symbols and 0 instances of `$$` in the main text. The single instance of "missing formula" was caused by the Chinese word order in a cross-page group moving the `$\lambda$` to the previous chunk, but no information was lost.

## Changes Not Implemented

- **Limit the number of characters per batch request:** (No more than 2000 characters per batch). Chunk-based translation took 22.8 seconds, which is within the error margin of 23.6 seconds. The number of requests increased from 119 to 141, and the input token count increased by 12%. The number of 429 errors increased from 4 to 8. Even the slowest batch requests with up to 2000 characters still took 15-22 seconds. At this point, the bottleneck is the account's throughput (approximately 66,000 tokens output in 23 seconds). Increasing the number of concurrent requests makes each one slower, and further breaking it down wouldn't make it faster. Therefore, this change was rejected.
- **Run domain recognition and context review concurrently:** Integrating domain guidance into the translation context during the execution plan. The breakpoint identity fingerprint (`resolved_policy_sha256`) would also be calculated based on the policy at that time. To implement this, it would need to be added after the fact, which would require changing the breakpoint resume functionality and would take approximately 5 seconds. This was not implemented. The previous change to avoid sending the "temperature" parameter already reduced the number of 400 errors by one (approximately 2 seconds).

## Further Potential Improvements

- The organization's concurrency limit and output throughput are both limited. Further improvements require upgrading to a higher API usage tier.
- The OCR (Paddle) step took approximately 40 seconds and is outside the scope of this optimization.
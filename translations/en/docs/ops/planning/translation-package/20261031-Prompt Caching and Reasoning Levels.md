> English translation of [docs/ops/planning/translation-package/20261031-提示词缓存与思考档位.md](../../../../../../docs/ops/planning/translation-package/20261031-提示词缓存与思考档位.md). The Chinese original is authoritative.

# Prompt Caching and Thinking Levels

2026-10-31, following up on [Speeding up Basic Translation](20261031-Speeding%20Up%20Standard%20Translation.md). After researching four Sonnet proxy agents (open-source PDF translation, Anthropic API, our internal time costs, and long-tail latency with commercial products), the user concluded: "Caching is important, and do everything else as I've instructed."

## Findings

- **`thinking=off` doesn't disable thinking.**  Under the Anthropic protocol, neither `off` nor `auto` includes a thinking field. Claude Haiku 5.5 uses the default "medium" effort (adaptive thinking) when no field is provided.  The translation of Chapter 12 by Jensen was approximately 260,000-330,000 tokens, but the actual output was 640,000 tokens – half of which was thinking.
- **No prompt caching is being used.** Each request carries the same set of rules, with domain guidance and batch retrieval memory inserted in the middle and at the end of the rules, followed by output formatting and formula rules.  The entire system prompt is different for each batch, and even with breakpoints, it cannot be cached.

## A/B Testing (Paid, each run with a cold start of the output directory)

| | Jensen, per chunk / output tokens | Quantum Chemistry -14, per chunk / output tokens | Quality |
|---|---|---|---|
| Haiku medium (≈ previous default) | 15.7 seconds / 47,000 | 24.7 seconds / 86,000 | Left a single English word "where" at the beginning of a sentence. |
| Haiku low | 19.8 seconds / 50,000 | 18.9 seconds / 59,000 | Same as medium, "where" is translated as "其中 (zhōngqí)". |
| Haiku `thinking: disabled` | 14.9 seconds / 38,000 | 23.5 seconds / 44,000 | Returned 5 short titles ("EXAMPLE", "We have") verbatim without translation. |
| qwen3.8-flash, thinking disabled | 24.7 seconds / 22,000 | 33.5 seconds / 29,000 | Clean; no 429 errors; DashScope auto-cache hit rate of 55%. |

Four instances of mismatched `$` symbols, exposed formulas, and `$$` appearing in the main text all resulted in 0 errors.  The per-chunk duration varied greatly, making it difficult to determine stable speed differences between levels. The "low" setting was stable and used fewer output tokens (the cost per output token is much higher than the input).  In the example `p014-b022` ("which has the same form as Eq. (8.94)."), both the "medium" and "low" settings returned the original text, which is another issue.

## Proposed Changes

- **Divide the system prompt into two sections** (`prompt_protocols.protocol_system_parts`): The first section contains rules that are constant throughout the book (rules, Chinese style, output format, formula rules). The second section contains document guidance and batch retrieval memory, each as a separate system message.  Under the Anthropic protocol, the first section is tagged with `cache_control` (`model_wire.anthropic_system_blocks` – it's not tagged if the first section is less than 800 characters, and caching is disabled or the section is too short). For OpenAI-formatted interfaces and the Rust executor, the two sections are merged into a single message before sending (`merge_system_messages`), with the rules still at the beginning. The content hasn't been changed; only the position of the domain guidance has been moved.  The baseline was frozen, and 28 use cases have been verified script by script.
- **Warm-up caching:** When caching is enabled with the Anthropic protocol, only send one request initially.  Once it starts returning results, the cache entry can be used. For long texts, the first request may take several seconds, so the concurrent processing is released after a maximum of 2.5 seconds (`configure_adaptive_concurrency(warmup_max_wait_s=...)`).
- **Thinking:** For the Anthropic protocol, `off` disables adaptive thinking and sets `effort: low`. For `auto`, the "low" setting is also applied to claude-haiku-5-5 (only tested models can be set this way, and it's the same for qwen3.8-flash and glm-5.3-flash).  `disabled` is not used.  Older models that don't support adaptive thinking receive a 400 error after each attempt without a thinking field, and the combination of rejected fields is remembered (only recorded when the error message specifically mentions thinking to avoid unrelated 400 errors from causing the system to stop adjusting the level).

## Verification (Paid, default parameters: `thinking=off`)

| | Per chunk | Input / Cached Read | Output | Quality |
|---|---|---|---|---|
| Jensen | 22.6 seconds | 3.15 million / 1.16 million (37%) | 49,000 | 271 translated chunks, 1 chunk of "First angle" returned verbatim (same as with medium). |
| Quantum Chemistry -14 | 23.9 seconds | 3.08 million / 1.19 million (39%) | 61,000 | 330 chunks fully translated. |

Cached reads are billed at one-tenth the normal rate: input costs are reduced by about one-third; output is reduced by two to three-tenths compared to the previous default. The speed is about the same as before (limited by account throughput).

## Not Implemented / Future Work

- The translation agent engine (`backend/translation-agent`) has its own requests and hasn't been modified.  Its initial translation does not include a thinking field and is also using the "medium" thinking level.
- qwen3.8-flash can be used as a cheaper option (selectable when creating a task, no code changes required).
- The remaining items 2, 4, and 5 (OCR-based domain recognition during OCR, OCR polling, rendering preparation) will be addressed in a separate branch.
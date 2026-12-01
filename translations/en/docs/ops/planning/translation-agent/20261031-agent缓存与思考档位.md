> English translation of [docs/ops/planning/translation-agent/20261031-agent缓存与思考档位.md](../../../../../../docs/ops/planning/translation-agent/20261031-agent缓存与思考档位.md). The Chinese original is authoritative.

# Agent Caching and "Thinking" Levels

2026-10-31: After completing the prompt caching and "thinking" level implementation (see "Prompt Caching and Thinking Levels" in the translation-package), users asked the translation agent engine:
"What should we do?" → "It's possible."

## Current Situation

- Initial translation, re-translation, and revision do not send the "thinking" field: Claude Haiku 5.5 uses the default "medium" effort level for thinking.
- No prompt caching is used: The system prompts for each role (initial translation of 3364 characters, reading, proofreading) are repeated verbatim in each book, and the input is recalculated for each page.

## A/B Testing (Paid, Paper 20261030160328-a5c727, pages 1-16, each run twice, using the same request)

| | Missed Translations | Formula Exposure | Unpaired `$` | Output Tokens | Average per page |
|---|---|---|---|---|---|
| medium (no field sent) | 0 | 0 | 0 | 16.2 million | 20.8 seconds |
| low (`effort: low`) | 0 | 0 | 0 | 10.9 million (-32%) | 14.5 seconds (-30%) |

Both groups of cached results account for approximately 34% of the input (system prompts). A sample of 105 segments showed no missed translations in English, no noticeably shortened translations, and variations in phrasing.
Previously, we tested disabling the "thinking" feature (`disabled`), which resulted in 6 instances of formula exposure, and we are not using that approach.

## Proposed Changes

- Change the system prompts in the requests to text blocks with `cache_control` (in `TranslationAgent._body`), defining the tools beforehand and caching them together.
- `TranslationAgent(effort=…)`: For initial translation, re-translation, and revision, send `thinking: adaptive` along with `output_config.effort`; for reading and proofreading, which already don't use thinking, force the use of tools and do not send the thinking field.
- In the official workflow (`workflow/agent_flow.agent_effort`), convert the task's "thinking" level to match the existing set ( `model_wire.anthropic_thinking_candidates`), which is the same as the legacy system:
  "off" and "auto" (for claude-haiku-5-5) are both considered "low," and specific levels are used as is. For other models, "auto" means no thinking field is sent.
- The prompt version remains unchanged (the text has not been modified). Because the request body has changed, the agent request cache (based on the hash of the entire request body) for all tasks will be invalidated.
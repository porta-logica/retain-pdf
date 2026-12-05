> English translation of [docs/ops/planning/translation-agent/20261119-按节翻译改成默认.md](../../../../../../docs/ops/planning/translation-agent/20261119-按节翻译改成默认.md). The Chinese original is authoritative.

## Translation Strategy: Section-by-Section Translation (Default for Humanities, Social Sciences, and Popular Reads)

2026-11-19. Following [Section-by-Section Translation](20261119-Translate%20by%20Section.md) and [Review of Section-by-Section Translations](20261119-Review%20After%20Section-by-Section%20Translation.md).

## Evaluation Results

All evaluations were blind, meaning users didn't know which approach was used for each submission:

| Sample | Comparison | User Feedback |
|---|---|---|
| 1. Introduction to "The Interloper," pages 12-17 | Haiku (section-by-section) vs. Top-tier model (first version), translation agency | Section-by-section translation is better, with some paragraphs superior to the translation agency's work. |
| 2. "The Interloper," pages 46-51 (field narrative) | Haiku (section-by-section) + semantic review vs. Original formal translation (first version, qwen3.8-flash) | Section-by-section translation is better. |
| 3. "Infidelity" manual, pages 70-75 (clinical explanations with case studies) | Haiku (section-by-section) + semantic review vs. Original formal translation (old process, Qwen3.8-27B) | Section-by-section translation is better. |
| 4. (qwen) | qwen3.8-flash (section-by-section) + semantic review vs. qwen3.8-flash (first version, formal translation) | "Okay," but the first version is slightly better. |

The section-by-section translation using qwen does not compress the content (the number of Chinese characters per paragraph is roughly the same across the three versions, totaling approximately 3201/3275/3260 characters for the 6 pages). The difference lies in the writing style: the structure allows the model more flexibility, and qwen itself cannot produce significantly better Chinese text. Technically, using the second version (section-by-section) with qwen is feasible (translating and reviewing one section at a time, all 22 sections were translated without any revisions), as the OpenAI protocol does not pass the `max_tokens` value down, and long responses for each section are handled by a shared request layer.

## User Preference: A

By default, section-by-section translation will be used for all humanities, social sciences, and popular reads, regardless of the model used (the alternative option is to only use Anthropic models, while qwen and deepseek would remain in the first version). The reasoning is:
- Haiku has shown significant improvement.
- qwen's performance is comparable to the original, but with significantly fewer requests (for the same 6 pages, the first version requires dozens of requests, approximately 45,000 input tokens, while the second version requires only 2 requests, approximately 10,000 tokens).
- Maintaining two separate processes requires managing and updating two systems.

- `agent_flow.agent_structure()`: If not set or set to a specific value, section-by-section translation is used; setting `RETAIN_AGENT_STRUCTURE=page` reverts to page-by-page translation (first version).
- For other formats like academic papers and textbooks, the default remains page-by-page.
- The fingerprint for page-by-page translation remains unchanged, while the fingerprint for section-by-section translation includes "+structure:section". When translating humanities texts, users who start the translation and then retry or resume later will have the text translated from the beginning using the section-by-section approach (OCR will still be used; the request cache for page-by-page translation will not be applicable).
- The default setting for `DocumentRun` and the default setting in `agent_lab` remain page-by-page (for comparison purposes), while the formal process is determined by `agent_structure()`.
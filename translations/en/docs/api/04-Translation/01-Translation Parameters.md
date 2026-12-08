> English translation of [docs/api/04-翻译/01-翻译参数.md](../../../../../docs/api/04-翻译/01-翻译参数.md). The Chinese original is authoritative.

## Translation Parameters

Translation parameters are located within the `translation` object in the create task request.

## Common Fields

```json
{
  "translation": {
    "api_key": "secret",
    "base_url": "https://api.deepseek.com/v1",
    "model": "deepseek-flash",
    "workers": 100,
    "batch_size": 1,
    "mode": "sci",
    "math_mode": "direct_typst",
    "context_mode": "needed",
    "glossary_mode": "matched",
    "memory_mode": "matched"
  }
}
```

Field Descriptions:

- `api_key`: The API key for the downstream large language model. This will not be echoed in the response.
- `base_url`: The base URL for the downstream model, compatible with OpenAI.
- `model`: The model name.
- `workers`: The number of concurrent translation workers. Maximum 256 (starting October 24, 2026. Exceeding this will result in an error: `translation.workers must be at most 256`).
- `batch_size`: The number of translation items included in each request. Maximum 1000 ( `classify_batch_size` is also limited to 1000).
- `mode`: The translation mode.
- `math_mode`: The formula processing mode. The default is `direct_typst`.
- `context_mode`: The context injection strategy.
- `glossary_mode`: The terminology injection strategy.
- `memory_mode`: The translation memory injection strategy.

## Preparation (`preparation`)

Optional, defaults to `off`. This generates the entire book's terminology library and style guide upfront before the initial translation, freezes them, and includes them in the input fingerprint of the translation checkpoint.

| Value | Behavior |
| --- | --- |
| `off` (default) | No output is generated. The prompt and unit cache keys are identical to when this field is not present. |
| `artifacts_only` | Only generates and freezes `translated/term-base.v1.json` and `translated/style-guide.v1.json`, without injecting them into the prompt. |
| `terms` | Generates the output and injects the terminology library in chunks (using the existing terminology table matching mechanism, prioritizing user terminology entries). |
| `terms+style` | In addition to `terms`, injects the style guide into the system prefix. |
| `editorial` | In addition to `terms+style`, a terminology specialist (model) reviews the terminology library after an initial scan: locks down the translation for professional terminology; preserves the original text for journal titles and book titles (using a "preserve" injection); does not lock or check people's names or organizations; removes common words. Annotations are only added to professional terminology that is marked with `annotate` during review. The review results are written to the `category`, `treatment`, `annotate`, and top-level `review` sections of `term-base.v1.json`. If some terms have been reviewed and others have not, the terminology library is not frozen, and a new initial scan and review will be performed on the next run. |

When injection is enabled, the injected content is included in the unit cache key, and switching between enabled and disabled states will not hit the old cache. Other values are rejected (with a 400 error) and will not be silently converted to the default value.

## Refinement (`refine` / `refine_max_items` / `refine_max_tokens`)

Optional, defaults to `refine=off`. Refinement involves "identifying errors and making targeted corrections" to the submitted translations. It runs during the rendering phase, before the actual rendering. Each accepted modification is recorded in the revision history (`source=refine`), and the original translation can be reverted. The report is written to `artifacts/refine_report.v1.json`, and the reading interface is `GET /api/v1/jobs/{job_id}/reports/refine`.

| Field | Value | Default | Description |
| --- | --- | --- | --- |
| `refine` | `off` / `review_only` / `review_and_fix` / `editorial` | `off` | `off`: Behaves the same as when this field is not present; `review_only`: Only identifies errors and generates a report; `review_and_fix`: Makes targeted corrections for critical and major issues; `editorial`: Editorial mode (see below). Other values are rejected (with a 400 error). |
| `refine_max_items` | Integer ≥ 0 | `0` | The maximum number of segments to be reviewed. `0` means unlimited (defaults to reviewing the entire book). |
| `refine_max_tokens` | Integer ≥ 0 | `0` | The total token limit for identifying and correcting errors. `0` means unlimited (default).  Each segment is approximately 330 tokens, so you can estimate the cost based on the number of segments. |

This only runs automatically during the "rendering immediately after translation" (`trigger=auto`).  Regular re-renders do not include refinement. Completed, older tasks can be refined in place using `retry-stage` with `stage=refine` (see "Stage Operations / retry-stage"), which is a one-time operation and does not change the task's `refine` setting.  The `reviewer_*` fields are used for identifying errors, and leaving them blank will revert to the translation model.

### Editorial Mode (`refine=editorial`)

Similar to `review_and_fix`, this runs before rendering and writes changes to the revision history. The difference is how the issues are handled:

1. **Rule-based corrections** (e.g., missing English cross-references): Identified as major or critical issues by the reviewer and quality control.
2. **When reviewer comments require changing the locked translation in the terminology library**, a terminology specialist (model) makes the decision: either maintain the original translation, change the terminology library (all blocks using the old translation are unified according to the rule, reported in `editorial.term_changes`), or hand it over to a human (reported in `editorial.disputes`). User terminology entries are always maintained. Inconsistent words throughout the book (some instances use the English, others are translated) are also determined by the terminology specialist on how to standardize them (`editorial.term_patrol`).
3. **The editor (model, only sees the list of issues, not the entire text)** selects from the allowed actions for each segment: make a local change / rewrite the entire segment / do not change / hand it over. The allowed actions are calculated based on the rules: severe omissions and numerical errors cannot be "not changed"; local changes are limited to a maximum of 2 times; if a formula or fragment is not unique, it will be rejected and no further changes will be allowed; rewriting the entire segment is limited to a maximum of 1 time. If the editor selects an action outside of the allowed actions or the request fails, the default action is taken (severe issues are rewritten, and other issues are locally changed). When the translation model's thinking depth is "automatic," the editor uses a medium thinking depth.
4. **Revisions are executed.** Each change goes through the same acceptance process as refinement (pre-rendering preview, placeholder and formula validation, no new issues from quality control, length budget). Blocks that have been changed are re-evaluated for quality control issues based on the modified results.
5. **The changed blocks are returned for review** (`editorial.recheck`), and new issues are added to the next round. Issues that are not resolved are passed on to the next round, with a maximum of 2 rounds. The remaining issues are added to a "waiting for human review" queue (reported in `editorial.escalated`, including the results of each attempt; details are visible in the book details. The old terminal agent was removed on 2026-11-03).

The models for reviewers, editors, revisions, and terminology specialists are requested in batches (with a maximum of 4 concurrent requests), and the changes are written back sequentially, block by block.

A log is kept in `artifacts/editorial/ledger.jsonl` (only appended: issue list, editor decisions, revision results, disputes and resolutions, hand-off). If the run is interrupted, the next time the translation is rendered, the run that was interrupted for the same translation will be resumed: the issue list from the log is reused, no new review is performed, and blocks that have already been changed are not processed. The report is in the same file as refinement, with `mode=editorial`, and there is a separate `editorial` section. Each modification record includes `action` (patch / rewrite) and `round`.

## API Protocol and Thinking Depth (`api_protocol` / `thinking`)

| Field | Value | Default | Description |
|---|---|---|---|
| `api_protocol` | `openai` / `anthropic` | `openai` | `openai`: `POST {base_url}/chat/completions`, `Authorization: Bearer`; `anthropic`: `POST {base_url}/messages`, `x-api-key` + `anthropic-version` (Anthropic Messages API). |
| `thinking` | `auto` / `off` / `low` / `medium` / `high` / `max` | `auto` | The thinking depth for the translation model. |
| `reviewer_api_protocol` | Blank / Same as above | Blank | The API protocol for the reviewer model. Blank means it will use the same protocol as `api_protocol`. |
| `reviewer_thinking` | Blank / Same as above | Blank | The thinking depth for the reviewer model. Blank means it will use the same depth as `thinking`. |

How `thinking` is applied to the request:

- `auto`: This disables or reduces thinking for models that have been tested to perform well with it (DashScope's qwen3.8-flash has thinking disabled, DeepSeek's glm-5.3-flash is set to `low`, and Anthropic's claude-haiku-5-5 is set to `low` starting October 31, 2026). For other models, no fields are added, and the service provider's default is used.
- For other values, the fields are changed according to the protocol and service provider: DashScope uses `enable_thinking` + `thinking_budget`; DeepSeek uses `reasoning_effort` / `thinking`; OpenAI uses `reasoning_effort` (`off` maps to `none`, `max` maps to `xhigh`); other OpenAI-format interfaces use `reasoning_effort`; Anthropic first uses adaptive thinking + `output_config.effort`, and if that is not supported, it uses `thinking.budget_tokens`.
- If the service provider rejects these fields with a 400 error, it will automatically revert to the next set of fields, and the last set will be without any thinking fields. This prevents translation failures due to thinking settings.
- With the Anthropic protocol, if `off` is specified, adaptive thinking + `output_config.effort: low` will be used (starting October 31, 2026; previously, no field was added). If adaptive thinking is not supported for older models, they will receive a 400 error once and then no field will be added (these models were not designed to have thinking enabled).
- With the Anthropic protocol, structural output is changed to a "only output JSON" requirement in the system prompt; when thinking is enabled, the `temperature` parameter is not passed.
- Prompt caching: The system prompt is divided into two parts: the rules that are consistent for the entire book are in the first part (add a `cache_control` breakpoint for Anthropic protocol), and the document guidance and memory for batch retrieval are in the second part. When caching is enabled, only one request is made, and after it starts returning (with a maximum wait time of 2.5 seconds), the remaining requests are sent. `RETAIN_TRANSLATION_PROMPT_CACHE=off` disables caching. For OpenAI-format interfaces, the two parts are combined into a single system prompt before sending, with the rules still in the first part, and prefixes are used for automatic caching as before.

## Translation Engine (`engine`)

Added on October 30, 2026.  Only add, do not modify: if not submitting, it's `legacy`, behaving exactly the same as before.

| Value | Behavior |
| --- | --- |
| `legacy` (default) | Existing process: batch translation, retries, garbled reconstruction, agent fixes, and final translation. |
| `agent` | Translation agent (`backend/translation-agent`): First reads the entire book (genre, style, terminology, names, all title translations), then translates one entire page in page order, each segment is checked by a program (formulas, numbering, markers, terminology, etc.), segments that do not pass are re-translated separately; after each page is translated, it is reviewed once: humanities and social sciences and popular books are reviewed in two rounds (first compare with the original text to check for meaning, then the editor only corrects the writing style), other genres are only corrected for the segments that are flagged in the issue list. |

Requirements and differences for `agent`:

- Supports all three `api_protocol` values (`openai`, `openai_responses`, and `anthropic`); only `anthropic` was supported before November 18, 2026 (an error will occur if another protocol is used: `translation.engine=agent requires translation.api_protocol=anthropic`), but this error will no longer occur. `math_mode` is handled as `direct_typst`.
- For both OpenAI protocol options, requests are sent through the translation's shared request layer (the same handling as with `legacy` for temperature, thinking fields, and JSON schema incompatibilities). If the service provider does not support JSON, it will revert to a JSON object.
- For the Anthropic protocol, the agent makes `messages` requests directly, as before.
- For both OpenAI protocol options, the translation process uses the same request layer as the shared request layer (same handling as with `legacy` for temperature, thinking fields, and JSON schema incompatibilities).
- For OpenAI protocol options, if the request is reverted to a JSON object (or it was originally a JSON object), the `input` section of the request must include a developer message in JSON format at the beginning, along with the original schema. The system prompt remains in the `instructions` section. OpenAI only looks for the word "json" in the `input` section, and if this was previously rejected, it will now also result in a 400 error (`Response input messages must contain the word 'json'`). In the `request_meta` section of the failure log, `response_format=none` will no longer be used; instead, `text.format=…` will be used.
- For the `openai_responses` protocol, when reverting to a JSON object (or it was originally a JSON object), the `input` section (or the section that becomes the `input` section) must include a developer message in JSON format, along with the original schema; the system prompt remains in the `instructions` section.
- The page reading, continuation, page strategy, and block classification, breakpoints, real-time translation, translation list, quality control, and rendering are the same as `legacy`; `batch_size` and `preparation` do not apply (the agent automatically performs initial reading and terminology library generation); `workers` only controls the preceding page strategy and continuation checks; the agent translates one page at a time in page order.
- `preparation` is handled as `off` (the agent automatically performs initial reading and does not run the terminology pre-scan and terminology review); the `refine` feature does not automatically run after translation (each page has already been reviewed by the agent), but the manual "retry rendering + refinement" feature is still available for the task. This was added on October 30, 2026, and previously, these features would run automatically, incurring unnecessary costs.
- The task's terminology library is used as before: `preserve` preserves the original text, `canonical` locks the terminology, and `preferred` uses the reviewed terminology (these must be used).
- Segments that cannot be translated even after re-translation are preserved as-is, marked as "dead letter" (`translation_diagnostics.degradation_reason = agent_fallback_source`), and are not blocked from being published. The task is completed with a notification of how many segments could not be translated.
- If the quota is used up or the API key is invalid, the translation phase fails, and the pages that have already been translated are kept; retried tasks resume from the point of interruption, and requests that have already been made do not incur additional costs.
- The usage log is recorded as `table_translation` (for "table translation").
- The task details request parameters echo `translation.engine`.

## Table Translation (`tables`)

Added on November 14, 2026 (Table Translation T3). Only add, do not modify: if not submitting, it's `keep`, behaving exactly the same as before.

| Value | Behavior |
| --- | --- |
| `keep` (default) | The entire table is preserved as-is (title and notes are translated normally). |
| `translate` | After the main text is translated, the table agent translates each table individually, and the results are written to `translated/tables.v1.json`. |

Currently, how `translate` works:

- Only tables with text layers are translated (table model `table.v1`: the structure is obtained from the OCR HTML, and the original text of the cells is obtained from the text layer of the original PDF); tables without text layers or with unreliable structures (parallel OCR, missing columns) are skipped, and the reason is written in the result.  The decision to translate or not is made by a human reviewer.
- Each table goes through a limited number of loops (a maximum of 6 rounds): the model provides one JSON action per round (either to retrieve a translation or to translate a cell), and the program checks each cell for numbers, superscripts, and whether it has been translated correctly, and if not, the cell is returned for re-submission. If there are still cells that have not been determined after the maximum number of rounds, the entire table is preserved as-is. Rules for numbers, chemical formulas, and numbering are defined before translation.
- The terminology is used according to the following priority: task terminology table > terminology defined in the main translation (`job-memory.json`) > terminology from previous translations.
- For retried tasks, if the same table (same engine, same prompt version, same cells, same table title) is in `tables.v1.json`, it is directly reused, without incurring additional costs.
- If the translation key is rejected by the upstream service (401/402/403), the entire task is stopped, and the pages that have already been translated are kept, just like with the main text; other request errors only cause the specific table to be preserved as-is.
- The usage log is recorded as `table_translation`.
- **This feature has not yet been integrated with PDF, Word, or page reading** (T4, T5 will be implemented later), so it only creates an additional output file for now.

## Directory Translation (`toc`)

Added on November 25, 2026, and **defaults to `agent`** (user-defined).

| Value | Behavior |
| --- | --- |
| `agent` (default) | The directory agent runs in parallel with the regular translation: at the beginning of the translation (along with domain recognition), the entire book's directory entries are translated once, and each entry is checked; the translated names are also used for titles with the same name in the main text (including titles with prefixes like "1.2", "Chapter 1:", "Appendix A"). These translated entries are used as the defined translations for the main text, and no further requests are made for them; the directory and main text titles are identical. The results are written to `translated/toc-agent.v1.json`. |
| `translate` | The directory entries are submitted to the regular translation process (this was the behavior before November 25, 2026). |

- This only applies to directory entries that are extracted as text layers ( `structure_role = toc_entry`); books without directory entries are handled the same as with `translate`.
  Scanned directory pages (without a text layer) currently cannot be split into entries and, as before, are submitted whole to the regular translation process.
- If a directory entry cannot be translated or the model request fails, the entry is not provided with a translation, and it is submitted to the regular translation process; this is no different from using `translate`. If the entire directory agent fails, only a log is created, and the translation continues.
- Translated entries that are not included in the translation checkpoint (starting November 26, 2026; previously, they were included) are not reused, and existing breakpoints are used to continue the translation; for retried tasks, the same entries are reused in `toc-agent.v1.json` without incurring additional costs.
- The usage log is recorded as `toc_translation`.
- **Symbol tables** (since 2026-11-29, same switch): a paper's symbol table (Nomenclature / Notation / List of Symbols / Abbreviations) is split into entries by text layer during normalization
  (`structure_role = symbol_entry`; only the descriptions are boxed, symbols, equals signs and units stay in the original image). With `agent`, the descriptions of the whole book are translated in one go (result written to `translated/symbol-agent.v1.json`),
  handed to the translation engine as fixed translations, and the translations are written back into the symbol table at the original position on the original baseline; "description source → translated term" (units removed) also serves as this book's glossary terms, present before the body translation starts,
  so the same word in the body gets the same translation (injected only as a suggestion, like the entries from the pre-translation term scan; for source terms already in the user's glossary, the user's are used). The terms do not enter the checkpoint fingerprint.
  With `translate`, symbol table entries are translated block by block like regular translation and are not used as terms. Symbol tables that are not recognized are translated as whole blocks, as before.
- The `translation.toc` parameter is echoed in the task details request parameters; for tasks created before this feature was added, this parameter does not exist, but the behavior is `agent` and the translation is not affected.

## Reviewer Model Configuration Options (`reviewer_*`)

All optional, default empty string. Used in two places: error-spotting in post-translation refinement (`refine`); and, with `engine=agent`, the per-page review and editorial rewrite (since 2026-11-18, see "Translation Engine" above).

- `reviewer_model`: The reviewer model name; if left empty, falls back to `model`.
- `reviewer_base_url`: The reviewer model endpoint; must start with `http://` or `https://`; if left empty, falls back to `base_url`.
- `reviewer_api_key`: Inline key. Handled exactly like `api_key`: when the job is created it is imported into the credential store, replaced by `reviewer_credential_ref` and cleared, never stored in plain text; the response only echoes `reviewer_api_key_configured`.
- `reviewer_credential_ref`: Credential reference (kind `translation_api_key`); mutually exclusive with `reviewer_api_key`.

When neither is given: if `reviewer_base_url` is empty or the same as `base_url`, it falls back to the translation key; if `reviewer_base_url` points at a different provider, there is no fallback, so the translation key is never sent to another service.

## Frontend Rules

- The standard user interface only displays core options such as the model, concurrency, and glossary.
- `context_mode`, `glossary_mode`, and `memory_mode` are more suitable as advanced options.
- `preparation`, `refine`, and `reviewer_*` are also placed in the advanced options; their behavior remains the same as before when not submitted.
- `api_protocol` and `thinking` are configured based on the service provider settings (in the "Interface Protocol" and "Thinking Depth" settings pages); when not submitted, they default to `openai` / `auto`, which is consistent with the previous behavior.
- `engine` is placed in the advanced options. All three interface protocols can select `agent` (previously, only Anthropic was available; this will be updated before 2026-11-18); when not submitted, it defaults to `legacy`.
- `tables` will not be included in the interface for now: until the reading page and PDF viewer implement the table translation feature (T4, T5), users will not see the effects.
- `toc` should not be included in the interface (default is `agent`); to disable the table of contents agent, submit the `translate` option.
- Do not store `api_key` or `reviewer_api_key` in visible logs or events.
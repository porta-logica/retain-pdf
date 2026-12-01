> English translation of [experiments/problem/translation.md](../../../../../experiments/problem/translation.md). The Chinese original is authoritative.

# 1. Recommended Overall Architecture

Avoid translating based on individual pages or raw blocks. We recommend using **translation units (TUs)** as the smallest unit of translation.

However, a TU is not simply a sentence or an OCR block. It should be a structured object:

```json
{
  "tu_id": "p0123_b0045_u0002",
  "page_idx": 123,
  "block_ids": ["b0045"],
  "source_text": "...",
  "protected_spans": [...],
  "layout_anchor": {
    "bbox": [...],
    "reading_order": 45,
    "block_kind": "text",
    "layout_role": "body"
  },
  "context": {
    "prev_summary": "...",
    "next_hint": "...",
    "section_title": "..."
  },
  "constraints": {
    "must_terms": [...],
    "placeholders": [...]
  }
}
```

We recommend changing the pipeline to this:

```
OCR normalized JSON
→ layout graph construction
→ block cleanup / formula / placeholder protection
→ TU segmentation
→ continuation candidate detection
→ glossary / memory retrieval
→ immutable context snapshot
→ scheduling / batching
→ LLM structured translation
→ deterministic validator
→ targeted retry
→ targeted repair
→ second validator
→ degraded export decision
→ diagnostics / manifest
```

There are three key changes:

1. **Build the layout graph first, then segment into TUs.**

   Do not simply concatenate blocks based on `reading_order`. Treat each block as a node in a graph, with edges representing:

   - Adjacency within the same page.
   - Adjacency within the same column.
   - Potential cross-column relationships.
   - Potential cross-page relationships.
   - Relationships between titles and body text.
   - Relationships between captions and figures/tables.
   - Relationships between footnotes and the main text references.

2. **Separate translation units and rendering units.**

   A single TU can span multiple blocks, but during re-assembly, the original block anchor should still be preserved.

   This way, even if continuation detection is incorrect, it won't immediately ruin the overall page structure.

3. **All outputs should have associated status information.**

   Each TU should have the following information:

```json
{
  "status": "ok | repaired | warning | failed | fallback_source",
  "severity": "P0 | P1 | P2 | P3",
  "validator_errors": [...],
  "repair_attempts": 1,
  "exportable": true
}
```

The most dangerous phrase in a large document system is: "It either succeeds completely, or fails completely."

A 500-page task must allow for **partial failures, partial degradation, and overall exportability**.

# 2. How to Choose: Block, Paragraph, Page, or TU?

Recommended Conclusion:

| Granularity | Recommended? | Reason |
|---|---|---|
|---|---|---|
| page | Not recommended as the smallest translation unit | Prompts are too large, page structure is complex, failure is costly, and retry costs are high. |
| block | Not recommended for direct translation | OCR blocks often break up sentences, and context is unstable. |
| paragraph | Can be used as an intermediate layer | Useful for body text, but not reliable for tables, captions, footnotes, or text near formulas. |
| TU | Recommended | Can be dynamically segmented based on semantics and layout, making it suitable for concurrency, validation, repair, and re-assembly. |

Recommended TU size:

```
Normal body text: 80 to 300 tokens
Complex scientific paragraphs: 100 to 500 tokens
Table cell: A single cell or a group of similar cells
Caption: Complete caption
Title: Separate TU
Formula description: Text outside the formula should be a separate TU; the formula itself should be protected.
Footnote: Separate TU, but with reference context.
```

Do not aim for the largest possible TU size.

Larger TUs provide more context, but they also increase the risk of empty translations, information leakage, timeouts, and formatting errors. Your current symptoms suggest that the batch size or TU size is too large, the constraints are too restrictive, and the retry strategy is not granular enough.

# 3. Where to Place Continuation Detection

My recommendation is a three-stage approach:

```
LLM pre-processing: Rules + layout graph generation of continuation candidates
LLM processing: Only allow judgments of low-risk semantic relationships; do not allow direct structural changes.
Post-translation: Only perform local repairs; do not perform large-scale rearrangements.
```

## 3.1 What Must Be Done Before the LLM

Continuation primarily involves structural issues, so rules should first be used to generate candidate continuations. Signals include:

1. Geometric signals
   - Vertical distance between bounding boxes.
   - X-axis overlap within the same column.
   - Column width.
   - Page margins.
   - Whether it crosses a page.
   - Whether it is in a header/footer area.

2. Text signals
   - Whether the previous block ends with a period, question mark, colon, or semicolon.
   - Whether the next block starts with a lowercase letter.
   - Whether it is hyphenated.
   - Whether it looks like a list item.
   - Whether it looks like a title.
   - Whether it contains a formula number.

3. Semantic role signals
   - Body text can be a candidate for continuation with other body text.
   - A title should not be merged with body text.
   - A caption should not be merged with body text.
   - A footnote should not be merged with body text; only establish a reference relationship.

4. Reading order signals
   - Continuous order within the same page.
   - Whether the order jumps across columns.
   - Whether it starts from the last body text on the previous page and goes to the first body text on the next page.

The output should not be a simple "yes/no" but rather:

```json
{
  "edge_type": "same_paragraph_candidate",
  "confidence": 0.82,
  "risk": "low | medium | high",
  "reasons": ["no_terminal_punctuation", "same_column", "small_vertical_gap"]
}
```

## 3.2 The LLM Can Only Handle Low-Confidence Candidates

Do not let the LLM freely decide on cross-page merging.

It can answer:

```json
{
  "is_continuation": true,
  "confidence": 0.67,
  "reason_code": "sentence_continues"
}
```

But it should not directly merge two blocks into a new structure. Structural changes must be executed by your rule layer.

## 3.3 Methods to Reduce Catastrophic Misjudgments

The most important rule: **Do not perform destructive merges.**

That is, even if two blocks are identified as a continuation, do not eliminate the original blocks. Use a virtual paragraph group:

```json
{
  "paragraph_group_id": "pg_123",
  "members": ["b10", "b11"],
  "merge_mode": "virtual",
  "render_split": "preserve_original_blocks"
}
```

During translation, you can treat them as a single TU or adjacent TUs, but re-assembly should still split them back into blocks.

If re-assembly is difficult, allow a single TU to produce `translated_segments` for multiple blocks:

```json
{
  "tu_id": "tu_123",
  "segments": [
    {"block_id": "b10", "translated_text": "..."},
    {"block_id": "b11", "translated_text": "..."}
  ]
}
```

Strategies for high-risk continuations:

```
High confidence: Allow virtual merging for translation.
Medium confidence: Translate separately but provide read-only neighbor context.
Low confidence: Completely separate and only enter diagnostics.
```

This way, misjudgments will not escalate into page-level incidents.

# 4. Quality Gate Grading

You should not only have pass/fail. We recommend a four-level system.

## 4.1 P0: Must Block the TU from Export

These issues cannot be ignored:

| Type | Example | Handling |
|---|---|---|
| Empty translation | Source is not empty, but the target is empty | Retry or repair; if it fails, use `fallback_source` and mark it in red. |
| Schema error | JSON parsing fails, fields are missing, IDs don't match | Retry |
| Item count error | Input 10 TUs, output 9 or 11 | Retry |
| Placeholder missing | `⟦PH_001⟧` is missing, duplicated, or rewritten | Repair; if it fails, it fails. |
| Formula corruption | LaTeX tokens are lost, or the formula number is incorrect | Repair or roll back. |
| Explanation leakage | Phrases like "This can be translated as" or "Here is the translation" appear | Repair |
| Obvious untranslated text | Entire paragraphs remain in English, but the target is Chinese | Retry/repair |
| Severe truncation | The target is abnormally short, and the meaning is obviously incomplete | Retry |
| Wrong page/wrong ID | The target is written to a different `tu_id` | Block |
| Incorrect protection span order | References, footnotes, or formula order is incorrect | Repair |

P0 is a **local block**, not a complete PDF block.

Unless P0 exceeds the threshold, such as:

```
P0 TU ratio > 0.5%
or P0 page ratio > 2%
or 3 consecutive pages have P0
```

Then block the entire document from export.

## 4.2 P1: Must Attempt Repair, But Degradation is Allowed

| Type | Example | Handling |
|---|---|---|
| Hard constraint on terminology not met | The user glossary specifies that A must be translated as B | Repair |
| Moderate English residue | Some English phrases remain, but not formulas or abbreviations | Repair |
| Minor formatting errors | Inconsistencies in list symbols, line breaks, or punctuation | Repair |
| Abnormal length ratio | The target/source ratio is abnormal | Repair |
| Duplicate output | The same sentence is repeated twice | Repair |
| Obvious style deviation | Becomes a summary, explanation, or rewrite | Repair |

If the repair fails for P1, it can be exported, but it must be included in the manifest.

## 4.3 P2: Only Go to Diagnostics

| Type | Example |
|---|---|
| Soft terminology preference not met | The domain glossary recommends a word, but it's not used |
| Small amount of English residue | DNA, HOMO, Gaussian, which may not be translated |
| Low-confidence continuation | The structure is uncertain but does not cause formatting errors |
| Slightly longer translation | May affect layout, but does not disrupt content |
| Slight inconsistency in style | "The calculation results show" vs. "The calculation results indicate" |

## 4.4 P3: Statistical Indicators

Examples:

```
Average length expansion rate
Terminology hit rate
Repair success rate
Number of tail retries
Number of warnings per page
```

P3 does not affect export; it is only used for health checks and regression testing.

# 5. How to Design the Repair Pipeline

Repair should not be a re-translation.

Repair should be a **localized fix for validator errors**.

Recommended state machine:

```
translate
→ validate
→ if P0/P1: targeted retry
→ validate
→ if still failed: targeted repair
→ validate again
→ if still failed: fallback policy
→ manifest
```

The LLM repair must be followed by another validation.

Do not blur this boundary. If the LLM participates in the generation, the result must pass validation. The structured output and validator are the core defense lines of a production system, not accessories to the prompt. Structured output reduces the risk of parsing and formatting drift, but still requires schema validation and business rule checks. [Cohere, Validating Outputs, https://cohere.com/llmu/validating-llm-outputs, accessed May 27, 2026][[1]](https://cohere.com/llmu/validating-llm-outputs)

## 5.1 The Repair Input Should Be Very Small

Do not feed the entire page to the repair process. Provide it with:

```json
{
  "source_text": "...",
  "bad_translation": "...",
  "validator_errors": [
    {
      "code": "PLACEHOLDER_MISSING",
      "missing": ["⟦MATH_003⟧"]
    }
  ],
  "constraints": {
    "must_keep_placeholders": ["⟦MATH_003⟧"]
  }
}
```

Let it output only:

```json
{
  "tu_id": "...",
  "repaired_translation": "..."
}
```

## 5.2 Repair Classification

| Error | Recommended Repair Method |
|---|---|
| Placeholder missing | Use rules to fix if the position can be determined; if not, use the LLM. |
| Formula corruption | Prioritize rule-based re-insertion to prevent the LLM from rewriting the formula. |
| Empty translation | Retranslate; do not call it a repair. |
| English residue | LLM repair |
| Explanation leakage | Rule-based removal + validator; use the LLM for repair if necessary. |
| Terminology not matched | LLM repair, but with a hard glossary. |
| Duplicate output | Prioritize rule-based deduplication; use the LLM if the meaning is uncertain. |
| Continuation merge error | It is not recommended to hard-fix; instead, return to TU segmentation and re-run the local area. |

## 5.3 What to Do After Repair Fails

Do not silently preserve bad translations. Recommended strategies:

```
P0 repair fails:
  Use `fallback_source`, mark `failed_exportable=false` or `true` depending on the business.
  Record in the manifest.
  Prompt for manual review in the UI.

P1 repair fails:
  Keep the best candidate.
  status=warning.
  Record in diagnostics.

P2:
  Do not repair; only record.
```

Is it allowed to fall back to the original text?

Yes, but it must be explicitly marked:

```json
{
  "status": "fallback_source",
  "reason": "EMPTY_TRANSLATION_REPAIR_FAILED",
  "display_text": "Original text...",
  "needs_review": true
}
```

Do not disguise `fallback_source` as a successful translation. This is a big pitfall.

# 6. How to Handle Tail Latency

Your last few batches are slow, usually due to four types of causes:

1. The batch contains very long items.
2. Certain requests trigger slow paths in the model.
3. After a 429 error, backoff leads to queuing.
4. When the main queue is ending, only stragglers remain.

We recommend using three queues:

```
main_queue: Initial translation
retry_queue: Retries after 429/5xx/timeout
tail_queue: Slow items, difficult items, repair items
```

Do not retry indefinitely within the main queue. The main queue should only run initial attempts and a very small number of quick retries.

## 6.1 Timeout Strategy

Set dynamic timeouts based on token length:

```
timeout = base + α * input_tokens + β * expected_output_tokens
```

Do not use the same timeout for all items. Short titles and long paragraphs should not be treated the same.

## 6.2 429

429 must respect the `Retry-After` header. If the header is missing, use exponential backoff with jitter. Common 429 handling includes rate limiting, queuing, waiting according to server prompts, and exponential backoff. [Postman, HTTP Error 429 Too Many Requests, https://blog.postman.com/http-error-429/, accessed May 27, 2026][[2]](https://blog.postman.com/http-error-429/)

Strategy:

```
429:
  Place in the `throttle_retry_queue`.
  Rate limit based on provider/model.
  Do not use main_queue worker resources.
```

## 6.3 5xx

```
5xx:
  Retry 1 to 2 times.
  Exponential backoff with jitter.
  If the number of retries exceeds the limit, move to the tail_queue.
```

## 6.4 Single Slow Item

Recommended:

```
If the latency exceeds the current model's p95 latency:
  Mark as a `slow_candidate`.

If the latency exceeds p99 or a hard deadline:
  Cancel or hedge.
  Place in the tail_queue.
```

A hedged request can reduce tail latency, but be cautious. Requesting the LLM is expensive and should not be done randomly. Only use it for:

```
High-value tasks.
Tasks that are close to the deadline.
When the queue has very few items remaining.
When the 429 rate is low.
When there is sufficient token budget available.
```

Only then should you hedge.

## 6.5 When Does Tail Retry Start

Two triggering conditions:

```
If the remaining items in the main_queue are less than 10% to 20%.
Or
If the age of a particular item exceeds p95_latency * 1.5.
```

Resource allocation recommendations:

```
main_queue: 80% of workers.
retry_queue: 15% of workers.
tail_queue: 5% of workers.
```

When the main_queue is below 20%:

```
main_queue: 50%
retry_queue: 25%
tail_queue: 25%
```

This prevents the tail queue from consuming resources from normal tasks.

## 6.6 Batch Strategy

Do not use a fixed batch size. Use token bucket batching:

```
Each batch has the following limits:
  max_items
  max_input_tokens
  max_expected_output_tokens
  max_layout_complexity
```

And sort the batch by complexity:

```
short_title
normal_paragraph
long_paragraph
table_cell
caption
formula_heavy
repair
```

Do not mix formula-heavy items with normal text in the same batch. One bad item can slow down the entire batch.

# 7. How to Design Glossary/Memory/Context

Do not rely on putting all glossaries into the prompt to achieve terminology consistency.

It should be **layered, with retrieval, and a distinction between hard and soft constraints**.

Translation memory and glossary are two different things: TM reuses previously translated segments, while a glossary manages terminology and specifies translation preferences. Both can improve consistency, but they have different functions. [Language Scientific, What’s The Difference Between Translation Memory and Glossary, https://www.languagescientific.com/whats-the-difference-between-translation-memory-tm-and-a-glossary/, accessed May 27, 2026][[3]](https://www.languagescientific.com/whats-the-difference-between-translation-memory-tm-and-a-glossary/)

CAT/TMS tools typically separate glossaries, translation memories, tags, or placeholder QA. [Smartcat, Translation memories glossaries, https://help.smartcat.com/6987550190610-leveraging-smartcat-linguistic-assets/, accessed May 27, 2026][[4]](https://help.smartcat.com/6987550190610-leveraging-smartcat-linguistic-assets/)

## 7.1 Recommended Priority

```
L0: User-enforced glossary.
L1: Project glossary.
L2: Terminology table within the document.
L3: Automatically extracted memory.
L4: Domain dictionary.
L5: Model's default knowledge.
```

In case of conflict:

```
User-enforced glossary > Project glossary > Document terminology > Memory > Domain dictionary
```

Each term should have attributes:

```json
{
  "source": "oscillator strength",
  "target": "振子强度",
  "priority": "hard | preferred | hint",
  "domain": "computational_chemistry",
  "case_sensitive": false,
  "allowed_variants": ["振子强度"],
  "do_not_translate": false
}
```

## 7.2 Inject the glossary into each item, do not globally inject it into the entire document.

```
Global: Translation style, target language, and a small number of high-priority terms.
Local: Hard/preferred terms that match the current translation unit (TU).
Retrieval: Top-K similar translation memory (TM) examples.
Context: The previous summary, without including large portions of the original text.

Local glossary retrieval:

source_text: exact match
+ lemma/stem match
+ phrase match
+ domain match
+ section match

Recommended number of terms to inject into each TU:

hard terms: Unlimited, but usually not many
preferred terms: Top 10 to 30
hint terms: Top 5 to 10
TM examples: Top 1 to 3

Do not exceed these quantities. The larger the prompt, the slower and less stable the process. You have already experienced this.

## 7.3 Terminology Validator

Do not rely solely on the prompt for terminology consistency. Implement a validator:

If the source text contains a hard term:
  The target text must contain the specified translation.
Otherwise, perform P1 repair.

If the source text contains a preferred term:
  If the target text does not match, perform P2 diagnostics.

Terminology QA and placeholder QA are common items in translation quality checks. [Phrase, Quality Assurance Strings, https://support.phrase.com/hc/en-us/articles/5820046486684-Quality-Assurance-Strings, accessed 2026-05-27]

# 8. Concurrent Translation Memory Updates

Avoid having all workers simultaneously read and write to the same memory.

This can lead to instability:

Worker A translates term X as "甲".
Worker B simultaneously translates term X as "乙".
Worker C reads "甲".
Worker D reads "乙".
The entire document drifts.

Recommended approach: **Snapshot + epoch merge**.

## 8.1 Before Starting a Document-Level Task

Read user glossary.
Read project glossary.
Read domain glossary.
Read historical translation memory (TM).
Create memory_snapshot_v1.

All workers only read the snapshot in each round.

## 8.2 Merge Once Per Chapter or Every N Pages

For example:

One epoch every 20 pages.
Or one epoch per chapter.

After each epoch:

Collect high-confidence translations that have passed the validator.
Extract candidate terms.
Detect conflicts.
Update document_memory_v2.
Use a new snapshot for the next epoch.

This improves consistency for long documents while still providing the benefit of context from previous sections.

## 8.3 What Can Be Added to the Translation Memory (TM)

Only these items are allowed:

status=ok
or status=repaired and second_validator_pass=true
and no P0/P1 errors
and a normal source/target length ratio
and no obvious English residues

Do not add fallback_source, warnings, or unconfirmed repairs to the TM. This will spread bad translations.

# 9. Preventing Model Explanation Leakage: What's Most Important

Rank the following in order of importance:

structured output / constrained decoding
> validator
> retry / repair
> prompt constraints

Prompts are only a soft constraint.

Production systems cannot rely on a simple "only output the translation" instruction to solve the problem.

Recommended output schema:

```json
{
  "items": [
    {
      "tu_id": "string",
      "translation": "string",
      "status": "translated"
    }
  ]
}
```

Strict requirements:

additionalProperties=false
The number of items must equal the input.
tu_id must match exactly.
translation must not be empty.
translation must not contain explanatory templates.

Explanation leakage can be detected using rules:

"Here is the translation"
"Sure,"
"This passage means"
"This can be translated as"
"The translation is as follows"
"I will"
"As a"
"As an"

However, do not rely solely on keywords. Add two more checks:

Is the target text a large copy of the source text?
Does the target text contain instruction/prompt fragments?

If structured output still leaks, immediately mark it as P0/P1.

First: retry with a stricter error message.
Second: repair by stripping/extracting.
Third: failed or fallback_source.

# 10. How to Protect Formulas, Placeholders, and Inline Math

For scientific papers/textbooks in PDF format, protecting formulas must rely on rule-based placeholders.

Do not trust the model to preserve the format of formulas.

The reason is simple: formulas are precise objects, not natural language. Translating mathematical formulas requires extremely high precision in symbols, which is different from translating ordinary text. [Petersen et al., Neural Machine Translation for Mathematical Formulae, ACL 2023, https://aclanthology.org/2023.acl-long.645.pdf]

## 10.1 Objects to Protect

Recommended objects to protect:

display math
inline math
LaTeX command
formula numbering
reference numbering [1], (3.2), Eq. (5)
variable names
units
chemical formulas
DOI / URL / email
placeholders
figure captions
footnote markers

For example:

The oscillator strength $f$ is defined by Eq. (3).

Convert this to:

The oscillator strength ⟦MATH_001⟧ is defined by ⟦REF_001⟧.

Translate to:

The oscillator strength ⟦MATH_001⟧ is defined by ⟦REF_001⟧.

Restore to:

The oscillator strength $f$ is defined by Eq. (3).

If you want to translate "Eq. (3)" to "式 (3)", do not protect the entire "Eq. (3)". Instead, break it down into:

Eq. ⟦REFNUM_001⟧

Let the model translate "Eq." and protect the numbering.

## 10.2 Placeholder Token Design

Tokens must:

be difficult for the model to rewrite
be easily recognizable by regular expressions
not conflict with the main text
preserve the order
allow multiset checks
be suitable for multiset checks

Recommended:

⟦MATH_000001⟧
⟦PH_000002⟧
⟦REF_000003⟧
⟦CHEM_000004⟧

The validator checks:

The placeholder multiset in the input must equal the placeholder multiset in the output.
Whether the order is allowed to change.
Whether there are any unknown placeholders.
Whether they are repeated.
Whether they are missing.

It is not recommended to allow the LLM to repair formulas.

If possible, use rules to repair them. If not possible, re-translate the TU.

# 11. Questions to Address Before and After the Main Translation, and for Diagnostics

## 11.1 Issues to Resolve Before the Main Translation

| Issue | Reason |
|---|---|
| Cleaning OCR output | Dirty input can amplify LLM errors. |
| Identifying headers/footers/page numbers | Otherwise, they pollute the context. |
| Protecting formulas/placeholders | This is a hard constraint. |
| TU segmentation | Determines concurrency and failure boundaries. |
| Continuation candidate detection | Structural issues should be addressed first. |
| Glossary conflicts | Otherwise, translations will drift between sections. |
| Translation memory snapshot | Concurrency consistency depends on it. |
| Batch bucketing | Avoids long items slowing down short items. |
| Export policy | Define what is considered exportable. |

## 11.2 Repairs After Translation

| Issue | Repair method |
|---|---|
| Empty translation | Re-translate, do not repair. |
| English residues | LLM repair. |
| Explanation leakage | Rule-based stripping + LLM repair. |
| Terminology mismatch | LLM repair. |
| Minor placeholder misalignment | Rule-based repair preferred. |
| Duplicate output | Rule-based deduplication or LLM repair. |
| Length anomalies | Re-translate or LLM repair. |
| Style inconsistencies | LLM repair. |

## 11.3 Only for Diagnostics

| Issue | Reason |
|---|---|
| Soft glossary mismatch | Should not block long documents. |
| Minor English abbreviations | Common in scientific texts. |
| Low-confidence continuations | Record for human review. |
| Minor length expansion | Leave to rendering or human review. |
| Minor style variations | Difficult to eliminate completely in long documents. |
| Suspected terminology conflicts | Can be resolved in the next glossary update. |

## 11.4 Areas Where Rules Should Not Be Used for Hard Repairs

| Scenario | Why |
|---|---|
| Complex semantic retranslation | Rules do not understand semantics. |
| Large-scale reordering of continuations | Can disrupt the layout. |
| Grammar adjustments due to terminology | Requires an LLM. |
| English residues in long sentences | Rule-based replacement can create grammatical errors. |
| Table semantic normalization | Requires context. |
| Paragraph joining | Requires an LLM. |

Rules are suitable for protection, detection, rollback, and local recovery.

LLMs are suitable for semantic translation, terminology integration, and grammatical error correction.

# 12. Recommended Metrics for Documents with 500+ Pages

You need to monitor three types of metrics: throughput, quality, and structural risk.

## 12.1 Performance Metrics

```
per_item_latency_p50 / p90 / p95 / p99
per_batch_latency_p50 / p95 / p99
queue_wait_time
tokens_per_second
items_per_minute
pages_per_hour
main_queue_remaining
retry_queue_size
tail_queue_size
tail_queue_oldest_age
timeout_count
429_count
5xx_count
hedged_request_count
cancelled_request_count
```

Focus on p95/p99, not just the average. Tail latency is an inherent distribution problem, and a small number of stragglers can significantly impact the overall completion time. [Tail Latency Study, https://accelazh.github.io/storage/Tail-Latency-Study]

## 12.2 Translation Quality Metrics

```
empty_translation_count
schema_error_count
explanation_leak_count
source_copy_ratio
english_residual_ratio
length_ratio_outlier_count
duplicate_output_count
truncation_count
retry_success_rate
repair_success_rate
second_validator_fail_rate
fallback_source_count
```

## 12.3 Structural Protection Metrics

```
placeholder_mismatch_count
formula_mismatch_count
unknown_placeholder_count
placeholder_order_error_count
inline_math_restore_fail_count
citation_marker_error_count
table_cell_count_mismatch
list_marker_damage_count
```

## 12.4 Terminology Consistency Metrics

```
hard_glossary_hit_rate
preferred_glossary_hit_rate
glossary_conflict_count
term_translation_variants_per_doc
term_drift_by_chapter
TM_reuse_rate
TM_conflict_rate
memory_update_rejected_count
```

## 12.5 Continuation Risk Metrics

```
continuation_candidate_count
high_confidence_merge_count
medium_confidence_context_only_count
cross_page_merge_count
cross_column_merge_count
continuation_repair_count
context_bleed_suspected_count
paragraph_split_error_count
```

## 12.6 Document-Level Export Metrics

```
P0_count
P1_count
P2_count
P0_page_count
P1_page_count
failed_TU_ratio
fallback_TU_ratio
review_required_page_count
export_blocked_reason
```

It is recommended to define health thresholds:

```
green:
  P0 ratio < 0.1%
  fallback ratio < 0.2%
  hard glossary hit rate > 99%
  placeholder mismatch = 0 after repair

yellow:
  P0 ratio < 0.5%
  fallback ratio < 1%
  P1 ratio < 3%

red:
  P0 ratio >= 0.5%
  fallback ratio >= 1%
  placeholder mismatch unresolved > 0
  formula restore fail > 0
```

# 13. Recommended Final Strategy

If I were to define an engineering solution for you, I would do the following:

## 13.1 Before the Main Translation

```
1. Create a layout graph.
2. Clean headers/footers/page numbers.
3. Protect formulas, placeholders, references, chemical formulas, and units.
4. Segment TUs, not directly by block or page.
5. Generate continuation candidates and confidence scores only.
6. Resolve glossary conflicts first, then apply layers.
7. Use a snapshot for the translation memory.
8. Batch items based on token count and complexity.
```

## 13.2 During Translation

```
1. Use structured output.
2. Each output must include the tu_id.
3. Prohibit free-text output.
4. Use small batches and many workers.
5. Do not retry in the main queue.
6. Handle 429/5xx/timeout errors in separate queues.
```

## 13.3 After Translation

```
1. Run the deterministic validator first.
2. Only repair P0/P1 errors.
3. After repair, a second validator is required.
4. If repair fails, use fallback_source or mark as failed.
5. Prevent a small number of bad TUs from blocking the entire document.
```

## 13.4 Glossary / Memory

```
1. User glossary has the highest priority.
2. Only matching terms should be injected into each TU.
3. Only a small number of global rules should be used for document-level processing.
4. The translation memory should only be read from snapshots concurrently.
5. Merge the memory once per chapter or every 20 pages.
6. Only translations that have passed the validator can be added to the memory.
```

## 13.5 Export

```
1. For P0 errors, mark the TU as failed or use fallback_source.
2. Whether a document can be exported depends on the thresholds, not on individual failures.
3. The manifest should record all downgrades.
4. Diagnostics should be provided for human review.
```

In summary:

> The core of a PDF translation system is not to ensure that each item is translated correctly on the first attempt, but to ensure that each item can be isolated, validated, repaired, downgraded, and tracked.

> A page is a rendering unit, a block is a layout unit, and a TU is a translation unit.

> Continuation, formulas, placeholders, and glossary conflicts should be controlled before translation; English residues, explanation leakage, and terminology mismatches should be repaired after translation; soft glossary and low-confidence structural risks should be flagged for diagnostics.
```